# Cehpoint Legal Research Assistant

A source-grounded legal research application for Indian Information Technology and Digital Personal Data Protection law. The platform supports legal document ingestion, hybrid retrieval, AI-assisted research with source citations, persistent research history, user authentication, and retrieval evaluation.

## Features

- Legal document ingestion and processing.
- Hybrid semantic and keyword-based retrieval.
- AI-generated legal research answers using Groq.
- Source-grounded answers with citation validation.
- User registration, login, and token-based authentication.
- Private research threads and user-specific research history.
- Research notes and pinned references.
- Retrieval evaluation dashboard.
- Automated backend tests.

## Technology Stack

- **Backend:** Python, FastAPI
- **Frontend:** React, Vite
- **Database:** SQLite, SQLAlchemy
- **Authentication:** JWT-based bearer token authentication
- **LLM:** Groq API
- **Retrieval:** Hybrid search with semantic vector indexing
- **Document Processing:** PyMuPDF and custom legal section parsing

## Prerequisites

- Python 3.10+
- Node.js and npm
- A Groq API key for AI-generated research answers

## Installation

From the project root, run the PowerShell installer:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\install.ps1
```

The installer:

1. Creates a Python virtual environment if needed.
2. Installs backend dependencies.
3. Creates the root `.env` file from `backend/.env.example` if it does not exist.
4. Installs frontend dependencies.
5. Preloads the legal corpus.
6. Builds document chunks and the semantic vector index.
7. Builds the frontend for production.

Configure the root `.env` file:

```env
GROQ_API_KEY=your_groq_api_key
GROQ_MODEL=your_model_name
AUTH_SECRET_KEY=your_long_random_secret
AUTH_TOKEN_EXPIRE_MINUTES=720
```

Generate a secure authentication secret using:

```powershell
python -c "import secrets; print(secrets.token_hex(32))"
```

Keep the actual `.env` file private. Never commit API keys, authentication secrets, or access tokens to Git.

## Running the Application

Start the backend from the project root:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --reload
```

Start the frontend in a separate terminal:

```powershell
cd frontend
npm run dev
```

Application: http://localhost:5173

Backend API: http://127.0.0.1:8000

API documentation: http://127.0.0.1:8000/docs

## Authentication and Data Ownership

The application supports:

- User registration and login.
- Password hashing.
- JWT bearer access tokens.
- Protected research API endpoints.
- Authenticated user profile retrieval.
- User-specific research thread creation and history.
- Ownership checks before accessing or modifying research threads.

Each research thread is associated with its owner. Users cannot access another user's private research threads, notes, or messages.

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

The application uses SQLAlchemy with SQLite.

Database initialization creates missing tables and applies incremental schema migrations.

The migration process checks whether the `user_id` column exists in `research_threads` and adds it if necessary. Existing records are preserved.

To initialize the database manually:

```powershell
cd backend
..\.\.venv\Scripts\python.exe -c "from app.database.connection import init_db; init_db(); print('Database initialized successfully.')"
```

## Evaluation

The application includes an evaluation dashboard accessible through the frontend navigation.

The retrieval benchmark contains 40 curated legal questions across:

- Digital Personal Data Protection Act
- Digital Personal Data Protection Rules
- Information Technology Act
- Intermediary Rules

The dashboard reports:

- Hit@5
- Mean Reciprocal Rank (MRR)
- Expected source recall
- Category-wise retrieval performance
- Citation accuracy and refusal rate availability

### Retrieval Benchmark Results

| Metric | Result |
|---|---:|
| Total questions | 40 |
| Hit@5 | 1.0000 |
| Mean Reciprocal Rank | 0.9133 |
| Expected source recall | 1.0000 |
| Retrieval hits | 40 |
| Retrieval misses | 0 |

To run the retrieval benchmark manually from the project root:

```powershell
$env:PYTHONPATH = "$PWD\backend"
.\.venv\Scripts\python.exe evaluation\run_evaluation.py
```

Detailed benchmark results are saved in `backend/evaluation/results.json`.

**Evaluation note:** Retrieval metrics measure performance against curated questions and expected sources. Citation accuracy and refusal rate are answer-level metrics and should only be reported after running a separate answer-quality evaluation.

## Testing

Run the complete backend test suite:

```powershell
cd backend
..\.\.venv\Scripts\python.exe -m pytest -v
```

Latest verified test results:

**43 passed**

Test coverage includes:

- PDF parsing and metadata extraction.
- Legal section and rule parsing.
- Citation validation.
- Insufficient-source refusal handling.
- API request validation.
- Backend health endpoint.
- User registration and authentication.
- Invalid credentials and token rejection.
- Protected API endpoints.
- Research thread ownership and access isolation.

Build the frontend:

```powershell
cd frontend
npm run build
```

## Current Limitations

- AI-generated research answers require valid Groq API credentials.
- Citation accuracy and refusal rate require a separate answer-level evaluation.
- Retrieval benchmark performance does not establish legal correctness or replace professional legal advice.

## Project Version

**0.1.0** — Legal research, authentication, retrieval evaluation, database migration, and automated testing development.