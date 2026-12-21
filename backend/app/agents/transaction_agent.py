"""Transaction Analysis Agent: rule-based + scikit-learn pattern & anomaly detection."""

import time

from sqlalchemy import func, select

from app.agents.base import AgentContext, AgentResult, BaseAgent
from app.ml.features import extract_transaction_features
from app.ml.predictor import predict_transaction_risk
from app.models.fraud import Transaction
from app.services.rule_engine import evaluate_transaction_rules


class TransactionAnalysisAgent(BaseAgent):
    """Analyzes transaction amount, velocity, timing, remarks, and ML anomaly signals."""

    name = "TransactionAnalysisAgent"
    stage = "specialist_transaction"

    async def run(self, context: AgentContext) -> AgentResult:
        started = time.perf_counter()

        prior_tx_count = 0
        if context.receiver_entity_id is not None:
            prior_tx_count = int(
                context.db.scalar(
                    select(func.count(Transaction.id)).where(
                        Transaction.user_id == context.user_id,
                        Transaction.receiver_entity_id == context.receiver_entity_id,
                    )
                )
                or 0
            )

        combined_text = " ".join(
            part for part in (context.description, context.supporting_notes) if part
        ).strip() or None

        rule_hits, rule_score = evaluate_transaction_rules(
            amount=context.amount,
            channel=context.channel,
            transaction_time=context.transaction_time,
            frequency_24h=context.frequency_24h,
            description=combined_text,
            prior_user_tx_count_to_receiver=prior_tx_count,
        )

        features = extract_transaction_features(
            amount=context.amount,
            channel=context.channel,
            transaction_time=context.transaction_time,
            frequency_24h=context.frequency_24h,
            description=combined_text,
            receiver_prior_flags=0,
        )
        ml_result = predict_transaction_risk(features)

        # Blend deterministic rules (65%) and synthetic ML anomaly/risk model (35%)
        combined_score = round(min(0.65 * rule_score + 0.35 * ml_result.ml_risk_score, 100.0), 2)

        evidence: list[dict] = [
            {
                "signal": hit.rule_id,
                "severity": hit.severity,
                "detail": hit.detail,
                "data_source": "rule_engine",
            }
            for hit in rule_hits
        ]

        if ml_result.anomaly_flag or ml_result.ml_risk_score >= 55.0:
            top_names = ", ".join(c["feature"] for c in ml_result.top_contributors[:2])
            evidence.append(
                {
                    "signal": "ML_PATTERN_ELEVATED",
                    "severity": "medium" if ml_result.ml_risk_score < 75 else "high",
                    "detail": (
                        f"Scikit-learn model scored {ml_result.ml_risk_score:.1f}/100 "
                        f"(anomaly_flag={ml_result.anomaly_flag}; top drivers: {top_names})."
                    ),
                    "data_source": "ml_synthetic_demo",
                }
            )

        if not evidence:
            evidence.append(
                {
                    "signal": "TX_NO_RULE_TRIGGERS",
                    "severity": "info",
                    "detail": "No suspicious amount, velocity, timing, or remark keywords triggered.",
                    "data_source": "rule_engine",
                }
            )

        limitations = [
            "ML scoring uses a model trained on synthetic demonstration data, not live bank/NPCI telemetry.",
            "Suspicious transaction patterns alone do not prove fraudulent intent.",
        ]

        confidence = 0.78 if combined_text else 0.68
        elapsed_ms = int((time.perf_counter() - started) * 1000)

        return AgentResult(
            agent_name=self.name,
            stage=self.stage,
            status="completed",
            risk_contribution=combined_score,
            confidence=confidence,
            data_source="rule_engine+ml_synthetic_demo",
            evidence=evidence,
            limitations=limitations,
            output_payload={
                "rule_score": rule_score,
                "ml_risk_score": ml_result.ml_risk_score,
                "anomaly_flag": ml_result.anomaly_flag,
                "anomaly_score": ml_result.anomaly_score,
                "top_ml_contributors": ml_result.top_contributors,
                "prior_user_tx_to_receiver": prior_tx_count,
                "extracted_features": features,
            },
            execution_ms=elapsed_ms,
        )
