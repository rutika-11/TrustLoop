import { useState } from 'react';
import { AlertCircle, Bell, CheckCircle2 } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import StatusBadge from '../components/ui/StatusBadge';

export default function ProfileSettingsPage() {
  const { user, updateProfile } = useAuth();
  const initialPrefs = user?.preferences || {};

  const [fullName, setFullName] = useState(user?.full_name || '');
  const [notifyHighRisk, setNotifyHighRisk] = useState(
    initialPrefs.notify_high_risk ?? true
  );
  const [notifyAnalysisComplete, setNotifyAnalysisComplete] = useState(
    initialPrefs.notify_analysis_complete ?? false
  );
  const [notifyModerationUpdates, setNotifyModerationUpdates] = useState(
    initialPrefs.notify_moderation_updates ?? true
  );
  const [saving, setSaving] = useState(false);
  const [notice, setNotice] = useState(null);

  const handleSave = async (event) => {
    event.preventDefault();
    setNotice(null);
    setSaving(true);
    try {
      await updateProfile({
        full_name: fullName.trim(),
        preferences: {
          notify_high_risk: notifyHighRisk,
          notify_analysis_complete: notifyAnalysisComplete,
          notify_moderation_updates: notifyModerationUpdates,
        },
      });
      setNotice({ type: 'success', text: 'Profile and notification preferences saved.' });
    } catch (err) {
      setNotice({ type: 'error', text: err.message || 'Could not update settings.' });
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="max-w-2xl space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-ocean-900">
          Profile &amp; Settings
        </h1>
        <p className="mt-1 text-sm text-slate-600">
          Manage your TrustLoop account details and in-app notification preferences.
        </p>
      </div>

      <div className="card p-6">
        <div className="mb-5 flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-4">
          <div>
            <p className="text-sm font-medium text-ocean-900">{user?.email}</p>
            <p className="text-xs text-slate-500">
              Account ID: <span className="font-mono text-[11px]">{user?.id || '—'}</span>
            </p>
          </div>
          <StatusBadge tone="champagne">Role: {user?.role}</StatusBadge>
        </div>

        {notice && (
          <div
            className={`mb-4 flex items-center gap-2 rounded-lg border p-3 text-xs ${
              notice.type === 'success'
                ? 'border-emerald-200 bg-risk-low-bg text-risk-low'
                : 'border-red-200 bg-risk-high-bg text-risk-high'
            }`}
          >
            {notice.type === 'success' ? (
              <CheckCircle2 className="h-4 w-4 shrink-0" />
            ) : (
              <AlertCircle className="h-4 w-4 shrink-0" />
            )}
            <span>{notice.text}</span>
          </div>
        )}

        <form onSubmit={handleSave} className="space-y-5">
          <div>
            <label htmlFor="profile-name" className="mb-1.5 block text-xs font-medium text-slate-700">
              Full name
            </label>
            <input
              id="profile-name"
              type="text"
              required
              minLength={2}
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              className="input-field"
            />
          </div>

          <div className="space-y-3 border-t border-slate-100 pt-4">
            <h2 className="flex items-center gap-2 text-sm font-semibold text-ocean-900">
              <Bell className="h-4 w-4 text-ocean-700" />
              Notification Preferences
            </h2>

            <label className="flex items-start gap-3 rounded-lg border border-slate-200 bg-slatebg p-3 text-xs">
              <input
                type="checkbox"
                checked={notifyHighRisk}
                onChange={(e) => setNotifyHighRisk(e.target.checked)}
                className="mt-0.5 rounded border-slate-300"
              />
              <div>
                <p className="font-medium text-ocean-900">High &amp; Critical Risk Alerts</p>
                <p className="text-slate-500">
                  Receive immediate in-app alerts when a transaction or loan app scores high or
                  critical risk.
                </p>
              </div>
            </label>

            <label className="flex items-start gap-3 rounded-lg border border-slate-200 bg-slatebg p-3 text-xs">
              <input
                type="checkbox"
                checked={notifyAnalysisComplete}
                onChange={(e) => setNotifyAnalysisComplete(e.target.checked)}
                className="mt-0.5 rounded border-slate-300"
              />
              <div>
                <p className="font-medium text-ocean-900">Analysis Completion Summaries</p>
                <p className="text-slate-500">
                  Also generate an informational notification when low or medium risk analyses
                  complete.
                </p>
              </div>
            </label>

            <label className="flex items-start gap-3 rounded-lg border border-slate-200 bg-slatebg p-3 text-xs">
              <input
                type="checkbox"
                checked={notifyModerationUpdates}
                onChange={(e) => setNotifyModerationUpdates(e.target.checked)}
                className="mt-0.5 rounded border-slate-300"
              />
              <div>
                <p className="font-medium text-ocean-900">Community Report Moderation Updates</p>
                <p className="text-slate-500">
                  Notify when an administrator updates the review status of a community report you
                  submitted.
                </p>
              </div>
            </label>
          </div>

          <button type="submit" disabled={saving} className="btn-primary">
            {saving ? 'Saving...' : 'Save changes'}
          </button>
        </form>
      </div>
    </div>
  );
}
