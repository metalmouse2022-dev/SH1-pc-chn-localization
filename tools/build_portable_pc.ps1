<#
.SYNOPSIS
    构建干净的《寂静岭 1》简体中文 PC 便携版（根目录仅保留 SilentHill.exe，其余全部收进 app\）
    大镜像与中文字体优先采用同盘硬链接，减少多余 SSD 写入。
.EXAMPLE
    $env:MSYS2_MINGW64_BIN = "D:\msys64\mingw64\bin"
    .\build_portable_pc.ps1 -Sh1pcBuildDir ".\sh1pc\pc_port\build" -DistDir ".\dist\SilentHill_PC_CN"
#>
param(
    [string]$Sh1pcBuildDir = ".\sh1pc\pc_port\build",
    [string]$DistDir = ".\dist\SilentHill_PC_CN",
    [string]$LauncherSource = (Join-Path $PSScriptRoot "launcher_stub.c"),
    [string]$GccPath = $(if ($env:MSYS2_MINGW64_BIN) { Join-Path $env:MSYS2_MINGW64_BIN "gcc.exe" } else { "gcc.exe" }),
    [string]$TmpDir = ".\tmp"
)

$ErrorActionPreference = "Stop"

if (-not (Test-Path -LiteralPath $Sh1pcBuildDir)) {
    throw "Build directory not found: $Sh1pcBuildDir"
}
if (-not (Test-Path -LiteralPath $LauncherSource)) {
    throw "Launcher stub source not found: $LauncherSource"
}

$BuildDir = (Resolve-Path -LiteralPath $Sh1pcBuildDir).Path
$AppDir   = Join-Path $DistDir "app"
New-Item -ItemType Directory -Force -Path $TmpDir | Out-Null

