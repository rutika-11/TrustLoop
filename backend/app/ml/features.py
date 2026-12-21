"""Feature engineering for transaction anomaly and risk scoring."""

from datetime import datetime
import math

from app.services.rule_engine import SUSPICIOUS_REMARK_KEYWORDS

CHANNEL_RISK_MAP: dict[str, float] = {
    "upi": 0.75,
    "imps": 0.70,
    "card": 0.50,
    "netbanking": 0.45,
    "neft": 0.30,
    "rtgs": 0.25,
    "bank_transfer": 0.45,
}

FEATURE_NAMES: list[str] = [
    "amount_log",
    "is_round_large_amount",
    "hour_sin",
    "is_odd_hour",
    "frequency_24h",
    "channel_risk",
    "suspicious_keyword_count",
    "receiver_prior_flags",
]


def extract_transaction_features(
    *,
    amount: float,
    channel: str,
    transaction_time: datetime,
    frequency_24h: int,
    description: str | None,
    receiver_prior_flags: int = 0,
) -> dict[str, float]:
    """Compute a deterministic numeric feature dictionary for ML inference."""
    safe_amount = max(float(amount), 1.0)
    amount_log = math.log10(safe_amount)
    is_round_large_amount = 1.0 if (safe_amount >= 5000.0 and safe_amount % 1000.0 == 0.0) else 0.0

    hour = float(transaction_time.hour)
    hour_sin = math.sin(2.0 * math.pi * hour / 24.0)
    is_odd_hour = 1.0 if 0 <= transaction_time.hour < 5 else 0.0

    freq = float(min(max(frequency_24h, 1), 50))
    channel_risk = CHANNEL_RISK_MAP.get(channel.lower(), 0.5)

    keyword_count = 0.0
    if description:
        lowered = description.lower()
        keyword_count = float(sum(1 for kw in SUSPICIOUS_REMARK_KEYWORDS if kw in lowered))

    prior_flags = float(min(max(receiver_prior_flags, 0), 20))

    return {
        "amount_log": round(amount_log, 4),
        "is_round_large_amount": is_round_large_amount,
        "hour_sin": round(hour_sin, 4),
        "is_odd_hour": is_odd_hour,
        "frequency_24h": freq,
        "channel_risk": channel_risk,
        "suspicious_keyword_count": keyword_count,
        "receiver_prior_flags": prior_flags,
    }
