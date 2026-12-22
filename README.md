# Cehpoint Legal Research Assistant

A source-grounded legal research application for Indian Information Technology and Digital Personal Data Protection law. It combines legal document ingestion, hybrid retrieval, AI-assisted research, citation validation, authentication, private research history, and retrieval evaluation.

## Features

- Legal PDF ingestion and processing.
- Hybrid semantic and keyword-based legal retrieval.
- AI-generated research answers using the Groq API.
- Source-grounded answers with citation validation.
- User registration, login, and JWT authentication.
- Private research threads, notes, and pinned references.
- Retrieval evaluation dashboard.
- Automated backend tests.

## Technology Stack

- **Backend:** Python, FastAPI
- **Frontend:** React, Vite
- **Database:** SQLite, SQLAlchemy
- **Authentication:** JWT bearer tokens
- **LLM:** Groq API
- **Retrieval:** Hybrid search and semantic vector indexing
- **Document processing:** PyMuPDF and custom legal section parsing

## Prerequisites

- Windows 10 or later (PowerShell)
- Python 3.10 or later
- Node.js and npm
- Internet access for dependency installation
- A Groq API key and supported model name for AI-generated answers

## Installation

Clone or extract the project and open PowerShell in the project root.

Run the installer:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\install.ps1
```

The installer performs the following operations:

1. Creates the root Python virtual environment (`.venv`) if needed.
2. Installs backend dependencies.
3. Creates the root `.env` file from `backend/.env.example` if one does not exist.
4. Installs frontend dependencies using `npm ci`.
5. Preloads legal documents, builds section chunks, and generates the semantic vector index.
6. Builds the frontend for production.

The original legal PDF files are located in `data/source_documents/`.

### Configure environment variables

After installation, open the root `.env` file and configure the following values:

```env
GROQ_API_KEY=your_groq_api_key
GROQ_MODEL=your_supported_groq_model
FRONTEND_URL=http://localhost:5173
AUTH_SECRET_KEY=your_long_random_secret
AUTH_TOKEN_EXPIRE_MINUTES=720
```

**Database configuration:** The application uses its configured default SQLite database when `DATABASE_URL` is not set. Do not add an empty `DATABASE_URL=` entry. If you use a different database, configure a valid SQLAlchemy database URL.

Generate a random authentication secret:

```powershell
python -c "import secrets; print(secrets.token_hex(32))"
```

Keep `.env` private. Never commit API keys, authentication secrets, or access tokens.

## Running the Application

Open two PowerShell terminals in the project root.

**Terminal 1 — Backend:**

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --reload
```

**Terminal 2 — Frontend:**

```powershell
cd frontend
npm run dev
```

Open the application:

- Frontend: http://localhost:5173
- Backend: http://127.0.0.1:8000
- API documentation: http://127.0.0.1:8000/docs

Stop either development server using `Ctrl+C`.

## Authentication and Data Ownership

The application supports:

- User registration and login.
- Password hashing.
- JWT bearer access tokens.
- Protected research API endpoints.
- Authenticated user profile retrieval.
- User-specific research threads and history.
- Ownership checks before accessing or modifying private research data.

Authentication endpoints:

| Method | Endpoint | Description |
|---|---|---|
| POST | `/api/auth/register` | Register a user |
| POST | `/api/auth/login` | Authenticate and obtain an access token |
| GET | `/api/auth/me` | Retrieve authenticated user information |

Protected endpoints require an access token in the HTTP Authorization header:

```http
Authorization: Bearer YOUR_ACCESS_TOKEN
```

## Database Initialization and Migrations

The application uses SQLAlchemy with SQLite by default.

Database initialization creates missing tables and applies incremental schema migrations. The current migration checks whether the `user_id` column exists in `research_threads` and adds it when necessary.

To initialize the database manually:

```powershell
.\.venv\Scripts\python.exe -c "import sys; sys.path.insert(0, 'backend'); from app.database.connection import init_db; init_db(); print('Database initialized successfully.')"
```

## Retrieval Evaluation

