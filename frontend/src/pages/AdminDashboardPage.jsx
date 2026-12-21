import { useCallback, useEffect, useState } from 'react';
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
  AlertCircle,
  Building2,
  CheckCircle2,
  FileSearch,
  Landmark,
  Plus,
  RefreshCw,
  ShieldAlert,
  Trash2,
  UserCheck,
} from 'lucide-react';
import { adminApi } from '../api/endpoints';
import StatusBadge from '../components/ui/StatusBadge';

const TABS = [
  { id: 'overview', label: 'Overview', icon: UserCheck },
  { id: 'reports', label: 'Report Moderation', icon: ShieldAlert },
  { id: 'entities', label: 'Suspicious Entities', icon: FileSearch },
  { id: 'lenders', label: 'Lender Registry', icon: Landmark },
  { id: 'analyses', label: 'Recent Analyses', icon: Building2 },
  { id: 'audit', label: 'Audit Logs', icon: CheckCircle2 },
];

const EMPTY_LENDER = {
  legal_name: '',
  registration_id: '',
  category: 'nbfc',
  official_domains: '',
  source_type: 'demo_reference',
  source_note: '',
};

export default function AdminDashboardPage() {
  const [activeTab, setActiveTab] = useState('overview');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');

  const [overview, setOverview] = useState(null);
  const [reports, setReports] = useState([]);
  const [reportFilter, setReportFilter] = useState('all');
  const [entities, setEntities] = useState([]);
  const [entityFilter, setEntityFilter] = useState('all');
  const [lenders, setLenders] = useState([]);
  const [lenderForm, setLenderForm] = useState(EMPTY_LENDER);
  const [analyses, setAnalyses] = useState([]);
  const [analysisModule, setAnalysisModule] = useState('all');
  const [auditLogs, setAuditLogs] = useState([]);
  const [auditActionFilter, setAuditActionFilter] = useState('');

  const loadTabData = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      if (activeTab === 'overview') {
        setOverview(await adminApi.getOverview());
      } else if (activeTab === 'reports') {
        setReports(await adminApi.listReports({ moderationStatus: reportFilter }));
      } else if (activeTab === 'entities') {
        setEntities(await adminApi.listEntities({ verificationStatus: entityFilter }));
      } else if (activeTab === 'lenders') {
        setLenders(await adminApi.listLenders());
      } else if (activeTab === 'analyses') {
        setAnalyses(await adminApi.listAnalyses({ module: analysisModule }));
      } else if (activeTab === 'audit') {
        setAuditLogs(await adminApi.listAuditLogs({ action: auditActionFilter }));
      }
    } catch (err) {
      setError(err.message || 'Failed to load administrative data.');
    } finally {
      setLoading(false);
    }
  }, [activeTab, reportFilter, entityFilter, analysisModule, auditActionFilter]);

  useEffect(() => {
    loadTabData();
  }, [loadTabData]);

  const handleModerate = async (reportId, nextStatus) => {
    if (
      nextStatus === 'corroborated' &&
      !window.confirm('Confirm marking this community report as corroborated?')
    ) {
      return;
    }
    setNotice('');
    setError('');
    try {
      await adminApi.moderateReport(reportId, { moderation_status: nextStatus });
      setNotice(`Report updated to '${nextStatus}'.`);
      loadTabData();
    } catch (err) {
      setError(err.message || 'Moderation action failed.');
    }
  };

  const handleEntityStatus = async (entityId, nextStatus) => {
    setNotice('');
    setError('');
    try {
      await adminApi.updateEntityStatus(entityId, { verification_status: nextStatus });
      setNotice(`Entity status updated to '${nextStatus}'.`);
      loadTabData();
    } catch (err) {
      setError(err.message || 'Could not update entity status.');
    }
  };

  const handleCreateLender = async (event) => {
    event.preventDefault();
    setNotice('');
    setError('');
    try {
      const domains = lenderForm.official_domains
        .split(',')
        .map((d) => d.trim())
        .filter(Boolean);
      await adminApi.createLender({
        legal_name: lenderForm.legal_name.trim(),
        registration_id: lenderForm.registration_id.trim() || null,
        category: lenderForm.category,
        official_domains: domains,
        source_type: lenderForm.source_type,
        source_note: lenderForm.source_note.trim(),
      });
      setLenderForm(EMPTY_LENDER);
      setNotice('Lender registry entry added.');
      loadTabData();
    } catch (err) {
      setError(err.message || 'Could not create lender entry.');
    }
  };

  const handleDeleteLender = async (id, name) => {
    if (!window.confirm(`Delete or archive lender '${name}'?`)) return;
    setNotice('');
    setError('');
    try {
      const res = await adminApi.deleteLender(id);
      setNotice(res.message);
      loadTabData();
    } catch (err) {
      setError(err.message || 'Could not remove lender.');
    }
  };

  const riskChartData = overview
    ? [
        { level: 'Low', count: overview.risk_distribution?.low ?? 0, color: '#047857' },
        { level: 'Medium', count: overview.risk_distribution?.medium ?? 0, color: '#B45309' },
        { level: 'High', count: overview.risk_distribution?.high ?? 0, color: '#B91C1C' },
        { level: 'Critical', count: overview.risk_distribution?.critical ?? 0, color: '#7F1D1D' },
      ]
    : [];

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-ocean-900">
            Admin Moderation Dashboard
          </h1>
          <p className="mt-1 text-sm text-slate-600">
            Role-protected governance for community reports, entity reviews, lender references,
            and audit logs.
          </p>
        </div>
        <button type="button" onClick={loadTabData} disabled={loading} className="btn-secondary">
          <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} />
          Refresh
        </button>
      </div>

      {/* Tabs */}
      <div className="flex flex-wrap gap-2 border-b border-slate-200 pb-3">
        {TABS.map(({ id, label, icon: Icon }) => (
          <button
            key={id}
            type="button"
            onClick={() => setActiveTab(id)}
            className={`inline-flex items-center gap-2 rounded-lg px-3.5 py-2 text-xs font-medium transition-colors ${
              activeTab === id
                ? 'bg-ocean-900 text-white'
                : 'border border-slate-200 bg-white text-slate-700 hover:bg-ocean-50'
            }`}
          >
            <Icon className="h-3.5 w-3.5" />
            {label}
          </button>
        ))}
      </div>

      {error && (
        <div className="flex items-center gap-2 rounded-lg border border-red-200 bg-risk-high-bg p-3 text-xs text-risk-high">
          <AlertCircle className="h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}
      {notice && (
        <div className="flex items-center gap-2 rounded-lg border border-emerald-200 bg-risk-low-bg p-3 text-xs text-risk-low">
          <CheckCircle2 className="h-4 w-4 shrink-0" />
          <span>{notice}</span>
        </div>
      )}

      {/* 1. Overview */}
      {activeTab === 'overview' && overview && (
        <div className="space-y-6">
          <div className="grid grid-cols-2 gap-4 md:grid-cols-4">
            {[
              { label: 'Total Users', value: overview.total_users },
              { label: 'Total Analyses', value: overview.total_analyses },
              { label: 'Pending Reports', value: overview.pending_community_reports },
              { label: 'Flagged Entities', value: overview.flagged_financial_entities },
            ].map((kpi) => (
              <div key={kpi.label} className="card p-4">
                <p className="text-[11px] font-medium uppercase tracking-wider text-slate-500">
                  {kpi.label}
                </p>
                <p className="mt-1 font-mono text-2xl font-semibold text-ocean-900">{kpi.value}</p>
              </div>
            ))}
          </div>

          <div className="grid gap-6 lg:grid-cols-2">
            <div className="card p-5">
              <h2 className="mb-3 text-sm font-semibold text-ocean-900">
                Platform Risk Distribution
              </h2>
              <div className="h-52 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={riskChartData}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" vertical={false} />
                    <XAxis dataKey="level" tick={{ fontSize: 12, fill: '#475569' }} />
                    <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: '#64748B' }} />
                    <Tooltip />
                    <Bar dataKey="count" radius={[4, 4, 0, 0]} maxBarSize={48}>
                      {riskChartData.map((entry) => (
                        <Cell key={entry.level} fill={entry.color} />
                      ))}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="card p-5">
              <h2 className="mb-3 text-sm font-semibold text-ocean-900">
                Recent Moderation &amp; Admin Activity
              </h2>
              {overview.recent_moderation_activity?.length === 0 ? (
                <p className="text-xs text-slate-500">No administrative actions recorded yet.</p>
              ) : (
                <ul className="divide-y divide-slate-100 text-xs">
                  {overview.recent_moderation_activity.map((act) => (
                    <li key={act.id} className="flex items-center justify-between py-2">
                      <div>
                        <p className="font-mono font-medium text-ocean-900">{act.action}</p>
                        <p className="text-slate-500">{act.resource_type}</p>
                      </div>
                      <span className="font-mono text-[11px] text-slate-500">
                        {new Date(act.created_at).toLocaleString()}
                      </span>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </div>
        </div>
      )}

      {/* 2. Community Report Moderation */}
      {activeTab === 'reports' && (
        <div className="space-y-4">
          <div className="card flex items-center gap-3 p-3">
            <label className="text-xs font-medium text-slate-600">Filter status:</label>
            <select
              value={reportFilter}
              onChange={(e) => setReportFilter(e.target.value)}
              className="input-field w-44 py-1.5 text-xs"
            >
              <option value="all">All Reports</option>
              <option value="unverified">Unverified</option>
              <option value="under_review">Under Review</option>
              <option value="corroborated">Corroborated</option>
              <option value="dismissed">Dismissed</option>
            </select>
          </div>

          {reports.length === 0 ? (
            <div className="card p-8 text-center text-xs text-slate-500">
              No community reports match this filter.
            </div>
          ) : (
            <div className="space-y-3">
              {reports.map((rep) => (
                <div key={rep.id} className="card space-y-3 p-5 text-xs">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex flex-wrap items-center gap-2">
                      <StatusBadge tone="champagne">{rep.category}</StatusBadge>
                      <StatusBadge
                        tone={
                          rep.moderation_status === 'corroborated'
                            ? 'high'
                            : rep.moderation_status === 'under_review'
                              ? 'medium'
                              : 'neutral'
                        }
                      >
                        {rep.moderation_status}
                      </StatusBadge>
                      {rep.entity_masked && (
                        <span className="font-mono font-semibold text-ocean-900">
                          {rep.entity_masked}
                        </span>
                      )}
                    </div>
                    <span className="font-mono text-[11px] text-slate-500">
                      {new Date(rep.created_at).toLocaleString()}
                    </span>
                  </div>

                  <p className="text-slate-700">{rep.description}</p>

                  {rep.evidence_items?.length > 0 && (
                    <div className="rounded border border-slate-200 bg-slatebg p-2.5">
                      <p className="font-semibold text-ocean-900">Submitted Evidence</p>
                      {rep.evidence_items.map((ev, idx) => (
                        <p key={idx} className="mt-1 text-slate-600">
                          • {ev.summary} <span className="text-slate-400">({ev.source_label})</span>
                        </p>
                      ))}
                    </div>
                  )}

                  {(rep.moderation_status === 'unverified' ||
                    rep.moderation_status === 'under_review') && (
                    <div className="flex flex-wrap gap-2 pt-1">
                      {rep.moderation_status === 'unverified' && (
                        <button
                          type="button"
                          onClick={() => handleModerate(rep.id, 'under_review')}
                          className="btn-secondary px-3 py-1.5 text-xs"
                        >
                          Move Under Review
                        </button>
                      )}
                      <button
                        type="button"
                        onClick={() => handleModerate(rep.id, 'corroborated')}
                        className="btn-primary px-3 py-1.5 text-xs"
                      >
                        Corroborate Report
                      </button>
                      <button
                        type="button"
                        onClick={() => handleModerate(rep.id, 'dismissed')}
                        className="btn-secondary px-3 py-1.5 text-xs"
                      >
                        Dismiss
                      </button>
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* 3. Suspicious Entities */}
      {activeTab === 'entities' && (
        <div className="space-y-4">
          <div className="card flex items-center gap-3 p-3">
            <label className="text-xs font-medium text-slate-600">Verification Status:</label>
            <select
              value={entityFilter}
              onChange={(e) => setEntityFilter(e.target.value)}
              className="input-field w-44 py-1.5 text-xs"
            >
              <option value="all">All Entities</option>
              <option value="unverified">Unverified</option>
              <option value="under_review">Under Review</option>
              <option value="corroborated">Corroborated</option>
              <option value="dismissed">Dismissed</option>
            </select>
          </div>

          <div className="card overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-200 bg-slatebg text-[11px] uppercase text-slate-500">
                <tr>
                  <th className="px-4 py-3">Masked Identifier</th>
                  <th className="px-4 py-3">Type</th>
                  <th className="px-4 py-3">Flags</th>
                  <th className="px-4 py-3">Reports (Unv / Corr)</th>
                  <th className="px-4 py-3">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {entities.map((ent) => (
                  <tr key={ent.id}>
                    <td className="px-4 py-3 font-mono font-medium text-ocean-900">
                      {ent.display_masked}
                    </td>
                    <td className="px-4 py-3">{ent.entity_type}</td>
                    <td className="px-4 py-3 font-mono">{ent.risk_flag_count}</td>
                    <td className="px-4 py-3 font-mono">
                      {ent.unverified_report_count} / {ent.corroborated_report_count}
                    </td>
                    <td className="px-4 py-3">
                      <select
                        value={ent.verification_status}
                        onChange={(e) => handleEntityStatus(ent.id, e.target.value)}
                        className="input-field w-36 py-1 text-xs"
                      >
                        <option value="unverified">unverified</option>
                        <option value="under_review">under_review</option>
                        <option value="corroborated">corroborated</option>
                        <option value="dismissed">dismissed</option>
                      </select>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* 4. Lender Registry */}
      {activeTab === 'lenders' && (
        <div className="grid gap-6 lg:grid-cols-12">
          <form onSubmit={handleCreateLender} className="card space-y-3 p-5 lg:col-span-5">
            <h2 className="flex items-center gap-2 text-sm font-semibold text-ocean-900">
              <Plus className="h-4 w-4" />
              Add Lender Reference Entry
            </h2>
            <input
              type="text"
              required
              placeholder="Legal Entity Name"
              value={lenderForm.legal_name}
              onChange={(e) => setLenderForm((p) => ({ ...p, legal_name: e.target.value }))}
              className="input-field"
            />
            <div className="grid grid-cols-2 gap-2">
              <input
                type="text"
                placeholder="Registration ID (optional)"
                value={lenderForm.registration_id}
                onChange={(e) => setLenderForm((p) => ({ ...p, registration_id: e.target.value }))}
                className="input-field font-mono"
              />
              <select
                value={lenderForm.category}
                onChange={(e) => setLenderForm((p) => ({ ...p, category: e.target.value }))}
                className="input-field"
              >
                <option value="nbfc">NBFC</option>
                <option value="scheduled_bank">Scheduled Bank</option>
                <option value="cooperative_bank">Cooperative Bank</option>
                <option value="fintech_partner">Fintech Partner</option>
              </select>
            </div>
            <input
              type="text"
              placeholder="Official domains (comma-separated, e.g. bajajfinserv.in)"
              value={lenderForm.official_domains}
              onChange={(e) => setLenderForm((p) => ({ ...p, official_domains: e.target.value }))}
              className="input-field font-mono"
            />
            <select
              value={lenderForm.source_type}
              onChange={(e) => setLenderForm((p) => ({ ...p, source_type: e.target.value }))}
              className="input-field"
            >
              <option value="demo_reference">demo_reference (Local Demo Catalog)</option>
              <option value="external_verified">external_verified (Authoritative Source Cited)</option>
            </select>
            <textarea
              rows={2}
              required
              placeholder="Source note / provenance documentation..."
              value={lenderForm.source_note}
              onChange={(e) => setLenderForm((p) => ({ ...p, source_note: e.target.value }))}
              className="input-field"
            />
            <button type="submit" className="btn-primary w-full text-xs">
              Save Lender Entry
            </button>
          </form>

          <div className="card overflow-x-auto lg:col-span-7">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-200 bg-slatebg text-[11px] uppercase text-slate-500">
                <tr>
                  <th className="px-4 py-3">Legal Name</th>
                  <th className="px-4 py-3">Domains</th>
                  <th className="px-4 py-3">Provenance</th>
                  <th className="px-4 py-3">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {lenders.length === 0 ? (
                  <tr>
                    <td colSpan={4} className="px-4 py-6 text-center text-slate-500">
                      No custom lender entries stored yet.
                    </td>
                  </tr>
                ) : (
                  lenders.map((l) => (
                    <tr key={l.id}>
                      <td className="px-4 py-3">
                        <p className="font-semibold text-ocean-900">{l.legal_name}</p>
                        <p className="font-mono text-[11px] text-slate-500">
                          {l.registration_id || 'No Reg ID'} • {l.category}
                        </p>
                      </td>
                      <td className="px-4 py-3 font-mono text-[11px]">
                        {(l.official_domains || []).join(', ') || '—'}
                      </td>
                      <td className="px-4 py-3">
                        <StatusBadge tone="champagne">{l.source_type}</StatusBadge>
                      </td>
                      <td className="px-4 py-3">
                        <button
                          type="button"
                          onClick={() => handleDeleteLender(l.id, l.legal_name)}
                          className="inline-flex items-center gap-1 text-risk-high hover:underline"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                          Remove
                        </button>
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* 5. Recent Analyses */}
      {activeTab === 'analyses' && (
        <div className="space-y-4">
          <div className="card flex items-center gap-3 p-3">
            <label className="text-xs font-medium text-slate-600">Module:</label>
            <select
              value={analysisModule}
              onChange={(e) => setAnalysisModule(e.target.value)}
              className="input-field w-48 py-1.5 text-xs"
            >
              <option value="all">All Modules</option>
              <option value="financial_fraud">Financial Fraud</option>
              <option value="loan_security">Loan Security</option>
            </select>
          </div>

          <div className="card overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-200 bg-slatebg text-[11px] uppercase text-slate-500">
                <tr>
                  <th className="px-4 py-3">Timestamp</th>
                  <th className="px-4 py-3">Module</th>
                  <th className="px-4 py-3">Masked Target</th>
                  <th className="px-4 py-3">Score</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {analyses.map((a) => (
                  <tr key={a.id}>
                    <td className="px-4 py-3 font-mono text-slate-500">
                      {new Date(a.created_at).toLocaleString()}
                    </td>
                    <td className="px-4 py-3">{a.module}</td>
                    <td className="px-4 py-3 font-mono">
                      {a.input_summary?.app_name || a.input_summary?.receiver_masked || '—'}
                    </td>
                    <td className="px-4 py-3">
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
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* 6. Audit Logs */}
      {activeTab === 'audit' && (
        <div className="space-y-4">
          <div className="card flex items-center gap-3 p-3">
            <label className="text-xs font-medium text-slate-600">Action Filter:</label>
            <input
              type="text"
              placeholder="e.g. admin. or fraud."
              value={auditActionFilter}
              onChange={(e) => setAuditActionFilter(e.target.value)}
              className="input-field w-56 py-1.5 text-xs font-mono"
            />
          </div>

          <div className="card overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-200 bg-slatebg text-[11px] uppercase text-slate-500">
                <tr>
                  <th className="px-4 py-3">Timestamp</th>
                  <th className="px-4 py-3">Action</th>
                  <th className="px-4 py-3">Resource</th>
                  <th className="px-4 py-3">Details (Masked)</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {auditLogs.map((log) => (
                  <tr key={log.id}>
                    <td className="whitespace-nowrap px-4 py-3 font-mono text-slate-500">
                      {new Date(log.created_at).toLocaleString()}
                    </td>
                    <td className="px-4 py-3 font-mono font-medium text-ocean-900">
                      {log.action}
                    </td>
                    <td className="px-4 py-3">{log.resource_type}</td>
                    <td className="px-4 py-3 font-mono text-[11px] text-slate-600">
                      {JSON.stringify(log.details)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
