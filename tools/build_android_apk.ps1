<#
.SYNOPSIS
    构建《寂静岭 1》简体中文 Android arm64-v8a APK（优化目标：骁龙 865 / Android 13）
    所有环境变量均通过参数或现有环境变量传入，不含硬编码个人路径。
.EXAMPLE
    .\build_android_apk.ps1 `
        -AndroidPortDir ".\sh1pc\android_port" `
        -JavaHome "D:\toolchain\jdk-17" `
        -AndroidHome "D:\toolchain\android-sdk" `
        -GradleBin "D:\toolchain\gradle-8.7\bin\gradle.bat" `
        -GradleUserHome "D:\toolchain\gradle_cache" `
        -TmpDir "D:\tmp"
#>
param(
    [string]$AndroidPortDir = ".\sh1pc\android_port",
    [string]$Task = "assembleDebug",
    [string]$JavaHome = $env:JAVA_HOME,
    [string]$AndroidHome = $(if ($env:ANDROID_HOME) { $env:ANDROID_HOME } else { $env:ANDROID_SDK_ROOT }),
    [string]$GradleBin = $(if ($env:GRADLE_BIN) { $env:GRADLE_BIN } else { "gradle" }),
    [string]$GradleUserHome = $env:GRADLE_USER_HOME,
    [string]$TmpDir = ".\tmp"
)

$ErrorActionPreference = "Stop"

if (-not (Test-Path -LiteralPath $AndroidPortDir)) {
    throw "Android port directory not found: $AndroidPortDir"
}
if (-not $JavaHome -or -not (Test-Path -LiteralPath $JavaHome)) {
    throw "JAVA_HOME is not set or does not exist. Pass -JavaHome <path-to-jdk17>."
}
if (-not $AndroidHome -or -not (Test-Path -LiteralPath $AndroidHome)) {
    throw "ANDROID_HOME / ANDROID_SDK_ROOT is not set or does not exist. Pass -AndroidHome <path-to-sdk>."
}

New-Item -ItemType Directory -Force -Path $TmpDir | Out-Null
$ResolvedTmp = (Resolve-Path -LiteralPath $TmpDir).Path

$env:JAVA_HOME        = $JavaHome
$env:ANDROID_HOME     = $AndroidHome
$env:ANDROID_SDK_ROOT = $AndroidHome
$env:TMP              = $ResolvedTmp
$env:TEMP             = $ResolvedTmp
if ($GradleUserHome) {
    $env:GRADLE_USER_HOME = $GradleUserHome
}
$env:PATH = "$env:JAVA_HOME\bin;$env:ANDROID_HOME\platform-tools;$env:PATH"

Write-Host "[1/2] 开始构建 Android arm64-v8a APK (:app:$Task)..." -ForegroundColor Cyan
Push-Location $AndroidPortDir
try {
    & $GradleBin --no-daemon ":app:$Task"
    if ($LASTEXITCODE -ne 0) { throw "Gradle build failed (exit $LASTEXITCODE)" }
} finally {
    Pop-Location
}

$Apk = Join-Path $AndroidPortDir "app\build\outputs\apk\debug\app-debug.apk"
if (Test-Path -LiteralPath $Apk) {
    $szMB = [math]::Round((Get-Item -LiteralPath $Apk).Length / 1MB, 2)
    Write-Host "[2/2] [DONE] APK 构建成功: $Apk ($szMB MB)" -ForegroundColor Green
}
