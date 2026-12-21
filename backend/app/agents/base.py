"""Base contracts and data structures for TrustLoop's multi-agent system."""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy.orm import Session


@dataclass
class AgentEvidence:
    """Single explainable piece of evidence produced by an agent."""

    signal: str
    severity: str  # info | low | medium | high
    detail: str
    data_source: str


@dataclass
class AgentResult:
    """Structured output returned by every specialized agent."""

    agent_name: str
    stage: str
    status: str  # completed | failed | partial
    risk_contribution: float  # 0..100 normalized score for this domain
    confidence: float  # 0..1
    data_source: str
    evidence: list[dict[str, Any]] = field(default_factory=list)
    limitations: list[str] = field(default_factory=list)
    output_payload: dict[str, Any] = field(default_factory=dict)
    execution_ms: int = 0


@dataclass
class AgentContext:
    """Shared immutable-by-convention context passed to specialized agents."""

    analysis_id: UUID
    user_id: UUID
    db: Session
    amount: float
    currency: str
    channel: str
    transaction_time: datetime
    frequency_24h: int
    sender_identifier: str
    sender_type: str
    receiver_identifier: str
    receiver_type: str
    ifsc_code: str | None = None
    receiver_name: str | None = None
    description: str | None = None
    supporting_notes: str | None = None
    sender_entity_id: UUID | None = None
    receiver_entity_id: UUID | None = None
    input_snapshot: dict[str, Any] = field(default_factory=dict)


class BaseAgent(ABC):
    """Abstract base class for all TrustLoop backend agents."""

    name: str
    stage: str

    @abstractmethod
    async def run(self, context: AgentContext) -> AgentResult:
        """Execute the agent's analysis and return a structured AgentResult."""
