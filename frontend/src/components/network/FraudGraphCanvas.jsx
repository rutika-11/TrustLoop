import { useState } from 'react';
import { ZoomIn, ZoomOut, RotateCcw } from 'lucide-react';

function nodeColors(node, isSelected) {
  if (node.verification_status === 'corroborated' || node.risk_flag_count > 0) {
    return {
      fill: '#FEF2F2',
      stroke: isSelected ? '#0B2545' : '#B91C1C',
      text: '#991B1B',
    };
  }
  if (node.verification_status === 'under_review') {
    return {
      fill: '#FFFBEB',
      stroke: isSelected ? '#0B2545' : '#B45309',
      text: '#92400E',
    };
  }
  return {
    fill: '#F0F5FA',
    stroke: isSelected ? '#D4B483' : '#134074',
    text: '#0B2545',
  };
}

export default function FraudGraphCanvas({
  nodes = [],
  edges = [],
  selectedNodeId = null,
  onSelectNode,
}) {
  const [zoom, setZoom] = useState(1);

  const nodeMap = new Map(nodes.map((n) => [n.id, n]));

  if (!nodes.length) {
    return (
      <div className="flex h-80 items-center justify-center rounded-lg border border-dashed border-slate-300 bg-slatebg p-6 text-center">
        <div>
          <p className="text-sm font-medium text-ocean-900">No entity relationships recorded yet</p>
          <p className="mt-1 text-xs text-slate-500">
            Run a Financial Fraud analysis to build real entity nodes and transaction edges in
            PostgreSQL.
          </p>
        </div>
      </div>
    );
  }

  return (
    <div className="relative overflow-hidden rounded-lg border border-slate-200 bg-white">
      {/* Toolbar */}
      <div className="flex items-center justify-between border-b border-slate-200 bg-slatebg px-4 py-2">
        <div className="flex flex-wrap items-center gap-4 text-[11px] text-slate-600">
          <span className="flex items-center gap-1.5">
            <span className="inline-block h-0.5 w-5 bg-ocean-700" />
            Direct Transaction Evidence
          </span>
          <span className="flex items-center gap-1.5">
            <span className="inline-block h-0.5 w-5 border-t-2 border-dashed border-champagne-600" />
            Inferred Shared Attribute (Not Proof)
          </span>
          <span className="flex items-center gap-1.5">
            <span className="inline-block h-2.5 w-2.5 rounded-full border border-risk-high bg-risk-high-bg" />
            Flagged / Corroborated
          </span>
        </div>

        <div className="flex items-center gap-1">
          <button
            type="button"
            onClick={() => setZoom((z) => Math.min(z + 0.2, 2.2))}
            className="rounded border border-slate-200 bg-white p-1.5 text-slate-600 hover:bg-surface"
            aria-label="Zoom in"
          >
            <ZoomIn className="h-3.5 w-3.5" />
          </button>
          <button
            type="button"
            onClick={() => setZoom((z) => Math.max(z - 0.2, 0.6))}
            className="rounded border border-slate-200 bg-white p-1.5 text-slate-600 hover:bg-surface"
            aria-label="Zoom out"
          >
            <ZoomOut className="h-3.5 w-3.5" />
          </button>
          <button
            type="button"
            onClick={() => setZoom(1)}
            className="rounded border border-slate-200 bg-white p-1.5 text-slate-600 hover:bg-surface"
            aria-label="Reset zoom"
          >
            <RotateCcw className="h-3.5 w-3.5" />
          </button>
        </div>
      </div>

      {/* SVG Graph Canvas */}
      <div className="h-[460px] w-full overflow-auto bg-slatebg">
        <svg
          viewBox="0 0 1000 600"
          className="h-full w-full"
          style={{ transform: `scale(${zoom})`, transformOrigin: 'center center' }}
        >
          <defs>
            <marker
              id="arrow-direct"
              viewBox="0 0 10 10"
              refX="24"
              refY="5"
              markerWidth="6"
              markerHeight="6"
              orient="auto-start-reverse"
            >
              <path d="M 0 1 L 10 5 L 0 9 z" fill="#134074" />
            </marker>
            <marker
              id="arrow-inferred"
              viewBox="0 0 10 10"
              refX="24"
              refY="5"
              markerWidth="6"
              markerHeight="6"
              orient="auto-start-reverse"
            >
              <path d="M 0 1 L 10 5 L 0 9 z" fill="#B8935A" />
            </marker>
          </defs>

          {/* Edges */}
          {edges.map((edge, idx) => {
            const src = nodeMap.get(edge.source);
            const tgt = nodeMap.get(edge.target);
            if (!src || !tgt) return null;
            const isInferred = edge.edge_category === 'inferred';
            return (
              <g key={`${edge.source}-${edge.target}-${idx}`}>
                <line
                  x1={src.x}
                  y1={src.y}
                  x2={tgt.x}
                  y2={tgt.y}
                  stroke={isInferred ? '#B8935A' : '#134074'}
                  strokeWidth={isInferred ? 1.5 : 2}
                  strokeDasharray={isInferred ? '5 4' : undefined}
                  strokeOpacity={0.75}
                  markerEnd={isInferred ? 'url(#arrow-inferred)' : 'url(#arrow-direct)'}
                />
              </g>
            );
          })}

          {/* Nodes */}
          {nodes.map((node) => {
            const isSelected = node.id === selectedNodeId;
            const colors = nodeColors(node, isSelected);
            const radius = 16 + Math.min(node.degree * 2, 10);
            return (
              <g
                key={node.id}
                onClick={() => onSelectNode && onSelectNode(node)}
                className="cursor-pointer"
              >
                <circle
                  cx={node.x}
                  cy={node.y}
                  r={radius}
                  fill={colors.fill}
                  stroke={colors.stroke}
                  strokeWidth={isSelected ? 3 : 1.75}
                />
                <text
                  x={node.x}
                  y={node.y + radius + 14}
                  textAnchor="middle"
                  fontSize="11"
                  fontFamily="JetBrains Mono, monospace"
                  fill="#0F172A"
                >
                  {node.label}
                </text>
              </g>
            );
          })}
        </svg>
      </div>
    </div>
  );
}
