<#
画面工坊 · 局域网启动脚本（Windows PowerShell 5.1+）

同一网络（同一 Wi-Fi / 交换机）里的同事可以用浏览器打开本机地址访问工作台。

用法（在仓库根目录）：
    .\start-lan.bat                       # 双击也可以
    .\start-lan.bat -Port 8200            # 换端口
    .\start-lan.bat -RequireToken         # 需要访问令牌才能使用（不放心网络时用）
    .\start-lan.bat -Rebuild              # 先重新构建前端
    .\start-lan.bat -OpenFirewall         # 防火墙拦截时，自动加放行规则（需管理员权限）

默认不需要访问令牌：同一网络里的人打开地址就能直接用。
加 -RequireToken 时会生成一个访问令牌（保存在 backend\data\lan-token.txt，下次沿用），
同事第一次打开网页时输入一次即可。按 Ctrl+C 停止服务。
#>
param(
    [int]$Port = 8100,
    [string]$Token = "",
    [switch]$RequireToken,
    [switch]$NoToken,          # 旧参数，现在默认就是不要令牌，保留兼容
    [switch]$Rebuild,
    [switch]$OpenFirewall
)

$ErrorActionPreference = "Stop"
try { [Console]::OutputEncoding = [System.Text.Encoding]::UTF8 } catch {}

$Root = Split-Path -Parent $PSScriptRoot
$Backend = Join-Path $Root "backend"
$Frontend = Join-Path $Root "frontend"
$Python = Join-Path $Root ".venv\Scripts\python.exe"

function Write-Step($msg) { Write-Host "==> $msg" -ForegroundColor Cyan }
function Stop-WithError($msg) { Write-Host "错误：$msg" -ForegroundColor Red; exit 1 }

# ---------- 1. Python 环境（坏了或没有就自动重建） ----------
function Test-Venv {
    if (-not (Test-Path $Python)) { return $false }
    # 不能直接用 2>$null：PS 5.1 下原生程序写 stderr 会被当成错误抛出
    $old = $ErrorActionPreference; $ErrorActionPreference = "Continue"
    try { & $Python -c "import django, rest_framework, PIL, dotenv" *> $null; return ($LASTEXITCODE -eq 0) }
    catch { return $false }
    finally { $ErrorActionPreference = $old }
}

function Find-Uv {
    $cmd = Get-Command uv -ErrorAction SilentlyContinue
    if ($cmd) { return $cmd.Source }
    $candidates = @(
        (Join-Path $env:USERPROFILE ".local\bin\uv.exe"),
        (Join-Path $env:USERPROFILE ".cargo\bin\uv.exe")
    ) + @(Get-ChildItem -Path (Join-Path $env:APPDATA "Python\Python3*\Scripts\uv.exe") -ErrorAction SilentlyContinue |
        ForEach-Object { $_.FullName })
    foreach ($c in $candidates) { if ($c -and (Test-Path $c)) { return $c } }
    return $null
}

