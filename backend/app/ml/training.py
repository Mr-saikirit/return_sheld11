"""Reproducible training and evaluation for the canonical Random Forest model."""

import hashlib
import json
import platform
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Optional, Tuple

import joblib
import pandas as pd
import sklearn
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import (
    StratifiedKFold,
    cross_validate,
    train_test_split,
)

from backend.app.ml.dataset import validate_training_dataframe
from backend.app.ml.feature_engineering import (
    FEATURE_COLUMNS,
    FEATURE_DEFAULTS,
    FEATURE_SCHEMA_VERSION,
    FEATURE_TRANSFORMATIONS,
    FEATURE_TYPES,
    TARGET_COLUMN,
    validate_feature_dataframe,
)

REPO_ROOT = Path(__file__).resolve().parents[3]
MODEL_VERSION = "1.1.0"
MODEL_FILENAME = "return_fraud_model_v1_1_0.joblib"
MODEL_PATH = REPO_ROOT / "models" / MODEL_FILENAME
METADATA_PATH = REPO_ROOT / "models" / "model_metadata.json"
RANDOM_SEED = 42
TEST_SIZE = 0.2
CROSS_VALIDATION_FOLDS = 5
MODEL_PARAMETERS = {
    "n_estimators": 100,
    "max_depth": 6,
    "min_samples_split": 4,
    "random_state": RANDOM_SEED,
    "n_jobs": 1,
}


def _new_classifier() -> RandomForestClassifier:
    return RandomForestClassifier(**MODEL_PARAMETERS)


def _split_dataset(
    frame: pd.DataFrame,
) -> Tuple[pd.DataFrame, pd.DataFrame, pd.Series, pd.Series]:
    features = frame.loc[:, FEATURE_COLUMNS]
    target = frame[TARGET_COLUMN]
    validate_feature_dataframe(features)
    if int(target.value_counts().min()) < 2:
        raise ValueError("Each target class needs at least two records for stratified splitting.")
    return train_test_split(
        features,
        target,
        test_size=TEST_SIZE,
        random_state=RANDOM_SEED,
        stratify=target,
    )


def _classification_metrics(model, features: pd.DataFrame, target: pd.Series) -> Dict[str, object]:
    predictions = model.predict(features)
    probabilities = model.predict_proba(features)
    class_one_index = list(model.classes_).index(1)
    positive_probabilities = probabilities[:, class_one_index]

    return {
        "accuracy": round(float(accuracy_score(target, predictions)), 4),
        "precision": round(float(precision_score(target, predictions, zero_division=0)), 4),
        "recall": round(float(recall_score(target, predictions, zero_division=0)), 4),
        "f1_score": round(float(f1_score(target, predictions, zero_division=0)), 4),
        "roc_auc": round(float(roc_auc_score(target, positive_probabilities)), 4),
        "confusion_matrix": confusion_matrix(target, predictions, labels=[0, 1]).tolist(),
        "classification_report": classification_report(
            target,
            predictions,
            labels=[0, 1],
            target_names=["normal_0", "suspicious_1"],
            output_dict=True,
            zero_division=0,
        ),
    }


