"""NetworkX graph builder and structural fraud relationship analyzer."""

from uuid import UUID

import networkx as nx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.fraud import EntityRelationship, FinancialEntity

DIRECT_PROVENANCE_PREFIXES = ("direct_", "corroborated_", "user_reported_")


def _classify_edge(provenance: str, relation_type: str) -> str:
    """Distinguish direct transaction/report evidence from inferred attribute links."""
    if provenance.startswith("inferred_") or relation_type.startswith("shared_attribute"):
        return "inferred"
    return "direct_evidence"


def build_networkx_graph(db: Session, max_edges: int = 400) -> tuple[nx.DiGraph, dict[str, FinancialEntity]]:
    """Load persisted entities and relationships into a NetworkX DiGraph."""
    graph = nx.DiGraph()

    edges = db.scalars(
        select(EntityRelationship).order_by(EntityRelationship.created_at.desc()).limit(max_edges)
    ).all()

    entity_ids: set[UUID] = set()
    for edge in edges:
        entity_ids.add(edge.source_id)
        entity_ids.add(edge.target_id)

    entities_by_id: dict[str, FinancialEntity] = {}
    if entity_ids:
        entities = db.scalars(
            select(FinancialEntity).where(FinancialEntity.id.in_(entity_ids))
        ).all()
        for ent in entities:
            key = str(ent.id)
            entities_by_id[key] = ent
            graph.add_node(
                key,
                entity_type=ent.entity_type,
                display_masked=ent.display_masked,
                verification_status=ent.verification_status,
                risk_flag_count=ent.risk_flag_count,
            )

    for edge in edges:
        src = str(edge.source_id)
        tgt = str(edge.target_id)
        if src not in graph:
            graph.add_node(src, entity_type=edge.source_type, display_masked=src[:8], verification_status="unverified", risk_flag_count=0)
        if tgt not in graph:
            graph.add_node(tgt, entity_type=edge.target_type, display_masked=tgt[:8], verification_status="unverified", risk_flag_count=0)

        edge_cat = _classify_edge(edge.provenance, edge.relation_type)
        if graph.has_edge(src, tgt):
            existing = graph[src][tgt]
            existing["tx_count"] = existing.get("tx_count", 1) + 1
            existing["weight"] = round(existing.get("weight", 1.0) + float(edge.weight), 2)
            if edge_cat == "direct_evidence":
                existing["edge_category"] = "direct_evidence"
        else:
            graph.add_edge(
                src,
                tgt,
                relation_type=edge.relation_type,
                edge_category=edge_cat,
                weight=float(edge.weight),
                confidence=float(edge.confidence),
                provenance=edge.provenance,
                tx_count=1,
            )

    return graph, entities_by_id


def analyze_entities_in_network(db: Session, target_entity_ids: list[UUID]) -> dict:
    """Compute NetworkX metrics around target entities, separating direct vs inferred edges."""
    graph, entities_by_id = build_networkx_graph(db)

    for eid in target_entity_ids:
        key = str(eid)
        if key not in graph:
            ent = db.get(FinancialEntity, eid)
            if ent:
                entities_by_id[key] = ent
                graph.add_node(
                    key,
                    entity_type=ent.entity_type,
                    display_masked=ent.display_masked,
                    verification_status=ent.verification_status,
                    risk_flag_count=ent.risk_flag_count,
                )

    undirected = graph.to_undirected()
    degree_centrality = nx.degree_centrality(graph) if graph.number_of_nodes() > 1 else {}

    flagged_nodes = {
        nid
        for nid, data in graph.nodes(data=True)
        if data.get("verification_status") == "corroborated" or data.get("risk_flag_count", 0) > 0
    }

    target_metrics: list[dict] = []
    direct_edge_count = 0
    inferred_edge_count = 0
    max_cluster_size = 1
    cycles_detected = 0
    nearest_flagged_hops: int | None = None

    for eid in target_entity_ids:
        key = str(eid)
        if key not in graph:
            continue
        in_deg = graph.in_degree(key)
        out_deg = graph.out_degree(key)
        component = nx.node_connected_component(undirected, key) if key in undirected else {key}
        max_cluster_size = max(max_cluster_size, len(component))

        for _, _, edata in graph.in_edges(key, data=True):
            if edata.get("edge_category") == "direct_evidence":
                direct_edge_count += 1
            else:
                inferred_edge_count += 1
        for _, _, edata in graph.out_edges(key, data=True):
            if edata.get("edge_category") == "direct_evidence":
                direct_edge_count += 1
            else:
                inferred_edge_count += 1

        # Shortest path to other flagged nodes in the component
        for fnode in flagged_nodes:
            if fnode == key or fnode not in component:
                continue
            try:
                dist = nx.shortest_path_length(undirected, source=key, target=fnode)
                if nearest_flagged_hops is None or dist < nearest_flagged_hops:
                    nearest_flagged_hops = dist
            except nx.NetworkXNoPath:
                continue

        target_metrics.append(
            {
                "entity_id": key,
                "display_masked": graph.nodes[key].get("display_masked", key[:8]),
                "in_degree": in_deg,
                "out_degree": out_deg,
                "degree_centrality": round(float(degree_centrality.get(key, 0.0)), 4),
                "component_size": len(component),
            }
        )

    # Bounded cycle check on directed subgraph of first target's component
    if target_entity_ids and str(target_entity_ids[0]) in undirected:
        comp_nodes = nx.node_connected_component(undirected, str(target_entity_ids[0]))
        if len(comp_nodes) <= 40:
            sub_di = graph.subgraph(comp_nodes)
            try:
                cycles = list(nx.simple_cycles(sub_di))
                cycles_detected = len(cycles)
            except Exception:
                cycles_detected = 0

    return {
        "total_graph_nodes": graph.number_of_nodes(),
        "total_graph_edges": graph.number_of_edges(),
        "max_cluster_size": max_cluster_size,
        "direct_edge_count": direct_edge_count,
        "inferred_edge_count": inferred_edge_count,
        "cycles_detected": cycles_detected,
        "nearest_flagged_hops": nearest_flagged_hops,
        "target_metrics": target_metrics,
    }


