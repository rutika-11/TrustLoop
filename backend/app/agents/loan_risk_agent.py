"""Loan Risk Assessment Agent: synthesizes loan security agents into an explainable report."""

import time

from app.agents.base import AgentResult, BaseAgent, LoanAgentContext
from app.agents.risk_assessment_agent import classify_risk_level
from app.services.llm_client import generate_risk_narrative

LOAN_WEIGHTS: dict[str, float] = {
    "LendingPartnerVerificationAgent": 0.25,
    "PermissionAnalysisAgent": 0.25,
    "FinancialTermsAgent": 0.30,
    "PrivacyAnalysisAgent": 0.20,
}


def _build_loan_recommendations(risk_level: str, results: list[AgentResult]) -> list[dict[str, str]]:
    recs: list[dict[str, str]] = []
    signals = {ev.get("signal", "") for r in results for ev in r.evidence}

    if risk_level in ("high", "critical"):
        recs.append(
            {
                "priority": "high",
                "title": "Do not install or share documents yet",
                "detail": "Multiple high-risk indicators were detected across permissions, terms, privacy, or lender domain alignment.",
            }
        )

    if any(s.startswith("PERM_EXCESSIVE_") or s == "PERM_HARASSMENT_BUNDLE" for s in signals):
        recs.append(
            {
                "priority": "high",
                "title": "Deny contacts, call-log, and gallery permissions",
                "detail": "Legitimate digital lenders do not require your contacts or call logs. Revoke these permissions or uninstall the app.",
            }
        )

    if any("ADVANCE_FEE" in s or "BEFORE_DISBURSAL" in s or "SECURITY_DEPOSIT" in s for s in signals):
        recs.append(
            {
                "priority": "high",
                "title": "Never pay upfront fees before loan disbursal",
                "detail": "Requests for processing fees, insurance, or security deposits before disbursing a loan are a hallmark of advance-fee fraud.",
            }
        )

    if any("EXTREME_EFFECTIVE_APR" in s or "ULTRA_SHORT_TENURE" in s for s in signals):
        recs.append(
            {
                "priority": "medium",
                "title": "Request a written Key Fact Statement (KFS)",
                "detail": "Confirm the annualized APR, exact net disbursed amount, and late-fee cap in a written KFS before accepting.",
            }
        )

    if any("DOMAIN_MISMATCH" in s or "NOT_IN_LOCAL_CATALOG" in s for s in signals):
        recs.append(
            {
                "priority": "medium",
                "title": "Verify NBFC registration independently",
                "detail": "Cross-check the lender's exact legal name and official domain on the RBI registered NBFC directory (rbi.org.in).",
            }
        )

    if not recs:
        recs.append(
            {
                "priority": "low",
                "title": "Keep copies of the Key Fact Statement & privacy terms",
                "detail": "No severe red flags were triggered in the provided details, but always retain written loan disclosures.",
            }
        )

    return recs


class LoanRiskAssessmentAgent(BaseAgent):
    """Combines Loan Security specialist outputs into a calibrated, transparent report."""

    name = "LoanRiskAssessmentAgent"
    stage = "synthesis"

    async def synthesize(
        self,
        context: LoanAgentContext,
        specialist_results: list[AgentResult],
    ) -> AgentResult:
        started = time.perf_counter()

        active = [r for r in specialist_results if r.status == "completed"]
        failed = [r for r in specialist_results if r.status != "completed"]

        def _effective_weight(res: AgentResult) -> float:
            # If a domain had no user inputs at all (e.g. no privacy text or no permissions),
            # reduce its weight so missing information never dilutes real findings or fakes safety.
            missing = res.output_payload.get("missing_information") or []
            if res.agent_name == "PermissionAnalysisAgent" and not context.permissions:
                return 0.05
            if res.agent_name == "PrivacyAnalysisAgent" and missing:
                return 0.05
            return LOAN_WEIGHTS.get(res.agent_name, 0.25)

        total_weight = sum(_effective_weight(r) for r in active)
        if total_weight <= 0:
            overall_score = 0.0
            confidence = 0.25
        else:
            overall_score = round(
                min(
                    sum(r.risk_contribution * _effective_weight(r) for r in active) / total_weight,
                    100.0,
                ),
                2,
            )
            confidence = round(
                sum(r.confidence * _effective_weight(r) for r in active) / total_weight,
                2,
            )

        risk_level = classify_risk_level(overall_score)
        recommendations = _build_loan_recommendations(risk_level, active)

        missing_information: list[str] = []
        limitations: list[str] = []
        lender_verification_status = "unavailable"
        for res in specialist_results:
            for m in res.output_payload.get("missing_information") or []:
                if m not in missing_information:
                    missing_information.append(m)
            for lim in res.limitations:
                if lim not in limitations:
                    limitations.append(lim)
            if res.agent_name == "LendingPartnerVerificationAgent":
                lender_verification_status = str(
                    res.output_payload.get("lender_verification_status", "unavailable")
                )

        if failed:
            limitations.append(
                f"Degraded execution: {', '.join(r.agent_name for r in failed)} did not complete."
            )
            confidence = round(max(confidence - 0.15, 0.15), 2)

        score_breakdown = {
            r.agent_name: {
                "score": r.risk_contribution,
                "weight": round(_effective_weight(r), 2),
                "confidence": r.confidence,
                "status": r.status,
                "data_source": r.data_source,
            }
            for r in specialist_results
        }

        deterministic_summary = (
            f"TrustLoop evaluated '{context.app_name}' with an overall risk score of "
            f"{overall_score:.1f}/100 ({risk_level.upper()}). "
            f"Lender verification status: {lender_verification_status}. "
            f"Assessment is based on user-submitted details and local rule/math checks; "
            f"missing information is disclosed separately and not treated as proof of fraud."
        )

        prompt_lines = [
            f"Loan App: {context.app_name}",
            f"Score: {overall_score:.1f}/100 ({risk_level})",
            f"Lender verification status: {lender_verification_status}",
            "Key evidence:",
        ]
        for r in active:
            for ev in r.evidence[:2]:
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
            data_source=f"loan_risk_synthesis+{ai_mode}",
            evidence=[
                {
                    "signal": f"LOAN_RISK_{risk_level.upper()}",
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
                "lender_verification_status": lender_verification_status,
                "missing_information": missing_information,
                "ai_mode": ai_mode,
                "executive_summary": executive_summary,
                "score_breakdown": score_breakdown,
                "recommendations": recommendations,
            },
            execution_ms=elapsed_ms,
        )

    async def run(self, context: LoanAgentContext) -> AgentResult:
        return await self.synthesize(context, [])
