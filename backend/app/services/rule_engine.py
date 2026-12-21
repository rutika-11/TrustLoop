"""Deterministic, explainable rule engine for Financial Fraud Detection."""

from dataclasses import dataclass
from datetime import datetime
import re

UPI_REGEX = re.compile(r"^[a-zA-Z0-9.\-_]{2,128}@[a-zA-Z]{2,64}$")
IFSC_REGEX = re.compile(r"^[A-Z]{4}0[A-Z0-9]{6}$")
BANK_ACCOUNT_REGEX = re.compile(r"^\d{9,18}$")

SUSPICIOUS_REMARK_KEYWORDS: dict[str, tuple[float, str]] = {
    "kyc": (18.0, "Mentions 'KYC' — commonly used in account-suspension impersonation scams."),
    "refund": (16.0, "Mentions 'refund' — scammers often trick victims into approving collect requests for fake refunds."),
    "lottery": (22.0, "Mentions 'lottery' — strong indicator of advance-fee fraud."),
    "prize": (20.0, "Mentions 'prize' — common advance-fee lure."),
    "winner": (20.0, "Mentions 'winner' — common advance-fee lure."),
    "customs": (18.0, "Mentions 'customs' — common parcel/courier extortion scam pattern."),
    "blocked": (18.0, "Mentions 'blocked' — urgency/fear tactic used in impersonation scams."),
    "urgent": (12.0, "Uses urgency framing ('urgent') to discourage verification."),
    "otp": (18.0, "References 'OTP' in transaction remarks."),
    "double": (20.0, "Promises 'double' returns — classic investment/ponzi lure."),
    "investment": (10.0, "References 'investment' — verify regulated entity before transferring."),
    "crypto": (12.0, "References 'crypto' — high-risk irreversible transfer context."),
    "deposit": (10.0, "References 'deposit' / upfront fee."),
    "processing fee": (18.0, "Requests upfront 'processing fee' — frequent in loan/prize scams."),
    "telegram": (16.0, "References 'Telegram' — common channel for task-scam and fake trading groups."),
    "part time": (16.0, "References 'part time' — common indicator of prepaid task scams."),
}

IMPERSONATION_HANDLE_TOKENS: tuple[str, ...] = (
    "support",
    "helpdesk",
    "care",
    "refund",
    "verify",
    "kyc",
    "official",
    "customer",
    "rbi",
    "sbihelp",
    "paytmcare",
    "phonepehelp",
    "gpayhelp",
    "winner",
    "claim",
    "prize",
    "customs",
)

KNOWN_LEGITIMATE_UPI_HANDLES: set[str] = {
    "okaxis",
    "okhdfcbank",
    "okicici",
    "oksbi",
    "ybl",
    "ibl",
    "axl",
    "paytm",
    "apl",
    "upi",
    "icici",
    "hdfcbank",
    "sbi",
    "axisbank",
    "kotak",
    "indus",
    "barodampay",
    "fbl",
}


@dataclass(frozen=True)
class RuleHit:
    """Single explainable rule evaluation outcome."""

    rule_id: str
    severity: str  # low | medium | high
    points: float
    summary: str
    detail: str


