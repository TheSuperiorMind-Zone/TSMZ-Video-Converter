# © Copyright by The Superior Mind-Zone — TSMZ AI Upscale installer wrapper.
$ErrorActionPreference = "Stop"
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
$ProgressPreference = "Continue"

$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$Tools = Join-Path $Root "tools"
$Dest = Join-Path $Tools "realesrgan"
$Zip = Join-Path $env:TEMP "tsmz-realesrgan-ncnn-vulkan.zip"
$Stage = Join-Path $env:TEMP ("tsmz-realesrgan-" + [guid]::NewGuid().ToString("N"))
$InstallStage = Join-Path $Tools ("realesrgan.installing-" + [guid]::NewGuid().ToString("N"))
$Backup = Join-Path $Tools ("realesrgan.backup-" + [guid]::NewGuid().ToString("N"))
$Url = "https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.5.0/realesrgan-ncnn-vulkan-20220424-windows.zip"
$MovedExisting = $false
$RequiredModels = @("realesrgan-x4plus", "realesrnet-x4plus", "realesrgan-x4plus-anime", "realesr-animevideov3-x2", "realesr-animevideov3-x3", "realesr-animevideov3-x4")

try {
    New-Item -ItemType Directory -Force -Path $Tools | Out-Null
    Write-Host "[1/5] Downloading the official Real-ESRGAN NCNN/Vulkan Windows package..." -ForegroundColor Cyan
    Write-Host "The download has a 30-minute timeout and retry policy."
    Remove-Item -LiteralPath $Zip -Force -ErrorAction SilentlyContinue
    $Curl = Get-Command "curl.exe" -ErrorAction SilentlyContinue
    if ($Curl) {
        & $Curl.Source --fail --location --retry 3 --retry-delay 2 --connect-timeout 25 --max-time 1800 --progress-bar --output $Zip $Url
        if ($LASTEXITCODE -ne 0) { throw "Real-ESRGAN download failed (curl exit code $LASTEXITCODE). Check the network and retry." }
    } else {
        Write-Host "curl.exe is unavailable; using PowerShell with a 30-minute timeout."
        $ProgressPreference = "SilentlyContinue"
        Invoke-WebRequest -UseBasicParsing -Uri $Url -OutFile $Zip -TimeoutSec 1800
        $ProgressPreference = "Continue"
    }
    if (-not (Test-Path -LiteralPath $Zip -PathType Leaf) -or (Get-Item -LiteralPath $Zip).Length -lt 10000000) {
        throw "Downloaded package is missing or unexpectedly small; the server may have returned an error page."
    }
    Write-Host ("[OK] Downloaded {0:N1} MB." -f ((Get-Item -LiteralPath $Zip).Length / 1MB)) -ForegroundColor Green

    Write-Host "[2/5] Extracting the portable package. Large model files can take a few minutes..."
    New-Item -ItemType Directory -Force -Path $Stage | Out-Null
    Expand-Archive -LiteralPath $Zip -DestinationPath $Stage -Force
    $Exe = Get-ChildItem -LiteralPath $Stage -Filter "realesrgan-ncnn-vulkan.exe" -File -Recurse | Select-Object -First 1
    if (-not $Exe -or $Exe.Length -le 0) { throw "The archive does not contain a non-empty realesrgan-ncnn-vulkan.exe." }
    $Source = $Exe.Directory.FullName
    $Models = Join-Path $Source "models"
    if (-not (Test-Path -LiteralPath $Models -PathType Container)) { throw "The portable package is missing its models folder." }

    Write-Host "[3/5] Verifying the engine and all 12 model files..."
    foreach ($Model in $RequiredModels) {
        foreach ($Extension in @(".param", ".bin")) {
            $ModelFile = Join-Path $Models ($Model + $Extension)
            if (-not (Test-Path -LiteralPath $ModelFile -PathType Leaf)) { throw "Missing model file: $ModelFile" }
            if ((Get-Item -LiteralPath $ModelFile).Length -le 0) { throw "Model file is empty: $ModelFile" }
        }
        Write-Host ("  [OK] {0}" -f $Model)
    }

    Write-Host "[4/5] Copying verified engine and models. Robocopy displays file-copy progress..."
    New-Item -ItemType Directory -Force -Path $InstallStage | Out-Null
    & robocopy.exe $Source $InstallStage /E /R:2 /W:2
    $CopyExit = $LASTEXITCODE
    if ($CopyExit -ge 8) { throw "Robocopy failed while staging Real-ESRGAN (exit code $CopyExit)." }

    $StagedExe = Join-Path $InstallStage "realesrgan-ncnn-vulkan.exe"
    $StagedModels = Join-Path $InstallStage "models"
    if (-not (Test-Path -LiteralPath $StagedExe -PathType Leaf) -or (Get-Item -LiteralPath $StagedExe).Length -le 0) {
        throw "Staged executable verification failed."
    }
    foreach ($Model in $RequiredModels) {
        foreach ($Extension in @(".param", ".bin")) {
            $ModelFile = Join-Path $StagedModels ($Model + $Extension)
            if (-not (Test-Path -LiteralPath $ModelFile -PathType Leaf) -or (Get-Item -LiteralPath $ModelFile).Length -le 0) {
                throw "Staged model verification failed: $ModelFile"
            }
        }
    }

    Write-Host "[5/5] Activating the new installation..."
    if (Test-Path -LiteralPath $Dest) {
        Move-Item -LiteralPath $Dest -Destination $Backup
        $MovedExisting = $true
    }
    try {
        Move-Item -LiteralPath $InstallStage -Destination $Dest
    } catch {
        if ($MovedExisting -and (Test-Path -LiteralPath $Backup) -and -not (Test-Path -LiteralPath $Dest)) {
            Move-Item -LiteralPath $Backup -Destination $Dest
            $MovedExisting = $false
        }
        throw
    }
    if ($MovedExisting -and (Test-Path -LiteralPath $Backup)) {
        Remove-Item -LiteralPath $Backup -Recurse -Force -ErrorAction SilentlyContinue
        $MovedExisting = $false
    }
    Write-Host "[OK] Real-ESRGAN and all six non-empty model pairs installed successfully." -ForegroundColor Green
    Write-Host "Installed at: $Dest"
}
catch {
    Write-Host ""
    Write-Host "[ERROR] $($_.Exception.Message)" -ForegroundColor Red
    exit 1
}
finally {
    if (Test-Path -LiteralPath $InstallStage) { Remove-Item -LiteralPath $InstallStage -Recurse -Force -ErrorAction SilentlyContinue }
    if ($MovedExisting -and (Test-Path -LiteralPath $Backup) -and -not (Test-Path -LiteralPath $Dest)) {
        Move-Item -LiteralPath $Backup -Destination $Dest -ErrorAction SilentlyContinue
    }
    if (Test-Path -LiteralPath $Backup) { Remove-Item -LiteralPath $Backup -Recurse -Force -ErrorAction SilentlyContinue }
    if (Test-Path -LiteralPath $Stage) { Remove-Item -LiteralPath $Stage -Recurse -Force -ErrorAction SilentlyContinue }
    if (Test-Path -LiteralPath $Zip) { Remove-Item -LiteralPath $Zip -Force -ErrorAction SilentlyContinue }
}
