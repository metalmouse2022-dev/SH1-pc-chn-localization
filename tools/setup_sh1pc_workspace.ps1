<#
.SYNOPSIS
    sh1pc 简中移植工作区初始化脚本（无硬编码个人路径，同盘硬链接保护 SSD）
.EXAMPLE
    .\setup_sh1pc_workspace.ps1 `
        -WorkspaceRoot "D:\sh1pc_zh_hans" `
        -DiscBinPath "D:\roms\Silent Hill (Japan) (CN-goro).bin" `
        -Msys2Root "D:\msys64"
#>
param(
    [string]$WorkspaceRoot = (Get-Location).Path,
    [Parameter(Mandatory = $true)]
    [string]$DiscBinPath,
    [string]$Msys2Root = $env:MSYS2_ROOT,
    [string]$ToolsOutputDir = ""
)

$ErrorActionPreference = "Stop"

if (-not (Test-Path -LiteralPath $DiscBinPath)) {
    throw "Disc image not found: $DiscBinPath"
}

Write-Host "[1/5] 初始化工作区: $WorkspaceRoot" -ForegroundColor Cyan
$RepoDir = Join-Path $WorkspaceRoot "sh1pc"
$TmpDir = Join-Path $WorkspaceRoot "tmp"
$GameDataDir = Join-Path $RepoDir "pc_port\build\gamedata"
$LoadOverrideDir = Join-Path $GameDataDir "load"

New-Item -ItemType Directory -Force -Path $WorkspaceRoot, $TmpDir | Out-Null
$env:TMP = $TmpDir
$env:TEMP = $TmpDir
if ($Msys2Root) {
    $env:MSYS2_ROOT = $Msys2Root
}

if (-not (Test-Path -LiteralPath $RepoDir)) {
    Write-Host "[2/5] 克隆 SlickAmogus/sh1pc 及子模块..." -ForegroundColor Cyan
    git clone --recurse-submodules https://github.com/SlickAmogus/sh1pc.git $RepoDir
} else {
    Write-Host "[2/5] 检测到已有仓库，同步子模块..." -ForegroundColor Cyan
    git -C $RepoDir submodule update --init --recursive
}

Write-Host "[3/5] 建立基线回退标签与简中开发分支..." -ForegroundColor Cyan
$existingTag = git -C $RepoDir tag -l "baseline-upstream"
if (-not $existingTag) {
    git -C $RepoDir tag baseline-upstream
}
$branchExists = git -C $RepoDir branch --list "feat/zh-hans"
if (-not $branchExists) {
    git -C $RepoDir checkout -b feat/zh-hans
}

Write-Host "[4/5] 通过同盘硬链接挂载 PS1 镜像（零多余 SSD 写入）..." -ForegroundColor Cyan
New-Item -ItemType Directory -Force -Path $GameDataDir, $LoadOverrideDir | Out-Null
$DiscFileName = Split-Path $DiscBinPath -Leaf
$TargetDiscPath = Join-Path $GameDataDir $DiscFileName

if (Test-Path -LiteralPath $TargetDiscPath) {
    Write-Host "      目标镜像已存在: $TargetDiscPath" -ForegroundColor Yellow
} else {
    $srcDrive = (Split-Path (Resolve-Path -LiteralPath $DiscBinPath).Path -Qualifier).ToUpper()
    $dstDrive = (Split-Path (Resolve-Path -LiteralPath $GameDataDir).Path -Qualifier).ToUpper()
    if ($srcDrive -eq $dstDrive) {
        New-Item -ItemType HardLink -Path $TargetDiscPath -Target $DiscBinPath | Out-Null
        Write-Host "      已创建同盘硬链接: $TargetDiscPath -> $DiscBinPath" -ForegroundColor Green
    } else {
        Write-Warning "源镜像 ($srcDrive) 与工作区 ($dstDrive) 不在同一分区，无法硬链接；请将两者移至同一分区后重试，避免大体积复制。"
    }
}

if ($ToolsOutputDir) {
    Write-Host "[5/5] 同步通用 Python 工具脚本到 $ToolsOutputDir ..." -ForegroundColor Cyan
    New-Item -ItemType Directory -Force -Path $ToolsOutputDir | Out-Null
    Copy-Item -Force (Join-Path $PSScriptRoot "*.py") $ToolsOutputDir
} else {
    Write-Host "[5/5] 跳过工具脚本复制（未指定 -ToolsOutputDir）。" -ForegroundColor Cyan
}

Write-Host "`n[DONE] 工作区就绪: $RepoDir" -ForegroundColor Green
Write-Host "提示：可先用 psx_iso_inspector.py 检查镜像区号与扇区格式（推荐 2352 字节原始 BIN）。" -ForegroundColor Yellow
