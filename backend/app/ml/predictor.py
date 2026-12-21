"""Scikit-learn transaction risk & anomaly predictor trained on synthetic demo data.

TRANSPARENCY NOTICE:
This model is trained deterministically on a synthetic demonstration dataset
because live bank/NPCI fraud telemetry is not available in this environment.
Every prediction explicitly carries `data_source="ml_synthetic_demo"`.
"""

from dataclasses import dataclass
from functools import lru_cache

import numpy as np
from sklearn.ensemble import IsolationForest
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from app.ml.features import FEATURE_NAMES


@dataclass(frozen=True)
class MLPredictionResult:
    """Structured output from the scikit-learn predictor."""

    ml_risk_score: float  # 0..100
    anomaly_flag: bool
    anomaly_score: float
    top_contributors: list[dict[str, object]]
    data_source: str = "ml_synthetic_demo"


def _build_synthetic_training_data() -> tuple[np.ndarray, np.ndarray]:
    """Generate a reproducible synthetic dataset representing normal vs suspicious patterns."""
    rng = np.random.default_rng(seed=42)

    # Normal transactions (n=240)
    n_norm = 240
    norm_amount_log = rng.normal(loc=3.1, scale=0.55, size=n_norm).clip(1.5, 4.6)
    norm_round = rng.binomial(1, 0.15, size=n_norm)
    norm_hours = rng.integers(8, 22, size=n_norm)
    norm_hour_sin = np.sin(2.0 * np.pi * norm_hours / 24.0)
    norm_odd_hour = np.zeros(n_norm)
    norm_freq = rng.integers(1, 4, size=n_norm)
    norm_channel = rng.choice([0.30, 0.45, 0.50, 0.75], size=n_norm, p=[0.2, 0.25, 0.2, 0.35])
    norm_kw = np.zeros(n_norm)
    norm_flags = np.zeros(n_norm)

    x_norm = np.column_stack(
        [
            norm_amount_log,
            norm_round,
            norm_hour_sin,
            norm_odd_hour,
            norm_freq,
            norm_channel,
            norm_kw,
            norm_flags,
        ]
    )
    y_norm = np.zeros(n_norm, dtype=int)

    # Suspicious synthetic transactions (n=160)
    n_susp = 160
    susp_amount_log = rng.normal(loc=4.4, scale=0.55, size=n_susp).clip(3.2, 5.8)
    susp_round = rng.binomial(1, 0.65, size=n_susp)
    susp_hours = rng.choice([0, 1, 2, 3, 4, 14, 21, 23], size=n_susp)
    susp_hour_sin = np.sin(2.0 * np.pi * susp_hours / 24.0)
    susp_odd_hour = (susp_hours < 5).astype(float)
    susp_freq = rng.integers(3, 14, size=n_susp)
    susp_channel = rng.choice([0.70, 0.75], size=n_susp, p=[0.3, 0.7])
    susp_kw = rng.integers(0, 4, size=n_susp)
    susp_flags = rng.integers(0, 5, size=n_susp)

    x_susp = np.column_stack(
        [
            susp_amount_log,
            susp_round,
            susp_hour_sin,
            susp_odd_hour,
            susp_freq,
            susp_channel,
            susp_kw,
            susp_flags,
        ]
    )
    y_susp = np.ones(n_susp, dtype=int)

    x_all = np.vstack([x_norm, x_susp])
    y_all = np.concatenate([y_norm, y_susp])
    return x_all, y_all


@dataclass
class _TrainedModels:
    classifier: Pipeline
    anomaly_detector: IsolationForest


@lru_cache(maxsize=1)
def _get_models() -> _TrainedModels:
    x_train, y_train = _build_synthetic_training_data()

    classifier = Pipeline(
        [
            ("scaler", StandardScaler()),
            ("clf", LogisticRegression(random_state=42, max_iter=500)),
        ]
    )
    classifier.fit(x_train, y_train)

    # Fit IsolationForest on the normal slice to measure behavioural deviation
    x_normal_only = x_train[y_train == 0]
    anomaly_detector = IsolationForest(
        contamination=0.05,
        random_state=42,
        n_estimators=100,
    )
    anomaly_detector.fit(x_normal_only)

    return _TrainedModels(classifier=classifier, anomaly_detector=anomaly_detector)


def predict_transaction_risk(features: dict[str, float]) -> MLPredictionResult:
    """Run scikit-learn classifier + IsolationForest anomaly detection on extracted features."""
    models = _get_models()
    vector = np.array([[features[name] for name in FEATURE_NAMES]], dtype=float)

    prob_suspicious = float(models.classifier.predict_proba(vector)[0][1])
    raw_anomaly = float(models.anomaly_detector.decision_function(vector)[0])
    is_anomaly = bool(models.anomaly_detector.predict(vector)[0] == -1)

    # Map decision_function (typically [-0.3, +0.3]) to [0, 1] anomaly intensity
    anomaly_intensity = float(np.clip(0.5 - raw_anomaly * 1.5, 0.0, 1.0))

    # Blend supervised synthetic pattern probability (75%) and anomaly intensity (25%)
    blended_score = round((0.75 * prob_suspicious + 0.25 * anomaly_intensity) * 100.0, 2)

    # Compute per-feature linear contributions from scaled vector * logistic weights
    scaler: StandardScaler = models.classifier.named_steps["scaler"]
    clf: LogisticRegression = models.classifier.named_steps["clf"]
    scaled_x = scaler.transform(vector)[0]
    coefs = clf.coef_[0]

    contributions = []
    for idx, name in enumerate(FEATURE_NAMES):
        impact = float(scaled_x[idx] * coefs[idx])
        contributions.append(
            {
                "feature": name,
                "value": round(float(vector[0][idx]), 4),
                "impact": round(impact, 4),
                "direction": "increases_risk" if impact > 0 else "reduces_risk",
            }
        )
    contributions.sort(key=lambda item: abs(float(item["impact"])), reverse=True)

    return MLPredictionResult(
        ml_risk_score=blended_score,
        anomaly_flag=is_anomaly,
        anomaly_score=round(anomaly_intensity, 4),
        top_contributors=contributions[:4],
    )
