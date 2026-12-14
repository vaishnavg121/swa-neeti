param (
    [switch]$Live,
    [int]$Runs = 2,
    [switch]$SkipBuild,
    [int]$ApiPort = 8010,
    [int]$WebPort = 3011,
    [string]$Filter = ""
)

# Browser acceptance suite. Each run starts from an empty data directory.
# Deterministic mode (default) uses no network inference. -Live uses the configured
# NVIDIA key from apps/api/.env and is slower; it is a smoke check, not the CI gate.
# It uses its own ports, build folder and data, so it can run beside a running app.

$ErrorActionPreference = "Stop"
Set-Location "$PSScriptRoot"
$python = if (Test-Path "$PSScriptRoot\.venv\Scripts\python.exe") { "$PSScriptRoot\.venv\Scripts\python.exe" } else { "python" }
$dataDir = "$PSScriptRoot\e2e_data"

if ($Live) {
    Write-Host "Mode: LIVE (NVIDIA Build, free endpoints)"
    Remove-Item Env:SWANEETI_E2E_MODE -ErrorAction SilentlyContinue
} else {
    Write-Host "Mode: DETERMINISTIC (no network inference)"
    $env:SWANEETI_E2E_MODE = "deterministic"
    # Deterministic vectors ship in the corpus; avoids loading BGE-M3 for a test run.
    $env:LEGAL_EMBEDDING_PROFILE = "deterministic"
}
$env:SWANEETI_DATA_DIR = $dataDir
$env:NEXT_PUBLIC_API_BASE_URL = "http://127.0.0.1:$ApiPort"
$env:SWANEETI_CORS_ORIGINS = "http://127.0.0.1:$WebPort"
$env:SWANEETI_DIST_DIR = ".next-e2e"
$env:E2E_API_URL = "http://127.0.0.1:$ApiPort"
$env:E2E_WEB_URL = "http://127.0.0.1:$WebPort"

# Ends a process this script started, with its children (pnpm starts node, uvicorn may start workers).
function Stop-Tree($process) {
    if ($process -and -not $process.HasExited) { & taskkill.exe /PID $process.Id /T /F 2>$null | Out-Null }
}

foreach ($port in $ApiPort, $WebPort) {
    if (Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue) {
        Write-Host "Port $port is already in use. Stop that program or pass -ApiPort / -WebPort."; exit 1
    }
}

function Wait-Url([string]$url, [int]$seconds) {
    for ($i = 0; $i -lt $seconds; $i++) {
        try {
            $resp = Invoke-WebRequest -Uri $url -UseBasicParsing -TimeoutSec 2 -ErrorAction SilentlyContinue
            if ($resp.StatusCode -eq 200) { return $true }
        } catch {}
        Start-Sleep -Seconds 1
    }
    return $false
}

if (-not $SkipBuild) {
    Write-Host "Building frontend..."
    Push-Location "apps\web"
    pnpm build
    if ($LASTEXITCODE -ne 0) { Pop-Location; Write-Error "Frontend build failed." }
    Pop-Location
}

$failed = 0
for ($run = 1; $run -le $Runs; $run++) {
    Write-Host "=== Run $run of $Runs (clean data) ==="
    if (Test-Path $dataDir) { Remove-Item -Recurse -Force $dataDir }

    $backend = Start-Process -FilePath $python -ArgumentList "-m uvicorn app.main:app --port $ApiPort" -WorkingDirectory "apps\api" `
        -RedirectStandardOutput "$PSScriptRoot\backend_e2e.log" -RedirectStandardError "$PSScriptRoot\backend_e2e_err.log" -PassThru -WindowStyle Hidden
    $env:PORT = "$WebPort"
    $frontend = Start-Process -FilePath "pnpm.cmd" -ArgumentList "start" -WorkingDirectory "apps\web" -PassThru -WindowStyle Hidden
    try {
        if (-not (Wait-Url "http://127.0.0.1:$ApiPort/health" 60)) { throw "Backend did not start (see backend_e2e_err.log)." }
        if (-not (Wait-Url "http://127.0.0.1:$WebPort/" 60)) { throw "Frontend did not start." }
        Push-Location "tests\e2e"
        npx playwright test --trace retain-on-failure $Filter
        if ($LASTEXITCODE -ne 0) { $failed++ }
        Pop-Location
    } finally {
        Stop-Tree $frontend
        Stop-Tree $backend
        Start-Sleep -Seconds 2
    }
}

if ($failed -gt 0) { Write-Host "$failed of $Runs run(s) failed."; exit 1 }
Write-Host "All $Runs run(s) passed."
exit 0