def build_graph_visualization_payload(
    db: Session,
    *,
    focus_entity_id: UUID | None = None,
    max_nodes: int = 60,
) -> dict:
    """Compute deterministic 2D layout coordinates and graph payload for the frontend."""
    graph, _ = build_networkx_graph(db)

    if focus_entity_id is not None:
        focus_key = str(focus_entity_id)
        if focus_key in graph:
            undirected = graph.to_undirected()
            ego_nodes = set(nx.ego_graph(undirected, focus_key, radius=2).nodes())
            graph = graph.subgraph(list(ego_nodes)[:max_nodes]).copy()

    if graph.number_of_nodes() > max_nodes:
        # Keep highest-degree nodes for clean UI rendering
        top_nodes = sorted(graph.degree(), key=lambda x: x[1], reverse=True)[:max_nodes]
        graph = graph.subgraph([n for n, _ in top_nodes]).copy()

    n_nodes = graph.number_of_nodes()
    if n_nodes == 0:
        return {
            "nodes": [],
            "edges": [],
            "stats": {
                "node_count": 0,
                "edge_count": 0,
                "direct_edges": 0,
                "inferred_edges": 0,
                "connected_components": 0,
            },
        }

    if n_nodes == 1:
        only_node = next(iter(graph.nodes()))
        pos = {only_node: (0.0, 0.0)}
    else:
        pos = nx.spring_layout(graph, seed=42, k=1.2 / (n_nodes**0.5))

    # Normalize layout coordinates into [100, 900] x [80, 520] SVG viewBox
    xs = [float(p[0]) for p in pos.values()]
    ys = [float(p[1]) for p in pos.values()]
    min_x, max_x = min(xs), max(xs)
    min_y, max_y = min(ys), max(ys)
    span_x = max(max_x - min_x, 1e-6)
    span_y = max(max_y - min_y, 1e-6)

    degree_cent = nx.degree_centrality(graph) if n_nodes > 1 else {n: 0.0 for n in graph.nodes()}

    nodes_out = []
    for node_id, data in graph.nodes(data=True):
        raw_x, raw_y = pos[node_id]
        norm_x = 500.0 if max_x == min_x else 100.0 + ((float(raw_x) - min_x) / span_x) * 800.0
        norm_y = 300.0 if max_y == min_y else 80.0 + ((float(raw_y) - min_y) / span_y) * 440.0
        nodes_out.append(
            {
                "id": node_id,
                "entity_type": data.get("entity_type", "unknown"),
                "label": data.get("display_masked", node_id[:8]),
                "verification_status": data.get("verification_status", "unverified"),
                "risk_flag_count": int(data.get("risk_flag_count", 0)),
                "degree": int(graph.degree(node_id)),
                "centrality": round(float(degree_cent.get(node_id, 0.0)), 4),
                "x": round(norm_x, 1),
                "y": round(norm_y, 1),
            }
        )

    edges_out = []
    direct_count = 0
    inferred_count = 0
    for src, tgt, edata in graph.edges(data=True):
        cat = edata.get("edge_category", "direct_evidence")
        if cat == "direct_evidence":
            direct_count += 1
        else:
            inferred_count += 1
        edges_out.append(
            {
                "source": src,
                "target": tgt,
                "relation_type": edata.get("relation_type", "paid"),
                "edge_category": cat,
                "weight": float(edata.get("weight", 1.0)),
                "confidence": float(edata.get("confidence", 0.5)),
                "provenance": edata.get("provenance", "unknown"),
                "tx_count": int(edata.get("tx_count", 1)),
            }
        )

    components = nx.number_connected_components(graph.to_undirected())
    return {
        "nodes": nodes_out,
        "edges": edges_out,
        "stats": {
            "node_count": n_nodes,
            "edge_count": len(edges_out),
            "direct_edges": direct_count,
            "inferred_edges": inferred_count,
            "connected_components": components,
        },
    }
