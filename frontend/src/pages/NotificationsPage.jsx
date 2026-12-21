import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Bell, Check, CheckCheck, ExternalLink, RefreshCw } from 'lucide-react';
import { notificationsApi } from '../api/endpoints';
import { useNotifications } from '../context/NotificationContext';
import StatusBadge from '../components/ui/StatusBadge';

const SEVERITY_TONES = {
  critical: 'high',
  high: 'high',
  warning: 'medium',
  medium: 'medium',
  low: 'low',
  info: 'champagne',
};

export default function NotificationsPage() {
  const { markRead, markAllRead, refreshNotifications } = useNotifications();
  const [items, setItems] = useState([]);
  const [unreadCount, setUnreadCount] = useState(0);
  const [unreadOnly, setUnreadOnly] = useState(false);
  const [severityFilter, setSeverityFilter] = useState('all');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const loadList = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const data = await notificationsApi.list({
        unreadOnly,
        severity: severityFilter,
        limit: 50,
      });
      setItems(data.items || []);
      setUnreadCount(data.unread_count ?? 0);
    } catch (err) {
      setError(err.message || 'Could not load notifications.');
    } finally {
      setLoading(false);
    }
  }, [unreadOnly, severityFilter]);

  useEffect(() => {
    loadList();
  }, [loadList]);

  const handleMarkSingle = async (id) => {
    try {
      await markRead(id);
      setItems((prev) =>
        prev
          .map((item) => (item.id === id ? { ...item, is_read: true } : item))
          .filter((item) => (!unreadOnly ? true : !item.is_read))
      );
      setUnreadCount((c) => Math.max(0, c - 1));
    } catch (err) {
      setError(err.message || 'Could not mark notification as read.');
    }
  };

  const handleMarkAll = async () => {
    try {
      await markAllRead();
      await loadList();
      refreshNotifications();
    } catch (err) {
      setError(err.message || 'Could not mark all notifications as read.');
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-ocean-900">Notifications</h1>
          <p className="mt-1 text-sm text-slate-600">
            In-app alerts from your analyses and community report moderation updates.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={handleMarkAll}
            disabled={unreadCount === 0 || loading}
            className="btn-secondary text-xs"
          >
            <CheckCheck className="h-4 w-4" />
            Mark all read ({unreadCount})
          </button>
          <button type="button" onClick={loadList} disabled={loading} className="btn-secondary text-xs">
            <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} />
            Refresh
          </button>
        </div>
      </div>

      {/* Filters */}
      <div className="card flex flex-wrap items-center justify-between gap-4 p-4">
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => setUnreadOnly(false)}
            className={`rounded-md px-3 py-1.5 text-xs font-medium transition-colors ${
              !unreadOnly ? 'bg-ocean-900 text-white' : 'bg-surface text-slate-700 hover:bg-ocean-50'
            }`}
          >
            All
          </button>
          <button
            type="button"
            onClick={() => setUnreadOnly(true)}
            className={`rounded-md px-3 py-1.5 text-xs font-medium transition-colors ${
              unreadOnly ? 'bg-ocean-900 text-white' : 'bg-surface text-slate-700 hover:bg-ocean-50'
            }`}
          >
            Unread ({unreadCount})
          </button>
        </div>

        <div className="flex items-center gap-2">
          <label htmlFor="notif-severity" className="text-xs font-medium text-slate-600">
            Severity:
          </label>
          <select
            id="notif-severity"
            value={severityFilter}
            onChange={(e) => setSeverityFilter(e.target.value)}
            className="input-field w-36 py-1.5 text-xs"
          >
            <option value="all">All Severities</option>
            <option value="critical">Critical</option>
            <option value="high">High</option>
            <option value="warning">Warning</option>
            <option value="medium">Medium</option>
            <option value="low">Low</option>
            <option value="info">Info</option>
          </select>
        </div>
      </div>

      {error && (
        <div className="rounded-lg border border-red-200 bg-risk-high-bg p-3 text-sm text-risk-high">
          {error}
        </div>
      )}

      {!loading && items.length === 0 ? (
        <div className="card flex flex-col items-center justify-center p-10 text-center">
          <Bell className="mb-3 h-9 w-9 text-ocean-400" />
          <p className="text-sm font-semibold text-ocean-900">
            {unreadOnly ? 'No unread notifications' : 'No notifications yet'}
          </p>
          <p className="mt-1 text-xs text-slate-500">
            Alerts appear here when high-risk detections occur or when your notification
            preferences trigger updates.
          </p>
        </div>
      ) : (
        <div className="space-y-3">
          {items.map((item) => (
            <div
              key={item.id}
              className={`card flex flex-col gap-3 p-4 sm:flex-row sm:items-start sm:justify-between ${
                !item.is_read ? 'border-l-4 border-l-champagne-400 bg-champagne-50/40' : ''
              }`}
            >
              <div className="space-y-1">
                <div className="flex flex-wrap items-center gap-2">
                  <StatusBadge tone={SEVERITY_TONES[item.severity] || 'neutral'}>
                    {item.severity.toUpperCase()}
                  </StatusBadge>
                  {!item.is_read && (
                    <span className="rounded bg-ocean-900 px-1.5 py-0.5 text-[10px] font-medium text-white">
                      Unread
                    </span>
                  )}
                  <span className="font-mono text-[11px] text-slate-500">
                    {new Date(item.created_at).toLocaleString()}
                  </span>
                </div>
                <p className="text-sm font-semibold text-ocean-900">{item.title}</p>
                <p className="text-xs leading-relaxed text-slate-600">{item.body}</p>
              </div>

              <div className="flex shrink-0 items-center gap-2">
                {item.link_path && (
                  <Link to={item.link_path} className="btn-secondary px-3 py-1.5 text-xs">
                    <ExternalLink className="h-3.5 w-3.5" />
                    Inspect
                  </Link>
                )}
                {!item.is_read && (
                  <button
                    type="button"
                    onClick={() => handleMarkSingle(item.id)}
                    className="btn-primary px-3 py-1.5 text-xs"
                  >
                    <Check className="h-3.5 w-3.5" />
                    Mark read
                  </button>
                )}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
