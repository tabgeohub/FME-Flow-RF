$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $root

Write-Host "Installing backend packages..."
py -m pip install -r server/requirements.txt

Write-Host "Installing frontend packages..."
Set-Location "$root\web"
if (-not (Test-Path "node_modules")) {
    npm install
}

Set-Location $root
Write-Host "Starting FME Flow Console..."
Start-Process -NoNewWindow py -ArgumentList "-m", "uvicorn", "app:app", "--app-dir", "server", "--reload", "--port", "8000"
Start-Sleep -Seconds 2
Set-Location "$root\web"
npm run dev
