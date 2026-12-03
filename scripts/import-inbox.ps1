<#
画面工坊 · 一键导入外部交付的图片

把同事（或生图 Agent）交来的图放进 inbox，然后双击 import-inbox.bat：

    inbox\assets\<code>.png、<code>@<差分>.png        素材（人物 / 器械 / 场景），导入后直接定稿
    inbox\shots\<病例>\1-术前\...\q01-...\xxx.png       成品画面，按游戏目录对到画面，导入为候选图

用法：
    .\import-inbox.bat                    # 默认病例 lmx-liver
    .\import-inbox.bat -Case lmx-liver-2  # 其他病例（成品画面也可以放在 inbox\shots\<病例> 下自动识别）
    .\import-inbox.bat -Lock              # 成品画面直接定稿（默认只作为候选图，在网页审核后再定稿）
    .\import-inbox.bat -DryRun            # 只检查文件名 / 目录能否对上，不导入

导入成功的文件会移到同目录的 _imported\ 下。工作台在运行时也可以导入，刷新网页即可看到。
#>
param(
    [string]$Case = "lmx-liver",
    [switch]$Lock,
    [switch]$DryRun
)

$ErrorActionPreference = "Stop"
try { [Console]::OutputEncoding = [System.Text.Encoding]::UTF8 } catch {}

$Root = Split-Path -Parent $PSScriptRoot
$Backend = Join-Path $Root "backend"
$Python = Join-Path $Root ".venv\Scripts\python.exe"
$Inbox = Join-Path $Root "inbox"
$env:PYTHONIOENCODING = "utf-8"

if (-not (Test-Path $Python)) {
    Write-Host "错误：还没有 Python 环境。先双击 start-lan.bat 启动一次（会自动建好环境），再运行本脚本。" -ForegroundColor Red
    exit 1
}
New-Item -ItemType Directory -Force (Join-Path $Inbox "assets"), (Join-Path $Inbox "shots") | Out-Null

function Invoke-Manage([string[]]$argList) {
    Push-Location $Backend
    $old = $ErrorActionPreference; $ErrorActionPreference = "Continue"
    try { & $Python manage.py @argList 2>&1 | ForEach-Object { Write-Host "    $_" } }
    finally { $ErrorActionPreference = $old; Pop-Location }
}

$extra = @()
if ($DryRun) { $extra += "--dry-run" } else { $extra += "--move" }

# ---------- 素材 ----------
$assetDir = Join-Path $Inbox "assets"
$assetFiles = @(Get-ChildItem -Path $assetDir -File -ErrorAction SilentlyContinue | Where-Object { $_.Extension -match '^\.(png|webp|jpe?g)$' })
if ($assetFiles.Count) {
    Write-Host "==> 素材：inbox\assets（$($assetFiles.Count) 张，病例级素材归到 $Case）" -ForegroundColor Cyan
    Invoke-Manage (@("import_asset_anchors", $assetDir, "--case", $Case) + $extra)
} else {
    Write-Host "==> 素材：inbox\assets 里没有图片，跳过" -ForegroundColor DarkGray
}

# ---------- 成品画面 ----------
$shotRoot = Join-Path $Inbox "shots"
$caseDirs = @(Get-ChildItem -Path $shotRoot -Directory -ErrorAction SilentlyContinue | Where-Object { $_.Name -notmatch '^(_imported|\d+-)' })
$targets = @()
if ($caseDirs.Count) {
    foreach ($d in $caseDirs) { $targets += , @($d.FullName, $d.Name) }
}
# 也接受直接放成 inbox\shots\1-术前\... 的情况（归到 -Case）
if (Get-ChildItem -Path $shotRoot -Directory -ErrorAction SilentlyContinue | Where-Object { $_.Name -match '^\d+-' }) {
    $targets += , @($shotRoot, $Case)
}
if (-not $targets.Count) {
    Write-Host "==> 成品画面：inbox\shots 里没有图片，跳过" -ForegroundColor DarkGray
}
foreach ($t in $targets) {
    $count = @(Get-ChildItem -Path $t[0] -Recurse -File -ErrorAction SilentlyContinue |
        Where-Object { $_.Extension -match '^\.(png|webp|jpe?g)$' -and $_.FullName -notmatch '\\_imported\\' }).Count
    if (-not $count) { continue }
    Write-Host "==> 成品画面：$($t[0])（$count 张 → 病例 $($t[1])）" -ForegroundColor Cyan
    $a = @("import_shot_images", $t[0], "--case", $t[1]) + $extra
    if ($Lock) { $a += "--lock" }
    Invoke-Manage $a
}

Write-Host ""
if ($DryRun) {
    Write-Host "检查完毕（没有导入）。去掉 -DryRun 再运行即可导入。" -ForegroundColor Green
} elseif ($Lock) {
    Write-Host "完成。素材已定稿；成品画面已定稿，可以在病例页「导出定稿」。" -ForegroundColor Green
} else {
    Write-Host "完成。素材已定稿；成品画面已作为候选图，到网页的节点画布里点开审核、定稿。" -ForegroundColor Green
}
