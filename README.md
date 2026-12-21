# TrustLoop — AI-Powered Financial Fraud Detection & Prevention Platform

TrustLoop is a full-stack fintech security platform addressing two major financial threats:

1. **Online Payment Scams** — Multi-agent evaluation of UPI IDs, bank accounts, transaction bursts, remarks, scikit-learn anomaly patterns, and NetworkX entity relationship graphs.
2. **Fraudulent Loan Applications** — Multi-agent auditing of lending partner claims, mobile permissions, hidden fees & effective APR math, privacy policies, SSRF-safe website checks, and PDF/TXT loan document parsing.

> **Transparency Principle:** TrustLoop never treats unverified community reports as confirmed fraud, never claims an account or lender is RBI-verified without an authoritative source, and explicitly labels `ml_synthetic_demo`, `demo_reference`, `deterministic_fallback`, and unavailable information.

---

## Architecture & Tech Stack

- **Frontend:** React 18, Vite, JavaScript, Tailwind CSS (Ocean Blue `#0B2545` & Champagne `#D4B483`), React Router (lazy-loaded routes), Recharts, Lucide React
- **Backend:** FastAPI, Pydantic v2, SQLAlchemy 2.0, Alembic, ReportLab (PDF export), Scikit-learn, NetworkX, PyPDF, BeautifulSoup4
- **Database:** Neon PostgreSQL (branch-first workflow: `dev` for development/migrations, `production` kept isolated)
- **Security:** Argon2 password hashing (`pwdlib`), JWT access tokens (`PyJWT`), rotating hashed refresh tokens, strict RBAC (`Depends(require_admin)`), SSRF protection, upload allowlist + magic-byte checks, keyed HMAC-SHA256 identifier hashing

---

## Implemented Modules & Pages

| Page | Route | Capabilities |
|---|---|---|
| Landing Page | `/` | Overview, module summary, transparency policy |
| Auth | `/auth` | Registration & login with Argon2 + JWT |
| Unified Dashboard | `/dashboard` | Real DB KPIs, Recharts risk distribution, recent analyses & notifications, live API/DB/AI status |
| Financial Fraud Detection | `/fraud-detection` | 5-agent transaction/UPI/bank risk pipeline, agent trace, community flagging |
| Loan App Security | `/loan-security` | 5-agent loan audit, permission matrix, effective APR math, PDF/TXT upload, PDF report export |
| Fraud Network | `/fraud-network` | Interactive NetworkX graph distinguishing direct evidence vs inferred shared-attribute edges |
| Risk Reports | `/reports`, `/reports/:id` | Detailed reports with provenance, limitations, and PDF/JSON download |
| Analysis History | `/history` | Unified history filterable by module and risk category |
| Notifications | `/notifications` | User-scoped alerts, severity/unread filters, mark read / mark all read |
| Profile & Settings | `/settings` | Profile name + notification preference toggles |
| Admin Dashboard | `/admin` | RBAC-protected overview, report moderation, entity review, lender registry CRUD, audit logs |

---

## Local Development Setup (Windows PowerShell)

### 1. Backend Setup
```powershell
py -3.12 -m venv backend\.venv
backend\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r backend\requirements.txt
Copy-Item backend\.env.example backend\.env
```

Configure `backend\.env` with your Neon `dev` `DATABASE_URL` and generated secrets:
```powershell
backend\.venv\Scripts\python.exe -c "import secrets; print('JWT_SECRET_KEY=' + secrets.token_urlsafe(48)); print('IDENTIFIER_HASH_PEPPER=' + secrets.token_urlsafe(32))"
```

Apply migrations on the development branch:
```powershell
Set-Location backend
.\.venv\Scripts\alembic.exe upgrade head
Set-Location ..
```

Start the FastAPI server (`http://127.0.0.1:8000/docs`):
```powershell
Set-Location backend
.\.venv\Scripts\uvicorn.exe app.main:app --reload --host 127.0.0.1 --port 8000
```

### 2. Frontend Setup
```powershell
Set-Location frontend
npm.cmd install
Copy-Item .env.example .env
npm.cmd run dev
```
Open `http://localhost:5173`.

### 3. Promote an Admin Account (Operator CLI Only)
Register a normal user via `/auth?mode=register`, then run:
```powershell
Set-Location backend
.\.venv\Scripts\python.exe -m app.db.promote_admin --email your-admin@example.com
```
Type `PROMOTE` when prompted.

### 4. Run Tests & Production Build
```powershell
# Backend tests (isolated in-memory SQLite per test)
Set-Location backend
.\.venv\Scripts\pytest.exe -v

# Frontend production build
Set-Location ..\frontend
npm.cmd run build
```

See [docs/deployment.md](docs/deployment.md) for production deployment checklist and environment variable reference.
