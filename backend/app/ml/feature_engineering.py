"""
Return Shield ML Feature Engineering Module.

This module defines the canonical feature schema used across:
1. Synthetic dataset generation
2. Model training
3. Model evaluation
4. Live inference prediction

CRITICAL DATA LEAKAGE PREVENTION GUARANTEE:
Under no circumstances should the rule engine fraud score ('risk_score'),
rule signals, or final risk level ('risk_level') be used as features for the ML model.
Using rule-derived scores would cause the ML model to trivially mimic the rule engine
instead of learning independent predictive behavioral signals from underlying data.
"""

from typing import Dict, Any, List
import pandas as pd
import numpy as np

# Canonical feature schema for Return Shield Phase 4 ML Model
FEATURE_COLUMNS: List[str] = [
    "total_orders",
    "total_returns",
    "return_ratio",
    "returns_last_7d",
    "returns_last_30d",
    "total_refunds",
    "refund_ratio",
    "repeated_reason_count",
    "days_since_delivery",
    "is_returnable",
    "evidence_count",
    "previous_approved_returns",
    "previous_rejected_returns",
    "previous_refunds",
]

FEATURE_SCHEMA_VERSION = "1.0.0"
DEFAULT_DAYS_SINCE_DELIVERY: int = 7
INTEGER_FEATURES = (
    "total_orders",
    "total_returns",
    "returns_last_7d",
    "returns_last_30d",
    "total_refunds",
    "repeated_reason_count",
    "days_since_delivery",
    "evidence_count",
    "previous_approved_returns",
    "previous_rejected_returns",
    "previous_refunds",
)
FLOAT_FEATURES = ("return_ratio", "refund_ratio")
BINARY_FEATURES = ("is_returnable",)
FEATURE_TYPES = {
    **{column: "integer" for column in INTEGER_FEATURES},
    **{column: "float" for column in FLOAT_FEATURES},
    **{column: "binary" for column in BINARY_FEATURES},
}
FEATURE_DEFAULTS = {
    **{column: 0 for column in INTEGER_FEATURES},
    "return_ratio": 0.0,
    "refund_ratio": 0.0,
    "days_since_delivery": DEFAULT_DAYS_SINCE_DELIVERY,
    "is_returnable": 1,
}
FEATURE_TRANSFORMATIONS = {
    **{column: "non-negative integer count" for column in INTEGER_FEATURES},
    "return_ratio": "total_returns / total_orders, rounded to 4 decimal places",
    "refund_ratio": "total_refunds / total_orders, rounded to 4 decimal places",
    "is_returnable": "boolean normalized to 0 or 1",
    "previous_refunds": "defaults to total_refunds when omitted",
}

TARGET_COLUMN: str = "suspicious_label"


def sanitize_feature_dict(features: Dict[str, Any]) -> Dict[str, Any]:
    """
    Normalizes and maps extracted return risk features into the exact canonical ML feature types.
    Handles None values, booleans, and aliases between rule features and ML features.
    """
    # Orders and returns counts
    total_orders = int(features.get("total_orders", 0) or 0)
    total_returns = int(features.get("total_returns", 0) or 0)
    return_ratio = float(features.get("return_ratio", 0.0) or 0.0)

    # Velocity
    returns_7d = int(features.get("returns_last_7d", 0) or 0)
    returns_30d = int(features.get("returns_last_30d", 0) or 0)

    # Refunds (handle refund_count alias if present)
    refund_cnt = features.get("total_refunds", features.get("refund_count", 0))
    total_refunds = int(refund_cnt or 0)
    refund_ratio = float(features.get("refund_ratio", 0.0) or 0.0)
    prev_refunds = int(features.get("previous_refunds", total_refunds) or 0)

    # Claims and patterns
    repeated_reason = int(features.get("repeated_reason_count", 0) or 0)

    # Timing relative to delivery: default to standard delivery window if not specified
    days_deliv = features.get("days_since_delivery")
    if days_deliv is None or days_deliv < 0:
        days_since_delivery = DEFAULT_DAYS_SINCE_DELIVERY
    else:
        days_since_delivery = int(days_deliv)

    # Policy and evidence
    is_ret = features.get("is_returnable", True)
    is_returnable = 1 if (is_ret is True or is_ret == 1 or str(is_ret).lower() in ["true", "1"]) else 0
    evidence_count = int(features.get("evidence_count", 0) or 0)

    # Historical outcomes
    prev_approved = int(features.get("previous_approved_returns", 0) or 0)
    prev_rejected = int(features.get("previous_rejected_returns", 0) or 0)

    return {
        "total_orders": total_orders,
        "total_returns": total_returns,
        "return_ratio": round(return_ratio, 4),
        "returns_last_7d": returns_7d,
        "returns_last_30d": returns_30d,
        "total_refunds": total_refunds,
        "refund_ratio": round(refund_ratio, 4),
        "repeated_reason_count": repeated_reason,
        "days_since_delivery": days_since_delivery,
        "is_returnable": is_returnable,
        "evidence_count": evidence_count,
        "previous_approved_returns": prev_approved,
        "previous_rejected_returns": prev_rejected,
        "previous_refunds": prev_refunds,
    }


def prepare_features_for_ml(raw_features: Dict[str, Any]) -> pd.DataFrame:
    """
    Transforms a single feature dictionary into a pandas DataFrame ready for ML inference,
    strictly ordered by FEATURE_COLUMNS.
    """
    sanitized = sanitize_feature_dict(raw_features)
    # Ensure exact column order
    ordered_data = {col: [sanitized[col]] for col in FEATURE_COLUMNS}
    return pd.DataFrame(ordered_data)


def validate_feature_dataframe(df: pd.DataFrame) -> bool:
    """
    Validates that a DataFrame contains all required feature columns with non-null values.
    """
    missing_cols = [col for col in FEATURE_COLUMNS if col not in df.columns]
    if missing_cols:
        raise ValueError(f"Feature DataFrame is missing required columns: {missing_cols}")
    if df[FEATURE_COLUMNS].isnull().any().any():
        raise ValueError("Feature DataFrame contains null/NaN values in required columns.")
    for column in FEATURE_COLUMNS:
        values = pd.to_numeric(df[column], errors="coerce")
        if values.isnull().any() or not np.isfinite(values.to_numpy(dtype=float)).all():
            raise ValueError(f"Feature column '{column}' must contain finite numeric values.")
    return True
