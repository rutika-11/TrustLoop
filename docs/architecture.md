# TrustLoop Architecture Reference

## Approved Technical Decisions

- **Database:** Neon PostgreSQL (hosted PostgreSQL, TLS required with `sslmode=require`). SQLAlchemy normalizes `postgresql://` and `postgres://` URLs to `postgresql+psycopg://` automatically.
- **AI Provider:** Google Gemini API integrated strictly on the backend. When `GEMINI_API_KEY` is blank, the system explicitly reports `ai_mode: "deterministic_fallback"`.
- **Frontend:** React 18, Vite, JavaScript, Tailwind CSS (Ocean Blue & Champagne palette), React Router, Recharts, Lucide React.
- **Backend:** FastAPI, Pydantic v2, SQLAlchemy 2.0, Alembic, Argon2 (`pwdlib`), JWT (`PyJWT`) + rotating hashed refresh tokens.
- **Shared Fraud Intelligence:** Unverified community reports are stored with `moderation_status="unverified"` and provenance items. They are never treated as confirmed fraud automatically.

## Planned Phase Roadmap

1. **Phase 1 (Complete):** Project foundation, PostgreSQL schema, Alembic migration, Argon2 + JWT auth, health checks, React shell, Ocean Blue & Champagne design system.
2. **Phase 2:** Multi-agent core (`BaseAgent`, `CentralOrchestratorAgent`, `RiskAssessmentAgent`) + Financial Fraud Detection module (Transaction, Account Intelligence, and Fraud Network agents + Scikit-learn + NetworkX).
3. **Phase 3:** Loan App Security Analysis module (Lending Partner Verification, Permission Analysis, Financial Terms/APR math, Privacy Analysis + Gemini adapter + PDF/TXT upload + SSRF-safe URL fetch) + interactive Fraud Network UI + Risk Reports + History.
4. **Phase 4:** Notifications, Admin Moderation Dashboard, audit log viewer, end-to-end tests, demo seed dataset clearly labeled as synthetic/reference.
