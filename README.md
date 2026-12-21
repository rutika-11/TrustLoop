# TrustLoop — AI-Powered Financial Fraud Detection & Prevention Platform

TrustLoop is a modular fintech security platform addressing two major threats:

1. **Online Payment Scams** — UPI ID, bank account, transaction pattern, and account-network risk analysis.
2. **Fraudulent Loan Applications** — Lending partner verification, mobile permission auditing, hidden fee/APR analysis, and privacy risk inspection.

> **Transparency Principle:** TrustLoop never treats unverified community reports as confirmed fraud and never claims an account, UPI ID, or lending partner is verified without a reliable source. When external APIs or LLM keys are not configured, the backend operates in an explicitly labeled deterministic fallback / demonstration mode.

---

## Architecture Overview

- **Frontend:** React 18, Vite, JavaScript, Tailwind CSS (Ocean Blue & Champagne theme), React Router, Recharts, Lucide React
- **Backend:** FastAPI, Pydantic v2, SQLAlchemy 2.0, Alembic
- **Database:** Neon PostgreSQL (hosted PostgreSQL with TLS via `sslmode=require`)
- **Security:** Argon2 password hashing (`pwdlib`), JWT access tokens (`PyJWT`), rotating hashed refresh tokens stored in PostgreSQL, RBAC (`user`, `admin`), CORS, strict input validation
- **AI / Intelligence (planned Phase 2–4):** Nine specialized backend agents, deterministic rule engine, Scikit-learn models, NetworkX graph analytics, and optional backend-only Google Gemini API integration with deterministic fallback

```text
TrustLoop/
├── docs/              # Architecture & API documentation
├── backend/           # FastAPI API, SQLAlchemy models, Alembic, future agents/ML/services
└── frontend/          # React + Vite + Tailwind web application
```

---

## Phase 1 Status (Foundation, Database & Auth)

Completed in Phase 1:
- Monorepo folder structure inside the existing `TrustLoop` repository (`main` branch)
- FastAPI application skeleton with modular core, db, models, schemas, and `/api/v1` routers
- Full normalized PostgreSQL schema & initial Alembic migration
- Neon PostgreSQL-ready SQLAlchemy 2.0 engine (`postgresql://` auto-normalized to `postgresql+psycopg://`, SSL-ready, `pool_pre_ping`)
- Secure registration, login, rotating refresh tokens, logout, and authenticated profile endpoints
- Health check endpoints (`/api/v1/health` and `/api/v1/health/db`)
- React + Vite + Tailwind CSS frontend with Ocean Blue & Champagne theme, Auth UI, protected dashboard shell, and live backend health indicator

*(Multi-agent orchestration, Fraud Detection workflow, and Loan App Security module are intentionally scheduled for subsequent phases.)*

---

## Local Setup (Windows PowerShell)

### Prerequisites
- Python **3.12** (`py -3.12`)
- Node.js (uses `npm.cmd` if PowerShell execution policy blocks `npm.ps1`)
- A **Neon PostgreSQL** project connection string

### 1. Backend Setup

```powershell
py -3.12 -m venv backend\.venv
backend\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r backend\requirements.txt
Copy-Item backend\.env.example backend\.env
```

Edit `backend\.env` and set:
- `DATABASE_URL` — your Neon PostgreSQL connection string (e.g., `postgresql://USER:PASSWORD@HOST/DB?sslmode=require`)
- `JWT_SECRET_KEY` — a strong random secret (generate with `python -c "import secrets; print(secrets.token_urlsafe(48))"`)
- `IDENTIFIER_HASH_PEPPER` — a separate random secret for hashing sensitive identifiers
- `GEMINI_API_KEY` *(optional)* — leave blank to run in deterministic fallback mode

Apply migrations once `DATABASE_URL` is configured:

```powershell
Set-Location backend
alembic upgrade head
Set-Location ..
```

Run the backend:

```powershell
Set-Location backend
.\.venv\Scripts\uvicorn.exe app.main:app --reload --host 127.0.0.1 --port 8000
```

Interactive API docs: http://127.0.0.1:8000/docs

### 2. Frontend Setup

```powershell
Set-Location frontend
npm.cmd install
Copy-Item .env.example .env
npm.cmd run dev
```

App URL: http://localhost:5173

### 3. Run Backend Tests

```powershell
Set-Location backend
.\.venv\Scripts\pytest.exe -v
```

Tests run against an isolated in-memory SQLite database strictly inside `pytest` so no live Neon database is required or mutated during unit tests. Production and local app runtime always target PostgreSQL.