Write-Host "[1/4] 准备干净便携目录: $DistDir" -ForegroundColor Cyan
$SaveBackup = $null
$SaveDir = Join-Path $AppDir "gamedata\save"
if (Test-Path -LiteralPath $SaveDir) {
    $SaveBackup = Join-Path $TmpDir "portable_save_backup"
    if (Test-Path -LiteralPath $SaveBackup) { Remove-Item -LiteralPath $SaveBackup -Recurse -Force }
    Copy-Item -LiteralPath $SaveDir -Destination $SaveBackup -Recurse -Force
}
if (Test-Path -LiteralPath $DistDir) { Remove-Item -LiteralPath $DistDir -Recurse -Force }
New-Item -ItemType Directory -Force -Path `
    $AppDir,
    (Join-Path $AppDir "maps"),
    (Join-Path $AppDir "gamedata\font"),
    (Join-Path $AppDir "gamedata\lang"),
    (Join-Path $AppDir "gamedata\load"),
    (Join-Path $AppDir "licenses") | Out-Null

Write-Host "[2/4] 编译根目录单文件启动器 SilentHill.exe（无黑框 GUI）..." -ForegroundColor Cyan
if ($env:MSYS2_MINGW64_BIN) {
    $env:PATH = "$env:MSYS2_MINGW64_BIN;$env:PATH"
}
& $GccPath -O2 -mwindows -municode -s -o (Join-Path $DistDir "SilentHill.exe") $LauncherSource
if ($LASTEXITCODE -ne 0) { throw "launcher_stub.c compile failed (exit $LASTEXITCODE)" }

Write-Host "[3/4] 拷贝运行必需文件到 app\..." -ForegroundColor Cyan
Copy-Item -Force (Join-Path $BuildDir "SilentHillPC.exe") $AppDir
foreach ($dll in Get-ChildItem -LiteralPath $BuildDir -Filter "*.dll") {
    Copy-Item -Force $dll.FullName $AppDir
}
foreach ($cfg in "gamecontrollerdb.txt", "config.cfg") {
    $srcCfg = Join-Path $BuildDir $cfg
    if (Test-Path -LiteralPath $srcCfg) {
        Copy-Item -Force -LiteralPath $srcCfg -Destination (Join-Path $AppDir $cfg)
    }
}
$LicDir = Join-Path $BuildDir "licenses"
if (Test-Path -LiteralPath $LicDir) {
    Copy-Item -Force -Recurse (Join-Path $LicDir "*") (Join-Path $AppDir "licenses")
}
$MapsDir = Join-Path $BuildDir "maps"
if (Test-Path -LiteralPath $MapsDir) {
    foreach ($m in Get-ChildItem -LiteralPath $MapsDir -Filter "*.dll") {
        Copy-Item -Force $m.FullName (Join-Path $AppDir "maps")
    }
}

# Language files: keep Chinese packs if present
foreach ($lf in "zh.pack", "zh.lang") {
    $srcLang = Join-Path $BuildDir "gamedata\lang\$lf"
    if (Test-Path -LiteralPath $srcLang) {
        Copy-Item -Force -LiteralPath $srcLang -Destination (Join-Path $AppDir "gamedata\lang\$lf")
    }
}

# Hardware Ray Tracing material table (required by PsyX_rt.cpp)
$rtMat = Join-Path $BuildDir "gamedata\rt_materials.txt"
if (Test-Path -LiteralPath $rtMat) {
    Copy-Item -Force -LiteralPath $rtMat -Destination (Join-Path $AppDir "gamedata\rt_materials.txt")
    Write-Host "      [OK] copied gamedata\rt_materials.txt" -ForegroundColor Green
} else {
    Write-Warning "Missing optional RT file: $rtMat"
}

# Runtime gamedata directories & files (CRT/post shaders, HD/PBR materials, icons, audio, RA)
foreach ($d in "shaders", "builtin", "icons", "image", "sound", "title", "ra", ".qol", ".chr") {
    $srcDir = Join-Path $BuildDir "gamedata\$d"
    if (Test-Path -LiteralPath $srcDir) {
        Copy-Item -LiteralPath $srcDir -Destination (Join-Path $AppDir "gamedata\$d") -Recurse -Force
        Write-Host "      [OK] copied gamedata\$d\" -ForegroundColor Green
    }
}
foreach ($f in "hires.dat", "chara_catalog.json") {
    $srcFile = Join-Path $BuildDir "gamedata\$f"
    if (Test-Path -LiteralPath $srcFile) {
        Copy-Item -Force -LiteralPath $srcFile -Destination (Join-Path $AppDir "gamedata\$f")
        Write-Host "      [OK] copied gamedata\$f" -ForegroundColor Green
    }
}

# Fonts: hardlink large CJK fonts (same volume) or copy fallback
foreach ($fn in "cjk.ttf", "cjk_pixel12.ttf") {
    $src = Join-Path $BuildDir "gamedata\font\$fn"
    $dst = Join-Path $AppDir "gamedata\font\$fn"
    if (Test-Path -LiteralPath $src) {
        $srcDrive = (Split-Path $src -Qualifier).ToUpper()
        $dstDrive = (Split-Path (Resolve-Path -LiteralPath (Split-Path $dst -Parent)).Path -Qualifier).ToUpper()
        if ($srcDrive -eq $dstDrive) {
            New-Item -ItemType HardLink -Path $dst -Target $src | Out-Null
        } else {
            Copy-Item -Force -LiteralPath $src -Destination $dst
        }
    }
}
foreach ($fn in "Tinos-Regular.ttf", "BarlowSemiCondensed-Regular.ttf", "Oswald-Regular.ttf", "eur16.tim") {
    $src = Join-Path $BuildDir "gamedata\font\$fn"
    if (Test-Path -LiteralPath $src) {
        Copy-Item -Force -LiteralPath $src -Destination (Join-Path $AppDir "gamedata\font\$fn")
    }
}

# Disc image: hardlink when on the same volume
$srcBin = Join-Path $BuildDir "gamedata\Silent Hill (Japan).bin"
$dstBin = Join-Path $AppDir "gamedata\Silent Hill (Japan).bin"
if (Test-Path -LiteralPath $srcBin) {
    $srcDrive = (Split-Path $srcBin -Qualifier).ToUpper()
    $dstDrive = (Split-Path (Resolve-Path -LiteralPath (Split-Path $dstBin -Parent)).Path -Qualifier).ToUpper()
    if ($srcDrive -eq $dstDrive) {
        New-Item -ItemType HardLink -Path $dstBin -Target $srcBin | Out-Null
    } else {
        Write-Warning "Disc image is on a different drive; copy it manually into $dstBin or keep both on the same drive for hardlinking."
    }
} else {
    Write-Warning "Disc image not found at $srcBin (supply your own legally dumped SLPM_861.92 .bin)."
}

# Restore user saves if present
if ($SaveBackup -and (Test-Path -LiteralPath $SaveBackup)) {
    Copy-Item -LiteralPath $SaveBackup -Destination $SaveDir -Recurse -Force
    Remove-Item -LiteralPath $SaveBackup -Recurse -Force
}

Write-Host "[4/4] 校验便携版根目录（应当仅剩 SilentHill.exe + app\）..." -ForegroundColor Cyan
Get-ChildItem -LiteralPath $DistDir -Force | Select-Object Mode, Length, Name | Format-Table -AutoSize
Write-Host "[DONE] 便携版已生成: $(Join-Path $DistDir 'SilentHill.exe')" -ForegroundColor Green
