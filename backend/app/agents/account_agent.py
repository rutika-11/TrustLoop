"""Account Intelligence Agent: entity heuristics, shared reports, and provenance."""

import time

from app.agents.base import AgentContext, AgentResult, BaseAgent
from app.services.intelligence_service import get_entity_intelligence
from app.services.rule_engine import evaluate_entity_rules


class AccountIntelligenceAgent(BaseAgent):
    """Evaluates sender/receiver identifiers, shared report history, and provenance."""

    name = "AccountIntelligenceAgent"
    stage = "specialist_account"

    async def run(self, context: AgentContext) -> AgentResult:
        started = time.perf_counter()

        rule_hits, entity_rule_score, entity_meta = evaluate_entity_rules(
            identifier=context.receiver_identifier,
            entity_type=context.receiver_type,
            ifsc_code=context.ifsc_code,
            claimed_name=context.receiver_name,
        )

        receiver_intel = (
            get_entity_intelligence(context.db, context.receiver_entity_id)
            if context.receiver_entity_id is not None
            else {}
        )
        sender_intel = (
            get_entity_intelligence(context.db, context.sender_entity_id)
            if context.sender_entity_id is not None
            else {}
        )

        unverified_reports = int(receiver_intel.get("unverified_report_count", 0))
        corroborated_reports = int(receiver_intel.get("corroborated_report_count", 0))
        prior_rx_count = int(receiver_intel.get("prior_tx_as_receiver", 0))

        evidence: list[dict] = [
            {
                "signal": hit.rule_id,
                "severity": hit.severity,
                "detail": hit.detail,
                "data_source": "rule_engine",
            }
            for hit in rule_hits
        ]

        intel_score = 0.0
        if corroborated_reports > 0:
            pts = min(35.0 + 10.0 * (corroborated_reports - 1), 60.0)
            intel_score += pts
            evidence.append(
                {
                    "signal": "ENT_CORROBORATED_REPORTS",
                    "severity": "high",
                    "detail": (
                        f"Receiver entity has {corroborated_reports} moderator-corroborated "
                        "report(s) in TrustLoop shared intelligence."
                    ),
                    "data_source": "shared_intelligence",
                }
            )

        if unverified_reports > 0:
            # Unverified community reports are surfaced as caution signals, NEVER confirmed fraud
            pts = min(10.0 * unverified_reports, 22.0)
            intel_score += pts
            evidence.append(
                {
                    "signal": "ENT_UNVERIFIED_COMMUNITY_REPORTS",
                    "severity": "medium",
                    "detail": (
                        f"Receiver entity has {unverified_reports} unverified community report(s). "
                        "Unverified reports are not treated as confirmed fraud."
                    ),
                    "data_source": "community_unverified",
                }
            )

        for ev in receiver_intel.get("recent_evidence", []):
            evidence.append(
                {
                    "signal": f"EVIDENCE_{ev['evidence_type'].upper()}",
                    "severity": "low",
                    "detail": f"{ev['summary']} (source: {ev['source_label']})",
                    "data_source": ev["source_label"],
                }
            )

        if not evidence:
            evidence.append(
                {
                    "signal": "ENT_NO_PRIOR_REPORTS",
                    "severity": "info",
                    "detail": (
                        "Receiver identifier passed syntactic format checks and has no prior "
                        "reports in TrustLoop. Absence of reports does not guarantee legitimacy."
                    ),
                    "data_source": "shared_intelligence",
                }
            )

        combined_score = round(min(entity_rule_score + intel_score, 100.0), 2)
        if corroborated_reports > 0:
            combined_score = max(combined_score, 65.0)

        limitations = [
            "TrustLoop does not have live bank/NPCI KYC or RBI account-holder verification access.",
            "Syntactic validity of a UPI ID or account number does not verify the account owner's identity.",
        ]
        if unverified_reports > 0 and corroborated_reports == 0:
            limitations.append(
                "Community reports on this entity are currently unverified and awaiting corroboration."
            )

        confidence = 0.82 if corroborated_reports > 0 else (0.65 if rule_hits else 0.52)
        elapsed_ms = int((time.perf_counter() - started) * 1000)

        return AgentResult(
            agent_name=self.name,
            stage=self.stage,
            status="completed",
            risk_contribution=combined_score,
            confidence=confidence,
            data_source="shared_intelligence+rule_engine",
            evidence=evidence,
            limitations=limitations,
            output_payload={
                "entity_rule_score": entity_rule_score,
                "shared_intel_score": round(intel_score, 2),
                "receiver_meta": entity_meta,
                "receiver_intelligence": receiver_intel,
                "sender_intelligence": sender_intel,
                "prior_tx_as_receiver": prior_rx_count,
            },
            execution_ms=elapsed_ms,
        )
