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
import StatusBadge from './StatusBadge';

const RISK_META = {
  low: { tone: 'low', label: 'Low Risk', barColor: '#047857' },
  medium: { tone: 'medium', label: 'Medium Risk', barColor: '#B45309' },
  high: { tone: 'high', label: 'High Risk', barColor: '#B91C1C' },
  critical: { tone: 'high', label: 'Critical Risk', barColor: '#991B1B' },
};

const AGENT_SHORT_LABELS = {
  TransactionAnalysisAgent: 'Transaction',
  AccountIntelligenceAgent: 'Account Intel',
  FraudNetworkAgent: 'Network Graph',
  LendingPartnerVerificationAgent: 'Lender',
  PermissionAnalysisAgent: 'Permissions',
  FinancialTermsAgent: 'Financial Terms',
  PrivacyAnalysisAgent: 'Privacy',
};

export default function RiskScoreCard({ analysis }) {
  const score = Number(analysis?.overall_score ?? 0);
  const level = analysis?.risk_level || 'low';
  const meta = RISK_META[level] || RISK_META.low;
  const confidencePct = Math.round(Number(analysis?.confidence ?? 0) * 100);
  const breakdown = analysis?.risk_report?.score_breakdown || {};
  const provenance = analysis?.risk_report?.provenance_summary || {};

  const chartData = Object.entries(breakdown).map(([agentName, info]) => ({
    name: AGENT_SHORT_LABELS[agentName] || agentName,
    score: Number(info?.score ?? 0),
    weightPct: Math.round(Number(info?.weight ?? 0) * 100),
  }));

  return (
    <div className="card p-6">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
        <div>
          <p className="text-xs font-medium uppercase tracking-wider text-slate-500">
            Consolidated Risk Assessment
          </p>
          <div className="mt-2 flex items-baseline gap-3">
            <span className="font-mono text-4xl font-semibold text-ocean-900">
              {score.toFixed(1)}
            </span>
            <span className="text-sm text-slate-500">/ 100</span>
            <StatusBadge tone={meta.tone}>{meta.label}</StatusBadge>
          </div>
        </div>

        <div className="flex flex-wrap gap-2">
          <StatusBadge tone="champagne">Confidence: {confidencePct}%</StatusBadge>
          <StatusBadge tone="neutral">
            Status: {provenance.verification_status || 'unverified'}
          </StatusBadge>
          <StatusBadge tone={analysis?.ai_mode === 'gemini_api' ? 'low' : 'neutral'}>
            AI: {analysis?.ai_mode === 'gemini_api' ? 'Gemini API' : 'Deterministic Fallback'}
          </StatusBadge>
        </div>
      </div>

      {/* Progress Bar */}
      <div className="mt-4 h-2.5 w-full overflow-hidden rounded-full bg-surface">
        <div
          className="h-full rounded-full transition-all duration-500"
          style={{ width: `${Math.min(Math.max(score, 2), 100)}%`, backgroundColor: meta.barColor }}
        />
      </div>

      {/* Executive Summary */}
      {analysis?.risk_report?.executive_summary && (
        <p className="mt-4 rounded-lg border border-slate-200 bg-slatebg p-3.5 text-sm leading-relaxed text-slate-700">
          {analysis.risk_report.executive_summary}
        </p>
      )}

      {/* Specialist Contribution Chart */}
      {chartData.length > 0 && (
        <div className="mt-5">
          <p className="mb-2 text-xs font-medium text-slate-600">
            Specialist Agent Risk Contributions (0–100 scale)
          </p>
          <div className="h-44 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chartData} margin={{ top: 8, right: 12, left: -16, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" vertical={false} />
                <XAxis dataKey="name" tick={{ fontSize: 12, fill: '#475569' }} />
                <YAxis domain={[0, 100]} tick={{ fontSize: 11, fill: '#64748B' }} />
                <Tooltip
                  formatter={(val, _name, props) => [
                    `${Number(val).toFixed(1)} / 100 (weight ${props.payload.weightPct}%)`,
                    'Contribution',
                  ]}
                  contentStyle={{
                    borderRadius: '8px',
                    borderColor: '#CBD5E1',
                    fontSize: '12px',
                  }}
                />
                <Bar dataKey="score" radius={[4, 4, 0, 0]} maxBarSize={54}>
                  {chartData.map((entry, idx) => (
                    <Cell
                      key={entry.name}
                      fill={
                        entry.score >= 60
                          ? '#B91C1C'
                          : entry.score >= 30
                            ? '#B45309'
                            : idx % 2 === 0
                              ? '#0B2545'
                              : '#134074'
                      }
                    />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      )}
    </div>
  );
}
