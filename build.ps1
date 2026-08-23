param(
  [string]$Python = "python"
)

$ErrorActionPreference = "Stop"
$Project = Split-Path -Parent $MyInvocation.MyCommand.Path
$Dist = Join-Path $Project "dist"

& $Python -m pip install --disable-pip-version-check PyInstaller PySide6-Essentials shiboken6
& $Python -m PyInstaller `
  --noconfirm `
  --clean `
  --onefile `
  --windowed `
  --uac-admin `
  --name "NoWr-Translate" `
  --icon (Join-Path $Project "assets\nowr-icon.ico") `
  --add-data "$(Join-Path $Project 'assets\nowr-icon.png');assets" `
  --distpath $Dist `
  --workpath (Join-Path $Project "build") `
  --specpath $Project `
  (Join-Path $Project "nowr_translate.py")

Write-Host "Built: $(Join-Path $Dist 'NoWr-Translate.exe')"
