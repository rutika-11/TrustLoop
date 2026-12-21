import { Link } from 'react-router-dom';
import {
  ArrowRight,
  Lock,
  Network,
  ShieldAlert,
  ShieldCheck,
  Smartphone,
} from 'lucide-react';
import BrandLogo from '../components/ui/BrandLogo';
import StatusBadge from '../components/ui/StatusBadge';
import { useAuth } from '../context/AuthContext';

export default function LandingPage() {
  const { isAuthenticated } = useAuth();

  return (
    <div className="min-h-screen bg-slatebg text-slate-900">
      {/* Header */}
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-4 sm:px-6">
          <BrandLogo />
          <div className="flex items-center gap-3">
            {isAuthenticated ? (
              <Link to="/dashboard" className="btn-primary">
                Open Dashboard
                <ArrowRight className="h-4 w-4" />
              </Link>
            ) : (
              <>
                <Link
                  to="/auth?mode=login"
                  className="rounded-lg px-3 py-2 text-sm font-medium text-ocean-900 hover:bg-ocean-50"
                >
                  Sign in
                </Link>
                <Link to="/auth?mode=register" className="btn-primary">
                  Create Account
                </Link>
              </>
            )}
          </div>
        </div>
      </header>

      {/* Hero */}
      <section className="border-b border-slate-200 bg-ocean-900 text-white">
        <div className="mx-auto max-w-6xl px-4 py-16 sm:px-6 lg:py-20">
          <StatusBadge
            tone="champagne"
            className="mb-6 border-champagne-400/40 bg-ocean-800 text-champagne-200"
          >
            Evidence-Driven Financial Security
          </StatusBadge>
          <h1 className="max-w-3xl text-3xl font-semibold tracking-tight sm:text-5xl sm:leading-[1.12]">
            Detect online payment scams and predatory loan apps before money leaves your account.
          </h1>
          <p className="mt-5 max-w-2xl text-base leading-relaxed text-slate-300">
            TrustLoop combines rule-based risk analysis, machine-learning anomaly models, account
            relationship graphs, and specialized backend AI agents—with clear provenance labels on
            every finding.
          </p>
          <div className="mt-8 flex flex-wrap items-center gap-3">
            <Link
              to={isAuthenticated ? '/dashboard' : '/auth?mode=register'}
              className="inline-flex items-center gap-2 rounded-lg bg-champagne-400 px-5 py-2.5 text-sm font-semibold text-ocean-950 transition-colors hover:bg-champagne-300"
            >
              {isAuthenticated ? 'Go to Workspace' : 'Get Started'}
              <ArrowRight className="h-4 w-4" />
            </Link>
            <Link
              to="/auth?mode=login"
              className="inline-flex items-center gap-2 rounded-lg border border-ocean-600 px-5 py-2.5 text-sm font-medium text-white transition-colors hover:bg-ocean-800"
            >
              Sign in to Existing Account
            </Link>
          </div>
        </div>
      </section>

      {/* Core Modules */}
      <section className="mx-auto max-w-6xl px-4 py-14 sm:px-6">
        <div className="mb-8">
          <h2 className="text-xl font-semibold text-ocean-900">Integrated Protection Architecture</h2>
          <p className="mt-1 text-sm text-slate-600">
            Built in disciplined phases with shared intelligence and zero fabricated verification
            claims.
          </p>
        </div>

        <div className="grid gap-5 md:grid-cols-3">
          <div className="card p-6">
            <div className="mb-4 flex h-10 w-10 items-center justify-center rounded-lg bg-ocean-50 text-ocean-900">
              <ShieldAlert className="h-5 w-5" />
            </div>
            <h3 className="text-base font-semibold text-ocean-900">Financial Fraud Detection</h3>
            <p className="mt-2 text-sm leading-relaxed text-slate-600">
              Inspect UPI IDs, bank account metadata, transaction bursts, and suspicious payment
              patterns with explainable evidence and recommendations.
            </p>
            <StatusBadge tone="neutral" className="mt-4">
              Scheduled: Phase 2
            </StatusBadge>
          </div>

          <div className="card p-6">
            <div className="mb-4 flex h-10 w-10 items-center justify-center rounded-lg bg-ocean-50 text-ocean-900">
              <Smartphone className="h-5 w-5" />
            </div>
            <h3 className="text-base font-semibold text-ocean-900">Loan App Security Analysis</h3>
            <p className="mt-2 text-sm leading-relaxed text-slate-600">
              Audit lending partner claims, excessive Android permissions, hidden processing fees,
              effective APR math, and privacy policy risks.
            </p>
            <StatusBadge tone="neutral" className="mt-4">
              Scheduled: Phase 3
            </StatusBadge>
          </div>

          <div className="card p-6">
            <div className="mb-4 flex h-10 w-10 items-center justify-center rounded-lg bg-champagne-100 text-ocean-900">
              <Network className="h-5 w-5" />
            </div>
            <h3 className="text-base font-semibold text-ocean-900">Shared Fraud Intelligence</h3>
            <p className="mt-2 text-sm leading-relaxed text-slate-600">
              NetworkX relationship graphs link reported entities across both modules while keeping
              unverified user reports separated from corroborated findings.
            </p>
            <StatusBadge tone="champagne" className="mt-4">
              Schema Ready (Phase 1)
            </StatusBadge>
          </div>
        </div>
      </section>

      {/* Transparency Strip */}
      <section className="border-t border-slate-200 bg-white">
        <div className="mx-auto flex max-w-6xl flex-col gap-4 px-4 py-8 sm:flex-row sm:items-center sm:justify-between sm:px-6">
          <div className="flex items-start gap-3">
            <Lock className="mt-0.5 h-5 w-5 shrink-0 text-ocean-700" />
            <div>
              <p className="text-sm font-medium text-ocean-900">
                Security &amp; Provenance by Design
              </p>
              <p className="text-xs text-slate-600">
                Argon2 password hashing, rotating JWT sessions, Neon PostgreSQL storage, and
                backend-only Gemini API integration with deterministic fallback.
              </p>
            </div>
          </div>
          <div className="flex items-center gap-2 text-xs text-slate-500">
            <ShieldCheck className="h-4 w-4 text-risk-low" />
            Phase 1 Foundation Active
          </div>
        </div>
      </section>
    </div>
  );
}
