# TrustLoop Deployment Readiness Guide

> **Note:** Local verification was performed against Neon `dev` (`br-falling-night-bio11px9`) and local Vite/Uvicorn servers. Do **not** deploy or migrate `production` without reviewing environment variables and secrets.

## 1. Environment Variables (Placeholders Only)

### Backend (`backend/.env` or Host Secrets)
| Variable | Required | Description |
|---|---|---|
| `APP_ENV` | Yes | Set to `production` in production (enforces strong `JWT_SECRET_KEY` and `IDENTIFIER_HASH_PEPPER`) |
| `DATABASE_URL` | Yes | Neon PostgreSQL connection string (`postgresql://USER:PASSWORD@HOST/neondb?sslmode=require`) |
| `JWT_SECRET_KEY` | Yes | Random 48+ byte secret (`secrets.token_urlsafe(48)`) |
| `IDENTIFIER_HASH_PEPPER` | Yes | Separate 32+ byte secret for HMAC-SHA256 identifier hashing |
| `CORS_ORIGINS` | Yes | Comma-separated frontend origin(s), e.g. `https://trustloop.example.com` |
| `GEMINI_API_KEY` | Optional | Backend-only Google Gemini API key (omit for `deterministic_fallback` mode) |
| `GEMINI_MODEL` | Optional | Defaults to `gemini-2.0-flash` |
| `DEMO_MODE` | Optional | Set `false` when connected to live external registries |

### Frontend (`frontend/.env` or Host Build Env)
| Variable | Required | Description |
|---|---|---|
| `VITE_API_BASE_URL` | Yes | Public backend API base URL, e.g. `https://api.trustloop.example.com/api/v1` |

## 2. Database Migration (Production Cutover)
1. Switch Neon CLI or set `DATABASE_URL` to your `production` branch.
2. Run migrations from `backend/`:
   ```bash
   alembic upgrade head
   ```
3. Verify `GET /api/v1/health/db` returns `{"status": "connected"}`.

## 3. Recommended Hosting Topology
- **Backend (FastAPI):** Render / Railway / Fly.io running:
  ```bash
  uvicorn app.main:app --host 0.0.0.0 --port $PORT
  ```
- **Frontend (React + Vite):** Vercel / Netlify building `frontend/` with `npm run build` (`dist/` output) and SPA fallback rewrite to `/index.html`.
- **Database:** Neon PostgreSQL with TLS (`sslmode=require`) and `pool_pre_ping=True`.
