<#
.SYNOPSIS
    Start Swa.Neeti locally: the FastAPI backend (port 8000) and the Next.js web app (port 3000).

.EXAMPLE
    .\start.ps1                      # live mode: real analysis with free NVIDIA Build models
.EXAMPLE
    .\start.ps1 -Mode deterministic  # offline mode: scripted model, no key or network needed
.EXAMPLE
    .\start.ps1 -Rebuild             # rebuild the web app first (after pulling changes)

Press Ctrl+C to stop both servers.
#>
param (
    [ValidateSet("live", "deterministic")]
    [string]$Mode = "live",
    [string]$DataDir = "",
    [int]$ApiPort = 8000,
    [int]$WebPort = 3000,
    [switch]$Rebuild,
    [switch]$NoBrowser
)

$ErrorActionPreference = "Stop"
$root = $PSScriptRoot
Set-Location $root

function Fail([string]$message, [string]$fix) {
    Write-Host ""
    Write-Host "  Cannot start: $message" -ForegroundColor Red
    if ($fix) { Write-Host "  Fix: $fix" -ForegroundColor Yellow }
    exit 1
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

# --- Prerequisites ------------------------------------------------------------------
$python = "$root\.venv\Scripts\python.exe"
if (-not (Test-Path $python)) {
    Fail "the Python virtual environment is missing." "py -3 -m venv .venv; .\.venv\Scripts\python.exe -m pip install -r apps\api\requirements.txt"
}
if (-not (Get-Command pnpm -ErrorAction SilentlyContinue)) {
    Fail "pnpm is not installed." "npm install -g pnpm"
}
if (-not (Test-Path "$root\apps\web\node_modules")) {
    Write-Host "Installing web dependencies..."
    Push-Location "$root\apps\web"; pnpm install; Pop-Location
}
if (-not $env:SWANEETI_CORPUS_PATH -and -not (Test-Path "$root\data\legal\corpus-v1.sqlite3")) {
    Write-Host "Downloading the legal corpus (about 20 MB)..."
    Push-Location "$root\apps\api"; & $python -m app.legal.corpus_release fetch; $fetched = $LASTEXITCODE; Pop-Location
    if ($fetched -ne 0) { Fail "the legal corpus could not be downloaded." "check the internet connection and try again, or build it yourself; see docs\LEGAL_CORPUS.md" }
}
foreach ($port in @($ApiPort, $WebPort)) {
    if (Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue) {
        Fail "port $port is already in use." "close the other program, or run: Get-NetTCPConnection -LocalPort $port | Select-Object OwningProcess"
    }
}

if ($Mode -eq "live") {
    $envFile = "$root\apps\api\.env"
    $hasKey = $env:NVIDIA_API_KEY -or ((Test-Path $envFile) -and (Select-String -Path $envFile -Pattern '^\s*NVIDIA_API_KEY\s*=\s*\S+' -Quiet))
    if (-not $hasKey) {
        Fail "live mode needs a free NVIDIA Build API key." "copy .env.example to apps\api\.env and set NVIDIA_API_KEY (get one at https://build.nvidia.com), or run .\start.ps1 -Mode deterministic"
    }
    Remove-Item Env:SWANEETI_E2E_MODE -ErrorAction SilentlyContinue
} else {
    $env:SWANEETI_E2E_MODE = "deterministic"
    $env:LEGAL_EMBEDDING_PROFILE = "deterministic"
    if (-not $DataDir) { $DataDir = "$root\.swaneeti_data_offline" }
}
if ($DataDir) { $env:SWANEETI_DATA_DIR = $DataDir }
$env:NEXT_PUBLIC_API_BASE_URL = "http://127.0.0.1:$ApiPort"
$env:SWANEETI_CORS_ORIGINS = "http://localhost:$WebPort,http://127.0.0.1:$WebPort"

if ($Rebuild -or -not (Test-Path "$root\apps\web\.next\BUILD_ID")) {
    Write-Host "Building the web app (about a minute)..."
    Push-Location "$root\apps\web"
    pnpm build
    $code = $LASTEXITCODE
    Pop-Location
    if ($code -ne 0) { Fail "the web app did not build." "run 'pnpm build' in apps\web and read the first error" }
}

# --- Start ---------------------------------------------------------------------------
$logDir = "$root\.logs"
New-Item -ItemType Directory -Force $logDir | Out-Null
Write-Host "Starting Swa.Neeti in $Mode mode..."
$backend = Start-Process -FilePath $python -ArgumentList "-m uvicorn app.main:app --host 127.0.0.1 --port $ApiPort" `
    -WorkingDirectory "$root\apps\api" -RedirectStandardOutput "$logDir\api.out.log" -RedirectStandardError "$logDir\api.log" -PassThru -WindowStyle Hidden
$env:PORT = "$WebPort"
$frontend = Start-Process -FilePath "pnpm.cmd" -ArgumentList "start" -WorkingDirectory "$root\apps\web" `
    -RedirectStandardOutput "$logDir\web.log" -RedirectStandardError "$logDir\web.err.log" -PassThru -WindowStyle Hidden

try {
    if (-not (Wait-Url "http://127.0.0.1:$ApiPort/health" 90)) { Fail "the backend did not start." "read .logs\api.log" }
    if (-not (Wait-Url "http://127.0.0.1:$WebPort/" 60)) { Fail "the web app did not start." "read .logs\web.err.log" }

    $runtime = Invoke-RestMethod "http://127.0.0.1:$ApiPort/health/runtime" -TimeoutSec 5
    Write-Host ""
    Write-Host "  Swa.Neeti is running" -ForegroundColor Green
    Write-Host "  App:      http://localhost:$WebPort"
    Write-Host "  API:      http://127.0.0.1:$ApiPort/docs"
    Write-Host "  Mode:     $($runtime.provider_mode)"
    if ($runtime.corpus) { Write-Host "  Corpus:   $($runtime.corpus.statute_documents) statutes, $($runtime.corpus.judgments) judgments, retrieval: $(if ($runtime.corpus.dense_profile) { $runtime.corpus.dense_profile } else { keyword only })" }
    Write-Host "  Logs:     .logs\api.log, .logs\web.log"
    Write-Host "  Press Ctrl+C to stop."
    if (-not $NoBrowser) { Start-Process "http://localhost:$WebPort" }

    while (-not $backend.HasExited -and -not $frontend.HasExited) { Start-Sleep -Seconds 2 }
    if ($backend.HasExited) { Write-Host "The backend stopped. See .logs\api.log" -ForegroundColor Red }
    if ($frontend.HasExited) { Write-Host "The web app stopped. See .logs\web.err.log" -ForegroundColor Red }
} finally {
    Write-Host "Stopping..."
    foreach ($proc in @($backend, $frontend)) {
        if ($proc -and -not $proc.HasExited) { & taskkill /PID $proc.Id /T /F 2>$null | Out-Null }
    }
}
