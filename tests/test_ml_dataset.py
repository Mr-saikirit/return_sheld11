import pandas as pd
import pytest

from backend.app.ml.dataset import validate_training_dataframe
from backend.app.ml.feature_engineering import (
    FEATURE_COLUMNS,
    FEATURE_DEFAULTS,
    TARGET_COLUMN,
    prepare_features_for_ml,
)
from scripts.train_model import generate_synthetic_historical_data


def valid_dataset() -> pd.DataFrame:
    first = {
        "total_orders": 10,
        "total_returns": 2,
        "return_ratio": 0.2,
        "returns_last_7d": 0,
        "returns_last_30d": 1,
        "total_refunds": 1,
        "refund_ratio": 0.1,
        "repeated_reason_count": 0,
        "days_since_delivery": 4,
        "is_returnable": 1,
        "evidence_count": 1,
        "previous_approved_returns": 1,
        "previous_rejected_returns": 0,
        "previous_refunds": 1,
        TARGET_COLUMN: 0,
    }
    second = {
        **first,
        "total_returns": 5,
        "return_ratio": 0.5,
        "returns_last_7d": 1,
        "returns_last_30d": 2,
        "total_refunds": 3,
        "refund_ratio": 0.3,
        "repeated_reason_count": 1,
        "days_since_delivery": 0,
        "evidence_count": 0,
        "previous_approved_returns": 2,
        "previous_rejected_returns": 1,
        "previous_refunds": 2,
        TARGET_COLUMN: 1,
    }
    return pd.DataFrame([first, second])


def test_validate_training_dataframe_removes_exact_duplicates():
    source = pd.concat([valid_dataset(), valid_dataset().iloc[[0]]], ignore_index=True)

    frame, report = validate_training_dataframe(source)

    assert len(frame) == 2
    assert report["input_rows"] == 3
    assert report["training_rows"] == 2
    assert report["exact_duplicates_removed"] == 1


@pytest.mark.parametrize(
    "change, message",
    [
        ({"risk_score": 90}, "unexpected columns"),
        ({"total_returns": 3}, "inconsistent values"),
        ({"suspicious_label": 2}, "only labels 0 and 1"),
    ],
)
def test_validate_training_dataframe_rejects_leakage_and_invalid_values(change, message):
    source = valid_dataset()
    column, value = next(iter(change.items()))
    if column in source.columns:
        source.loc[0, column] = value
    else:
        source[column] = value

    with pytest.raises(ValueError, match=message):
        validate_training_dataframe(source)


def test_validate_training_dataframe_rejects_missing_columns():
    source = valid_dataset().drop(columns=["evidence_count"])

    with pytest.raises(ValueError, match="missing columns"):
        validate_training_dataframe(source)


def test_feature_defaults_match_inference_sanitizer():
    features = prepare_features_for_ml({})

    assert list(features.columns) == FEATURE_COLUMNS
    assert features.iloc[0]["days_since_delivery"] == FEATURE_DEFAULTS["days_since_delivery"]


def test_synthetic_generator_produces_validated_rows(tmp_path):
    dataset_path = tmp_path / "synthetic.csv"

    generated = generate_synthetic_historical_data(dataset_path, n_records=100, seed=7)
    validated, report = validate_training_dataframe(generated)

    assert len(validated) <= 100
    assert report["input_rows"] == 100
    assert report["exact_duplicates_removed"] == 100 - len(validated)
    assert dataset_path.is_file()
