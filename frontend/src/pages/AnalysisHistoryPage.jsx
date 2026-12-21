import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Download, ExternalLink, History, RefreshCw } from 'lucide-react';
import { analysesApi, reportsApi } from '../api/endpoints';
import StatusBadge from '../components/ui/StatusBadge';

export default function AnalysisHistoryPage() {
  const [items, setItems] = useState([]);
  const [moduleFilter, setModuleFilter] = useState('all');
  const [riskFilter, setRiskFilter] = useState('all');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const loadHistory = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const rows = await analysesApi.list({
        module: moduleFilter,
        riskLevel: riskFilter,
        limit: 50,
      });
      setItems(rows);
    } catch (err) {
      setError(err.message || 'Could not load analysis history.');
    } finally {
      setLoading(false);
    }
  }, [moduleFilter, riskFilter]);

  useEffect(() => {
    loadHistory();
  }, [loadHistory]);

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-ocean-900">
            Analysis History
          </h1>
          <p className="mt-1 text-sm text-slate-600">
            Unified history across Financial Fraud Detection and Loan App Security analyses.
          </p>
        </div>
        <button type="button" onClick={loadHistory} disabled={loading} className="btn-secondary">
          <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} />
          Refresh
        </button>
      </div>

      {/* Filters */}
      <div className="card flex flex-wrap items-center gap-4 p-4">
        <div>
          <label className="mb-1 block text-[11px] font-medium uppercase tracking-wider text-slate-500">
            Module
          </label>
          <select
            value={moduleFilter}
            onChange={(e) => setModuleFilter(e.target.value)}
            className="input-field py-1.5 text-xs"
          >
            <option value="all">All Modules</option>
            <option value="financial_fraud">Financial Fraud Detection</option>
            <option value="loan_security">Loan App Security</option>
          </select>
        </div>

        <div>
          <label className="mb-1 block text-[11px] font-medium uppercase tracking-wider text-slate-500">
            Risk Category
          </label>
          <select
            value={riskFilter}
            onChange={(e) => setRiskFilter(e.target.value)}
            className="input-field py-1.5 text-xs"
          >
            <option value="all">All Categories</option>
            <option value="low">Low</option>
            <option value="medium">Medium</option>
            <option value="high">High</option>
            <option value="critical">Critical</option>
          </select>
        </div>
      </div>

      {error && (
        <div className="rounded-lg border border-red-200 bg-risk-high-bg p-3 text-sm text-risk-high">
          {error}
        </div>
      )}

      {items.length === 0 && !loading ? (
        <div className="card flex flex-col items-center justify-center p-10 text-center">
          <History className="mb-3 h-9 w-9 text-ocean-400" />
          <p className="text-sm font-semibold text-ocean-900">No analyses found</p>
          <p className="mt-1 text-xs text-slate-500">
            Run a Financial Fraud or Loan App Security analysis to populate your history.
          </p>
        </div>
      ) : (
        <div className="card overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-200 bg-slatebg text-[11px] uppercase tracking-wider text-slate-500">
              <tr>
                <th className="px-4 py-3">Timestamp</th>
                <th className="px-4 py-3">Module</th>
                <th className="px-4 py-3">Target</th>
                <th className="px-4 py-3">Score</th>
                <th className="px-4 py-3">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {items.map((item) => {
                const targetLabel =
                  item.module === 'loan_security'
                    ? item.input_summary?.app_name || 'Loan App'
                    : item.input_summary?.receiver_masked || 'Transaction';
                const tone =
                  item.risk_level === 'high' || item.risk_level === 'critical'
                    ? 'high'
                    : item.risk_level === 'medium'
                      ? 'medium'
                      : 'low';
                return (
                  <tr key={item.id} className="hover:bg-slatebg">
                    <td className="whitespace-nowrap px-4 py-3 font-mono text-slate-600">
                      {new Date(item.created_at).toLocaleString()}
                    </td>
                    <td className="px-4 py-3">
                      <StatusBadge tone={item.module === 'loan_security' ? 'champagne' : 'neutral'}>
                        {item.module === 'loan_security' ? 'Loan Security' : 'Financial Fraud'}
                      </StatusBadge>
                    </td>
                    <td className="px-4 py-3 font-medium text-ocean-900">{targetLabel}</td>
                    <td className="px-4 py-3">
                      <StatusBadge tone={tone}>
                        {Number(item.overall_score ?? 0).toFixed(1)} ({item.risk_level})
                      </StatusBadge>
                    </td>
                    <td className="px-4 py-3">
                      <div className="flex items-center gap-2">
                        <Link
                          to={`/reports/${item.id}`}
                          className="inline-flex items-center gap-1 font-medium text-ocean-700 hover:underline"
                        >
                          <ExternalLink className="h-3.5 w-3.5" />
                          Report
                        </Link>
                        <button
                          type="button"
                          onClick={() => reportsApi.downloadPdf(item.id)}
                          className="inline-flex items-center gap-1 text-slate-600 hover:text-ocean-900"
                        >
                          <Download className="h-3.5 w-3.5" />
                          PDF
                        </button>
                      </div>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
