import { useCallback, useEffect, useState } from 'react';
import { RefreshCw, Network, ShieldAlert } from 'lucide-react';
import { networkApi } from '../api/endpoints';
import FraudGraphCanvas from '../components/network/FraudGraphCanvas';
import StatusBadge from '../components/ui/StatusBadge';

export default function FraudNetworkPage() {
  const [graphData, setGraphData] = useState({ nodes: [], edges: [], stats: {} });
  const [selectedEntity, setSelectedEntity] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const loadGraph = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const data = await networkApi.getGraph();
      setGraphData(data);
    } catch (err) {
      setError(err.message || 'Could not load network graph.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadGraph();
  }, [loadGraph]);

  const handleSelectNode = async (node) => {
    try {
      const detail = await networkApi.getEntityDetail(node.id);
      setSelectedEntity(detail.entity);
    } catch {
      setSelectedEntity({
        entity_id: node.id,
        display_masked: node.label,
        entity_type: node.entity_type,
        verification_status: node.verification_status,
        risk_flag_count: node.risk_flag_count,
      });
    }
  };

  const stats = graphData.stats || {};

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-ocean-900">
            Fraud Network Visualisation
          </h1>
          <p className="mt-1 text-sm text-slate-600">
            NetworkX entity relationship graph built from recorded transactions and shared
            intelligence.
          </p>
        </div>
        <button type="button" onClick={loadGraph} disabled={loading} className="btn-secondary">
          <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} />
          Refresh Graph
        </button>
      </div>

      {error && (
        <div className="rounded-lg border border-red-200 bg-risk-high-bg p-3 text-sm text-risk-high">
          {error}
        </div>
      )}

      {/* Graph Stats */}
      <div className="grid grid-cols-2 gap-4 md:grid-cols-5">
        {[
          { label: 'Entity Nodes', value: stats.node_count ?? 0 },
          { label: 'Total Edges', value: stats.edge_count ?? 0 },
          { label: 'Direct Evidence Edges', value: stats.direct_edges ?? 0 },
          { label: 'Inferred Edges', value: stats.inferred_edges ?? 0 },
          { label: 'Clusters', value: stats.connected_components ?? 0 },
        ].map((item) => (
          <div key={item.label} className="card p-4">
            <p className="text-[11px] font-medium uppercase tracking-wider text-slate-500">
              {item.label}
            </p>
            <p className="mt-1 font-mono text-2xl font-semibold text-ocean-900">{item.value}</p>
          </div>
        ))}
      </div>

      <div className="grid gap-6 lg:grid-cols-12">
        <div className="lg:col-span-8">
          <FraudGraphCanvas
            nodes={graphData.nodes}
            edges={graphData.edges}
            selectedNodeId={selectedEntity?.entity_id}
            onSelectNode={handleSelectNode}
          />
        </div>

        {/* Entity Inspector */}
        <div className="card p-5 lg:col-span-4">
          <h2 className="flex items-center gap-2 text-sm font-semibold text-ocean-900">
            <Network className="h-4 w-4 text-ocean-700" />
            Entity Inspector
          </h2>
          {!selectedEntity ? (
            <p className="mt-4 text-xs leading-relaxed text-slate-500">
              Click any node in the graph to inspect its masked identifier, verification status,
              prior transaction counts, and unverified vs corroborated report counts.
            </p>
          ) : (
            <div className="mt-4 space-y-3 text-xs">
              <div className="rounded-lg border border-slate-200 bg-slatebg p-3">
                <p className="font-mono text-sm font-semibold text-ocean-900">
                  {selectedEntity.display_masked}
                </p>
                <p className="mt-0.5 text-slate-500">Type: {selectedEntity.entity_type}</p>
                <div className="mt-2 flex flex-wrap gap-2">
                  <StatusBadge
                    tone={
                      selectedEntity.verification_status === 'corroborated' ? 'high' : 'champagne'
                    }
                  >
                    {selectedEntity.verification_status}
                  </StatusBadge>
                  <StatusBadge tone={selectedEntity.risk_flag_count > 0 ? 'high' : 'neutral'}>
                    High-Risk Flags: {selectedEntity.risk_flag_count ?? 0}
                  </StatusBadge>
                </div>
              </div>

              <div className="grid grid-cols-2 gap-2">
                <div className="rounded border border-slate-200 p-2.5">
                  <p className="text-slate-500">Unverified Reports</p>
                  <p className="mt-0.5 font-mono text-base font-semibold text-ocean-900">
                    {selectedEntity.unverified_report_count ?? 0}
                  </p>
                </div>
                <div className="rounded border border-slate-200 p-2.5">
                  <p className="text-slate-500">Corroborated</p>
                  <p className="mt-0.5 font-mono text-base font-semibold text-ocean-900">
                    {selectedEntity.corroborated_report_count ?? 0}
                  </p>
                </div>
                <div className="rounded border border-slate-200 p-2.5">
                  <p className="text-slate-500">Received Tx</p>
                  <p className="mt-0.5 font-mono text-base font-semibold text-ocean-900">
                    {selectedEntity.prior_tx_as_receiver ?? 0}
                  </p>
                </div>
                <div className="rounded border border-slate-200 p-2.5">
                  <p className="text-slate-500">Sent Tx</p>
                  <p className="mt-0.5 font-mono text-base font-semibold text-ocean-900">
                    {selectedEntity.prior_tx_as_sender ?? 0}
                  </p>
                </div>
              </div>

              <div className="flex items-start gap-2 rounded border border-amber-200 bg-risk-medium-bg p-2.5 text-[11px] text-risk-medium">
                <ShieldAlert className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                <span>
                  Shared-attribute edges (dashed) indicate structural similarity only and never
                  prove fraud on their own.
                </span>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