if (-not (Test-Venv)) {
    Write-Host ""
    if (Test-Path (Join-Path $Root ".venv")) {
        Write-Host "Python 虚拟环境不可用（常见原因：项目文件夹是从别的电脑拷过来的，.venv 不能跨电脑使用）。" -ForegroundColor Yellow
    } else {
        Write-Host "还没有 Python 虚拟环境（第一次在这台电脑上运行）。" -ForegroundColor Yellow
    }
    Write-Step "自动重建 Python 环境（需要联网，首次约 1~3 分钟）"

    $uv = Find-Uv
    if (-not $uv) {
        $sysPy = Get-Command py, python -ErrorAction SilentlyContinue | Select-Object -First 1
        if (-not $sysPy) {
            Stop-WithError "这台电脑没有 Python，也没有 uv。请先安装 uv：在 PowerShell 运行`n    powershell -ExecutionPolicy ByPass -c `"irm https://astral.sh/uv/install.ps1 | iex`"`n然后重新双击 start-lan.bat。"
        }
        Write-Step "安装 uv（Python 包管理工具）"
        $old = $ErrorActionPreference; $ErrorActionPreference = "Continue"
        & $sysPy.Source -m pip install --user --quiet uv
        $ErrorActionPreference = $old
        $uv = Find-Uv
        if (-not $uv) { Stop-WithError "uv 安装失败。请手动安装 uv 后重试（见 docs\工作台使用说明.md）。" }
    }

    $venvDir = Join-Path $Root ".venv"
    if (Test-Path $venvDir) {
        $backup = "$venvDir.broken-" + (Get-Date -Format "yyyyMMdd-HHmmss")
        Write-Step "把坏掉的 .venv 改名为 $(Split-Path -Leaf $backup)（确认没问题后可以删掉）"
        Rename-Item -Path $venvDir -NewName (Split-Path -Leaf $backup)
    }

    Push-Location $Root
    $old = $ErrorActionPreference; $ErrorActionPreference = "Continue"
    try {
        & $uv sync --python 3.11
        if ($LASTEXITCODE -ne 0) {
            # 个别电脑上 uv 下载的 Python 会出现「Missing expected target directory for Python minor version link」
            Write-Host "uv sync 失败，改用已安装的 Python 3.11 重试……" -ForegroundColor Yellow
            $local = Get-ChildItem -Path (Join-Path $env:APPDATA "uv\python\cpython-3.11*\python.exe") -ErrorAction SilentlyContinue |
                Select-Object -First 1
            if ($local) {
                $env:UV_PYTHON_DOWNLOADS = "never"
                & $uv sync --python $local.FullName
            }
        }
    } finally {
        $ErrorActionPreference = $old
        Pop-Location
    }
    if (-not (Test-Venv)) { Stop-WithError "Python 环境重建失败，请把上面的输出发给维护者。" }
    Write-Host "Python 环境已就绪。" -ForegroundColor Green
}

$busy = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
if ($busy) {
    $procId = ($busy | Select-Object -First 1).OwningProcess
    $procName = (Get-Process -Id $procId -ErrorAction SilentlyContinue).ProcessName
    Stop-WithError "端口 $Port 已被占用（进程 $procName，PID $procId）。先关掉它，或用 -Port 换一个端口。"
}

# ---------- 2. 前端 ----------
$dist = Join-Path $Frontend "dist\index.html"
if ($Rebuild -or -not (Test-Path $dist)) {
    if (-not (Get-Command npm -ErrorAction SilentlyContinue)) {
        Stop-WithError "前端还没构建，且找不到 npm。请安装 Node.js 18+ 后重试。"
    }
    Push-Location $Frontend
    try {
        if (-not (Test-Path (Join-Path $Frontend "node_modules"))) {
            Write-Step "安装前端依赖（首次，较慢）"
            npm install
            if ($LASTEXITCODE -ne 0) { Stop-WithError "npm install 失败" }
        }
        Write-Step "构建前端"
        npm run build
        if ($LASTEXITCODE -ne 0) { Stop-WithError "前端构建失败" }
    } finally { Pop-Location }
}

# ---------- 3. 数据库 ----------
Write-Step "检查数据库"
Push-Location $Backend
$old = $ErrorActionPreference; $ErrorActionPreference = "Continue"
$migrateOut = & $Python manage.py migrate --noinput 2>&1
$migrateCode = $LASTEXITCODE
$ErrorActionPreference = $old
Pop-Location
if ($migrateCode -ne 0) {
    $migrateOut | ForEach-Object { Write-Host "    $_" }
    Stop-WithError "数据库迁移失败（详细信息见上面）"
}

# ---------- 4. 本机局域网地址 ----------
$ips = @(Get-NetIPConfiguration -ErrorAction SilentlyContinue |
    Where-Object { $_.IPv4DefaultGateway -and $_.NetAdapter.Status -eq "Up" } |
    ForEach-Object { $_.IPv4Address.IPAddress })
