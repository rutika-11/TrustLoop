import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  CheckCircle2,
  Cpu,
  Database,
  RefreshCw,
  Server,
  ShieldAlert,
  Smartphone,
  AlertTriangle,
} from 'lucide-react';
import { authApi, healthApi } from '../api/endpoints';
import { useAuth } from '../context/AuthContext';
import StatusBadge from '../components/ui/StatusBadge';

export default function DashboardPage() {
  const { user } = useAuth();
  const [serviceHealth, setServiceHealth] = useState(null);
  const [dbHealth, setDbHealth] = useState(null);
  const [summary, setSummary] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const fetchStatus = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const [apiStatus, databaseStatus, dashSummary] = await Promise.all([
        healthApi.getServiceHealth(),
        healthApi.getDatabaseHealth(),
        authApi.getDashboard().catch(() => null),
      ]);
      setServiceHealth(apiStatus);
      setDbHealth(databaseStatus);
      setSummary(dashSummary);
    } catch (err) {
      setError(err.message || 'Could not load live backend health status.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchStatus();
  }, [fetchStatus]);

  const dbConnected = dbHealth?.status === 'connected';

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-ocean-900">
            Welcome, {user?.full_name}
          </h1>
          <p className="mt-1 text-sm text-slate-600">
            Live infrastructure readiness for your TrustLoop workspace. No simulated fraud metrics
            are shown here.
          </p>
        </div>
        <button type="button" onClick={fetchStatus} disabled={loading} className="btn-secondary">
          <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} />
          Refresh status
        </button>
      </div>

      {error && (
        <div className="flex items-start gap-2.5 rounded-lg border border-red-200 bg-risk-high-bg p-4 text-sm text-risk-high">
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {/* Live Infrastructure Cards */}
      <div className="grid gap-4 md:grid-cols-3">
        <div className="card p-5">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium uppercase tracking-wider text-slate-500">
              API Service
            </span>
            <Server className="h-4 w-4 text-ocean-700" />
          </div>
          <div className="mt-3 flex items-center gap-2">
            <StatusBadge tone={serviceHealth?.status === 'ok' ? 'low' : 'medium'}>
              {loading ? 'Checking...' : serviceHealth?.status === 'ok' ? 'Online' : 'Unavailable'}
            </StatusBadge>
            {serviceHealth?.version && (
              <span className="font-mono text-xs text-slate-500">v{serviceHealth.version}</span>
            )}
          </div>
          <p className="mt-2 text-xs text-slate-600">
            Environment: <span className="font-medium">{serviceHealth?.environment || '—'}</span>
          </p>
        </div>

        <div className="card p-5">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium uppercase tracking-wider text-slate-500">
              Neon PostgreSQL
            </span>
            <Database className="h-4 w-4 text-ocean-700" />
          </div>
          <div className="mt-3">
            <StatusBadge tone={dbConnected ? 'low' : 'medium'}>
              {loading ? 'Checking...' : dbConnected ? 'Connected' : dbHealth?.status || 'Unknown'}
            </StatusBadge>
          </div>
          <p className="mt-2 text-xs text-slate-600">
            {dbHealth?.message || 'Waiting for live database probe.'}
          </p>
        </div>

        <div className="card p-5">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium uppercase tracking-wider text-slate-500">
              AI Execution Mode
            </span>
            <Cpu className="h-4 w-4 text-ocean-700" />
          </div>
          <div className="mt-3">
            <StatusBadge tone={serviceHealth?.ai_mode === 'gemini_api' ? 'low' : 'champagne'}>
              {loading
                ? 'Checking...'
                : serviceHealth?.ai_mode === 'gemini_api'
                  ? 'Gemini API Active'
                  : 'Deterministic Fallback'}
            </StatusBadge>
          </div>
          <p className="mt-2 text-xs text-slate-600">
            {serviceHealth?.ai_mode === 'gemini_api'
              ? 'Backend Gemini integration configured.'
              : 'Set GEMINI_API_KEY in backend/.env to enable LLM synthesis.'}
          </p>
        </div>
      </div>

      {/* Phase Roadmap & Module Entry */}
      <div className="grid gap-4 lg:grid-cols-2">
        <div className="card p-6">
          <div className="flex items-start justify-between gap-3">
            <div className="flex items-center gap-3">
              <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-ocean-50 text-ocean-900">
                <ShieldAlert className="h-5 w-5" />
              </div>
              <div>
                <h2 className="text-base font-semibold text-ocean-900">
                  Financial Fraud Detection
                </h2>
                <p className="text-xs text-slate-500">UPI ID, Bank Account &amp; Transaction Agents</p>
              </div>
            </div>
            <StatusBadge tone="low">Active (Phase 2)</StatusBadge>
          </div>
          <p className="mt-3 text-sm text-slate-600">
            5-agent pipeline (Orchestrator, Transaction ML + Rules, Account Intelligence, NetworkX
            Graph, and Risk Assessment) is live.
            {summary && (
              <span className="mt-1 block font-mono text-xs text-ocean-800">
                Your analyses: {summary.total_analyses} • High/Critical: {summary.high_risk_count}
              </span>
            )}
          </p>
          <Link
            to="/fraud-detection"
            className="mt-4 inline-block text-xs font-medium text-ocean-700 hover:text-ocean-900 hover:underline"
          >
            Launch Fraud Detection →
          </Link>
        </div>

        <div className="card p-6">
          <div className="flex items-start justify-between gap-3">
            <div className="flex items-center gap-3">
              <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-champagne-100 text-ocean-900">
                <Smartphone className="h-5 w-5" />
              </div>
              <div>
                <h2 className="text-base font-semibold text-ocean-900">
                  Loan App Security Analysis
                </h2>
                <p className="text-xs text-slate-500">
                  Lender, Permissions, APR &amp; Privacy Agents
                </p>
              </div>
            </div>
            <StatusBadge tone="low">Active (Phase 3)</StatusBadge>
          </div>
          <p className="mt-3 text-sm text-slate-600">
            Lender verification, permission auditing, effective APR math, PDF/TXT document parsing,
            and privacy policy analysis are live.
          </p>
          <Link
            to="/loan-security"
            className="mt-4 inline-block text-xs font-medium text-ocean-700 hover:text-ocean-900 hover:underline"
          >
            Launch Loan App Security →
          </Link>
        </div>
      </div>

      {/* Phase 1 Checklist */}
      <div className="card p-6">
        <h2 className="text-sm font-semibold text-ocean-900">Phase 1 Foundation Verification</h2>
        <ul className="mt-3 grid gap-2 text-sm text-slate-700 sm:grid-cols-2">
          {[
            'Monorepo structure configured in main branch',
            'Argon2 password hashing & JWT auth flow',
            'Rotating revocable refresh tokens',
            'SQLAlchemy 2.0 + Alembic PostgreSQL schema',
            'CORS & typed frontend API client',
            'Ocean Blue & Champagne responsive shell',
          ].map((item) => (
            <li key={item} className="flex items-center gap-2">
              <CheckCircle2 className="h-4 w-4 shrink-0 text-risk-low" />
              <span>{item}</span>
            </li>
          ))}
        </ul>
      </div>
    </div>
  );
}
