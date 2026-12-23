param(
    [switch]$NoBrowser,
    [switch]$NoPause
)

$ErrorActionPreference = "Stop"

function Fail-WithMessage {
    param([string]$Message)
    Write-Host ""
    Write-Host "============================================================" -ForegroundColor Red
    Write-Host "  AGRIGUARDIAN DEMO STARTUP FAILED" -ForegroundColor Red
    Write-Host "============================================================" -ForegroundColor Red
    Write-Host $Message -ForegroundColor Red
    Write-Host ""
    if (-not $NoPause) {
        Read-Host "Press Enter to close this window"
    }
    exit 1
}

try {
    $ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
    $RepoRoot = Resolve-Path (Join-Path $ScriptDir "..")
    $BackendDir = Join-Path $RepoRoot "backend"
    $FrontendDir = Join-Path $RepoRoot "frontend"

    Write-Host "============================================================" -ForegroundColor Green
    Write-Host "  AgriGuardian — DEMO MODE Launcher (No Hardware Needed)" -ForegroundColor Green
    Write-Host "============================================================" -ForegroundColor Green
    Write-Host "Workspace: $RepoRoot"
    Write-Host ""

    # 1. Check prerequisites
    foreach ($cmd in @("python", "node", "npm")) {
        if (-not (Get-Command $cmd -ErrorAction SilentlyContinue)) {
            Fail-WithMessage "Missing prerequisite: '$cmd' is not installed or not in PATH.`nInstall Python 3.11+ (python.org) and Node.js LTS (nodejs.org), then re-run start-demo.bat."
        }
    }
    Write-Host "[OK] Prerequisites found: python, node, npm" -ForegroundColor Green

    # 2. Ensure .env exists (never silently overwrite hardware mode!)
    $EnvPath = Join-Path $RepoRoot ".env"
    $EnvExample = Join-Path $RepoRoot ".env.example"
    if (-not (Test-Path $EnvPath)) {
        if (-not (Test-Path $EnvExample)) {
            Fail-WithMessage "Missing .env.example in $RepoRoot"
        }
        $secret = & python -c "import secrets; print(secrets.token_urlsafe(48))"
        $content = Get-Content $EnvExample -Raw
        $content = $content -replace "JWT_SECRET_KEY=CHANGE_ME_TO_A_RANDOM_SECRET_AT_LEAST_32_CHARS", "JWT_SECRET_KEY=$secret"
        $content | Set-Content -Encoding utf8 $EnvPath
        Write-Host "[OK] Created .env with random JWT secret (AGRIGUARDIAN_MODE=demo)" -ForegroundColor Green
    } else {
        $envRaw = Get-Content $EnvPath -Raw
        if ($envRaw -match "(?m)^AGRIGUARDIAN_MODE\s*=\s*hardware\s*$") {
            Fail-WithMessage ".env is currently set to AGRIGUARDIAN_MODE=hardware.`nRefusing to start DEMO MODE or seed demo accounts while in hardware mode.`nChange AGRIGUARDIAN_MODE=demo in .env if you want to launch Demo Mode."
        }
        Write-Host "[OK] Existing .env verified (DEMO MODE)" -ForegroundColor Green
    }

    # 3. Backend virtual environment & dependencies
    $VenvPython = Join-Path $BackendDir ".venv\Scripts\python.exe"
    if (-not (Test-Path $VenvPython)) {
        Write-Host "[..] Creating backend Python virtual environment..." -ForegroundColor Yellow
        Push-Location $BackendDir
        & python -m venv .venv
        if ($LASTEXITCODE -ne 0) { Pop-Location; Fail-WithMessage "Failed to create backend Python virtual environment." }
        & $VenvPython -m pip install --upgrade pip
        $reqFile = if (Test-Path "requirements.lock") { "requirements.lock" } else { "requirements.in" }
        & $VenvPython -m pip install -r $reqFile
        $pipCode = $LASTEXITCODE
        Pop-Location
        if ($pipCode -ne 0) { Fail-WithMessage "Failed to install backend Python dependencies from $reqFile." }
    }
    Write-Host "[OK] Backend Python environment ready" -ForegroundColor Green

    # 4. Frontend node_modules
    $ViteCmd = Join-Path $FrontendDir "node_modules\.bin\vite.cmd"
    if (-not (Test-Path $ViteCmd)) {
        Write-Host "[..] Installing frontend npm dependencies (first run may take a few minutes)..." -ForegroundColor Yellow
        Push-Location $FrontendDir
        if (Test-Path "package-lock.json") {
            & npm ci --no-audit --no-fund
        } else {
            & npm install --no-audit --no-fund
        }
        $npmCode = $LASTEXITCODE
        Pop-Location
        if ($npmCode -ne 0) { Fail-WithMessage "Failed to install frontend npm packages." }
    }
    Write-Host "[OK] Frontend npm packages ready" -ForegroundColor Green

    # 5. Database migrations
    Write-Host "[..] Applying database migrations (alembic upgrade head)..." -ForegroundColor Yellow
    Push-Location $BackendDir
    & $VenvPython -m alembic upgrade head
    $migCode = $LASTEXITCODE
    if ($migCode -ne 0) { Pop-Location; Fail-WithMessage "Database migration failed (alembic upgrade head). Check backend errors above." }

    # 6. Idempotent DEMO seed (accounts + robot + 30-day simulated history)
    Write-Host "[..] Ensuring demo accounts and 30-day simulated history (idempotent)..." -ForegroundColor Yellow
    & $VenvPython -m scripts.seed_demo
    $seedCode = $LASTEXITCODE
    Pop-Location
    if ($seedCode -ne 0) { Fail-WithMessage "Demo seed failed (scripts.seed_demo)." }

    # 7. Check port conflicts (8000 backend, 5173 frontend)
    foreach ($port in @(8000, 5173)) {
        $existing = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1
        if ($existing) {
            $proc = Get-Process -Id $existing.OwningProcess -ErrorAction SilentlyContinue
            $pname = if ($proc) { "$($proc.ProcessName) (PID $($proc.Id))" } else { "PID $($existing.OwningProcess)" }
            Fail-WithMessage "Port $port is already in use by $pname.`nStop that process (or close any previous AgriGuardian window) and run start-demo.bat again."
        }
    }
    Write-Host "[OK] Ports 8000 and 5173 are free" -ForegroundColor Green

    # 8. Start Backend & Simulator (in-process) and Frontend bound to 0.0.0.0 for LAN/phone access
    $BackendArgs = "-NoExit -Command `"Set-Location '$BackendDir'; Write-Host 'AgriGuardian Backend + Demo Simulator (port 8000)' -ForegroundColor Green; & '$VenvPython' -m uvicorn app.main:app --host 0.0.0.0 --port 8000`""
    $FrontendArgs = "-NoExit -Command `"Set-Location '$FrontendDir'; Write-Host 'AgriGuardian Frontend Vite Server (port 5173)' -ForegroundColor Green; npm run dev -- --host 0.0.0.0 --port 5173`""

    Write-Host "[..] Starting FastAPI backend + in-process simulator on 0.0.0.0:8000..." -ForegroundColor Yellow
    Start-Process -FilePath "powershell.exe" -ArgumentList $BackendArgs -WindowStyle Minimized | Out-Null

    Write-Host "[..] Starting Vite frontend on 0.0.0.0:5173..." -ForegroundColor Yellow
    Start-Process -FilePath "powershell.exe" -ArgumentList $FrontendArgs -WindowStyle Minimized | Out-Null

    # 9. Wait until both respond HTTP 200
    Write-Host "[..] Waiting for backend and frontend to respond..." -ForegroundColor Yellow
    $backendReady = $false
    $frontendReady = $false
    for ($i = 0; $i -lt 45; $i++) {
        if (-not $backendReady) {
            try {
                $r = Invoke-WebRequest -Uri "http://127.0.0.1:8000/api/v1/health" -UseBasicParsing -TimeoutSec 2
                if ($r.StatusCode -eq 200) { $backendReady = $true }
            } catch {}
        }
        if (-not $frontendReady) {
            try {
                $r2 = Invoke-WebRequest -Uri "http://127.0.0.1:5173/" -UseBasicParsing -TimeoutSec 2
                if ($r2.StatusCode -eq 200) { $frontendReady = $true }
            } catch {}
        }
        if ($backendReady -and $frontendReady) { break }
        Start-Sleep -Seconds 1
    }

    if (-not $backendReady) {
        Fail-WithMessage "Backend did not respond on http://127.0.0.1:8000/api/v1/health within 45 seconds.`nOpen the minimized 'AgriGuardian Backend' PowerShell window to inspect the error log."
    }
    if (-not $frontendReady) {
        Fail-WithMessage "Frontend did not respond on http://127.0.0.1:5173/ within 45 seconds.`nOpen the minimized 'AgriGuardian Frontend' PowerShell window to inspect the error log."
    }

    # 10. Detect LAN IP & check Windows Firewall for port 5173
    $lanIps = Get-NetIPAddress -AddressFamily IPv4 -ErrorAction SilentlyContinue |
        Where-Object { $_.IPAddress -notlike '127.*' -and $_.IPAddress -notlike '169.254.*' } |
        Select-Object -ExpandProperty IPAddress -Unique

    $fwRule = Get-NetFirewallPortFilter -Protocol TCP -ErrorAction SilentlyContinue |
        Where-Object { $_.LocalPort -eq "5173" } |
        Get-NetFirewallRule -ErrorAction SilentlyContinue |
        Where-Object { $_.Direction -eq "Inbound" -and $_.Action -eq "Allow" -and $_.Enabled -eq "True" }

    Write-Host ""
    Write-Host "============================================================" -ForegroundColor Green
    Write-Host "  AGRIGUARDIAN DEMO MODE IS RUNNING" -ForegroundColor Green
    Write-Host "============================================================" -ForegroundColor Green
    Write-Host "  Open on this PC   : http://localhost:5173" -ForegroundColor Cyan
    foreach ($ip in $lanIps) {
        Write-Host "  Open on phone LAN : http://${ip}:5173" -ForegroundColor Cyan
    }
    Write-Host "  API Health        : http://localhost:8000/api/v1/health"
    Write-Host ""
    Write-Host "  Demo accounts (DEMO MODE only, password for all: Demo@12345):" -ForegroundColor Yellow
    Write-Host "    Admin    : admin@demo.local"
    Write-Host "    Operator : operator@demo.local"
    Write-Host "    Viewer   : viewer@demo.local"
    Write-Host ""
    if (-not $fwRule) {
        Write-Host "  [NOTE] Windows Firewall has no inbound Allow rule for TCP port 5173." -ForegroundColor Yellow
        Write-Host "         If your phone on the same Wi-Fi cannot connect, run this in an" -ForegroundColor Yellow
        Write-Host "         Administrator PowerShell window:" -ForegroundColor Yellow
        Write-Host "         netsh advfirewall firewall add rule name=`"AgriGuardian Demo 5173`" dir=in action=allow protocol=TCP localport=5173 profile=private" -ForegroundColor White
    } else {
        Write-Host "  [OK] Windows Firewall allows inbound TCP port 5173." -ForegroundColor Green
    }
    Write-Host ""
    Write-Host "  Two minimized PowerShell windows run the Backend (8000) and Frontend (5173)."
    Write-Host "  Close those windows to stop the servers."
    Write-Host "============================================================" -ForegroundColor Green

    if (-not $NoBrowser) {
        Start-Process "http://localhost:5173" | Out-Null
    }
}
catch {
    Fail-WithMessage ("Unexpected error: " + $_.Exception.Message)
}
