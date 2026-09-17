param (
    [switch]$Live
)

$ErrorActionPreference = "Stop"
Set-Location "$PSScriptRoot"

if ($Live) {
    Write-Host "Running in LIVE NVIDIA SMOKE mode..."
} else {
    Write-Host "Running in DETERMINISTIC ACCEPTANCE mode..."
    $env:SWANEETI_E2E_MODE = "deterministic"
}

Write-Host "Starting Backend..."
$env:SWANEETI_DATA_DIR = "C:\Users\gvnag\Documents\ChatGPT\Swa.Neeti\e2e_data"
$backendProcess = Start-Process -FilePath "python" -ArgumentList "-m uvicorn app.main:app --port 8000" -WorkingDirectory "apps\api" -PassThru -WindowStyle Hidden

Write-Host "Waiting for backend health..."
$backendReady = $false
for ($i = 0; $i -lt 30; $i++) {
    try {
        $resp = Invoke-WebRequest -Uri "http://127.0.0.1:8000/health" -UseBasicParsing -ErrorAction SilentlyContinue
        if ($resp.StatusCode -eq 200) {
            $backendReady = $true
            break
        }
    } catch {}
    Start-Sleep -Seconds 1
}

if (-not $backendReady) {
    Write-Error "Backend failed to start."
    Stop-Process -Id $backendProcess.Id -Force
    exit 1
}

Write-Host "Starting Frontend..."
$env:PORT = "3001"
$frontendProcess = Start-Process -FilePath "pnpm.cmd" -ArgumentList "start" -WorkingDirectory "apps\web" -PassThru -WindowStyle Hidden

Write-Host "Waiting for frontend health..."
$frontendReady = $false
for ($i = 0; $i -lt 30; $i++) {
    try {
        $resp = Invoke-WebRequest -Uri "http://127.0.0.1:3001/" -UseBasicParsing -ErrorAction SilentlyContinue
        if ($resp.StatusCode -eq 200) {
            $frontendReady = $true
            break
        }
    } catch {}
    Start-Sleep -Seconds 1
}

if (-not $frontendReady) {
    Write-Error "Frontend failed to start."
    Stop-Process -Id $backendProcess.Id -Force
    Stop-Process -Id $frontendProcess.Id -Force
    exit 1
}

Write-Host "Running Playwright Tests (Run 1)..."
Set-Location "tests\e2e"
npx playwright test
$run1Code = $LASTEXITCODE

Write-Host "Running Playwright Tests (Run 2)..."
npx playwright test
$run2Code = $LASTEXITCODE

Write-Host "Cleaning up..."
Stop-Process -Id $backendProcess.Id -Force
Stop-Process -Id $frontendProcess.Id -Force

if ($run1Code -ne 0 -or $run2Code -ne 0) {
    exit 1
}
exit 0