The project includes a retrieval evaluation dashboard.

The benchmark contains 40 curated legal questions across:

- Digital Personal Data Protection Act, 2023
- Digital Personal Data Protection Rules, 2025
- Information Technology Act, 2000
- Information Technology (Intermediary Guidelines and Digital Media Ethics Code) Rules, 2021

### Verified retrieval benchmark

| Metric | Result |
|---|---:|
| Total questions | 40 |
| Hit@5 | 1.0000 |
| Mean Reciprocal Rank (MRR) | 0.9133 |
| Expected source recall | 1.0000 |
| Retrieval hits | 40 |
| Retrieval misses | 0 |

Run the retrieval benchmark from the project root:

```powershell
$env:PYTHONPATH = "$PWD\backend"
.\.venv\Scripts\python.exe backend\evaluation\run_evaluation.py
```

Detailed benchmark results are stored in `backend/evaluation/results.json`.

**Evaluation note:** Retrieval metrics measure retrieval performance against curated questions and expected sources. They do not establish legal correctness. Citation accuracy and refusal rate require separate answer-level evaluation.

## Testing

Run the backend test suite from the project root:

```powershell
$env:PYTHONPATH = "$PWD\backend"
.\.venv\Scripts\python.exe -m pytest .\backend\tests -v
```

Previously verified backend test result: **43 passed**.

Build the frontend:

```powershell
cd frontend
npm run build
```

Available frontend scripts:

- `npm run dev` — Start the development server.
- `npm run build` — Create a production build.
- `npm run preview` — Preview the production build.
- `npm run lint` — Run the configured linter.

## Troubleshooting

### Python is not recognized

Install Python and ensure it is added to PATH. Reopen PowerShell and check:

```powershell
python --version
```

### npm is not recognized

Install Node.js, which includes npm. Reopen PowerShell and check:

```powershell
node --version
npm --version
```

### Backend dependencies fail to install

Upgrade pip and retry:

```powershell
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r .\backend\requirements.txt
```

### AI answers fail

Check that `GROQ_API_KEY` and `GROQ_MODEL` are correctly configured in the root `.env` file. Also check the Groq account's model availability and rate limits.

### Legal retrieval returns no results

Verify that the legal PDFs exist in `data/source_documents/`.

Rerun the corpus preparation scripts from the project root:

```powershell
.\.venv\Scripts\python.exe .\backend\preload_corpus.py
.\.venv\Scripts\python.exe .\backend\build_chunks.py
.\.venv\Scripts\python.exe .\backend\build_vector_index.py
```

### Frontend cannot reach the backend

Ensure the backend is running at `http://127.0.0.1:8000` and check `FRONTEND_URL` in the root `.env`.

## Uninstallation

Stop the backend and frontend servers with `Ctrl+C`.

To remove the installed Python environment and frontend dependencies:

```powershell
Remove-Item -Recurse -Force .\.venv
Remove-Item -Recurse -Force .\frontend\node_modules
Remove-Item -Recurse -Force .\frontend\dist -ErrorAction SilentlyContinue
```

To remove local environment secrets:

```powershell
Remove-Item .\.env -ErrorAction SilentlyContinue
Remove-Item .\backend\.env -ErrorAction SilentlyContinue
Remove-Item .\frontend\.env -ErrorAction SilentlyContinue
```

To also remove generated application data, inspect the contents first and remove only the generated directories and database files:

- `data/database/`
- `data/processed/`
- `data/vector_store/`

**Do not delete `data/source_documents/` if you want to retain the original legal PDF corpus.**

To completely remove the project, close terminals using the project directory and delete the extracted or cloned project folder.

## Current Limitations

- AI-generated research answers require valid Groq API credentials and available model quota.
- Retrieval benchmark performance does not guarantee legal correctness.
- The application is a research aid and does not replace qualified legal advice.
- Legal provisions and commencement status should be verified against authoritative current government publications before relying on them.

## Version

**0.1.0** — Initial development release covering legal retrieval, AI-assisted research, authentication, ownership isolation, evaluation, and automated testing.
