import { useState } from 'react';
import {
  AlertCircle,
  AlertTriangle,
  CheckCircle2,
  Download,
  FileUp,
  Info,
  ShieldCheck,
  Smartphone,
  Sparkles,
} from 'lucide-react';
import { loansApi, reportsApi } from '../api/endpoints';
import AgentTracePanel from '../components/agents/AgentTracePanel';
import RiskScoreCard from '../components/ui/RiskScoreCard';
import StatusBadge from '../components/ui/StatusBadge';

const PERMISSION_OPTIONS = [
  { id: 'READ_CONTACTS', label: 'Read Contacts', group: 'high_risk' },
  { id: 'READ_CALL_LOG', label: 'Read Call Log', group: 'high_risk' },
  { id: 'READ_SMS', label: 'Read SMS', group: 'high_risk' },
  { id: 'READ_MEDIA_IMAGES', label: 'Read Photos / Gallery', group: 'high_risk' },
  { id: 'RECORD_AUDIO', label: 'Record Audio', group: 'high_risk' },
  { id: 'SYSTEM_ALERT_WINDOW', label: 'Display Over Other Apps', group: 'high_risk' },
  { id: 'QUERY_ALL_PACKAGES', label: 'View Installed Apps', group: 'high_risk' },
  { id: 'ACCESS_FINE_LOCATION', label: 'Precise Location', group: 'context' },
  { id: 'CAMERA', label: 'Camera (e-KYC)', group: 'standard' },
  { id: 'USE_BIOMETRIC', label: 'Biometric Unlock', group: 'standard' },
];

const INITIAL_FORM = {
  app_name: '',
  claimed_lender: '',
  registration_id: '',
  website_url: '',
  permissions: [],
  principal_amount: '',
  stated_interest_rate: '',
  processing_fee_pct: '',
  tenure_days: '',
  terms_text: '',
  privacy_policy_text: '',
};

