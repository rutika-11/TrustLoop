"""Permission Analysis Agent: audits mobile permissions for lending necessity vs abuse risk."""

import time

from app.agents.base import AgentResult, BaseAgent, LoanAgentContext

PERMISSION_CATALOG: dict[str, dict] = {
    "READ_CONTACTS": {
        "category": "excessive",
        "points": 28.0,
        "reason": "Loan apps do not need your contact list to underwrite credit; contact scraping is a primary harassment/extortion vector.",
    },
    "WRITE_CONTACTS": {
        "category": "excessive",
        "points": 22.0,
        "reason": "Modifying device contacts is unnecessary for any legitimate lending workflow.",
    },
    "READ_CALL_LOG": {
        "category": "excessive",
        "points": 28.0,
        "reason": "Call history access enables tracking who you call and is prohibited under digital lending privacy norms.",
    },
    "READ_SMS": {
        "category": "excessive",
        "points": 24.0,
        "reason": "Broad SMS access exposes OTPs, bank balances, and private messages beyond one-time verification.",
    },
    "RECEIVE_SMS": {
        "category": "excessive",
        "points": 16.0,
        "reason": "Background SMS interception can capture banking OTPs without explicit user action.",
    },
    "READ_MEDIA_IMAGES": {
        "category": "excessive",
        "points": 22.0,
        "reason": "Broad gallery/photo access is unnecessary when a single file-picker selection suffices for KYC.",
    },
    "READ_EXTERNAL_STORAGE": {
        "category": "excessive",
        "points": 18.0,
        "reason": "Broad storage access exposes personal files and photos unrelated to loan documentation.",
    },
    "RECORD_AUDIO": {
        "category": "excessive",
        "points": 20.0,
        "reason": "Microphone recording is not required for standard loan applications.",
    },
    "SYSTEM_ALERT_WINDOW": {
        "category": "excessive",
        "points": 16.0,
        "reason": "Screen overlay permission can be abused for clickjacking or persistent lock-screen intimidation.",
    },
    "QUERY_ALL_PACKAGES": {
        "category": "excessive",
        "points": 14.0,
        "reason": "Enumerating all installed apps profiles financial/banking apps without clear underwriting need.",
    },
    "ACCESS_FINE_LOCATION": {
        "category": "context_dependent",
        "points": 8.0,
        "reason": "Precise GPS may be used for fraud/KYC geotagging, but continuous background tracking is excessive.",
    },
    "READ_PHONE_STATE": {
        "category": "context_dependent",
        "points": 6.0,
        "reason": "Sometimes used for device binding, though unnecessary on modern Android scoped APIs.",
    },
    "CAMERA": {
        "category": "justified",
        "points": 0.0,
        "reason": "Reasonably required if used strictly during active e-KYC selfie or ID capture.",
    },
    "INTERNET": {
        "category": "justified",
        "points": 0.0,
        "reason": "Required for standard app-to-server communication.",
    },
    "USE_BIOMETRIC": {
        "category": "justified",
        "points": 0.0,
        "reason": "Supports local device unlock security.",
    },
}


class PermissionAnalysisAgent(BaseAgent):
    """Evaluates requested mobile permissions and separates justified vs excessive access."""

    name = "PermissionAnalysisAgent"
    stage = "specialist_permissions"

    async def run(self, context: LoanAgentContext) -> AgentResult:
        started = time.perf_counter()
        raw_perms = [p.strip().upper().replace("ANDROID.PERMISSION.", "") for p in context.permissions if p.strip()]
        unique_perms = list(dict.fromkeys(raw_perms))

        if not unique_perms:
            return AgentResult(
                agent_name=self.name,
                stage=self.stage,
                status="completed",
                risk_contribution=0.0,
                confidence=0.30,
                data_source="user_provided+rule_engine",
                evidence=[
                    {
                        "signal": "PERM_NOT_PROVIDED",
                        "severity": "info",
                        "detail": "No mobile permissions were provided; permission risk could not be evaluated.",
                        "data_source": "user_provided",
                    }
                ],
                limitations=["Permission list was not supplied by the user."],
                output_payload={
                    "excessive_permissions": [],
                    "context_dependent_permissions": [],
                    "justified_permissions": [],
                    "missing_information": ["Requested mobile app permissions were not provided."],
                },
                execution_ms=int((time.perf_counter() - started) * 1000),
            )

        excessive: list[dict] = []
        context_dep: list[dict] = []
        justified: list[dict] = []
        evidence: list[dict] = []
        score = 0.0

        for perm in unique_perms:
            meta = PERMISSION_CATALOG.get(perm)
            if meta is None:
                context_dep.append({"permission": perm, "reason": "Unclassified permission; review app justification."})
                score += 4.0
                continue

            entry = {"permission": perm, "reason": meta["reason"]}
            if meta["category"] == "excessive":
                excessive.append(entry)
                score += meta["points"]
                evidence.append(
                    {
                        "signal": f"PERM_EXCESSIVE_{perm}",
                        "severity": "high" if meta["points"] >= 22 else "medium",
                        "detail": f"{perm}: {meta['reason']}",
                        "data_source": "rule_engine",
                    }
                )
            elif meta["category"] == "context_dependent":
                context_dep.append(entry)
                score += meta["points"]
                evidence.append(
                    {
                        "signal": f"PERM_CONTEXT_{perm}",
                        "severity": "low",
                        "detail": f"{perm}: {meta['reason']}",
                        "data_source": "rule_engine",
                    }
                )
            else:
                justified.append(entry)

        # Synergy risk: Contacts + Call Log / SMS together is a classic predatory harassment bundle
        excessive_names = {e["permission"] for e in excessive}
        if "READ_CONTACTS" in excessive_names and (
            "READ_CALL_LOG" in excessive_names or "READ_SMS" in excessive_names or "READ_MEDIA_IMAGES" in excessive_names
        ):
            score += 18.0
            evidence.append(
                {
                    "signal": "PERM_HARASSMENT_BUNDLE",
                    "severity": "high",
                    "detail": "Combination of contacts with call-log/SMS/gallery access strongly resembles abusive debt-collection app patterns.",
                    "data_source": "rule_engine",
                }
            )

        if not evidence:
            evidence.append(
                {
                    "signal": "PERM_ONLY_STANDARD_DECLARED",
                    "severity": "info",
                    "detail": "Only standard feature-justified permissions were declared.",
                    "data_source": "rule_engine",
                }
            )

        elapsed_ms = int((time.perf_counter() - started) * 1000)
        return AgentResult(
            agent_name=self.name,
            stage=self.stage,
            status="completed",
            risk_contribution=round(min(score, 100.0), 2),
            confidence=0.85,
            data_source="rule_engine+user_provided",
            evidence=evidence,
            limitations=[
                "Permission analysis relies on user-declared or store-listed permissions, not APK binary decompilation."
            ],
            output_payload={
                "excessive_permissions": excessive,
                "context_dependent_permissions": context_dep,
                "justified_permissions": justified,
                "missing_information": [],
            },
            execution_ms=elapsed_ms,
        )
