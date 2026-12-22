$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $PSScriptRoot
$Backend = Join-Path $Root "backend"
$Frontend = Join-Path $Root "frontend"
$Venv = Join-Path $Root ".venv"

Write-Host "`n========================================"
Write-Host " CEHPOINT LEGAL RESEARCH ASSISTANT"
Write-Host " INSTALLER"
Write-Host "========================================`n"

Set-Location $Root

# Check prerequisites
if (-not (Get-Command python -ErrorAction SilentlyContinue)) {
    throw "Python is not installed or not available in PATH."
}

if (-not (Get-Command npm -ErrorAction SilentlyContinue)) {
    throw "Node.js and npm are required."
}

if (-not (Test-Path (Join-Path $Frontend "package-lock.json"))) {
    throw "frontend/package-lock.json is missing."
}

# Create virtual environment
if (-not (Test-Path $Venv)) {
    Write-Host "[1/6] Creating Python virtual environment..."
    python -m venv $Venv
    if ($LASTEXITCODE -ne 0) { throw "Virtual environment creation failed." }
} else {
    Write-Host "[1/6] Existing virtual environment found."
}

$Python = Join-Path $Venv "Scripts\python.exe"

# Install Python dependencies
Write-Host "[2/6] Installing backend dependencies..."
& $Python -m pip install --upgrade pip
if ($LASTEXITCODE -ne 0) { throw "pip upgrade failed." }

& $Python -m pip install -r (Join-Path $Backend "requirements.txt")
if ($LASTEXITCODE -ne 0) { throw "Backend dependency installation failed." }

# Configure environment
Write-Host "[3/6] Checking environment configuration..."
$EnvFile = Join-Path $Root ".env"
$EnvExample = Join-Path $Backend ".env.example"

if (-not (Test-Path $EnvExample)) {
    throw "backend/.env.example is missing."
}

if (-not (Test-Path $EnvFile)) {
    Copy-Item $EnvExample $EnvFile
    Write-Host "Created root .env from backend/.env.example."
    Write-Host "Add your GROQ_API_KEY and GROQ_MODEL to .env for AI answers."
} else {
    Write-Host "Existing .env preserved."
}

# Install frontend dependencies
Write-Host "[4/6] Installing frontend dependencies..."
Set-Location $Frontend
npm ci
if ($LASTEXITCODE -ne 0) { throw "Frontend dependency installation failed." }

# Preload legal corpus and prepare retrieval
Write-Host "[5/6] Preloading legal documents..."
Set-Location $Backend

& $Python preload_corpus.py
if ($LASTEXITCODE -ne 0) { throw "Legal corpus preload failed." }

Write-Host "Building section chunks..."
& $Python build_chunks.py
if ($LASTEXITCODE -ne 0) { throw "Chunk generation failed." }

Write-Host "Building semantic vector index..."
& $Python build_vector_index.py
if ($LASTEXITCODE -ne 0) { throw "Vector index generation failed." }

# Build frontend
Write-Host "[6/6] Building frontend..."
Set-Location $Frontend
npm run build
if ($LASTEXITCODE -ne 0) { throw "Frontend production build failed." }

Set-Location $Root

Write-Host "`n========================================"
Write-Host " INSTALLATION COMPLETED SUCCESSFULLY"
Write-Host "========================================"
Write-Host "Backend:  http://127.0.0.1:8000"
Write-Host "Frontend: http://localhost:5173"
Write-Host "`nStart backend:"
Write-Host ".\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --reload"
Write-Host "`nStart frontend in another terminal:"
Write-Host "cd frontend; npm run dev"
