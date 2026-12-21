"""Privacy Analysis Agent: inspects privacy policies for excessive collection & resale risks."""

import time

from app.agents.base import AgentResult, BaseAgent, LoanAgentContext

PRIVACY_RISK_PATTERNS: dict[str, tuple[str, float, str]] = {
    "contacts": ("PRIV_COLLECTS_CONTACTS", 24.0, "Policy references collecting user contacts or address book."),
    "call log": ("PRIV_COLLECTS_CALL_LOGS", 24.0, "Policy references collecting phone call logs."),
    "sms": ("PRIV_COLLECTS_SMS", 20.0, "Policy references reading or storing SMS messages."),
    "gallery": ("PRIV_COLLECTS_GALLERY", 20.0, "Policy references accessing device photos/gallery."),
    "third party": ("PRIV_THIRD_PARTY_SHARING", 14.0, "Policy permits sharing user data with third parties."),
    "marketing partners": ("PRIV_MARKETING_RESALE", 18.0, "Policy permits sharing data with marketing partners or telemarketers."),
    "sell your": ("PRIV_DATA_SALE", 24.0, "Policy contains language allowing sale or monetization of personal data."),
    "indefinitely": ("PRIV_INDEFINITE_RETENTION", 16.0, "Policy states data may be retained indefinitely."),
    "irrevocable": ("PRIV_FORCED_CONSENT", 16.0, "Policy claims irrevocable consent for data processing."),
}


class PrivacyAnalysisAgent(BaseAgent):
    """Analyzes privacy policy text, uploaded documents, and fetched URL text."""

    name = "PrivacyAnalysisAgent"
    stage = "specialist_privacy"

    async def run(self, context: LoanAgentContext) -> AgentResult:
        started = time.perf_counter()
        combined_text = " ".join(
            part
            for part in (context.privacy_policy_text, context.document_text, context.fetched_url_text)
            if part
        ).strip()

        if not combined_text:
            return AgentResult(
                agent_name=self.name,
                stage=self.stage,
                status="completed",
                risk_contribution=0.0,
                confidence=0.28,
                data_source="user_provided",
                evidence=[
                    {
                        "signal": "PRIV_POLICY_NOT_PROVIDED",
                        "severity": "info",
                        "detail": "No privacy policy text or document was available to inspect.",
                        "data_source": "user_provided",
                    }
                ],
                limitations=["Privacy policy text was not provided or could not be extracted."],
                output_payload={
                    "missing_information": ["Privacy policy text was not provided."],
                    "has_grievance_disclosure": False,
                    "has_deletion_disclosure": False,
                },
                execution_ms=int((time.perf_counter() - started) * 1000),
            )

        lowered = combined_text.lower()
        evidence: list[dict] = []
        score = 0.0

        for phrase, (signal, pts, detail) in PRIVACY_RISK_PATTERNS.items():
            if phrase in lowered:
                score += pts
                evidence.append(
                    {
                        "signal": signal,
                        "severity": "high" if pts >= 20 else "medium",
                        "detail": detail,
                        "data_source": "rule_engine",
                    }
                )

        has_grievance = any(k in lowered for k in ("grievance", "nodal officer", "dpo", "ombudsman"))
        has_deletion = any(k in lowered for k in ("delete", "erasure", "revoke consent", "withdraw consent"))

        if not has_grievance:
            score += 12.0
            evidence.append(
                {
                    "signal": "PRIV_MISSING_GRIEVANCE_OFFICER",
                    "severity": "medium",
                    "detail": "No Grievance / Data Protection Officer contact disclosure detected in the provided text.",
                    "data_source": "rule_engine",
                }
            )
        if not has_deletion:
            score += 10.0
            evidence.append(
                {
                    "signal": "PRIV_MISSING_DELETION_RIGHT",
                    "severity": "low",
                    "detail": "No clear data deletion or consent withdrawal process was detected.",
                    "data_source": "rule_engine",
                }
            )

        if not evidence:
            evidence.append(
                {
                    "signal": "PRIV_STANDARD_DISCLOSURES_PRESENT",
                    "severity": "info",
                    "detail": "No high-risk data-scraping or resale clauses detected; grievance and deletion terms present.",
                    "data_source": "rule_engine",
                }
            )

        elapsed_ms = int((time.perf_counter() - started) * 1000)
        return AgentResult(
            agent_name=self.name,
            stage=self.stage,
            status="completed",
            risk_contribution=round(min(score, 100.0), 2),
            confidence=0.76,
            data_source="rule_engine+user_provided",
            evidence=evidence,
            limitations=[
                "Privacy analysis evaluates text supplied or fetched from the public page; actual runtime SDK telemetry is not inspected."
            ],
            output_payload={
                "missing_information": [],
                "has_grievance_disclosure": has_grievance,
                "has_deletion_disclosure": has_deletion,
                "analyzed_char_count": len(combined_text),
            },
            execution_ms=elapsed_ms,
        )
