import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  AlertCircle,
  AlertTriangle,
  CheckCircle2,
  Flag,
  Network,
  ShieldAlert,
  Sparkles,
} from 'lucide-react';
import { fraudApi, intelligenceApi } from '../api/endpoints';
import AgentTracePanel from '../components/agents/AgentTracePanel';
import RiskScoreCard from '../components/ui/RiskScoreCard';
import StatusBadge from '../components/ui/StatusBadge';

function getDefaultLocalDateTime() {
  const now = new Date();
  const offsetMs = now.getTimezoneOffset() * 60_000;
  return new Date(now.getTime() - offsetMs).toISOString().slice(0, 16);
}

const INITIAL_FORM = {
  amount: '',
  currency: 'INR',
  channel: 'upi',
  transaction_time: getDefaultLocalDateTime(),
  frequency_24h: '1',
  sender_identifier: '',
  sender_type: 'upi_id',
  receiver_identifier: '',
  receiver_type: 'upi_id',
  ifsc_code: '',
  receiver_name: '',
  description: '',
  supporting_notes: '',
};

export default function FraudDetectionPage() {
  const [form, setForm] = useState(INITIAL_FORM);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');
  const [result, setResult] = useState(null);
  const [history, setHistory] = useState([]);
  const [reportNotice, setReportNotice] = useState('');
  const [reporting, setReporting] = useState(false);

  const loadHistory = useCallback(async () => {
    try {
      const rows = await fraudApi.getHistory(8);
      setHistory(rows);
    } catch {
      // Non-fatal if history fails initially
    }
  }, []);

  useEffect(() => {
    loadHistory();
  }, [loadHistory]);

  const updateField = (key, value) => {
    setForm((prev) => ({ ...prev, [key]: value }));
  };

  const loadSyntheticSample = () => {
    setError('');
    setForm({
      amount: '48000',
      currency: 'INR',
      channel: 'upi',
      transaction_time: '2026-12-21T02:15',
      frequency_24h: '6',
      sender_identifier: 'aarav.mehta@okhdfcbank',
      sender_type: 'upi_id',
      receiver_identifier: 'rbi.kycrefund992104@fastpay',
      receiver_type: 'upi_id',
      ifsc_code: '',
      receiver_name: 'RBI Refund Desk',
      description: 'Urgent KYC verification refund fee',
      supporting_notes: 'Synthetic demo input: caller asked to approve collect request.',
    });
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    setError('');
    setReportNotice('');

    const amountNum = Number(form.amount);
    if (!Number.isFinite(amountNum) || amountNum <= 0) {
      setError('Enter a valid transaction amount greater than 0.');
      return;
    }

    setSubmitting(true);
    try {
      const payload = {
        amount: amountNum,
        currency: form.currency,
        channel: form.channel,
        transaction_time: new Date(form.transaction_time).toISOString(),
        frequency_24h: Math.max(1, Number(form.frequency_24h) || 1),
        sender_identifier: form.sender_identifier.trim(),
        sender_type: form.sender_type,
        receiver_identifier: form.receiver_identifier.trim(),
        receiver_type: form.receiver_type,
        ifsc_code: form.ifsc_code.trim() || null,
        receiver_name: form.receiver_name.trim() || null,
        description: form.description.trim() || null,
        supporting_notes: form.supporting_notes.trim() || null,
      };
      const data = await fraudApi.analyze(payload);
      setResult(data);
      loadHistory();
    } catch (err) {
      setError(err.message || 'Analysis failed. Verify your inputs and try again.');
    } finally {
      setSubmitting(false);
    }
  };

  const handleLoadPastAnalysis = async (id) => {
    setError('');
    try {
      const data = await fraudApi.getAnalysis(id);
      setResult(data);
    } catch (err) {
      setError(err.message || 'Could not load analysis details.');
    }
  };

  const handleReportSuspicious = async () => {
    if (!form.receiver_identifier.trim()) {
      setReportNotice('Receiver identifier is required in the form to submit a community report.');
      return;
    }
    setReporting(true);
    setReportNotice('');
    try {
      const created = await intelligenceApi.submitReport({
        identifier: form.receiver_identifier.trim(),
        entity_type: form.receiver_type,
        category: 'upi_scam',
        description:
          form.description.trim() ||
          'User flagged counterparty during transaction fraud evaluation.',
        evidence_summary: form.supporting_notes.trim() || null,
      });
      setReportNotice(
        `Submitted report (${created.id.slice(0, 8)}) with status "${created.moderation_status}". Unverified reports are never treated as confirmed fraud.`
      );
    } catch (err) {
      setReportNotice(err.message || 'Could not submit community report.');
    } finally {
      setReporting(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-ocean-900">
            Financial Fraud Detection
          </h1>
          <p className="mt-1 text-sm text-slate-600">
            Multi-agent evaluation of UPI IDs, bank accounts, transaction patterns, and entity
            networks.
          </p>
        </div>
        <button type="button" onClick={loadSyntheticSample} className="btn-secondary">
          <Sparkles className="h-4 w-4 text-champagne-600" />
          Load Synthetic Demo Input
        </button>
      </div>

      <div className="grid gap-6 lg:grid-cols-12">
        {/* Left: Input Form */}
        <form onSubmit={handleSubmit} className="card space-y-4 p-6 lg:col-span-5">
          <div className="flex items-center justify-between border-b border-slate-100 pb-3">
            <h2 className="flex items-center gap-2 text-base font-semibold text-ocean-900">
              <ShieldAlert className="h-4 w-4 text-ocean-700" />
              Transaction Details
            </h2>
            <StatusBadge tone="champagne">5-Agent Pipeline</StatusBadge>
          </div>

          {error && (
            <div className="flex items-start gap-2 rounded-lg border border-red-200 bg-risk-high-bg p-3 text-xs text-risk-high">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
              <span>{error}</span>
            </div>
          )}

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">Amount *</label>
              <input
                type="number"
                step="0.01"
                min="1"
                required
                value={form.amount}
                onChange={(e) => updateField('amount', e.target.value)}
                className="input-field font-mono"
                placeholder="25000"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">Currency</label>
              <select
                value={form.currency}
                onChange={(e) => updateField('currency', e.target.value)}
                className="input-field"
              >
                <option value="INR">INR</option>
                <option value="USD">USD</option>
                <option value="EUR">EUR</option>
                <option value="GBP">GBP</option>
              </select>
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">Payment Channel</label>
              <select
                value={form.channel}
                onChange={(e) => updateField('channel', e.target.value)}
                className="input-field"
              >
                <option value="upi">UPI</option>
                <option value="imps">IMPS</option>
                <option value="neft">NEFT</option>
                <option value="rtgs">RTGS</option>
                <option value="card">Card</option>
                <option value="bank_transfer">Bank Transfer</option>
              </select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">
                24h Transfer Count
              </label>
              <input
                type="number"
                min="1"
                max="200"
                value={form.frequency_24h}
                onChange={(e) => updateField('frequency_24h', e.target.value)}
                className="input-field font-mono"
              />
            </div>
          </div>

          <div>
            <label className="mb-1 block text-xs font-medium text-slate-700">
              Transaction Date &amp; Time *
            </label>
            <input
              type="datetime-local"
              required
              value={form.transaction_time}
              onChange={(e) => updateField('transaction_time', e.target.value)}
              className="input-field font-mono"
            />
          </div>

          <div className="grid grid-cols-3 gap-2">
            <div className="col-span-1">
              <label className="mb-1 block text-xs font-medium text-slate-700">Sender Type</label>
              <select
                value={form.sender_type}
                onChange={(e) => updateField('sender_type', e.target.value)}
                className="input-field"
              >
                <option value="upi_id">UPI ID</option>
                <option value="bank_account">Account</option>
                <option value="phone">Phone</option>
              </select>
            </div>
            <div className="col-span-2">
              <label className="mb-1 block text-xs font-medium text-slate-700">
                Sender Identifier *
              </label>
              <input
                type="text"
                required
                value={form.sender_identifier}
                onChange={(e) => updateField('sender_identifier', e.target.value)}
                className="input-field font-mono"
                placeholder="sender@okaxis"
              />
            </div>
          </div>

          <div className="grid grid-cols-3 gap-2">
            <div className="col-span-1">
              <label className="mb-1 block text-xs font-medium text-slate-700">Receiver Type</label>
              <select
                value={form.receiver_type}
                onChange={(e) => updateField('receiver_type', e.target.value)}
                className="input-field"
              >
                <option value="upi_id">UPI ID</option>
                <option value="bank_account">Account</option>
                <option value="phone">Phone</option>
                <option value="merchant">Merchant</option>
              </select>
            </div>
            <div className="col-span-2">
              <label className="mb-1 block text-xs font-medium text-slate-700">
                Receiver Identifier *
              </label>
              <input
                type="text"
                required
                value={form.receiver_identifier}
                onChange={(e) => updateField('receiver_identifier', e.target.value)}
                className="input-field font-mono"
                placeholder="receiver@psp or account no."
              />
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">
                Receiver Name (Optional)
              </label>
              <input
                type="text"
                value={form.receiver_name}
                onChange={(e) => updateField('receiver_name', e.target.value)}
                className="input-field"
                placeholder="Claimed payee name"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">
                IFSC Code (Optional)
              </label>
              <input
                type="text"
                value={form.ifsc_code}
                onChange={(e) => updateField('ifsc_code', e.target.value)}
                className="input-field font-mono uppercase"
                placeholder="HDFC0001234"
              />
            </div>
          </div>

          <div>
            <label className="mb-1 block text-xs font-medium text-slate-700">
              Payment Remarks / Description
            </label>
            <input
              type="text"
              value={form.description}
              onChange={(e) => updateField('description', e.target.value)}
              className="input-field"
              placeholder="e.g. KYC update, refund request, invoice payment"
            />
          </div>

          <div>
            <label className="mb-1 block text-xs font-medium text-slate-700">
              Supporting Context (Optional)
            </label>
            <textarea
              rows={2}
              value={form.supporting_notes}
              onChange={(e) => updateField('supporting_notes', e.target.value)}
              className="input-field"
              placeholder="Caller claims, urgency framing, collect request details..."
            />
          </div>

          <button type="submit" disabled={submitting} className="btn-primary w-full">
            {submitting ? 'Running 5-Agent Analysis...' : 'Run Fraud Risk Analysis'}
          </button>
        </form>

        {/* Right: Results */}
        <div className="space-y-6 lg:col-span-7">
          {!result ? (
            <div className="card flex min-h-[340px] flex-col items-center justify-center p-8 text-center">
              <ShieldAlert className="mb-3 h-10 w-10 text-ocean-400" />
              <h2 className="text-base font-semibold text-ocean-900">
                Submit a transaction to begin multi-agent inspection
              </h2>
              <p className="mt-1 max-w-md text-xs leading-relaxed text-slate-500">
                CentralOrchestratorAgent will dispatch TransactionAnalysisAgent,
                AccountIntelligenceAgent, and FraudNetworkAgent, then synthesize explainable
                evidence via RiskAssessmentAgent.
              </p>
            </div>
          ) : (
            <>
              <RiskScoreCard analysis={result} />

              {/* Recommendations & Limitations */}
              <div className="grid gap-4 md:grid-cols-2">
                <div className="card p-5">
                  <h3 className="mb-3 flex items-center gap-2 text-sm font-semibold text-ocean-900">
                    <CheckCircle2 className="h-4 w-4 text-risk-low" />
                    Preventive Recommendations
                  </h3>
                  <ul className="space-y-2.5 text-xs">
                    {(result.risk_report?.recommendations || []).map((rec, i) => (
                      <li key={i} className="rounded-lg border border-slate-200 bg-slatebg p-3">
                        <p className="font-semibold text-ocean-900">{rec.title}</p>
                        <p className="mt-1 text-slate-600">{rec.detail}</p>
                      </li>
                    ))}
                  </ul>
                </div>

                <div className="card p-5">
                  <h3 className="mb-3 flex items-center gap-2 text-sm font-semibold text-ocean-900">
                    <AlertTriangle className="h-4 w-4 text-risk-medium" />
                    Limitations &amp; Provenance
                  </h3>
                  <ul className="list-disc space-y-1.5 pl-4 text-xs text-slate-600">
                    {(result.risk_report?.limitations || []).map((lim, i) => (
                      <li key={i}>{lim}</li>
                    ))}
                  </ul>

                  <div className="mt-4 flex flex-wrap gap-2 border-t border-slate-100 pt-3">
                    <Link to="/fraud-network" className="btn-secondary px-3 py-1.5 text-xs">
                      <Network className="h-3.5 w-3.5" />
                      Inspect in Network Graph
                    </Link>
                    {form.receiver_identifier.trim() && (
                      <button
                        type="button"
                        onClick={handleReportSuspicious}
                        disabled={reporting}
                        className="btn-secondary px-3 py-1.5 text-xs"
                      >
                        <Flag className="h-3.5 w-3.5" />
                        {reporting ? 'Submitting...' : 'Flag Entity (Unverified)'}
                      </button>
                    )}
                  </div>
                  {reportNotice && (
                    <p className="mt-2 text-[11px] text-ocean-800">{reportNotice}</p>
                  )}
                </div>
              </div>

              <AgentTracePanel agentRuns={result.agent_runs || []} />
            </>
          )}

          {/* Recent History */}
          {history.length > 0 && (
            <div className="card p-5">
              <h3 className="mb-3 text-sm font-semibold text-ocean-900">
                Recent Financial Fraud Analyses
              </h3>
              <div className="divide-y divide-slate-100">
                {history.map((item) => (
                  <button
                    key={item.id}
                    type="button"
                    onClick={() => handleLoadPastAnalysis(item.id)}
                    className="flex w-full items-center justify-between gap-3 py-2.5 text-left text-xs transition-colors hover:bg-slatebg"
                  >
                    <div className="min-w-0">
                      <p className="truncate font-mono font-medium text-ocean-900">
                        {item.input_summary?.receiver_masked || 'Counterparty'}
                      </p>
                      <p className="text-slate-500">
                        {item.input_summary?.currency}{' '}
                        {Number(item.input_summary?.amount || 0).toLocaleString()} •{' '}
                        {String(item.input_summary?.channel || '').toUpperCase()}
                      </p>
                    </div>
                    <div className="flex items-center gap-2">
                      <StatusBadge
                        tone={
                          item.risk_level === 'high' || item.risk_level === 'critical'
                            ? 'high'
                            : item.risk_level === 'medium'
                              ? 'medium'
                              : 'low'
                        }
                      >
                        {Number(item.overall_score ?? 0).toFixed(1)} ({item.risk_level})
                      </StatusBadge>
                    </div>
                  </button>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
