# start.ps1 - start the FastAPI app from inside the backend/ folder
# Sets PYTHONPATH so the project root is visible to python imports (allows `import backend`)

# Resolve project root (parent of this script's folder)
$projectRoot = Split-Path -Parent $PSScriptRoot

# Add project root to PYTHONPATH for this process
$env:PYTHONPATH = $projectRoot
Write-Host "PYTHONPATH set to: $env:PYTHONPATH"

# Activate venv if present
$venvActivate = Join-Path $PSScriptRoot ".venv\Scripts\Activate.ps1"
if (Test-Path $venvActivate) {
    Write-Host "Activating venv at: $venvActivate"
    & $venvActivate
}

# Run uvicorn
uvicorn backend.app.main:app --reload --port 8000