export default function LoanSecurityPage() {
  const [form, setForm] = useState(INITIAL_FORM);
  const [docFile, setDocFile] = useState(null);
  const [submitting, setSubmitting] = useState(false);
  const [downloading, setDownloading] = useState(false);
  const [error, setError] = useState('');
  const [result, setResult] = useState(null);

  const togglePermission = (permId) => {
    setForm((prev) => ({
      ...prev,
      permissions: prev.permissions.includes(permId)
        ? prev.permissions.filter((p) => p !== permId)
        : [...prev.permissions, permId],
    }));
  };

  const loadSyntheticSample = () => {
    setError('');
    setDocFile(null);
    setForm({
      app_name: 'QuickCash Instant Loan',
      claimed_lender: 'Bajaj Finance Limited',
      registration_id: '',
      website_url: 'https://quickcash-demo-example.com',
      permissions: ['READ_CONTACTS', 'READ_CALL_LOG', 'READ_SMS', 'READ_MEDIA_IMAGES', 'CAMERA'],
      principal_amount: '10000',
      stated_interest_rate: '24',
      processing_fee_pct: '15',
      tenure_days: '7',
      terms_text:
        'A 15% non-refundable processing fee is deducted. Security deposit required before disbursal. Late penalty 2% per day.',
      privacy_policy_text:
        'We collect your contacts, call log, SMS, and gallery photos and may share them with third party marketing partners indefinitely.',
    });
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    setError('');
    if (form.app_name.trim().length < 2) {
      setError('Enter the loan application name (at least 2 characters).');
      return;
    }

    setSubmitting(true);
    try {
      let data;
      if (docFile) {
        const fd = new FormData();
        fd.append('app_name', form.app_name.trim());
        if (form.claimed_lender.trim()) fd.append('claimed_lender', form.claimed_lender.trim());
        if (form.registration_id.trim()) fd.append('registration_id', form.registration_id.trim());
        if (form.website_url.trim()) fd.append('website_url', form.website_url.trim());
        fd.append('permissions_json', JSON.stringify(form.permissions));
        if (form.stated_interest_rate !== '')
          fd.append('stated_interest_rate', String(form.stated_interest_rate));
        if (form.processing_fee_pct !== '')
          fd.append('processing_fee_pct', String(form.processing_fee_pct));
        if (form.tenure_days !== '') fd.append('tenure_days', String(form.tenure_days));
        if (form.principal_amount !== '')
          fd.append('principal_amount', String(form.principal_amount));
        if (form.privacy_policy_text.trim())
          fd.append('privacy_policy_text', form.privacy_policy_text.trim());
        if (form.terms_text.trim()) fd.append('terms_text', form.terms_text.trim());
        fd.append('file', docFile);
        data = await loansApi.analyzeWithDocument(fd);
      } else {
        data = await loansApi.analyze({
          app_name: form.app_name.trim(),
          claimed_lender: form.claimed_lender.trim() || null,
          registration_id: form.registration_id.trim() || null,
          website_url: form.website_url.trim() || null,
          permissions: form.permissions,
          principal_amount: form.principal_amount !== '' ? Number(form.principal_amount) : null,
          stated_interest_rate:
            form.stated_interest_rate !== '' ? Number(form.stated_interest_rate) : null,
          processing_fee_pct:
            form.processing_fee_pct !== '' ? Number(form.processing_fee_pct) : null,
          tenure_days: form.tenure_days !== '' ? Number(form.tenure_days) : null,
          terms_text: form.terms_text.trim() || null,
          privacy_policy_text: form.privacy_policy_text.trim() || null,
        });
      }
      setResult(data);
    } catch (err) {
      setError(err.message || 'Loan security analysis failed.');
    } finally {
      setSubmitting(false);
    }
  };

  const handleDownloadPdf = async () => {
    if (!result?.id) return;
    setDownloading(true);
    try {
      await reportsApi.downloadPdf(result.id);
    } catch (err) {
      setError(err.message || 'Could not download PDF report.');
    } finally {
      setDownloading(false);
    }
  };

  const termsRun = result?.agent_runs?.find((r) => r.agent_name === 'FinancialTermsAgent');
  const lenderRun = result?.agent_runs?.find(
    (r) => r.agent_name === 'LendingPartnerVerificationAgent'
  );
  const missingInfo = result?.risk_report?.provenance_summary?.missing_information || [];

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-ocean-900">
            Loan App Security Analysis
          </h1>
          <p className="mt-1 text-sm text-slate-600">
            Audit lending partner claims, mobile permissions, hidden fees, effective APR, privacy
            policies, and loan documents. Partial information is supported.
          </p>
        </div>
        <button type="button" onClick={loadSyntheticSample} className="btn-secondary">
          <Sparkles className="h-4 w-4 text-champagne-600" />
          Load Synthetic Demo Loan App
        </button>
      </div>

      <div className="grid gap-6 lg:grid-cols-12">
        {/* Submission Form */}
        <form onSubmit={handleSubmit} className="card space-y-5 p-6 lg:col-span-5">
          <div className="flex items-center justify-between border-b border-slate-100 pb-3">
            <h2 className="flex items-center gap-2 text-base font-semibold text-ocean-900">
              <Smartphone className="h-4 w-4 text-ocean-700" />
              Loan App &amp; Terms
            </h2>
            <StatusBadge tone="champagne">5-Agent Audit</StatusBadge>
          </div>

          {error && (
            <div className="flex items-start gap-2 rounded-lg border border-red-200 bg-risk-high-bg p-3 text-xs text-risk-high">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
              <span>{error}</span>
            </div>
          )}

          <div className="space-y-3">
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">
                Loan App Name *
              </label>
              <input
                type="text"
                required
                value={form.app_name}
                onChange={(e) => setForm((p) => ({ ...p, app_name: e.target.value }))}
                className="input-field"
                placeholder="e.g. QuickCash Instant Loan"
              />
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">
                  Claimed Lender / NBFC
                </label>
                <input
                  type="text"
                  value={form.claimed_lender}
                  onChange={(e) => setForm((p) => ({ ...p, claimed_lender: e.target.value }))}
                  className="input-field"
                  placeholder="Optional"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">
                  Registration ID
                </label>
                <input
                  type="text"
                  value={form.registration_id}
                  onChange={(e) => setForm((p) => ({ ...p, registration_id: e.target.value }))}
                  className="input-field font-mono"
                  placeholder="e.g. N-13.01958"
                />
              </div>
            </div>

            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">
                Website URL (HTTP/HTTPS only)
              </label>
              <input
                type="url"
                value={form.website_url}
                onChange={(e) => setForm((p) => ({ ...p, website_url: e.target.value }))}
                className="input-field font-mono"
                placeholder="https://example-lender.com"
              />
            </div>
          </div>

          {/* Permissions Checklist */}
          <div>
            <p className="mb-2 text-xs font-medium text-slate-700">Requested Mobile Permissions</p>
            <div className="grid grid-cols-2 gap-2">
              {PERMISSION_OPTIONS.map((perm) => {
                const checked = form.permissions.includes(perm.id);
                return (
                  <label
                    key={perm.id}
                    className={`flex cursor-pointer items-center gap-2 rounded-md border px-2.5 py-2 text-xs transition-colors ${
                      checked
                        ? perm.group === 'high_risk'
                          ? 'border-red-300 bg-risk-high-bg text-risk-high'
                          : 'border-ocean-300 bg-ocean-50 text-ocean-900'
                        : 'border-slate-200 bg-white text-slate-700 hover:bg-slatebg'
                    }`}
                  >
                    <input
                      type="checkbox"
                      checked={checked}
                      onChange={() => togglePermission(perm.id)}
                      className="rounded border-slate-300"
                    />
                    <span className="truncate">{perm.label}</span>
                  </label>
                );
              })}
            </div>
          </div>

          {/* Financial Parameters */}
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">
                Principal Amount
              </label>
              <input
                type="number"
                min="1"
                value={form.principal_amount}
                onChange={(e) => setForm((p) => ({ ...p, principal_amount: e.target.value }))}
                className="input-field font-mono"
                placeholder="10000"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">
                Stated Rate (% p.a.)
              </label>
              <input
                type="number"
                step="0.1"
                min="0"
                value={form.stated_interest_rate}
                onChange={(e) => setForm((p) => ({ ...p, stated_interest_rate: e.target.value }))}
                className="input-field font-mono"
                placeholder="24"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">
                Processing Fee (%)
              </label>
              <input
                type="number"
                step="0.1"
                min="0"
                max="100"
                value={form.processing_fee_pct}
                onChange={(e) => setForm((p) => ({ ...p, processing_fee_pct: e.target.value }))}
                className="input-field font-mono"
                placeholder="2.5"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">
                Repayment Tenure (Days)
              </label>
              <input
                type="number"
                min="1"
                max="3650"
                value={form.tenure_days}
                onChange={(e) => setForm((p) => ({ ...p, tenure_days: e.target.value }))}
                className="input-field font-mono"
                placeholder="90"
              />
            </div>
          </div>

          <div>
            <label className="mb-1 block text-xs font-medium text-slate-700">
              Loan Terms &amp; Charges Text (Optional)
            </label>
            <textarea
              rows={2}
              value={form.terms_text}
              onChange={(e) => setForm((p) => ({ ...p, terms_text: e.target.value }))}
              className="input-field"
              placeholder="Paste fee clauses, penalty terms, or Key Fact Statement text..."
            />
          </div>

          <div>
            <label className="mb-1 block text-xs font-medium text-slate-700">
              Privacy Policy Text (Optional)
            </label>
            <textarea
              rows={2}
              value={form.privacy_policy_text}
              onChange={(e) => setForm((p) => ({ ...p, privacy_policy_text: e.target.value }))}
              className="input-field"
              placeholder="Paste privacy policy excerpts..."
            />
          </div>

          <div>
            <label className="mb-1 block text-xs font-medium text-slate-700">
              Supporting Document (.pdf or .txt, max 5 MB)
            </label>
            <label className="flex cursor-pointer items-center justify-between rounded-lg border border-dashed border-slate-300 bg-slatebg px-3 py-2.5 text-xs text-slate-600 hover:border-ocean-500">
              <span className="flex items-center gap-2 truncate">
                <FileUp className="h-4 w-4 shrink-0 text-ocean-700" />
                {docFile ? docFile.name : 'Choose PDF or TXT loan agreement / policy...'}
              </span>
              <input
                type="file"
                accept=".pdf,.txt,application/pdf,text/plain"
                className="hidden"
                onChange={(e) => setDocFile(e.target.files?.[0] || null)}
              />
            </label>
          </div>

          <button type="submit" disabled={submitting} className="btn-primary w-full">
            {submitting ? 'Running Loan Security Audit...' : 'Analyze Loan App Security'}
          </button>
        </form>

        {/* Results */}
        <div className="space-y-6 lg:col-span-7">
          {!result ? (
            <div className="card flex min-h-[360px] flex-col items-center justify-center p-8 text-center">
              <ShieldCheck className="mb-3 h-10 w-10 text-ocean-400" />
              <h2 className="text-base font-semibold text-ocean-900">
                Submit loan app details to generate a security report
              </h2>
              <p className="mt-1 max-w-md text-xs leading-relaxed text-slate-500">
                TrustLoop checks lender claims, mobile permissions, effective APR math, privacy
                disclosures, and uploaded PDF/TXT documents—clearly separating verified data from
                unavailable fields.
              </p>
            </div>
          ) : (
            <>
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div className="flex flex-wrap items-center gap-2">
                  <StatusBadge tone="champagne">
                    Lender Status: {lenderRun?.output_payload?.lender_verification_status || 'unavailable'}
                  </StatusBadge>
                  {termsRun?.output_payload?.effective_apr_pct != null && (
                    <StatusBadge
                      tone={termsRun.output_payload.effective_apr_pct >= 60 ? 'high' : 'neutral'}
                    >
                      Effective APR: {termsRun.output_payload.effective_apr_pct}%
                    </StatusBadge>
                  )}
                </div>
                <button
                  type="button"
                  onClick={handleDownloadPdf}
                  disabled={downloading}
                  className="btn-secondary px-3 py-1.5 text-xs"
                >
                  <Download className="h-3.5 w-3.5" />
                  {downloading ? 'Preparing PDF...' : 'Download PDF Report'}
                </button>
              </div>

              <RiskScoreCard analysis={result} />

              {missingInfo.length > 0 && (
                <div className="rounded-lg border border-champagne-300 bg-champagne-50 p-4 text-xs text-ocean-900">
                  <p className="flex items-center gap-1.5 font-semibold">
                    <Info className="h-4 w-4 text-champagne-600" />
                    Unavailable / Missing Information (Not Treated as Fraud)
                  </p>
                  <ul className="mt-1.5 list-disc space-y-0.5 pl-5 text-slate-700">
                    {missingInfo.map((m, i) => (
                      <li key={i}>{m}</li>
                    ))}
                  </ul>
                </div>
              )}

              <div className="grid gap-4 md:grid-cols-2">
                <div className="card p-5">
                  <h3 className="mb-3 flex items-center gap-2 text-sm font-semibold text-ocean-900">
                    <CheckCircle2 className="h-4 w-4 text-risk-low" />
                    Recommendations
                  </h3>
                  <ul className="space-y-2 text-xs">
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
                    Analytical Limitations
                  </h3>
                  <ul className="list-disc space-y-1.5 pl-4 text-xs text-slate-600">
                    {(result.risk_report?.limitations || []).map((lim, i) => (
                      <li key={i}>{lim}</li>
                    ))}
                  </ul>
                </div>
              </div>

              <AgentTracePanel agentRuns={result.agent_runs || []} />
            </>
          )}
        </div>
      </div>
    </div>
  );
}
