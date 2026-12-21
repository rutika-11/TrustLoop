"""Lending Partner Verification Agent: checks registry claims & URL domain alignment."""

import time
from urllib.parse import urlparse

from sqlalchemy import select

from app.agents.base import AgentResult, BaseAgent, LoanAgentContext
from app.models.loan import LenderRegistryEntry

# Clearly labeled local reference entries used only when lender_registry table is empty.
# Never claims live RBI API verification.
DEMO_REFERENCE_LENDERS: list[dict] = [
    {
        "legal_name": "Bajaj Finance Limited",
        "registration_id": "N-13.01958",
        "category": "nbfc",
        "official_domains": ["bajajfinserv.in"],
        "source_type": "demo_reference",
    },
    {
        "legal_name": "HDFC Bank Limited",
        "registration_id": "BANK-HDFC-REF",
        "category": "scheduled_bank",
        "official_domains": ["hdfcbank.com"],
        "source_type": "demo_reference",
    },
    {
        "legal_name": "ICICI Bank Limited",
        "registration_id": "BANK-ICICI-REF",
        "category": "scheduled_bank",
        "official_domains": ["icicibank.com"],
        "source_type": "demo_reference",
    },
    {
        "legal_name": "KreditBee (Krazybee Services Pvt Ltd)",
        "registration_id": "N-02.00289",
        "category": "nbfc",
        "official_domains": ["kreditbee.in", "krazybee.in"],
        "source_type": "demo_reference",
    },
]


def _extract_domain(url: str | None) -> str | None:
    if not url:
        return None
    host = (urlparse(url.strip()).hostname or "").lower().rstrip(".")
    return host or None


def _domain_matches(host: str | None, official_domains: list[str]) -> bool:
    if not host:
        return False
    for d in official_domains:
        d_low = d.lower().strip()
        if host == d_low or host.endswith(f".{d_low}"):
            return True
    return False


class LendingPartnerVerificationAgent(BaseAgent):
    """Evaluates claimed lender identity, registration metadata, and official domain alignment."""

    name = "LendingPartnerVerificationAgent"
    stage = "specialist_lender"

    async def run(self, context: LoanAgentContext) -> AgentResult:
        started = time.perf_counter()
        evidence: list[dict] = []
        missing_info: list[str] = []
        score = 0.0

        claimed = (context.claimed_lender or "").strip()
        reg_id = (context.registration_id or "").strip()
        url_domain = context.url_fetch_meta.get("domain") or _extract_domain(context.website_url)

        if not claimed:
            missing_info.append("Claimed lending partner / NBFC name was not provided.")
        if not reg_id:
            missing_info.append("RBI / NBFC registration number was not provided.")
        if not context.website_url:
            missing_info.append("Application website URL was not provided.")

        # Load persisted registry entries + demo reference fallback
        db_entries = context.db.scalars(select(LenderRegistryEntry).limit(100)).all()
        catalog: list[dict] = [
            {
                "id": str(e.id),
                "legal_name": e.legal_name,
                "registration_id": e.registration_id,
                "category": e.category,
                "official_domains": e.official_domains or [],
                "source_type": e.source_type,
            }
            for e in db_entries
        ]
        if not catalog:
            catalog = DEMO_REFERENCE_LENDERS

        matched_entry: dict | None = None
        if claimed or reg_id:
            for entry in catalog:
                name_match = claimed and (
                    claimed.lower() in entry["legal_name"].lower()
                    or entry["legal_name"].lower() in claimed.lower()
                )
                reg_match = reg_id and entry.get("registration_id") and (
                    reg_id.lower() == str(entry["registration_id"]).lower()
                )
                if name_match or reg_match:
                    matched_entry = entry
                    break

        verification_status = "unavailable"
        if matched_entry is not None:
            source_label = matched_entry.get("source_type", "demo_reference")
            verification_status = "demo_reference_match"
            evidence.append(
                {
                    "signal": "LENDER_REFERENCE_MATCH",
                    "severity": "info",
                    "detail": (
                        f"Claimed lender matched local reference record '{matched_entry['legal_name']}' "
                        f"(source: {source_label}). This is NOT live RBI API verification."
                    ),
                    "data_source": source_label,
                }
            )
            official_domains = matched_entry.get("official_domains") or []
            if url_domain and official_domains and not _domain_matches(url_domain, official_domains):
                verification_status = "domain_mismatch"
                score += 48.0
                evidence.append(
                    {
                        "signal": "LENDER_OFFICIAL_DOMAIN_MISMATCH",
                        "severity": "high",
                        "detail": (
                            f"Submitted website domain '{url_domain}' does not match reference official "
                            f"domains ({', '.join(official_domains)}) for {matched_entry['legal_name']}."
                        ),
                        "data_source": "rule_engine",
                    }
                )
        elif claimed or reg_id:
            verification_status = "unverified_claim"
            score += 12.0
            evidence.append(
                {
                    "signal": "LENDER_NOT_IN_LOCAL_CATALOG",
                    "severity": "low",
                    "detail": (
                        f"Lender '{claimed or reg_id}' was not found in TrustLoop's local reference catalog. "
                        "Absence from the local catalog does NOT prove the lender is fraudulent."
                    ),
                    "data_source": "user_provided",
                }
            )
        else:
            score += 10.0
            evidence.append(
                {
                    "signal": "LENDER_INFO_MISSING",
                    "severity": "low",
                    "detail": "No lending partner name or registration ID was disclosed in the submission.",
                    "data_source": "user_provided",
                }
            )

        # URL security checks (SSRF blocked or insecure HTTP)
        if context.website_url:
            if context.url_fetch_meta.get("blocked_reason"):
                reason = context.url_fetch_meta["blocked_reason"]
                is_ssrf = "Blocked" in reason or "private" in reason or "Unsafe redirect" in reason
                pts = 35.0 if is_ssrf else 10.0
                score += pts
                evidence.append(
                    {
                        "signal": "URL_SECURITY_OR_FETCH_ISSUE",
                        "severity": "high" if is_ssrf else "low",
                        "detail": f"Website URL check noted: {reason}",
                        "data_source": "url_security",
                    }
                )
            elif not context.url_fetch_meta.get("is_https", True):
                score += 22.0
                evidence.append(
                    {
                        "signal": "URL_INSECURE_HTTP",
                        "severity": "medium",
                        "detail": "Loan website uses unencrypted HTTP instead of HTTPS.",
                        "data_source": "url_security",
                    }
                )

        limitations = [
            "TrustLoop is not connected to a live RBI NBFC/Bank registration API; reference matches use a local demo catalog.",
            "A reachable HTTPS website does not prove a lender is licensed or safe.",
        ]

        confidence = 0.72 if matched_entry else (0.50 if claimed else 0.35)
        elapsed_ms = int((time.perf_counter() - started) * 1000)

        return AgentResult(
            agent_name=self.name,
            stage=self.stage,
            status="completed",
            risk_contribution=round(min(score, 100.0), 2),
            confidence=confidence,
            data_source="reference_registry_demo+url_security",
            evidence=evidence,
            limitations=limitations,
            output_payload={
                "lender_verification_status": verification_status,
                "matched_lender_id": matched_entry.get("id") if matched_entry else None,
                "matched_legal_name": matched_entry.get("legal_name") if matched_entry else None,
                "url_domain": url_domain,
                "url_fetch_meta": context.url_fetch_meta,
                "missing_information": missing_info,
            },
            execution_ms=elapsed_ms,
        )
