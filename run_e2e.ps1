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

# Clean up any lingering listeners on ports 8000 / 3001
Get-NetTCPConnection -LocalPort 8000, 3001 -State Listen -ErrorAction SilentlyContinue | ForEach-Object {
    Stop-Process -Id $_.OwningProcess -Force -ErrorAction SilentlyContinue
}
Start-Sleep -Seconds 1

Write-Host "Starting Backend..."
$env:SWANEETI_DATA_DIR = "$PSScriptRoot\e2e_data"
$pythonPath = if (Test-Path "$PSScriptRoot\.venv\Scripts\python.exe") { "$PSScriptRoot\.venv\Scripts\python.exe" } else { "python" }
$backendProcess = Start-Process -FilePath $pythonPath -ArgumentList "-m uvicorn app.main:app --port 8000" -WorkingDirectory "apps\api" -RedirectStandardOutput "$PSScriptRoot\backend_e2e.log" -RedirectStandardError "$PSScriptRoot\backend_e2e_err.log" -PassThru -WindowStyle Hidden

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
    if ($backendProcess) { Stop-Process -Id $backendProcess.Id -Force -ErrorAction SilentlyContinue }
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
    if ($backendProcess) { Stop-Process -Id $backendProcess.Id -Force -ErrorAction SilentlyContinue }
    if ($frontendProcess) { Stop-Process -Id $frontendProcess.Id -Force -ErrorAction SilentlyContinue }
    exit 1
}

try {
    Write-Host "Running Playwright Tests (Run 1)..."
    Set-Location "tests\e2e"
    npx playwright test
    $run1Code = $LASTEXITCODE

    Write-Host "Running Playwright Tests (Run 2)..."
    npx playwright test
    $run2Code = $LASTEXITCODE
} finally {
    Write-Host "Cleaning up..."
    Set-Location "$PSScriptRoot"
    if ($backendProcess) { Stop-Process -Id $backendProcess.Id -Force -ErrorAction SilentlyContinue }
    if ($frontendProcess) { Stop-Process -Id $frontendProcess.Id -Force -ErrorAction SilentlyContinue }
    Get-NetTCPConnection -LocalPort 8000, 3001 -State Listen -ErrorAction SilentlyContinue | ForEach-Object {
        Stop-Process -Id $_.OwningProcess -Force -ErrorAction SilentlyContinue
    }
}

if ($run1Code -ne 0 -or $run2Code -ne 0) {
    exit 1
}
exit 0
