const STYLES = {
  low: 'border-emerald-200 bg-risk-low-bg text-risk-low',
  medium: 'border-amber-200 bg-risk-medium-bg text-risk-medium',
  high: 'border-red-200 bg-risk-high-bg text-risk-high',
  neutral: 'border-slate-200 bg-surface text-slate-700',
  champagne: 'border-champagne-300 bg-champagne-100 text-ocean-900',
};

export default function StatusBadge({ tone = 'neutral', children, className = '' }) {
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-md border px-2.5 py-0.5 text-xs font-medium ${
        STYLES[tone] || STYLES.neutral
      } ${className}`}
    >
      {children}
    </span>
  );
}