def _cross_validation_metrics(
    features: pd.DataFrame, target: pd.Series
) -> Tuple[int, Dict[str, Dict[str, float]]]:
    folds = min(CROSS_VALIDATION_FOLDS, int(target.value_counts().min()))
    if folds < 2:
        raise ValueError("At least two records per class are required for cross-validation.")

    cv = StratifiedKFold(n_splits=folds, shuffle=True, random_state=RANDOM_SEED)
    scores = cross_validate(
        _new_classifier(),
        features,
        target,
        cv=cv,
        scoring=("accuracy", "precision", "recall", "f1", "roc_auc"),
        n_jobs=1,
        error_score="raise",
    )
    results = {
        metric: {
            "mean": round(float(scores[f"test_{metric}"].mean()), 4),
            "std": round(float(scores[f"test_{metric}"].std()), 4),
        }
        for metric in ("accuracy", "precision", "recall", "f1", "roc_auc")
    }
    return folds, results


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as artifact:
        for chunk in iter(lambda: artifact.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def train_and_save(
    source: pd.DataFrame,
    dataset_name: str,
    dataset_sha256: str,
    validation_report: Dict[str, object],
    synthetic: bool,
    models_dir: Optional[Path] = None,
) -> Dict[str, object]:
    """Validate, train, evaluate, and atomically persist a versioned artifact."""
    frame, current_validation = validate_training_dataframe(source)
    validation = dict(current_validation)
    validation.update(validation_report)
    x_train, x_test, y_train, y_test = _split_dataset(frame)

    folds, cross_validation = _cross_validation_metrics(x_train, y_train)
    model = _new_classifier()
    model.fit(x_train, y_train)
    holdout_metrics = _classification_metrics(model, x_test, y_test)

    model_importance = [
        {
            "feature": feature,
            "importance": round(float(importance), 6),
            "interpretation": "Impurity-based predictive importance; not causal.",
        }
        for feature, importance in sorted(
            zip(FEATURE_COLUMNS, model.feature_importances_),
            key=lambda item: item[1],
            reverse=True,
        )
    ]

    output_dir = Path(models_dir) if models_dir else MODEL_PATH.parent
    output_dir.mkdir(parents=True, exist_ok=True)
    artifact_path = output_dir / MODEL_FILENAME
    temporary_artifact = artifact_path.with_name(artifact_path.name + ".tmp")
    joblib.dump(model, temporary_artifact)
    temporary_artifact.replace(artifact_path)

    metadata: Dict[str, object] = {
        "model_name": "Return Fraud Random Forest",
        "model_version": MODEL_VERSION,
        "algorithm": "RandomForestClassifier",
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "python_version": platform.python_version(),
        "scikit_learn_version": sklearn.__version__,
        "dataset": {
            "file": Path(dataset_name).name,
            "version": f"sha256:{dataset_sha256}",
            "synthetic": bool(synthetic),
            "total_records": int(len(frame)),
            "train_records": int(len(x_train)),
            "test_records": int(len(x_test)),
            "class_distribution": {
                "normal_0": int((frame[TARGET_COLUMN] == 0).sum()),
                "suspicious_1": int((frame[TARGET_COLUMN] == 1).sum()),
            },
            "validation": validation,
        },
        "feature_schema_version": FEATURE_SCHEMA_VERSION,
        "features": FEATURE_COLUMNS,
        "feature_schema": {
            "types": FEATURE_TYPES,
            "defaults": FEATURE_DEFAULTS,
            "transformations": FEATURE_TRANSFORMATIONS,
        },
        "target": TARGET_COLUMN,
        "training_config": {
            "test_size": TEST_SIZE,
            "random_seed": RANDOM_SEED,
            "cross_validation_folds": folds,
            "hyperparameters": MODEL_PARAMETERS,
        },
        "metrics": holdout_metrics,
        "cross_validation": cross_validation,
        "feature_importance": model_importance,
        "artifact": {
            "path": artifact_path.relative_to(REPO_ROOT).as_posix()
            if artifact_path.is_relative_to(REPO_ROOT)
            else artifact_path.name,
            "sha256": _sha256_file(artifact_path),
        },
        "known_limitations": [
            "The bundled dataset is synthetic; these metrics do not establish real-world fraud performance.",
            "Feature importance describes model associations and is not a causal explanation.",
            "Thresholds and operational actions remain governed by the existing risk engine.",
        ],
        "data_leakage_safeguards": [
            "Only the canonical FEATURE_COLUMNS are passed to the estimator.",
            "Unexpected dataset columns are rejected.",
            "The target label is separated from model features.",
            "The held-out test partition is not used for training or cross-validation.",
        ],
    }
    metadata_path = output_dir / METADATA_PATH.name
    temporary_metadata = metadata_path.with_name(metadata_path.name + ".tmp")
    temporary_metadata.write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    temporary_metadata.replace(metadata_path)
    return metadata


def evaluate_saved_model(
    source: pd.DataFrame, model_path: Optional[Path] = None
) -> Dict[str, object]:
    """Evaluate the saved estimator on the reproducible stratified holdout split."""
    frame, _ = validate_training_dataframe(source)
    _, x_test, _, y_test = _split_dataset(frame)
    artifact_path = Path(model_path) if model_path else MODEL_PATH
    if not artifact_path.is_file():
        raise FileNotFoundError(f"Model artifact does not exist: {artifact_path}")
    model = joblib.load(artifact_path)
    if list(getattr(model, "feature_names_in_", [])) != FEATURE_COLUMNS:
        raise ValueError("Saved model feature schema does not match the canonical schema.")
    return _classification_metrics(model, x_test, y_test)
