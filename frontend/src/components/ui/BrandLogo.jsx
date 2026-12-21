import { ShieldCheck } from 'lucide-react';

export default function BrandLogo({ dark = false }) {
  return (
    <div className="flex items-center gap-2.5">
      <div
        className={`flex h-9 w-9 items-center justify-center rounded-lg border ${
          dark
            ? 'border-champagne-400/50 bg-ocean-800 text-champagne-300'
            : 'border-ocean-900 bg-ocean-900 text-champagne-300'
        }`}
      >
        <ShieldCheck className="h-5 w-5" strokeWidth={1.9} />
      </div>
      <div className="leading-tight">
        <span
          className={`block text-base font-semibold tracking-tight ${
            dark ? 'text-white' : 'text-ocean-900'
          }`}
        >
          TrustLoop
        </span>
        <span
          className={`block text-[10px] font-medium uppercase tracking-[0.14em] ${
            dark ? 'text-champagne-300' : 'text-slate-500'
          }`}
        >
          Financial Security
        </span>
      </div>
    </div>
  );
}