def evaluate_transaction_rules(
    *,
    amount: float,
    channel: str,
    transaction_time: datetime,
    frequency_24h: int,
    description: str | None,
    prior_user_tx_count_to_receiver: int = 0,
) -> tuple[list[RuleHit], float]:
    """Evaluate deterministic transaction-level risk rules.

    Returns (list of RuleHit, capped rule score 0..100).
    """
    hits: list[RuleHit] = []
    score = 0.0

    # 1. High-value transfer thresholds (INR context)
    if amount >= 100_000:
        hits.append(
            RuleHit(
                rule_id="TX_VERY_HIGH_AMOUNT",
                severity="high",
                points=24.0,
                summary="Very high transfer amount",
                detail=f"Amount ({amount:,.2f}) exceeds 100,000 threshold, amplifying potential scam loss.",
            )
        )
        score += 24.0
    elif amount >= 25_000:
        hits.append(
            RuleHit(
                rule_id="TX_ELEVATED_AMOUNT",
                severity="medium",
                points=12.0,
                summary="Elevated transfer amount",
                detail=f"Amount ({amount:,.2f}) is in an elevated tier (>= 25,000).",
            )
        )
        score += 12.0

    # 2. Round-amount structuring heuristic (common in social-engineering & task scams)
    if amount >= 5000 and amount % 1000 == 0:
        hits.append(
            RuleHit(
                rule_id="TX_ROUND_AMOUNT",
                severity="low",
                points=6.0,
                summary="Exact round transfer amount",
                detail="Exact round multiples >= 5,000 can appear in scripted scam tiers, though also common in legitimate rent/fees.",
            )
        )
        score += 6.0

    # 3. High 24-hour transaction velocity
    if frequency_24h >= 8:
        hits.append(
            RuleHit(
                rule_id="TX_BURST_FREQUENCY",
                severity="high",
                points=25.0,
                summary="Extreme 24-hour transfer frequency",
                detail=f"{frequency_24h} transfers in 24h indicates rapid-drain or multi-stage task scam velocity.",
            )
        )
        score += 25.0
    elif frequency_24h >= 4:
        hits.append(
            RuleHit(
                rule_id="TX_ELEVATED_FREQUENCY",
                severity="medium",
                points=14.0,
                summary="Elevated 24-hour transfer frequency",
                detail=f"{frequency_24h} transfers in 24h is above typical single-payment cadence.",
            )
        )
        score += 14.0

    # 4. Odd-hour activity (00:00 - 04:59)
    hour = transaction_time.hour
    if 0 <= hour < 5:
        hits.append(
            RuleHit(
                rule_id="TX_ODD_HOUR",
                severity="medium",
                points=10.0,
                summary="Late-night / early-morning transaction",
                detail=f"Transaction timestamp hour ({hour:02d}:00) falls in low-vigilance window (00:00–04:59).",
            )
        )
        score += 10.0

    # 5. Repeated transfers to the same receiver in user's history
    if prior_user_tx_count_to_receiver >= 2:
        hits.append(
            RuleHit(
                rule_id="TX_REPEATED_RECEIVER",
                severity="medium",
                points=12.0,
                summary="Repeated transfers to same receiver",
                detail=f"This receiver appears in {prior_user_tx_count_to_receiver} prior analyzed transfers in your history.",
            )
        )
        score += 12.0

    # 6. Channel context
    if channel.lower() in {"upi", "imps"} and amount >= 50_000:
        hits.append(
            RuleHit(
                rule_id="TX_INSTANT_RAIL_HIGH_VALUE",
                severity="low",
                points=6.0,
                summary="High-value instant payment rail",
                detail=f"Channel '{channel.upper()}' settles near-instantly and is difficult to reverse once authorized.",
            )
        )
        score += 6.0

    # 7. Remarks / description social-engineering keyword scan
    if description:
        lowered = description.lower()
        matched_keywords: list[str] = []
        keyword_points = 0.0
        for kw, (pts, desc) in SUSPICIOUS_REMARK_KEYWORDS.items():
            if kw in lowered:
                matched_keywords.append(kw)
                keyword_points += pts
                hits.append(
                    RuleHit(
                        rule_id=f"TX_KEYWORD_{kw.upper().replace(' ', '_')}",
                        severity="high" if pts >= 18.0 else "medium",
                        points=pts,
                        summary=f"Suspicious remark keyword: '{kw}'",
                        detail=desc,
                    )
                )
        score += min(keyword_points, 35.0)

    return hits, min(round(score, 2), 100.0)


