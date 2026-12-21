import { Link } from 'react-router-dom';
import { Layers } from 'lucide-react';
import StatusBadge from '../components/ui/StatusBadge';

export default function ModulePlaceholderPage({ title, phase, description }) {
  return (
    <div className="mx-auto max-w-2xl py-8">
      <div className="card p-8 text-center">
        <div className="mx-auto mb-4 flex h-12 w-12 items-center justify-center rounded-lg bg-ocean-50 text-ocean-900">
          <Layers className="h-6 w-6" />
        </div>
        <StatusBadge tone="champagne" className="mb-3">
          Scheduled: {phase}
        </StatusBadge>
        <h1 className="text-xl font-semibold text-ocean-900">{title}</h1>
        <p className="mt-2 text-sm leading-relaxed text-slate-600">{description}</p>
        <p className="mt-3 text-xs text-slate-500">
          Database tables and API versioning are prepared in Phase 1. No placeholder risk scores or
          simulated AI output are displayed.
        </p>
        <Link to="/dashboard" className="btn-secondary mt-6">
          Return to Dashboard
        </Link>
      </div>
    </div>
  );
}
