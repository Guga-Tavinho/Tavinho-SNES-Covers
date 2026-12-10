# Gera o executavel da SNES Cover Tools em dist\SNES-Cover-Tools.exe
#   powershell -ExecutionPolicy Bypass -File build.ps1
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
python -m pip install --quiet --upgrade -r requirements.txt
python -m PyInstaller SNES-Cover-Tools.spec --noconfirm --clean
Write-Host "Pronto: dist\SNES-Cover-Tools.exe"
