"""Fraud Network Detection Agent: NetworkX graph & relationship analysis."""

import time

from app.agents.base import AgentContext, AgentResult, BaseAgent
from app.services.graph_service import analyze_entities_in_network


class FraudNetworkAgent(BaseAgent):
    """Analyzes NetworkX relationships, clusters, centrality, and direct vs inferred edges."""

    name = "FraudNetworkAgent"
    stage = "specialist_network"

    async def run(self, context: AgentContext) -> AgentResult:
        started = time.perf_counter()

        target_ids = [
            eid
            for eid in (context.sender_entity_id, context.receiver_entity_id)
            if eid is not None
        ]
        if not target_ids:
            return AgentResult(
                agent_name=self.name,
                stage=self.stage,
                status="completed",
                risk_contribution=0.0,
                confidence=0.35,
                data_source="network_analysis",
                evidence=[
                    {
                        "signal": "NET_NO_ENTITY_IDS",
                        "severity": "info",
                        "detail": "No persisted entity nodes available for graph traversal.",
                        "data_source": "network_analysis",
                    }
                ],
                limitations=["Graph traversal requires at least one persisted entity node."],
                output_payload={},
                execution_ms=int((time.perf_counter() - started) * 1000),
            )

        metrics = analyze_entities_in_network(context.db, target_ids)
        direct_edges = int(metrics["direct_edge_count"])
        inferred_edges = int(metrics["inferred_edge_count"])
        cluster_size = int(metrics["max_cluster_size"])
        cycles = int(metrics["cycles_detected"])
        nearest_hops = metrics["nearest_flagged_hops"]

        score = 0.0
        evidence: list[dict] = []

        if nearest_hops is not None:
            if nearest_hops == 1:
                score += 42.0
                evidence.append(
                    {
                        "signal": "NET_DIRECT_LINK_TO_FLAGGED",
                        "severity": "high",
                        "detail": "Entity is directly connected (1 hop) to a flagged or corroborated entity in the graph.",
                        "data_source": "network_analysis",
                    }
                )
            elif nearest_hops == 2:
                score += 24.0
                evidence.append(
                    {
                        "signal": "NET_TWO_HOP_LINK_TO_FLAGGED",
                        "severity": "medium",
                        "detail": "Entity is within 2 hops of a flagged entity in the transaction network.",
                        "data_source": "network_analysis",
                    }
                )

        if cycles > 0:
            score += min(18.0 + 6.0 * (cycles - 1), 32.0)
            evidence.append(
                {
                    "signal": "NET_CIRCULAR_FLOW_DETECTED",
                    "severity": "high",
                    "detail": f"Detected {cycles} directed cycle(s) in the local transaction cluster (possible layering/pass-through).",
                    "data_source": "network_analysis",
                }
            )

        if cluster_size >= 5 and direct_edges >= 4:
            score += 16.0
            evidence.append(
                {
                    "signal": "NET_DENSE_DIRECT_CLUSTER",
                    "severity": "medium",
                    "detail": f"Entity belongs to a connected cluster of {cluster_size} nodes with {direct_edges} direct transaction edges.",
                    "data_source": "network_analysis",
                }
            )

        if inferred_edges > 0 and direct_edges <= 1:
            # Shared attribute alone is NEVER proof of fraud — cap its contribution low
            score += min(inferred_edges * 4.0, 8.0)
            evidence.append(
                {
                    "signal": "NET_INFERRED_SHARED_ATTRIBUTE",
                    "severity": "low",
                    "detail": (
                        f"Found {inferred_edges} inferred shared-attribute link(s) (e.g., common uncommon PSP). "
                        "A shared attribute alone does not establish fraud or coordination."
                    ),
                    "data_source": "network_analysis",
                }
            )

        if not evidence:
            evidence.append(
                {
                    "signal": "NET_ISOLATED_OR_LOW_CONNECTIVITY",
                    "severity": "info",
                    "detail": (
                        f"No cycles or proximity to flagged entities found "
                        f"(cluster size={cluster_size}, direct edges={direct_edges})."
                    ),
                    "data_source": "network_analysis",
                }
            )

        limitations = [
            "Network analysis reflects only transactions and reports recorded in TrustLoop, not the full banking network.",
            "Inferred shared-attribute edges are low-confidence contextual signals, not proof of collusion.",
        ]

        confidence = 0.75 if direct_edges >= 2 or nearest_hops is not None else 0.50
        elapsed_ms = int((time.perf_counter() - started) * 1000)

        return AgentResult(
            agent_name=self.name,
            stage=self.stage,
            status="completed",
            risk_contribution=round(min(score, 100.0), 2),
            confidence=confidence,
            data_source="network_analysis",
            evidence=evidence,
            limitations=limitations,
            output_payload=metrics,
            execution_ms=elapsed_ms,
        )
