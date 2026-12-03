<#
画面工坊 · 局域网启动脚本（Windows PowerShell 5.1+）

同一网络（同一 Wi-Fi / 交换机）里的同事可以用浏览器打开本机地址访问工作台。

用法（在仓库根目录）：
    .\start-lan.bat                       # 双击也可以
    .\start-lan.bat -Port 8200            # 换端口
    .\start-lan.bat -NoToken              # 不要访问令牌（仅限可信网络）
    .\start-lan.bat -Rebuild              # 先重新构建前端
    .\start-lan.bat -OpenFirewall         # 防火墙拦截时，自动加放行规则（需管理员权限）

默认会生成一个访问令牌（保存在 backend\data\lan-token.txt，下次启动沿用）；
同事第一次打开网页时输入一次即可。按 Ctrl+C 停止服务。
#>
param(
    [int]$Port = 8100,
    [string]$Token = "",
    [switch]$NoToken,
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

# ---------- 1. 环境检查 ----------
if (-not (Test-Path $Python)) {
    Stop-WithError "找不到 Python 虚拟环境（$Python）。请先按 docs\工作台使用说明.md 执行 uv sync。"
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
& $Python manage.py migrate --noinput | Out-Null
if ($LASTEXITCODE -ne 0) { Pop-Location; Stop-WithError "数据库迁移失败" }
Pop-Location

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
if ($NoToken) {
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
