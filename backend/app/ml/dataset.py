"""Dataset validation shared by the Return Shield ML training tools."""

import hashlib
from pathlib import Path
from typing import Dict, Tuple

import numpy as np
import pandas as pd

from backend.app.ml.feature_engineering import (
    BINARY_FEATURES,
    FEATURE_COLUMNS,
    INTEGER_FEATURES,
    TARGET_COLUMN,
)

COUNT_FEATURES = (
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


def validate_training_dataframe(
    source: pd.DataFrame,
) -> Tuple[pd.DataFrame, Dict[str, object]]:
    """Validate schema and relationships, then remove exact duplicate records."""
    if source.empty:
        raise ValueError("Training dataset is empty.")
    if source.columns.duplicated().any():
        raise ValueError("Training dataset contains duplicate column names.")

    required = FEATURE_COLUMNS + [TARGET_COLUMN]
    missing = [column for column in required if column not in source.columns]
    unexpected = [column for column in source.columns if column not in required]
    if missing or unexpected:
        details = []
        if missing:
            details.append(f"missing columns: {missing}")
        if unexpected:
            details.append(
                f"unexpected columns (possible target leakage): {unexpected}"
            )
        raise ValueError("Invalid training dataset schema; " + "; ".join(details))

    frame = source.loc[:, required].copy()
    for column in required:
        values = pd.to_numeric(frame[column], errors="coerce")
        if values.isna().any():
            raise ValueError(f"Column '{column}' contains missing or non-numeric values.")
        if not np.isfinite(values.to_numpy(dtype=float)).all():
            raise ValueError(f"Column '{column}' contains non-finite values.")
        frame[column] = values

    integer_columns = list(INTEGER_FEATURES) + list(BINARY_FEATURES) + [TARGET_COLUMN]
    for column in integer_columns:
        values = frame[column].to_numpy(dtype=float)
        if not np.equal(values, np.floor(values)).all():
            raise ValueError(f"Column '{column}' must contain integer values.")
        frame[column] = frame[column].astype("int64")

    if not set(frame[TARGET_COLUMN].unique()).issubset({0, 1}):
        raise ValueError(f"Target '{TARGET_COLUMN}' must contain only labels 0 and 1.")
    if frame[TARGET_COLUMN].nunique() != 2:
        raise ValueError("Training dataset must contain both target classes.")

    invalid_counts = {
        column: int((frame[column] < 0).sum())
        for column in COUNT_FEATURES
        if (frame[column] < 0).any()
    }
    if invalid_counts:
        raise ValueError(f"Count features cannot be negative: {invalid_counts}")

    for column in ("return_ratio", "refund_ratio"):
        if ((frame[column] < 0) | (frame[column] > 1)).any():
            raise ValueError(f"Column '{column}' must be between 0 and 1.")
    if not frame["is_returnable"].isin([0, 1]).all():
        raise ValueError("'is_returnable' must contain only 0 or 1.")
    if (frame["total_orders"] == 0).any():
        raise ValueError("'total_orders' must be greater than zero.")

    inconsistent = {
        "total_returns > total_orders": frame["total_returns"] > frame["total_orders"],
        "returns_last_7d > returns_last_30d": frame["returns_last_7d"] > frame["returns_last_30d"],
        "returns_last_30d > total_returns": frame["returns_last_30d"] > frame["total_returns"],
        "total_refunds > total_returns": frame["total_refunds"] > frame["total_returns"],
        "previous_refunds > total_refunds": frame["previous_refunds"] > frame["total_refunds"],
        "previous outcomes > total_returns": (
            frame["previous_approved_returns"] + frame["previous_rejected_returns"]
        ) > frame["total_returns"],
        "repeated_reason_count > total_returns": (
            frame["repeated_reason_count"] > frame["total_returns"]
        ),
    }
    for column, count_column in (
        ("return_ratio", "total_returns"),
        ("refund_ratio", "total_refunds"),
    ):
        expected = frame[count_column] / frame["total_orders"]
        inconsistent[f"{column} inconsistent with counts"] = ~np.isclose(
            frame[column].to_numpy(dtype=float),
            expected.to_numpy(dtype=float),
            atol=0.00011,
            rtol=0.0,
        )

    invalid_rows = {
        reason: int(mask.sum())
        for reason, mask in inconsistent.items()
        if mask.any()
    }
    if invalid_rows:
        raise ValueError(f"Training dataset contains inconsistent values: {invalid_rows}")

    duplicate_features = frame.groupby(FEATURE_COLUMNS, dropna=False)[
        TARGET_COLUMN
    ].nunique()
    if (duplicate_features > 1).any():
        raise ValueError(
            "Identical feature rows have conflicting target labels; resolve them before training."
        )

    duplicate_count = int(frame.duplicated().sum())
    frame = frame.drop_duplicates().reset_index(drop=True)
    class_distribution = {
        str(label): int(count)
        for label, count in frame[TARGET_COLUMN].value_counts().sort_index().items()
    }
    report: Dict[str, object] = {
        "input_rows": int(len(source)),
        "training_rows": int(len(frame)),
        "exact_duplicates_removed": duplicate_count,
        "class_distribution": class_distribution,
    }
    return frame, report


def load_training_dataset(path: Path) -> Tuple[pd.DataFrame, Dict[str, object], str]:
    """Load, validate, and hash a CSV dataset without exposing its contents."""
    path = Path(path)
    if not path.is_file():
        raise FileNotFoundError(f"Training dataset does not exist: {path}")

    contents = path.read_bytes()
    dataset_hash = hashlib.sha256(contents).hexdigest()
    source = pd.read_csv(path)
    validated, report = validate_training_dataframe(source)
    return validated, report, dataset_hash
