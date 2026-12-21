import { useCallback, useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { ArrowLeft, Download, FileText, Info } from 'lucide-react';
import { reportsApi } from '../api/endpoints';
import AgentTracePanel from '../components/agents/AgentTracePanel';
import RiskScoreCard from '../components/ui/RiskScoreCard';
import StatusBadge from '../components/ui/StatusBadge';

export default function RiskReportsPage() {
  const { id } = useParams();
  const [reports, setReports] = useState([]);
  const [detail, setDetail] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const loadData = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      if (id) {
        const data = await reportsApi.getDetail(id);
        setDetail(data);
      } else {
        const rows = await reportsApi.list({ limit: 50 });
        setReports(rows);
        setDetail(null);
      }
    } catch (err) {
      setError(err.message || 'Could not load risk reports.');
    } finally {
      setLoading(false);
    }
  }, [id]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  if (id && detail) {
    const missing = detail.risk_report?.provenance_summary?.missing_information || [];
    return (
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <Link
            to="/reports"
            className="inline-flex items-center gap-1.5 text-xs font-medium text-ocean-700 hover:underline"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            All Risk Reports
          </Link>
          <button
            type="button"
            onClick={() => reportsApi.downloadPdf(detail.id)}
            className="btn-primary px-3.5 py-2 text-xs"
          >
            <Download className="h-3.5 w-3.5" />
            Download PDF Report
          </button>
        </div>

        <RiskScoreCard analysis={detail} />

        {missing.length > 0 && (
          <div className="rounded-lg border border-champagne-300 bg-champagne-50 p-4 text-xs text-ocean-900">
            <p className="flex items-center gap-1.5 font-semibold">
              <Info className="h-4 w-4 text-champagne-600" />
              Unavailable / Missing Information
            </p>
            <ul className="mt-1.5 list-disc space-y-0.5 pl-5 text-slate-700">
              {missing.map((m, i) => (
                <li key={i}>{m}</li>
              ))}
            </ul>
          </div>
        )}

        <div className="grid gap-4 md:grid-cols-2">
          <div className="card p-5">
            <h3 className="mb-3 text-sm font-semibold text-ocean-900">Recommendations</h3>
            <ul className="space-y-2 text-xs">
              {(detail.risk_report?.recommendations || []).map((r, i) => (
                <li key={i} className="rounded-lg border border-slate-200 bg-slatebg p-3">
                  <p className="font-semibold text-ocean-900">{r.title}</p>
                  <p className="mt-1 text-slate-600">{r.detail}</p>
                </li>
              ))}
            </ul>
          </div>
          <div className="card p-5">
            <h3 className="mb-3 text-sm font-semibold text-ocean-900">Limitations</h3>
            <ul className="list-disc space-y-1.5 pl-4 text-xs text-slate-600">
              {(detail.risk_report?.limitations || []).map((l, i) => (
                <li key={i}>{l}</li>
              ))}
            </ul>
          </div>
        </div>

        <AgentTracePanel agentRuns={detail.agent_runs || []} />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-ocean-900">
          Risk Analysis Reports
        </h1>
        <p className="mt-1 text-sm text-slate-600">
          Complete evidence-backed risk reports with PDF export.
        </p>
      </div>

      {error && (
        <div className="rounded-lg border border-red-200 bg-risk-high-bg p-3 text-sm text-risk-high">
          {error}
        </div>
      )}

      {!loading && reports.length === 0 ? (
        <div className="card flex flex-col items-center justify-center p-10 text-center">
          <FileText className="mb-3 h-9 w-9 text-ocean-400" />
          <p className="text-sm font-semibold text-ocean-900">No risk reports generated yet</p>
          <p className="mt-1 text-xs text-slate-500">
            Run a Financial Fraud or Loan App Security analysis to generate your first report.
          </p>
        </div>
      ) : (
        <div className="grid gap-4 md:grid-cols-2">
          {reports.map((rep) => {
            const tone =
              rep.risk_level === 'high' || rep.risk_level === 'critical'
                ? 'high'
                : rep.risk_level === 'medium'
                  ? 'medium'
                  : 'low';
            return (
              <div key={rep.report_id} className="card flex flex-col justify-between p-5">
                <div>
                  <div className="flex items-center justify-between gap-2">
                    <StatusBadge tone={rep.module === 'loan_security' ? 'champagne' : 'neutral'}>
                      {rep.module === 'loan_security' ? 'Loan Security' : 'Financial Fraud'}
                    </StatusBadge>
                    <StatusBadge tone={tone}>
                      {Number(rep.overall_score ?? 0).toFixed(1)} ({rep.risk_level})
                    </StatusBadge>
                  </div>
                  <h2 className="mt-3 text-sm font-semibold text-ocean-900">{rep.title}</h2>
                  <p className="mt-1 font-mono text-[11px] text-slate-500">
                    {new Date(rep.created_at).toLocaleString()} • status: {rep.verification_status}
                  </p>
                </div>

                <div className="mt-4 flex items-center justify-between border-t border-slate-100 pt-3">
                  <Link
                    to={`/reports/${rep.analysis_id}`}
                    className="text-xs font-medium text-ocean-700 hover:underline"
                  >
                    Open Full Report →
                  </Link>
                  <button
                    type="button"
                    onClick={() => reportsApi.downloadPdf(rep.analysis_id)}
                    className="inline-flex items-center gap-1 text-xs font-medium text-slate-600 hover:text-ocean-900"
                  >
                    <Download className="h-3.5 w-3.5" />
                    PDF
                  </button>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
