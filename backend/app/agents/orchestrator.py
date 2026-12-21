"""Central Orchestrator Agent: coordinates specialist agents and persists real execution traces."""

import asyncio
from datetime import datetime, timezone
import logging
import time
from uuid import UUID

from app.agents.account_agent import AccountIntelligenceAgent
from app.agents.base import AgentContext, AgentResult, LoanAgentContext
from app.agents.financial_terms_agent import FinancialTermsAgent
from app.agents.lender_agent import LendingPartnerVerificationAgent
from app.agents.loan_risk_agent import LoanRiskAssessmentAgent
from app.agents.network_agent import FraudNetworkAgent
from app.agents.permission_agent import PermissionAnalysisAgent
from app.agents.privacy_agent import PrivacyAnalysisAgent
from app.agents.risk_assessment_agent import RiskAssessmentAgent
from app.agents.transaction_agent import TransactionAnalysisAgent
from app.core.config import get_settings
from app.models.analysis import AgentRun, Analysis, RiskReport
from app.models.fraud import Transaction
from app.models.loan import LoanApp, LoanDocument
from app.models.system import AuditLog, Notification
from app.schemas.fraud import FraudAnalyzeRequest
from app.schemas.loan import LoanAnalyzeRequest
from app.services.document_parser import ParsedDocument
from app.services.intelligence_service import (
    record_transaction_relationships,
    upsert_financial_entity,
)
from app.services.url_fetcher import safe_fetch_url_text

logger = logging.getLogger(__name__)


