# Raahi.ai V1 on Windows. Run from the main folder:   powershell -ExecutionPolicy Bypass -File backend\scripts\dev.ps1 <command>
#
#   install    Python and npm packages (no AI, camera or GPU packages)
#   services   database, cache and road router in Docker; tables and hospital data. Safe to repeat
#   map        Gurugram roads from OpenStreetMap (about 56 MB, once), road graph, OSRM files
#   land       buildings, parks, water and sector names from OpenStreetMap (about 70 MB, once), made into our own map tiles
#   build      the screens
#   backend    the server with the built screens, live operation: http://127.0.0.1:8000/   (Ctrl+C stops it)
#   simulator  only made-up drives, cut off from everything real: http://127.0.0.1:8100/   (beside 'backend', in a window of its own)
#   demo       the same with SIMULATED ambulances and patients in a database of its own. For development only
#   frontend   the screens while you change them: http://localhost:5173/   (needs backend too, and
#              RAAHI_FRONTEND_ORIGINS=http://localhost:5173 in backend\.env)
#   health     what is running
#   verify     what works. Asks a paid service only if you approved it (other\docs\ZERO_COST_AUDIT.md); in zero-cost mode it asks none
#   peak       what Google, Mapbox and Mappls answer now (about 55 requests, 3 minutes). Does nothing in zero-cost mode
#   phone      prepares an Android phone on the USB cable to use this server. Nothing is put on the internet
#   report     hospital data quality and access reports
#   test       all tests, also those that need PostgreSQL (in databases of their own)
#   stop       stops the Docker services. The data stays
param([Parameter(Position = 0)][ValidateSet("install", "services", "map", "land", "build", "backend", "simulator", "demo", "frontend", "health", "verify", "peak", "phone", "report", "test", "stop")][string]$Command = "health", [int]$Port = 8000)

$ErrorActionPreference = "Stop"
$Root = (Resolve-Path "$PSScriptRoot\..\..").Path
$Python = "$Root\.venv\Scripts\python.exe"
$Osrm = "ghcr.io/project-osrm/osrm-backend:v6.0.0"
$env:PYTHONUTF8 = "1"
Set-Location $Root

function Invoke-Checked([scriptblock]$What) { & $What; if ($LASTEXITCODE -ne 0) { throw "Stopped: the last step failed (code $LASTEXITCODE)." } }
function Invoke-Compose { docker compose --env-file backend\.env -f backend\docker-compose.yml @args }
function Test-Port([int]$Number) { [bool](Get-NetTCPConnection -State Listen -LocalPort $Number -ErrorAction SilentlyContinue) }

