"""Financial Terms Analysis Agent: effective APR math, hidden fee & predatory clause detection."""

import time

from app.agents.base import AgentResult, BaseAgent, LoanAgentContext

PREDATORY_TERM_PATTERNS: dict[str, tuple[float, str]] = {
    "advance fee": (24.0, "Mentions an 'advance fee' before loan disbursal — strong indicator of advance-fee loan fraud."),
    "before disbursal": (24.0, "Requires payment 'before disbursal' — legitimate lenders deduct fees from disbursal rather than collecting upfront."),
    "security deposit": (22.0, "Requests a 'security deposit' to unlock a loan — common scam pattern."),
    "2% per day": (25.0, "References daily penalty/interest rates (~730% annualized)."),
    "daily penalty": (18.0, "Imposes compounding daily late-payment penalties."),
    "non-refundable": (12.0, "Includes non-refundable fee clauses even if loan is cancelled or rejected."),
    "auto-debit": (10.0, "References mandatory auto-debit / e-NACH; verify cap and revocation terms."),
    "hidden": (10.0, "References undisclosed or variable charges."),
}


class FinancialTermsAgent(BaseAgent):
    """Calculates effective APR, flags excessive processing fees, and scans loan terms."""

    name = "FinancialTermsAgent"
    stage = "specialist_financial_terms"

    async def run(self, context: LoanAgentContext) -> AgentResult:
        started = time.perf_counter()
        evidence: list[dict] = []
        missing_info: list[str] = []
        score = 0.0

        rate = context.stated_interest_rate
        fee_pct = context.processing_fee_pct
        tenure = context.tenure_days

        if rate is None:
            missing_info.append("Stated annual interest rate (%) was not provided.")
        if fee_pct is None:
            missing_info.append("Processing / platform fee (%) was not provided.")
        if tenure is None:
            missing_info.append("Loan repayment tenure (days) was not provided.")

        effective_apr: float | None = None
        if fee_pct is not None and fee_pct >= 12.0:
            score += 32.0
            evidence.append(
                {
                    "signal": "TERMS_EXCESSIVE_PROCESSING_FEE",
                    "severity": "high",
                    "detail": f"Processing fee of {fee_pct:.1f}% is unusually high and substantially inflates true borrowing cost.",
                    "data_source": "financial_math",
                }
            )
        elif fee_pct is not None and fee_pct >= 5.0:
            score += 15.0
            evidence.append(
                {
                    "signal": "TERMS_ELEVATED_PROCESSING_FEE",
                    "severity": "medium",
                    "detail": f"Processing fee of {fee_pct:.1f}% is above typical regulated consumer loan ranges (1–3%).",
                    "data_source": "financial_math",
                }
            )

        if tenure is not None and tenure <= 14:
            score += 26.0
            evidence.append(
                {
                    "signal": "TERMS_ULTRA_SHORT_TENURE",
                    "severity": "high",
                    "detail": f"Repayment tenure of {tenure} day(s) is characteristic of predatory 7-day/14-day debt-trap apps.",
                    "data_source": "rule_engine",
                }
            )
        elif tenure is not None and tenure <= 30:
            score += 10.0
            evidence.append(
                {
                    "signal": "TERMS_SHORT_TENURE",
                    "severity": "low",
                    "detail": f"Short repayment window ({tenure} days) leaves little buffer before penalty triggers.",
                    "data_source": "rule_engine",
                }
            )

        if rate is not None and rate >= 36.0:
            score += 20.0
            evidence.append(
                {
                    "signal": "TERMS_HIGH_STATED_RATE",
                    "severity": "high",
                    "detail": f"Stated interest rate of {rate:.1f}% p.a. is very high for retail credit.",
                    "data_source": "financial_math",
                }
            )

        # Effective APR calculation combining stated interest + annualized upfront fee drag
        if rate is not None or (fee_pct is not None and tenure is not None):
            base_rate = float(rate or 0.0)
            fee_drag_apr = 0.0
            if fee_pct is not None and tenure is not None and tenure > 0 and fee_pct < 95.0:
                fee_drag_apr = (fee_pct / (100.0 - fee_pct)) * (365.0 / float(tenure)) * 100.0
            effective_apr = round(base_rate + fee_drag_apr, 2)

            if effective_apr >= 120.0:
                score += 32.0
                evidence.append(
                    {
                        "signal": "TERMS_EXTREME_EFFECTIVE_APR",
                        "severity": "high",
                        "detail": f"Estimated effective APR is {effective_apr:.1f}% when upfront fees and tenure are annualized.",
                        "data_source": "financial_math",
                    }
                )
            elif effective_apr >= 48.0:
                score += 16.0
                evidence.append(
                    {
                        "signal": "TERMS_ELEVATED_EFFECTIVE_APR",
                        "severity": "medium",
                        "detail": f"Estimated effective APR is {effective_apr:.1f}% (above standard consumer lending benchmarks).",
                        "data_source": "financial_math",
                    }
                )

        combined_terms = " ".join(
            part for part in (context.terms_text, context.document_text) if part
        ).strip()
        if combined_terms:
            lowered = combined_terms.lower()
            for phrase, (pts, detail) in PREDATORY_TERM_PATTERNS.items():
                if phrase in lowered:
                    score += pts
                    evidence.append(
                        {
                            "signal": f"TERMS_CLAUSE_{phrase.upper().replace(' ', '_').replace('%', 'PCT')}",
                            "severity": "high" if pts >= 20 else "medium",
                            "detail": detail,
                            "data_source": "rule_engine",
                        }
                    )
        else:
            missing_info.append("Loan terms / agreement text was not provided.")

        if not evidence:
            evidence.append(
                {
                    "signal": "TERMS_NO_PREDATORY_SIGNALS",
                    "severity": "info",
                    "detail": "No predatory fee or APR triggers found in the provided financial parameters.",
                    "data_source": "financial_math",
                }
            )

        provided_count = sum(
            x is not None for x in (rate, fee_pct, tenure)
        ) + (1 if combined_terms else 0)
        confidence = round(0.30 + 0.14 * provided_count, 2)

        elapsed_ms = int((time.perf_counter() - started) * 1000)
        return AgentResult(
            agent_name=self.name,
            stage=self.stage,
            status="completed",
            risk_contribution=round(min(score, 100.0), 2),
            confidence=confidence,
            data_source="financial_math+rule_engine",
            evidence=evidence,
            limitations=[
                "Effective APR assumes upfront processing fee deduction and simple annualized fee drag; exact KFS schedule may differ."
            ],
            output_payload={
                "effective_apr_pct": effective_apr,
                "stated_interest_rate": rate,
                "processing_fee_pct": fee_pct,
                "tenure_days": tenure,
                "missing_information": missing_info,
            },
            execution_ms=elapsed_ms,
        )
