$ErrorActionPreference = "Stop"

$projectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $projectRoot

$venvPython = Join-Path $projectRoot "venv\Scripts\python.exe"
if (-not (Test-Path $venvPython)) {
    throw "venv bulunamadi: $venvPython"
}
$pythonExe = $venvPython

& $pythonExe -m pip install --upgrade pip
& $pythonExe -m pip install -r requirements.txt

if (Test-Path (Join-Path $projectRoot "build")) {
    Remove-Item -Recurse -Force (Join-Path $projectRoot "build")
}
if (Test-Path (Join-Path $projectRoot "dist")) {
    Remove-Item -Recurse -Force (Join-Path $projectRoot "dist")
}
if (Test-Path (Join-Path $projectRoot "pw_fish.spec")) {
    Remove-Item -Force (Join-Path $projectRoot "pw_fish.spec")
}

& $pythonExe -m PyInstaller `
    --noconfirm `
    --clean `
    --windowed `
    --onedir `
    --name pw_fish `
    --collect-all cv2 `
    --collect-all PIL `
    --add-data "bot_data;bot_data" `
    app_main.py

Write-Host ""
Write-Host "Build tamamlandi." -ForegroundColor Green
Write-Host "Calistirilacak dosya: dist\\pw_fish\\pw_fish.exe" -ForegroundColor Cyan