switch ($Command) {
    "install" {
        if (-not (Test-Path $Python)) { Invoke-Checked { py -3.12 -m venv .venv } }
        Invoke-Checked { & $Python -m pip install -r backend\requirements-backend.txt -r backend\requirements-test.txt }
        Push-Location frontend\web; try { Invoke-Checked { npm ci --no-audit --no-fund } } finally { Pop-Location }
        Push-Location frontend\apps; try { Invoke-Checked { npm ci --ignore-scripts --no-audit --no-fund } } finally { Pop-Location }
    }
    "services" {
        Invoke-Checked { & $Python backend\src\v1\settings.py }
        Invoke-Checked { Invoke-Compose up -d --wait db cache }
        if (Test-Path backend\data\gurugram\osrm\roads.osrm.mldgr) { Invoke-Checked { Invoke-Compose --profile routing up -d osrm } }
        else { Write-Host "No road map yet: run 'map', then 'services' again, for route previews." }
        Invoke-Checked { & $Python -m alembic -c backend\alembic.ini upgrade head }
        Invoke-Checked { & $Python backend\src\v1\hospitals.py import }
    }
    "map" {
        Invoke-Checked { & $Python backend\src\v1\roads.py fetch }
        Invoke-Checked { & $Python backend\src\v1\roads.py build }
        New-Item -ItemType Directory -Force backend\data\gurugram\osrm | Out-Null
        Copy-Item backend\data\gurugram\roads.osm backend\data\gurugram\osrm\roads.osm -Force
        Invoke-Checked { docker run --rm -m 3g -v "$Root\backend\data\gurugram\osrm:/data" $Osrm sh -c "osrm-extract -t 6 -p /opt/car.lua /data/roads.osm && osrm-partition /data/roads.osrm && osrm-customize /data/roads.osrm" }
    }
    "land" {
        Invoke-Checked { & $Python backend\src\v1\land.py fetch }
        Invoke-Checked { & $Python backend\src\v1\land.py build }
    }
    "simulator" {
        $P = if ($PSBoundParameters.ContainsKey("Port")) { $Port } else { 8100 }
        if (Test-Port $P) { throw "Port $P is in use. Is the simulator running already? Open http://127.0.0.1:$P/" }
        $env:RAAHI_AI = "off"
        & $Python backend\src\api_run.py --simulator --port $P
    }
    "build" {
        Push-Location frontend\web; try { Invoke-Checked { npm run build } } finally { Pop-Location }
        Push-Location frontend\apps; try { Invoke-Checked { npm run build -w "@raahi/dashboard" } } finally { Pop-Location }
    }
    { $_ -in "backend", "demo" } {
        if (Test-Port $Port) { throw "Port $Port is in use. Is the server running already? Or choose another: -Port 8010" }
        $env:RAAHI_AI = "off"   # V1 uses no AI model and no GPU
        if ($Command -eq "demo") { & $Python backend\src\api_run.py --port $Port --demo } else { & $Python backend\src\api_run.py --port $Port }
    }
    "frontend" { Push-Location frontend\apps; try { npm run web } finally { Pop-Location } }
    "health" {
        docker ps --filter "name=raahi-v1" --format "{{.Names}}  {{.Status}}  {{.Ports}}"
        foreach ($p in 5432, 6379, 5000, $Port, 5173) { "port $p : " + $(if (Test-Port $p) { "in use" } else { "free" }) }
        & $Python backend\src\v1\verify.py --local
    }
    "verify" { & $Python backend\src\v1\verify.py }
    "peak" { & $Python backend\scripts\check_providers.py }
    "phone" {
        $adb = @((Get-Command adb -ErrorAction SilentlyContinue).Source, "E:\platform-tools\adb.exe", "E:\Android\platform-tools\adb.exe", "$env:LOCALAPPDATA\Android\Sdk\platform-tools\adb.exe") | Where-Object { $_ -and (Test-Path $_) } | Select-Object -First 1
        if (-not (Test-Port $Port)) { Write-Host "NOT READY: the server does not run. In another window: dev.ps1 backend" } else { Write-Host "ok: the server answers on port $Port" }
        if (-not $adb) { Write-Host "NOT READY: adb is missing. Download 'SDK Platform-Tools for Windows' from Google (about 10 MB) and unpack it to E:\platform-tools"; return }
        $phones = @(& $adb devices | Select-Object -Skip 1 | Where-Object { $_ -match "\S" })
        if (-not $phones) { Write-Host "NOT READY: no phone. Switch on Developer options and USB debugging, and connect the cable"; return }
        if ($phones -match "unauthorized") { Write-Host "NOT READY: allow USB debugging on the phone, then run this again"; return }
        Invoke-Checked { & $adb reverse "tcp:$Port" "tcp:$Port" }
        & $adb reverse tcp:8081 tcp:8081 | Out-Null   # for the phone app while it is being developed
        Write-Host "ok: on the phone, http://localhost:$Port is this computer. Open it in Chrome and sign in as driver."
        Write-Host "At the end: $adb reverse --remove-all, and switch USB debugging off."
    }
    "report" { Invoke-Checked { & $Python backend\src\v1\quality.py } }
    "test" {
        Invoke-Checked { & $Python -m pytest -q }
        Invoke-Checked { & $Python backend\scripts\test_postgres.py }
        Push-Location frontend\apps; try { Invoke-Checked { npm test } } finally { Pop-Location }
    }
    "stop" { Invoke-Compose --profile routing stop; Write-Host "Stopped. The data is kept. A server started with 'backend' is stopped with Ctrl+C in its own window." }
}