class CentralOrchestratorAgent:
    """Coordinates the Financial Fraud multi-agent pipeline and persists all real outputs."""

    name = "CentralOrchestratorAgent"

    def __init__(
        self,
        specialists: list | None = None,
        risk_agent: RiskAssessmentAgent | None = None,
    ) -> None:
        self.specialists = specialists or [
            TransactionAnalysisAgent(),
            AccountIntelligenceAgent(),
            FraudNetworkAgent(),
        ]
        self.risk_agent = risk_agent or RiskAssessmentAgent()

    async def _run_specialist_safe(self, agent, context: AgentContext) -> AgentResult:
        """Execute a specialist agent and convert unexpected exceptions into a failed AgentResult."""
        started = time.perf_counter()
        try:
            return await agent.run(context)
        except Exception as exc:
            logger.exception("Specialist agent %s failed: %s", agent.name, exc)
            elapsed_ms = int((time.perf_counter() - started) * 1000)
            return AgentResult(
                agent_name=agent.name,
                stage=getattr(agent, "stage", "specialist"),
                status="failed",
                risk_contribution=0.0,
                confidence=0.0,
                data_source="agent_error",
                evidence=[
                    {
                        "signal": "AGENT_EXECUTION_ERROR",
                        "severity": "info",
                        "detail": f"{agent.name} encountered an internal error ({exc.__class__.__name__}).",
                        "data_source": "orchestrator",
                    }
                ],
                limitations=[f"{agent.name} failed during execution and was excluded from scoring."],
                output_payload={"error": str(exc)},
                execution_ms=elapsed_ms,
            )

    async def analyze_transaction(
        self,
        *,
        db,
        user_id: UUID,
        payload: FraudAnalyzeRequest,
    ) -> Analysis:
        """Run end-to-end Financial Fraud multi-agent analysis and persist results."""
        orch_started = time.perf_counter()
        settings = get_settings()

        # 1. Upsert masked sender & receiver FinancialEntity nodes
        sender_meta = {"channel": payload.channel}
        receiver_meta = {"channel": payload.channel}
        if payload.receiver_type == "upi_id" and "@" in payload.receiver_identifier:
            receiver_meta["psp_handle"] = payload.receiver_identifier.split("@", 1)[1].lower()
        if payload.ifsc_code:
            receiver_meta["ifsc_bank_prefix"] = payload.ifsc_code.strip().upper()[:4]

        sender_entity = upsert_financial_entity(
            db,
            identifier=payload.sender_identifier,
            entity_type=payload.sender_type,
            metadata_updates=sender_meta,
        )
        receiver_entity = upsert_financial_entity(
            db,
            identifier=payload.receiver_identifier,
            entity_type=payload.receiver_type,
            metadata_updates=receiver_meta,
        )

        # 2. Create parent Analysis record
        analysis = Analysis(
            user_id=user_id,
            module="financial_fraud",
            status="running",
            input_summary={
                "amount": float(payload.amount),
                "currency": payload.currency,
                "channel": payload.channel,
                "sender_masked": sender_entity.display_masked,
                "receiver_masked": receiver_entity.display_masked,
                "receiver_type": payload.receiver_type,
                "frequency_24h": payload.frequency_24h,
            },
            demo_mode=settings.demo_mode,
            ai_mode=settings.ai_mode,
        )
        db.add(analysis)
        db.flush()

        # 3. Record direct & inferred relationships BEFORE NetworkAgent runs
        record_transaction_relationships(
            db,
            sender_entity=sender_entity,
            receiver_entity=receiver_entity,
            amount=float(payload.amount),
            analysis_id=analysis.id,
        )

        # 4. Build shared AgentContext
        context = AgentContext(
            analysis_id=analysis.id,
            user_id=user_id,
            db=db,
            amount=float(payload.amount),
            currency=payload.currency,
            channel=payload.channel,
            transaction_time=payload.transaction_time,
            frequency_24h=payload.frequency_24h,
            sender_identifier=sender_entity.display_masked,
            sender_type=payload.sender_type,
            receiver_identifier=payload.receiver_identifier,
            receiver_type=payload.receiver_type,
            ifsc_code=payload.ifsc_code,
            receiver_name=payload.receiver_name,
            description=payload.description,
            supporting_notes=payload.supporting_notes,
            sender_entity_id=sender_entity.id,
            receiver_entity_id=receiver_entity.id,
            input_snapshot=analysis.input_summary,
        )

        # 5. Execute specialist agents concurrently (safe against individual failures)
        specialist_results = await asyncio.gather(
            *(self._run_specialist_safe(agent, context) for agent in self.specialists)
        )

        # 6. Synthesize final assessment via RiskAssessmentAgent
        synthesis_result = await self.risk_agent.synthesize(context, list(specialist_results))
        synth_payload = synthesis_result.output_payload

        overall_score = float(synth_payload["overall_score"])
        risk_level = str(synth_payload["risk_level"])
        confidence = float(synth_payload["confidence"])
        actual_ai_mode = str(synth_payload["ai_mode"])

        # 7. Persist Transaction record
        tx_features = {}
        for res in specialist_results:
            if res.agent_name == "TransactionAnalysisAgent":
                tx_features = res.output_payload.get("extracted_features", {})
                break

        tx_record = Transaction(
            analysis_id=analysis.id,
            user_id=user_id,
            sender_entity_id=sender_entity.id,
            receiver_entity_id=receiver_entity.id,
            amount=float(payload.amount),
            currency=payload.currency,
            channel=payload.channel,
            transaction_time=payload.transaction_time,
            frequency_24h=payload.frequency_24h,
            description=payload.description,
            features=tx_features,
        )
        db.add(tx_record)

        # Increment entity risk_flag_count only when score is high/critical
        if risk_level in ("high", "critical"):
            receiver_entity.risk_flag_count += 1

        # 8. Persist real AgentRun records (orchestrator + specialists + risk synthesis)
        orch_elapsed = int((time.perf_counter() - orch_started) * 1000)
        orch_run = AgentRun(
            analysis_id=analysis.id,
            agent_name=self.name,
            stage="orchestration",
            status="completed",
            input_snapshot=analysis.input_summary,
            output_payload={
                "dispatched_agents": [a.name for a in self.specialists] + [self.risk_agent.name],
                "completed_specialists": sum(1 for r in specialist_results if r.status == "completed"),
                "failed_specialists": sum(1 for r in specialist_results if r.status != "completed"),
            },
            evidence=[
                {
                    "signal": "ORCH_PIPELINE_EXECUTED",
                    "severity": "info",
                    "detail": f"Coordinated {len(specialist_results)} specialist agents and 1 synthesis agent.",
                    "data_source": "orchestrator",
                }
            ],
            risk_contribution=overall_score,
            confidence=confidence,
            data_source="orchestrator",
            limitations=[],
            execution_ms=orch_elapsed,
        )
        db.add(orch_run)

        for res in [*specialist_results, synthesis_result]:
            db.add(
                AgentRun(
                    analysis_id=analysis.id,
                    agent_name=res.agent_name,
                    stage=res.stage,
                    status=res.status,
                    input_snapshot=analysis.input_summary,
                    output_payload=res.output_payload,
                    evidence=res.evidence,
                    risk_contribution=res.risk_contribution,
                    confidence=res.confidence,
                    data_source=res.data_source,
                    limitations=res.limitations,
                    execution_ms=res.execution_ms,
                )
            )

        # 9. Persist consolidated RiskReport
        report = RiskReport(
            analysis_id=analysis.id,
            title=f"Financial Fraud Risk Assessment — {receiver_entity.display_masked}",
            executive_summary=synth_payload["executive_summary"],
            score_breakdown=synth_payload["score_breakdown"],
            recommendations=synth_payload["recommendations"],
            limitations=synthesis_result.limitations,
            provenance_summary={
                "verification_status": synth_payload["verification_status"],
                "ai_mode": actual_ai_mode,
                "demo_mode": settings.demo_mode,
                "data_sources": sorted({r.data_source for r in [*specialist_results, synthesis_result]}),
            },
        )
        db.add(report)

        # 10. Create alert notification on high/critical detections
        if risk_level in ("high", "critical"):
            db.add(
                Notification(
                    user_id=user_id,
                    severity="critical" if risk_level == "critical" else "warning",
                    title=f"{risk_level.capitalize()} Risk Payment Detected ({overall_score:.0f}/100)",
                    body=(
                        f"Transfer of {payload.currency} {float(payload.amount):,.2f} to "
                        f"{receiver_entity.display_masked} scored {overall_score:.1f}/100."
                    ),
                    link_path="/fraud-detection",
                )
            )

        db.add(
            AuditLog(
                actor_id=user_id,
                action="fraud.analysis.completed",
                resource_type="analysis",
                resource_id=str(analysis.id),
                details={
                    "overall_score": overall_score,
                    "risk_level": risk_level,
                    "ai_mode": actual_ai_mode,
                },
            )
        )

        # Finalize Analysis row
        analysis.status = "completed"
        analysis.ai_mode = actual_ai_mode
        analysis.overall_score = overall_score
        analysis.risk_level = risk_level
        analysis.confidence = confidence
        analysis.completed_at = datetime.now(timezone.utc)

        db.commit()
        db.refresh(analysis)
        return analysis

    async def analyze_loan_app(
        self,
        *,
        db,
        user_id: UUID,
        payload: LoanAnalyzeRequest,
        parsed_document: ParsedDocument | None = None,
    ) -> Analysis:
        """Run end-to-end Loan App Security multi-agent analysis and persist results."""
        orch_started = time.perf_counter()
        settings = get_settings()

        # Optional SSRF-safe URL fetch before dispatching specialist agents
        url_fetch_meta: dict = {}
        fetched_url_text: str | None = None
        if payload.website_url:
            fetch_res = await safe_fetch_url_text(payload.website_url)
            url_fetch_meta = {
                "requested_url": fetch_res.requested_url,
                "final_url": fetch_res.final_url,
                "domain": fetch_res.domain,
                "is_https": fetch_res.is_https,
                "fetched": fetch_res.fetched,
                "status_code": fetch_res.status_code,
                "page_title": fetch_res.page_title,
                "blocked_reason": fetch_res.blocked_reason,
            }
            if fetch_res.extracted_text:
                fetched_url_text = fetch_res.extracted_text

        analysis = Analysis(
            user_id=user_id,
            module="loan_security",
            status="running",
            input_summary={
                "app_name": payload.app_name,
                "claimed_lender": payload.claimed_lender,
                "website_url": payload.website_url,
                "permission_count": len(payload.permissions),
                "has_document": parsed_document is not None,
            },
            demo_mode=settings.demo_mode,
            ai_mode=settings.ai_mode,
        )
        db.add(analysis)
        db.flush()

        doc_text = parsed_document.extracted_text if parsed_document else None
        loan_context = LoanAgentContext(
            analysis_id=analysis.id,
            user_id=user_id,
            db=db,
            app_name=payload.app_name,
            package_name=payload.package_name,
            website_url=payload.website_url,
            claimed_lender=payload.claimed_lender,
            registration_id=payload.registration_id,
            permissions=payload.permissions,
            stated_interest_rate=payload.stated_interest_rate,
            processing_fee_pct=payload.processing_fee_pct,
            tenure_days=payload.tenure_days,
            principal_amount=payload.principal_amount,
            privacy_policy_text=payload.privacy_policy_text,
            terms_text=payload.terms_text,
            document_text=doc_text,
            fetched_url_text=fetched_url_text,
            url_fetch_meta=url_fetch_meta,
            input_snapshot=analysis.input_summary,
        )

        loan_specialists = [
            LendingPartnerVerificationAgent(),
            PermissionAnalysisAgent(),
            FinancialTermsAgent(),
            PrivacyAnalysisAgent(),
        ]
        specialist_results = await asyncio.gather(
            *(self._run_specialist_safe(agent, loan_context) for agent in loan_specialists)
        )

        loan_risk_agent = LoanRiskAssessmentAgent()
        synthesis_result = await loan_risk_agent.synthesize(loan_context, list(specialist_results))
        synth_payload = synthesis_result.output_payload

        overall_score = float(synth_payload["overall_score"])
        risk_level = str(synth_payload["risk_level"])
        confidence = float(synth_payload["confidence"])
        actual_ai_mode = str(synth_payload["ai_mode"])

        matched_lender_id = None
        for res in specialist_results:
            if res.agent_name == "LendingPartnerVerificationAgent":
                raw_lid = res.output_payload.get("matched_lender_id")
                if raw_lid:
                    try:
                        matched_lender_id = UUID(str(raw_lid))
                    except ValueError:
                        matched_lender_id = None

        loan_app = LoanApp(
            analysis_id=analysis.id,
            user_id=user_id,
            app_name=payload.app_name,
            package_name=payload.package_name,
            website_url=payload.website_url,
            claimed_lender=payload.claimed_lender,
            matched_lender_id=matched_lender_id,
            permissions=payload.permissions,
            stated_interest_rate=payload.stated_interest_rate,
            processing_fee_pct=payload.processing_fee_pct,
            tenure_days=payload.tenure_days,
            principal_amount=payload.principal_amount,
            privacy_policy_text=payload.privacy_policy_text,
            terms_text=payload.terms_text,
        )
        db.add(loan_app)
        db.flush()

        if parsed_document is not None:
            db.add(
                LoanDocument(
                    loan_app_id=loan_app.id,
                    filename=parsed_document.filename,
                    file_type=parsed_document.file_type,
                    size_bytes=parsed_document.size_bytes,
                    sha256_hash=parsed_document.sha256_hash,
                    extracted_text=parsed_document.extracted_text,
                    parse_status=parsed_document.parse_status,
                )
            )

        orch_elapsed = int((time.perf_counter() - orch_started) * 1000)
        db.add(
            AgentRun(
                analysis_id=analysis.id,
                agent_name=self.name,
                stage="orchestration",
                status="completed",
                input_snapshot=analysis.input_summary,
                output_payload={
                    "dispatched_agents": [a.name for a in loan_specialists] + [loan_risk_agent.name],
                    "completed_specialists": sum(1 for r in specialist_results if r.status == "completed"),
                    "failed_specialists": sum(1 for r in specialist_results if r.status != "completed"),
                },
                evidence=[
                    {
                        "signal": "ORCH_LOAN_PIPELINE_EXECUTED",
                        "severity": "info",
                        "detail": f"Coordinated {len(specialist_results)} loan security agents and 1 synthesis agent.",
                        "data_source": "orchestrator",
                    }
                ],
                risk_contribution=overall_score,
                confidence=confidence,
                data_source="orchestrator",
                limitations=[],
                execution_ms=orch_elapsed,
            )
        )

        for res in [*specialist_results, synthesis_result]:
            db.add(
                AgentRun(
                    analysis_id=analysis.id,
                    agent_name=res.agent_name,
                    stage=res.stage,
                    status=res.status,
                    input_snapshot=analysis.input_summary,
                    output_payload=res.output_payload,
                    evidence=res.evidence,
                    risk_contribution=res.risk_contribution,
                    confidence=res.confidence,
                    data_source=res.data_source,
                    limitations=res.limitations,
                    execution_ms=res.execution_ms,
                )
            )

        db.add(
            RiskReport(
                analysis_id=analysis.id,
                title=f"Loan App Security Report — {payload.app_name}",
                executive_summary=synth_payload["executive_summary"],
                score_breakdown=synth_payload["score_breakdown"],
                recommendations=synth_payload["recommendations"],
                limitations=synthesis_result.limitations,
                provenance_summary={
                    "verification_status": synth_payload["lender_verification_status"],
                    "missing_information": synth_payload["missing_information"],
                    "ai_mode": actual_ai_mode,
                    "demo_mode": settings.demo_mode,
                    "data_sources": sorted({r.data_source for r in [*specialist_results, synthesis_result]}),
                },
            )
        )

        if risk_level in ("high", "critical"):
            db.add(
                Notification(
                    user_id=user_id,
                    severity="critical" if risk_level == "critical" else "warning",
                    title=f"{risk_level.capitalize()} Risk Loan App Detected ({overall_score:.0f}/100)",
                    body=f"Loan app '{payload.app_name}' scored {overall_score:.1f}/100.",
                    link_path=f"/reports/{analysis.id}",
                )
            )

        db.add(
            AuditLog(
                actor_id=user_id,
                action="loan.analysis.completed",
                resource_type="analysis",
                resource_id=str(analysis.id),
                details={"app_name": payload.app_name, "overall_score": overall_score, "risk_level": risk_level},
            )
        )

        analysis.status = "completed"
        analysis.ai_mode = actual_ai_mode
        analysis.overall_score = overall_score
        analysis.risk_level = risk_level
        analysis.confidence = confidence
        analysis.completed_at = datetime.now(timezone.utc)

        db.commit()
        db.refresh(analysis)
        return analysis
