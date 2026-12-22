# Changelog

All notable changes to the Cehpoint Legal Research Assistant are documented here.

## [0.1.0] - 2026-12-22

### Added
- Legal PDF ingestion and preprocessing.
- Legal section and rule parsing for Indian IT and DPDP legislation.
- Hybrid semantic and keyword-based legal retrieval.
- Groq-powered AI legal research responses.
- Source citation handling and citation validation.
- User registration and login.
- Password hashing and JWT bearer authentication.
- Protected API endpoints and authenticated user profile retrieval.
- User-specific research threads and ownership isolation.
- Research notes and pinned references.
- SQLite database initialization and incremental schema migration.
- Retrieval evaluation dashboard.
- Curated 40-question legal retrieval benchmark.
- Backend automated test suite.
- PowerShell installation script for environment setup, corpus processing, indexing, and frontend build.

### Evaluation
- Retrieval Hit@5: 1.0000.
- Mean Reciprocal Rank: 0.9133.
- Expected source recall: 1.0000.
- Retrieval hits: 40/40.
- Previously verified backend tests: 43 passed.
- Previously verified frontend production build completed successfully.

### Documentation
- Installation and environment configuration instructions.
- Application startup instructions.
- Authentication endpoint documentation.
- Retrieval benchmark instructions and results.
- Troubleshooting and uninstallation instructions.

### Notes
- AI-generated answers require a valid Groq API key and supported model.
- Retrieval benchmark results do not independently establish legal correctness.
- This release is a development release.