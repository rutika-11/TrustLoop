import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import {
  AlertTriangle,
  Bell,
  Cpu,
  Database,
  ExternalLink,
  RefreshCw,
  Server,
  ShieldAlert,
  Smartphone,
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
        authApi.getDashboard(),
      ]);
      setServiceHealth(apiStatus);
      setDbHealth(databaseStatus);
      setSummary(dashSummary);
    } catch (err) {
      setError(err.message || 'Could not load dashboard metrics.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchStatus();
  }, [fetchStatus]);

  const dbConnected = dbHealth?.status === 'connected';
  const riskDist = summary?.risk_distribution || { low: 0, medium: 0, high: 0, critical: 0 };
  const chartData = [
    { name: 'Low', count: riskDist.low, color: '#047857' },
    { name: 'Medium', count: riskDist.medium, color: '#B45309' },
    { name: 'High', count: riskDist.high, color: '#B91C1C' },
    { name: 'Critical', count: riskDist.critical, color: '#7F1D1D' },
  ];
  const hasAnyAnalyses = (summary?.total_analyses ?? 0) > 0;

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-ocean-900">
            Welcome, {user?.full_name}
          </h1>
          <p className="mt-1 text-sm text-slate-600">
            Unified financial fraud &amp; loan app security overview powered by live PostgreSQL
            records.
          </p>
        </div>
        <button type="button" onClick={fetchStatus} disabled={loading} className="btn-secondary">
          <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} />
          Refresh
        </button>
      </div>

      {error && (
        <div className="flex items-start gap-2.5 rounded-lg border border-red-200 bg-risk-high-bg p-4 text-sm text-risk-high">
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {/* 4 Unified KPI Cards */}
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <div className="card p-5">
          <p className="text-xs font-medium uppercase tracking-wider text-slate-500">
            Total Analyses
          </p>
          <p className="mt-2 font-mono text-3xl font-semibold text-ocean-900">
            {loading ? '—' : summary?.total_analyses ?? 0}
          </p>
        </div>
        <div className="card p-5">
          <p className="text-xs font-medium uppercase tracking-wider text-slate-500">
            Financial Fraud
          </p>
          <p className="mt-2 font-mono text-3xl font-semibold text-ocean-900">
            {loading ? '—' : summary?.financial_fraud_analyses ?? 0}
          </p>
        </div>
        <div className="card p-5">
          <p className="text-xs font-medium uppercase tracking-wider text-slate-500">
            Loan Security
          </p>
          <p className="mt-2 font-mono text-3xl font-semibold text-ocean-900">
            {loading ? '—' : summary?.loan_security_analyses ?? 0}
          </p>
        </div>
        <div className="card p-5">
          <p className="text-xs font-medium uppercase tracking-wider text-slate-500">
            High &amp; Critical Alerts
          </p>
          <p className="mt-2 font-mono text-3xl font-semibold text-risk-high">
            {loading ? '—' : summary?.high_risk_count ?? 0}
          </p>
        </div>
      </div>

      {/* Risk Chart + Recent Notifications */}
      <div className="grid gap-6 lg:grid-cols-12">
        <div className="card p-6 lg:col-span-7">
          <div className="mb-4 flex items-center justify-between">
            <h2 className="text-sm font-semibold text-ocean-900">Risk Category Distribution</h2>
            <StatusBadge tone="champagne">Real DB Counts</StatusBadge>
          </div>
          {!hasAnyAnalyses ? (
            <div className="flex h-52 items-center justify-center rounded-lg border border-dashed border-slate-200 bg-slatebg p-6 text-center text-xs text-slate-500">
              No analyses recorded yet. Run a Financial Fraud or Loan Security check to view your
              risk distribution.
            </div>
          ) : (
            <div className="h-52 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={chartData} margin={{ top: 8, right: 12, left: -16, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" vertical={false} />
                  <XAxis dataKey="name" tick={{ fontSize: 12, fill: '#475569' }} />
                  <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: '#64748B' }} />
                  <Tooltip />
                  <Bar dataKey="count" radius={[4, 4, 0, 0]} maxBarSize={52}>
                    {chartData.map((entry) => (
                      <Cell key={entry.name} fill={entry.color} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>

        <div className="card p-6 lg:col-span-5">
          <div className="mb-4 flex items-center justify-between">
            <h2 className="flex items-center gap-2 text-sm font-semibold text-ocean-900">
              <Bell className="h-4 w-4 text-ocean-700" />
              Recent Notifications
            </h2>
            <Link to="/notifications" className="text-xs font-medium text-ocean-700 hover:underline">
              View all ({summary?.unread_notifications ?? 0} unread)
            </Link>
          </div>

          {!summary?.recent_notifications?.length ? (
            <p className="text-xs text-slate-500">No notifications recorded yet.</p>
          ) : (
            <ul className="space-y-2.5">
              {summary.recent_notifications.map((n) => (
                <li
                  key={n.id}
                  className="rounded-lg border border-slate-200 bg-slatebg p-3 text-xs"
                >
                  <div className="flex items-center justify-between gap-2">
                    <StatusBadge
                      tone={
                        n.severity === 'critical' || n.severity === 'high'
                          ? 'high'
                          : n.severity === 'warning' || n.severity === 'medium'
                            ? 'medium'
                            : 'champagne'
                      }
                    >
                      {n.severity}
                    </StatusBadge>
                    <span className="font-mono text-[10px] text-slate-500">
                      {new Date(n.created_at).toLocaleDateString()}
                    </span>
                  </div>
                  <p className="mt-1.5 font-medium text-ocean-900">{n.title}</p>
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>

      {/* Module Quick Launch */}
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
                <p className="text-xs text-slate-500">UPI ID, Bank Account &amp; NetworkX Agents</p>
              </div>
            </div>
            <Link to="/fraud-detection" className="btn-primary px-3.5 py-2 text-xs">
              Launch
            </Link>
          </div>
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
            <Link to="/loan-security" className="btn-primary px-3.5 py-2 text-xs">
              Launch
            </Link>
          </div>
        </div>
      </div>

      {/* Recent Analyses Table */}
      <div className="card p-6">
        <div className="mb-3 flex items-center justify-between">
          <h2 className="text-sm font-semibold text-ocean-900">Recent Analyses</h2>
          <Link to="/history" className="text-xs font-medium text-ocean-700 hover:underline">
            Full History →
          </Link>
        </div>

        {!summary?.recent_analyses?.length ? (
          <p className="text-xs text-slate-500">No analyses yet.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-200 text-[11px] uppercase text-slate-500">
                <tr>
                  <th className="py-2 pr-4">Date</th>
                  <th className="py-2 pr-4">Module</th>
                  <th className="py-2 pr-4">Target</th>
                  <th className="py-2 pr-4">Risk</th>
                  <th className="py-2">Report</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {summary.recent_analyses.map((a) => (
                  <tr key={a.id}>
                    <td className="py-2.5 pr-4 font-mono text-slate-500">
                      {new Date(a.created_at).toLocaleString()}
                    </td>
                    <td className="py-2.5 pr-4">
                      {a.module === 'loan_security' ? 'Loan Security' : 'Financial Fraud'}
                    </td>
                    <td className="py-2.5 pr-4 font-mono text-ocean-900">
                      {a.input_summary?.app_name || a.input_summary?.receiver_masked || '—'}
                    </td>
                    <td className="py-2.5 pr-4">
                      <StatusBadge
                        tone={
                          a.risk_level === 'high' || a.risk_level === 'critical'
                            ? 'high'
                            : a.risk_level === 'medium'
                              ? 'medium'
                              : 'low'
                        }
                      >
                        {Number(a.overall_score ?? 0).toFixed(1)} ({a.risk_level})
                      </StatusBadge>
                    </td>
                    <td className="py-2.5">
                      <Link
                        to={`/reports/${a.id}`}
                        className="inline-flex items-center gap-1 font-medium text-ocean-700 hover:underline"
                      >
                        <ExternalLink className="h-3 w-3" />
                        Open
                      </Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Live Infrastructure Status Strip */}
      <div className="grid gap-4 md:grid-cols-3">
        <div className="card flex items-center justify-between p-4">
          <div className="flex items-center gap-2.5">
            <Server className="h-4 w-4 text-ocean-700" />
            <span className="text-xs font-medium text-slate-700">API Service</span>
          </div>
          <StatusBadge tone={serviceHealth?.status === 'ok' ? 'low' : 'medium'}>
            {serviceHealth?.status === 'ok' ? `Online v${serviceHealth.version}` : 'Checking'}
          </StatusBadge>
        </div>

        <div className="card flex items-center justify-between p-4">
          <div className="flex items-center gap-2.5">
            <Database className="h-4 w-4 text-ocean-700" />
            <span className="text-xs font-medium text-slate-700">Neon PostgreSQL</span>
          </div>
          <StatusBadge tone={dbConnected ? 'low' : 'medium'}>
            {dbConnected ? 'Connected' : dbHealth?.status || 'Checking'}
          </StatusBadge>
        </div>

        <div className="card flex items-center justify-between p-4">
          <div className="flex items-center gap-2.5">
            <Cpu className="h-4 w-4 text-ocean-700" />
            <span className="text-xs font-medium text-slate-700">AI Mode</span>
          </div>
          <StatusBadge tone={serviceHealth?.ai_mode === 'gemini_api' ? 'low' : 'champagne'}>
            {serviceHealth?.ai_mode === 'gemini_api' ? 'Gemini API' : 'Deterministic Fallback'}
          </StatusBadge>
        </div>
      </div>
    </div>
  );
}
