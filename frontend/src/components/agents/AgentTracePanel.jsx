import { useState } from 'react';
import { ChevronDown, ChevronRight, Clock, Cpu } from 'lucide-react';
import StatusBadge from '../ui/StatusBadge';

export default function AgentTracePanel({ agentRuns = [] }) {
  const [expandedId, setExpandedId] = useState(null);

  if (!agentRuns.length) {
    return null;
  }

  return (
    <div className="card p-6">
      <div className="mb-4 flex items-center justify-between">
        <div>
          <h2 className="text-base font-semibold text-ocean-900">
            Multi-Agent Execution Trace
          </h2>
          <p className="text-xs text-slate-500">
            Real backend agent runs persisted in PostgreSQL with timing, data sources, and
            limitations.
          </p>
        </div>
        <StatusBadge tone="champagne">{agentRuns.length} Agents Executed</StatusBadge>
      </div>

      <div className="divide-y divide-slate-200 rounded-lg border border-slate-200">
        {agentRuns.map((run) => {
          const isOpen = expandedId === run.id;
          return (
            <div key={run.id} className="bg-white">
              <button
                type="button"
                onClick={() => setExpandedId(isOpen ? null : run.id)}
                className="flex w-full items-center justify-between gap-3 px-4 py-3 text-left transition-colors hover:bg-slatebg"
              >
                <div className="flex min-w-0 items-center gap-3">
                  {isOpen ? (
                    <ChevronDown className="h-4 w-4 shrink-0 text-slate-500" />
                  ) : (
                    <ChevronRight className="h-4 w-4 shrink-0 text-slate-500" />
                  )}
                  <Cpu className="h-4 w-4 shrink-0 text-ocean-700" />
                  <div className="min-w-0">
                    <p className="truncate text-sm font-medium text-ocean-900">{run.agent_name}</p>
                    <p className="truncate font-mono text-[11px] text-slate-500">
                      stage: {run.stage} • source: {run.data_source}
                    </p>
                  </div>
                </div>

                <div className="flex shrink-0 items-center gap-2">
                  <span className="hidden items-center gap-1 font-mono text-xs text-slate-500 sm:inline-flex">
                    <Clock className="h-3 w-3" />
                    {run.execution_ms} ms
                  </span>
                  <StatusBadge tone={run.status === 'completed' ? 'low' : 'high'}>
                    {run.status}
                  </StatusBadge>
                  <span className="w-14 text-right font-mono text-xs font-semibold text-ocean-900">
                    {Number(run.risk_contribution).toFixed(1)}
                  </span>
                </div>
              </button>

              {isOpen && (
                <div className="border-t border-slate-100 bg-slatebg px-4 py-3.5 text-xs">
                  <div className="mb-3 flex flex-wrap gap-3 text-slate-600">
                    <span>
                      Confidence: <strong className="font-mono">{Math.round(run.confidence * 100)}%</strong>
                    </span>
                    <span>
                      Duration: <strong className="font-mono">{run.execution_ms} ms</strong>
                    </span>
                  </div>

                  {run.evidence?.length > 0 && (
                    <div className="mb-3">
                      <p className="mb-1.5 font-semibold text-ocean-900">Evidence Findings</p>
                      <ul className="space-y-1.5">
                        {run.evidence.map((ev, idx) => (
                          <li
                            key={`${ev.signal}-${idx}`}
                            className="rounded border border-slate-200 bg-white p-2.5 text-slate-700"
                          >
                            <div className="flex flex-wrap items-center justify-between gap-2">
                              <span className="font-mono text-[11px] font-semibold text-ocean-900">
                                {ev.signal}
                              </span>
                              <span className="font-mono text-[10px] text-slate-500">
                                {ev.severity} • {ev.data_source}
                              </span>
                            </div>
                            <p className="mt-1 text-slate-600">{ev.detail}</p>
                          </li>
                        ))}
                      </ul>
                    </div>
                  )}

                  {run.limitations?.length > 0 && (
                    <div>
                      <p className="mb-1 font-semibold text-slate-700">Limitations</p>
                      <ul className="list-disc space-y-0.5 pl-4 text-slate-600">
                        {run.limitations.map((lim, i) => (
                          <li key={i}>{lim}</li>
                        ))}
                      </ul>
                    </div>
                  )}
                </div>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}
