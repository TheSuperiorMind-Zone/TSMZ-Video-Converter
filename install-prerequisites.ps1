# © Copyright by The Superior Mind-Zone — TSMZ prerequisite installer.
param(
    [Parameter(Mandatory = $true)]
    [ValidateSet("Python", "FFmpeg")]
    [string]$Component
)

$ErrorActionPreference = "Stop"
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
$ProgressPreference = "Continue"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$Tools = Join-Path $Root "tools"
New-Item -ItemType Directory -Force -Path $Tools | Out-Null

function Invoke-Download {
    param([string]$Url, [string]$Destination, [string]$Label)
    Write-Host ""
    Write-Host "[DOWNLOAD] $Label" -ForegroundColor Cyan
    Write-Host "Source: $Url"
    Remove-Item -LiteralPath $Destination -Force -ErrorAction SilentlyContinue
    $Curl = Get-Command "curl.exe" -ErrorAction SilentlyContinue
    if ($Curl) {
        & $Curl.Source --fail --location --retry 3 --retry-delay 2 --connect-timeout 25 --max-time 1800 --progress-bar --output $Destination $Url
        if ($LASTEXITCODE -ne 0) {
            throw "curl could not download $Label (exit code $LASTEXITCODE). Check the network and retry."
        }
    } else {
        Write-Host "curl.exe is unavailable; using PowerShell web request with a 30-minute timeout."
        $ProgressPreference = "SilentlyContinue"
        Invoke-WebRequest -UseBasicParsing -Uri $Url -OutFile $Destination -TimeoutSec 1800
        $ProgressPreference = "Continue"
    }
    if (-not (Test-Path -LiteralPath $Destination -PathType Leaf)) {
        throw "Download did not create the expected file: $Destination"
    }
    $Length = (Get-Item -LiteralPath $Destination).Length
    if ($Length -lt 1000000) {
        throw "Downloaded file is unexpectedly small ($Length bytes). It may be an HTML error page."
    }
    Write-Host ("[OK] Download complete: {0:N1} MB" -f ($Length / 1MB)) -ForegroundColor Green
}

