"""NetworkX Fraud Relationship Graph endpoints."""

from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.exceptions import AppError
from app.db.session import get_db
from app.models.fraud import FinancialEntity
from app.models.user import User
from app.schemas.fraud import NetworkGraphResponse
from app.services.graph_service import build_graph_visualization_payload
from app.services.intelligence_service import get_entity_intelligence

router = APIRouter(prefix="/network", tags=["Fraud Network"])


@router.get(
    "/graph",
    response_model=NetworkGraphResponse,
    summary="Fetch NetworkX entity relationship graph with layout coordinates",
)
def get_network_graph(
    focus_entity_id: UUID | None = Query(default=None),
    max_nodes: int = Query(default=50, ge=5, le=120),
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> NetworkGraphResponse:
    """Return masked entity nodes, direct/inferred edges, and NetworkX metrics."""
    payload = build_graph_visualization_payload(
        db,
        focus_entity_id=focus_entity_id,
        max_nodes=max_nodes,
    )
    return NetworkGraphResponse(**payload)


@router.get(
    "/entity/{entity_id}",
    summary="Inspect shared intelligence and ego-network for a financial entity",
)
def get_entity_network_detail(
    entity_id: UUID,
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Return masked entity intelligence + ego-graph around that entity."""
    entity = db.get(FinancialEntity, entity_id)
    if entity is None:
        raise AppError("Entity not found.", status_code=status.HTTP_404_NOT_FOUND, code="not_found")
    intel = get_entity_intelligence(db, entity_id)
    ego = build_graph_visualization_payload(db, focus_entity_id=entity_id, max_nodes=35)
    return {
        "entity": intel,
        "graph": ego,
    }