if (-not $ips) {
    $ips = @(Get-NetIPAddress -AddressFamily IPv4 -ErrorAction SilentlyContinue |
        Where-Object { $_.IPAddress -notmatch '^(127\.|169\.254\.)' } |
        ForEach-Object { $_.IPAddress })
}
if (-not $ips) { Write-Host "没有找到局域网 IPv4 地址，只能本机访问。" -ForegroundColor Yellow }
$hostName = $env:COMPUTERNAME

# ---------- 5. 访问令牌 ----------
$tokenFile = Join-Path $Backend "data\lan-token.txt"
if (-not $RequireToken -and -not $Token) {
    $Token = ""
} elseif (-not $Token) {
    if (Test-Path $tokenFile) {
        $Token = (Get-Content $tokenFile -Raw).Trim()
    }
    if (-not $Token) {
        $chars = "abcdefghjkmnpqrstuvwxyz23456789".ToCharArray()
        $Token = -join (1..8 | ForEach-Object { $chars | Get-Random })
        New-Item -ItemType Directory -Force (Split-Path $tokenFile) | Out-Null
        Set-Content -Path $tokenFile -Value $Token -Encoding ASCII
    }
}

# ---------- 6. 防火墙 ----------
$fwOn = @(Get-NetFirewallProfile -ErrorAction SilentlyContinue | Where-Object { $_.Enabled }).Count -gt 0
if ($fwOn) {
    $ruleName = "manga-factory $Port"
    $rule = Get-NetFirewallRule -DisplayName $ruleName -ErrorAction SilentlyContinue
    if (-not $rule) {
        $isAdmin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole(
            [Security.Principal.WindowsBuiltInRole]::Administrator)
        if ($OpenFirewall -and $isAdmin) {
            Write-Step "添加防火墙放行规则（仅本地子网，TCP $Port）"
            New-NetFirewallRule -DisplayName $ruleName -Direction Inbound -Protocol TCP -LocalPort $Port `
                -Action Allow -RemoteAddress LocalSubnet -Profile Domain, Private | Out-Null
        } else {
            Write-Host ""
            Write-Host "提示：Windows 防火墙已开启，同事可能连不上。" -ForegroundColor Yellow
            Write-Host "      用管理员身份运行：.\start-lan.bat -OpenFirewall   （只放行本地子网的 TCP $Port）" -ForegroundColor Yellow
            Write-Host "      或在 Windows 弹出的「是否允许 Python 访问网络」对话框里勾选「专用网络」并允许。" -ForegroundColor Yellow
        }
    }
}

# ---------- 7. 启动 ----------
$allowed = @("localhost", "127.0.0.1", $hostName) + $ips
$env:DJANGO_ALLOWED_HOSTS = ($allowed | Where-Object { $_ } | Select-Object -Unique) -join ","
$env:DJANGO_DEBUG = "false"          # 局域网共享时不显示调试页面
$env:API_TOKEN = $Token
$env:PYTHONIOENCODING = "utf-8"

Write-Host ""
Write-Host "================ 画面工坊已在局域网启动 ================" -ForegroundColor Green
Write-Host "本机打开：    http://127.0.0.1:$Port"
foreach ($ip in $ips) { Write-Host "同事打开：    http://${ip}:$Port" -ForegroundColor Green }
if ($hostName) { Write-Host "（或者：     http://${hostName}:$Port ，取决于网络是否支持计算机名）" }
if ($Token) {
    Write-Host "访问令牌：    $Token" -ForegroundColor Yellow
    Write-Host "              同事第一次打开时输入；保存在 backend\data\lan-token.txt，删掉该文件可换新令牌"
} else {
    Write-Host "访问令牌：    未启用（任何能连上本机的人都可以操作）" -ForegroundColor Yellow
}
Write-Host "停止服务：    在本窗口按 Ctrl+C"
Write-Host "=========================================================" -ForegroundColor Green
Write-Host ""

Push-Location $Backend
try {
    & $Python manage.py runserver "0.0.0.0:$Port" --noreload --insecure
} finally {
    Pop-Location
}