def evaluate_entity_rules(
    *,
    identifier: str,
    entity_type: str,
    ifsc_code: str | None = None,
    claimed_name: str | None = None,
) -> tuple[list[RuleHit], float, dict]:
    """Evaluate format and impersonation heuristics for a UPI ID or bank account.

    Note: Passing format validation NEVER means an account is externally verified.
    """
    hits: list[RuleHit] = []
    score = 0.0
    cleaned = identifier.strip()
    meta: dict[str, object] = {
        "format_valid": False,
        "external_kyc_verified": False,
    }

    if entity_type == "upi_id":
        is_valid = bool(UPI_REGEX.match(cleaned))
        meta["format_valid"] = is_valid
        if not is_valid:
            hits.append(
                RuleHit(
                    rule_id="ENT_INVALID_UPI_FORMAT",
                    severity="medium",
                    points=18.0,
                    summary="Malformed UPI ID format",
                    detail="Identifier does not match standard user@psp UPI handle syntax.",
                )
            )
            score += 18.0
        else:
            local_part, psp_handle = cleaned.lower().split("@", 1)
            meta["psp_handle"] = psp_handle
            if psp_handle not in KNOWN_LEGITIMATE_UPI_HANDLES:
                hits.append(
                    RuleHit(
                        rule_id="ENT_UNCOMMON_UPI_PSP",
                        severity="low",
                        points=10.0,
                        summary=f"Uncommon UPI PSP handle '@{psp_handle}'",
                        detail="Handle is not in the standard list of common Indian UPI PSP suffixes; verify authenticity.",
                    )
                )
                score += 10.0

            matched_tokens = [tok for tok in IMPERSONATION_HANDLE_TOKENS if tok in local_part]
            if matched_tokens:
                pts = min(15.0 + 5.0 * len(matched_tokens), 35.0)
                hits.append(
                    RuleHit(
                        rule_id="ENT_UPI_IMPERSONATION_PATTERN",
                        severity="high",
                        points=pts,
                        summary="Impersonation-style keywords in UPI handle",
                        detail=(
                            f"UPI handle contains high-risk service/lure tokens ({', '.join(matched_tokens)}). "
                            "Legitimate banks and support desks do not collect funds via personal UPI IDs."
                        ),
                    )
                )
                score += pts

            if re.search(r"\d{6,}", local_part) and any(
                t in local_part for t in ("pay", "care", "help", "cash", "loan")
            ):
                hits.append(
                    RuleHit(
                        rule_id="ENT_DISPOSABLE_HANDLE_PATTERN",
                        severity="medium",
                        points=12.0,
                        summary="Numeric + generic service UPI handle pattern",
                        detail="Combination of generic finance terms and long digit sequences is common in disposable scam handles.",
                    )
                )
                score += 12.0

    elif entity_type == "bank_account":
        digits_only = re.sub(r"[\s\-]", "", cleaned)
        is_valid = bool(BANK_ACCOUNT_REGEX.match(digits_only))
        meta["format_valid"] = is_valid
        if not is_valid:
            hits.append(
                RuleHit(
                    rule_id="ENT_INVALID_ACCOUNT_FORMAT",
                    severity="medium",
                    points=15.0,
                    summary="Unusual bank account number length",
                    detail="Standard bank account numbers are typically 9 to 18 digits.",
                )
            )
            score += 15.0

        if ifsc_code:
            ifsc_clean = ifsc_code.strip().upper()
            if not IFSC_REGEX.match(ifsc_clean):
                hits.append(
                    RuleHit(
                        rule_id="ENT_INVALID_IFSC",
                        severity="medium",
                        points=16.0,
                        summary="Invalid IFSC code format",
                        detail="IFSC must follow 11-character pattern (4 letters + '0' + 6 alphanumeric characters).",
                    )
                )
                score += 16.0
            else:
                meta["ifsc_bank_prefix"] = ifsc_clean[:4]

    else:
        meta["format_valid"] = len(cleaned) >= 4

    if claimed_name and any(
        tok in claimed_name.lower() for tok in ("rbi", "police", "cbi", "customs", "lottery", "refund desk")
    ):
        hits.append(
            RuleHit(
                rule_id="ENT_HIGH_RISK_CLAIMED_NAME",
                severity="high",
                points=24.0,
                summary="High-risk claimed receiver name",
                detail="Claimed receiver name references government/authority or refund/lottery framing.",
            )
        )
        score += 24.0

    return hits, min(round(score, 2), 100.0), meta
