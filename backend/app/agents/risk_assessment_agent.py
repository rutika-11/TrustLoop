"""Risk Assessment Agent: consolidates specialist findings into explainable risk output."""

import time

from app.agents.base import AgentContext, AgentResult, BaseAgent
from app.services.llm_client import generate_risk_narrative

BASE_WEIGHTS: dict[str, float] = {
    "TransactionAnalysisAgent": 0.45,
    "AccountIntelligenceAgent": 0.35,
    "FraudNetworkAgent": 0.20,
}


def classify_risk_level(score: float) -> str:
    """Map 0..100 numeric score to clear risk category."""
    if score >= 75.0:
        return "critical"
    if score >= 50.0:
        return "high"
    if score >= 25.0:
        return "medium"
    return "low"


def build_recommendations(
    risk_level: str,
    specialist_results: list[AgentResult],
) -> list[dict[str, str]]:
    """Generate evidence-backed preventive recommendations."""
    recs: list[dict[str, str]] = []
    signals = {
        ev.get("signal", "")
        for res in specialist_results
        for ev in res.evidence
    }

    if risk_level in ("high", "critical"):
        recs.append(
            {
                "priority": "high",
                "title": "Pause or avoid transferring funds",
                "detail": "Multiple risk indicators were triggered. Do not authorize or approve collect requests until independently verified through an official channel.",
            }
        )

    if any("IMPERSONATION" in s or "HIGH_RISK_CLAIMED_NAME" in s for s in signals):
        recs.append(
            {
                "priority": "high",
                "title": "Verify through official bank/merchant channels",
                "detail": "Legitimate banks, regulators (RBI), and customer support teams never ask you to transfer money or approve a UPI collect request to receive a refund or complete KYC.",
            }
        )

    if any("KEYWORD_REFUND" in s or "KEYWORD_LOTTERY" in s or "KEYWORD_KYC" in s for s in signals):
        recs.append(
            {
                "priority": "high",
                "title": "Do not enter your UPI PIN to receive money",
                "detail": "Entering a UPI PIN is only required to send money, never to receive a refund, cashback, or prize.",
            }
        )

    if any("BURST_FREQUENCY" in s or "ELEVATED_FREQUENCY" in s for s in signals):
        recs.append(
            {
                "priority": "medium",
                "title": "Review recent 24-hour transfer activity",
                "detail": "Rapid consecutive transfers are common in multi-step task scams. Check your bank statement and freeze the channel if any transfer was coerced.",
            }
        )

    if any("CORROBORATED" in s or "DIRECT_LINK_TO_FLAGGED" in s for s in signals):
        recs.append(
            {
                "priority": "high",
                "title": "Report and block suspicious counterparty",
                "detail": "If you were solicited or defrauded, preserve transaction IDs/screenshots and report via India's National Cyber Crime Portal (1930 / cybercrime.gov.in) or your local authority.",
            }
        )

    if not recs:
        recs.append(
            {
                "priority": "low",
                "title": "Confirm recipient identity before sending",
                "detail": "No strong scam indicators were detected in the provided inputs, but always verify the recipient's registered name in your payment app before confirming.",
            }
        )

    return recs


class RiskAssessmentAgent(BaseAgent):
    """Synthesizes specialist agent outputs into a final score, provenance, and recommendations."""

    name = "RiskAssessmentAgent"
    stage = "synthesis"

    async def synthesize(
        self,
        context: AgentContext,
        specialist_results: list[AgentResult],
    ) -> AgentResult:
        started = time.perf_counter()

        active_results = [r for r in specialist_results if r.status == "completed"]
        failed_results = [r for r in specialist_results if r.status != "completed"]

        def _effective_weight(res: AgentResult) -> float:
            if res.agent_name == "FraudNetworkAgent" and res.risk_contribution == 0.0:
                # A brand-new isolated entity with no network signal should not dilute
                # strong transaction or impersonation findings.
                return 0.05
            return BASE_WEIGHTS.get(res.agent_name, 0.2)

        total_weight = sum(_effective_weight(r) for r in active_results)
        if total_weight <= 0:
            overall_score = 0.0
            confidence = 0.2
        else:
            weighted_sum = sum(
                r.risk_contribution * _effective_weight(r)
                for r in active_results
            )
            overall_score = round(min(weighted_sum / total_weight, 100.0), 2)
            confidence = round(
                sum(
                    r.confidence * _effective_weight(r)
                    for r in active_results
                )
                / total_weight,
                2,
            )

        risk_level = classify_risk_level(overall_score)
        recommendations = build_recommendations(risk_level, active_results)

        limitations: list[str] = []
        for res in specialist_results:
            for lim in res.limitations:
                if lim not in limitations:
                    limitations.append(lim)
        if failed_results:
            failed_names = ", ".join(r.agent_name for r in failed_results)
            limitations.append(
                f"Degraded execution: {failed_names} did not complete; weights were rebalanced across available agents."
            )
            confidence = round(max(confidence - 0.15, 0.15), 2)

        # Determine verification status honestly
        has_corroborated = any(
            ev.get("signal") == "ENT_CORROBORATED_REPORTS"
            for r in active_results
            for ev in r.evidence
        )
        verification_status = "corroborated_signal_present" if has_corroborated else "unverified"

        score_breakdown = {
            r.agent_name: {
                "score": r.risk_contribution,
                "weight": BASE_WEIGHTS.get(r.agent_name, 0.2),
                "confidence": r.confidence,
                "status": r.status,
                "data_source": r.data_source,
            }
            for r in specialist_results
        }

        deterministic_summary = (
            f"TrustLoop assessed this {context.channel.upper()} transfer of "
            f"{context.currency} {context.amount:,.2f} with an overall risk score of "
            f"{overall_score:.1f}/100 ({risk_level.upper()}). "
            f"Assessment combines {len(active_results)} specialist agent(s) "
            f"(verification status: {verification_status})."
        )

        # Optional backend-only Gemini narrative (never changes numeric score)
        prompt_lines = [
            f"Transaction: {context.currency} {context.amount:.2f} via {context.channel.upper()}",
            f"Score: {overall_score:.1f}/100 ({risk_level})",
            "Key evidence:",
        ]
        for r in active_results:
            for ev in r.evidence[:3]:
                prompt_lines.append(f"- [{r.agent_name}] ({ev.get('severity')}): {ev.get('detail')}")

        narrative, ai_mode = await generate_risk_narrative("\n".join(prompt_lines))
        executive_summary = narrative or deterministic_summary

        elapsed_ms = int((time.perf_counter() - started) * 1000)
        return AgentResult(
            agent_name=self.name,
            stage=self.stage,
            status="completed",
            risk_contribution=overall_score,
            confidence=confidence,
            data_source=f"risk_synthesis+{ai_mode}",
            evidence=[
                {
                    "signal": f"RISK_LEVEL_{risk_level.upper()}",
                    "severity": "high" if risk_level in ("high", "critical") else "info",
                    "detail": deterministic_summary,
                    "data_source": "risk_synthesis",
                }
            ],
            limitations=limitations,
            output_payload={
                "overall_score": overall_score,
                "risk_level": risk_level,
                "confidence": confidence,
                "verification_status": verification_status,
                "ai_mode": ai_mode,
                "executive_summary": executive_summary,
                "score_breakdown": score_breakdown,
                "recommendations": recommendations,
            },
            execution_ms=elapsed_ms,
        )

    async def run(self, context: AgentContext) -> AgentResult:
        return await self.synthesize(context, [])