try {
    if ($Component -eq "Python") {
        $Version = "3.13.17"
        $Arch = $env:PROCESSOR_ARCHITECTURE
        if ($env:PROCESSOR_ARCHITEW6432) { $Arch = $env:PROCESSOR_ARCHITEW6432 }
        switch -Regex ($Arch) {
            "^(ARM64)$" { $FileArch = "arm64"; break }
            "^(AMD64|x86_64)$" { $FileArch = "amd64"; break }
            default { $FileArch = "win32" }
        }
        $Installer = Join-Path $env:TEMP "python-$Version-$FileArch.exe"
        $Url = "https://www.python.org/ftp/python/$Version/python-$Version-$FileArch.exe"
        Invoke-Download -Url $Url -Destination $Installer -Label "Python $Version ($FileArch)"
        Write-Host "[INSTALL] Running the official Python installer in quiet per-user mode..."
        $Arguments = @("/quiet", "InstallAllUsers=0", "PrependPath=1", "Include_launcher=1", "Include_pip=1", "Include_test=0", "Include_doc=0", "Shortcuts=0")
        $Process = Start-Process -FilePath $Installer -ArgumentList $Arguments -PassThru
        if (-not $Process.WaitForExit(600000)) {
            $Process.Kill()
            throw "Python installer exceeded the 10-minute limit and was stopped."
        }
        if ($Process.ExitCode -ne 0) {
            throw "Python installer returned exit code $($Process.ExitCode)."
        }
        $PythonHome = Join-Path $env:LOCALAPPDATA "Programs\Python\Python313"
        $PythonExe = Join-Path $PythonHome "python.exe"
        if (-not (Test-Path -LiteralPath $PythonExe -PathType Leaf)) {
            throw "Python installer returned success, but python.exe was not found at $PythonExe."
        }
        & $PythonExe -c "import sys; raise SystemExit(0 if sys.version_info >= (3,10) else 1)"
        if ($LASTEXITCODE -ne 0) { throw "The installed Python failed its version check." }
        $env:PATH = "$PythonHome;$PythonHome\Scripts;$env:LOCALAPPDATA\Programs\Python\Launcher;$env:PATH"
        Write-Host "[OK] Python installed and version-checked: $(& $PythonExe --version)" -ForegroundColor Green
        Remove-Item -LiteralPath $Installer -Force -ErrorAction SilentlyContinue
    }

    if ($Component -eq "FFmpeg") {
        $Url = "https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip"
        $Zip = Join-Path $env:TEMP "tsmz-ffmpeg-release-essentials.zip"
        $Stage = Join-Path $env:TEMP ("tsmz-ffmpeg-stage-" + [guid]::NewGuid().ToString("N"))
        $InstallStage = Join-Path $Tools ("ffmpeg.installing-" + [guid]::NewGuid().ToString("N"))
        $Destination = Join-Path $Tools "ffmpeg"
        $Backup = Join-Path $Tools ("ffmpeg.backup-" + [guid]::NewGuid().ToString("N"))
        $MovedExisting = $false
        try {
            Invoke-Download -Url $Url -Destination $Zip -Label "FFmpeg essentials ZIP (includes libx265)"
            Write-Host "[EXTRACT] Expanding FFmpeg ZIP. This archive is large; extraction may take a few minutes..."
            New-Item -ItemType Directory -Force -Path $Stage | Out-Null
            Expand-Archive -LiteralPath $Zip -DestinationPath $Stage -Force
            $FfmpegFound = Get-ChildItem -LiteralPath $Stage -Filter "ffmpeg.exe" -File -Recurse | Select-Object -First 1
            if (-not $FfmpegFound) { throw "The FFmpeg archive contains no ffmpeg.exe." }
            $BuildRoot = Split-Path -Parent (Split-Path -Parent $FfmpegFound.FullName)
            $FfprobeSource = Join-Path $FfmpegFound.Directory.FullName "ffprobe.exe"
            if (-not (Test-Path -LiteralPath $FfprobeSource -PathType Leaf)) { throw "The FFmpeg archive is missing ffprobe.exe." }
            Write-Host "[VERIFY] Checking the downloaded encoder before installing it..."
            $EncoderText = (& $FfmpegFound.FullName -hide_banner -encoders 2>&1 | Out-String)
            if ($LASTEXITCODE -ne 0 -or $EncoderText -notmatch "\blibx265\b") {
                throw "This FFmpeg build does not expose the required libx265 encoder."
            }
            Write-Host "[COPY] Staging FFmpeg files locally. Robocopy shows file-copy progress."
            New-Item -ItemType Directory -Force -Path $InstallStage | Out-Null
            & robocopy.exe $BuildRoot $InstallStage /E /R:2 /W:2
            $CopyExit = $LASTEXITCODE
            if ($CopyExit -ge 8) { throw "Robocopy failed while staging FFmpeg (exit code $CopyExit)." }
            $StagedBin = Join-Path $InstallStage "bin"
            $StagedFfmpeg = Join-Path $StagedBin "ffmpeg.exe"
            $StagedFfprobe = Join-Path $StagedBin "ffprobe.exe"
            if (-not (Test-Path -LiteralPath $StagedFfmpeg -PathType Leaf) -or -not (Test-Path -LiteralPath $StagedFfprobe -PathType Leaf)) {
                throw "Staged FFmpeg binaries failed verification."
            }
            $StagedEncoders = (& $StagedFfmpeg -hide_banner -encoders 2>&1 | Out-String)
            if ($LASTEXITCODE -ne 0 -or $StagedEncoders -notmatch "\blibx265\b") { throw "Staged FFmpeg does not contain libx265." }
            if (Test-Path -LiteralPath $Destination) {
                Move-Item -LiteralPath $Destination -Destination $Backup
                $MovedExisting = $true
            }
            try {
                Move-Item -LiteralPath $InstallStage -Destination $Destination
            } catch {
                if ($MovedExisting -and (Test-Path -LiteralPath $Backup) -and -not (Test-Path -LiteralPath $Destination)) {
                    Move-Item -LiteralPath $Backup -Destination $Destination
                    $MovedExisting = $false
                }
                throw
            }
            if ($MovedExisting -and (Test-Path -LiteralPath $Backup)) {
                Remove-Item -LiteralPath $Backup -Recurse -Force -ErrorAction SilentlyContinue
                $MovedExisting = $false
            }
            $env:PATH = (Join-Path $Destination "bin") + ";" + $env:PATH
            Write-Host "[OK] FFmpeg, FFprobe and libx265 installed locally." -ForegroundColor Green
        } finally {
            if (Test-Path -LiteralPath $InstallStage) { Remove-Item -LiteralPath $InstallStage -Recurse -Force -ErrorAction SilentlyContinue }
            if ($MovedExisting -and (Test-Path -LiteralPath $Backup) -and -not (Test-Path -LiteralPath $Destination)) {
                Move-Item -LiteralPath $Backup -Destination $Destination -ErrorAction SilentlyContinue
            }
            if (Test-Path -LiteralPath $Backup) { Remove-Item -LiteralPath $Backup -Recurse -Force -ErrorAction SilentlyContinue }
            if (Test-Path -LiteralPath $Stage) { Remove-Item -LiteralPath $Stage -Recurse -Force -ErrorAction SilentlyContinue }
            if (Test-Path -LiteralPath $Zip) { Remove-Item -LiteralPath $Zip -Force -ErrorAction SilentlyContinue }
        }
    }
}
catch {
    Write-Host ""
    Write-Host "[ERROR] $($_.Exception.Message)" -ForegroundColor Red
    exit 1
}
exit 0
