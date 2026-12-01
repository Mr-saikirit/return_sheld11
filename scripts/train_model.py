"""Generate or load a dataset, then train the canonical ReturnShield model."""

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from backend.app.ml.dataset import load_training_dataset
from backend.app.ml.training import MODEL_PATH, train_and_save

DATA_FILE = REPO_ROOT / "data" / "return_history.csv"


def generate_synthetic_historical_data(
    filepath: Path, n_records: int = 1000, seed: int = 42
) -> pd.DataFrame:
    """Write deterministic, internally consistent synthetic training records."""
    if n_records < 20:
        raise ValueError("Synthetic generation requires at least 20 records.")

    rng = np.random.RandomState(seed)
    normal_count = int(round(n_records * 0.65))
    records = []

    for label, count in ((0, normal_count), (1, n_records - normal_count)):
        for _ in range(count):
            total_orders = int(rng.randint(4, 30) if label == 0 else rng.randint(3, 16))
            if label == 0:
                total_returns = int(
                    rng.randint(0, max(1, total_orders // 4) + 1)
                )
                returns_30d = int(
                    rng.choice([0, 1, 2, 3], p=[0.58, 0.32, 0.08, 0.02])
                )
                returns_7d = int(rng.choice([0, 1, 2], p=[0.92, 0.07, 0.01]))
                total_refunds = int(rng.randint(0, total_returns + 1))
                repeated_reason = int(rng.choice([0, 1, 2], p=[0.88, 0.09, 0.03]))
                days_since_delivery = int(rng.randint(1, 28))
                is_returnable = int(rng.choice([1, 0], p=[0.97, 0.03]))
                evidence_count = int(rng.choice([0, 1, 2, 3], p=[0.08, 0.37, 0.42, 0.13]))
                previous_rejected = int(rng.choice([0, 1], p=[0.96, 0.04]))
            else:
                pattern = str(
                    rng.choice(
                        ["velocity", "high_refund", "immediate_no_evidence", "stealth"]
                    )
                )
                if pattern == "velocity":
                    total_returns = int(rng.randint(2, total_orders + 1))
                    returns_30d = int(rng.randint(2, total_returns + 1))
                    returns_7d = int(rng.randint(1, returns_30d + 1))
                    total_refunds = int(rng.randint(1, total_returns + 1))
                    repeated_reason = int(rng.randint(1, 5))
                    days_since_delivery = int(rng.choice([0, 1, 2, 4]))
                    is_returnable = int(rng.choice([1, 0], p=[0.85, 0.15]))
                    evidence_count = int(rng.choice([0, 1], p=[0.75, 0.25]))
                    previous_rejected = int(rng.choice([0, 1, 2], p=[0.40, 0.40, 0.20]))
                elif pattern == "high_refund":
                    total_returns = int(rng.randint(2, total_orders + 1))
                    returns_30d = int(rng.randint(1, total_returns + 1))
                    returns_7d = int(rng.randint(0, returns_30d + 1))
                    total_refunds = int(rng.randint(2, total_returns + 1))
                    repeated_reason = int(rng.randint(1, 4))
                    days_since_delivery = int(rng.choice([0, 1, 14, 15, 20]))
                    is_returnable = 1
                    evidence_count = int(rng.choice([0, 1, 2], p=[0.70, 0.20, 0.10]))
                    previous_rejected = int(rng.choice([0, 1, 2], p=[0.50, 0.35, 0.15]))
                elif pattern == "stealth":
                    total_returns = int(rng.randint(2, min(4, total_orders) + 1))
                    returns_30d = int(rng.randint(1, min(3, total_returns) + 1))
                    returns_7d = int(rng.choice([0, 1]))
                    total_refunds = int(rng.randint(1, total_returns + 1))
                    repeated_reason = int(rng.choice([1, 2]))
                    days_since_delivery = int(rng.randint(3, 12))
                    is_returnable = 1
                    evidence_count = int(rng.choice([0, 1], p=[0.60, 0.40]))
                    previous_rejected = int(rng.choice([0, 1], p=[0.75, 0.25]))
                else:
                    total_returns = int(rng.randint(1, total_orders + 1))
                    returns_30d = int(rng.randint(1, total_returns + 1))
                    returns_7d = int(rng.randint(0, returns_30d + 1))
                    total_refunds = int(rng.randint(1, total_returns + 1))
                    repeated_reason = int(rng.randint(1, 3))
                    days_since_delivery = 0
                    is_returnable = int(rng.choice([1, 0], p=[0.80, 0.20]))
                    evidence_count = 0
                    previous_rejected = int(rng.choice([0, 1], p=[0.70, 0.30]))

            total_returns = min(total_returns, total_orders)
            returns_30d = min(returns_30d, total_returns)
            returns_7d = min(returns_7d, returns_30d)
            total_refunds = min(total_refunds, total_returns)
            repeated_reason = min(repeated_reason, total_returns)
            previous_rejected = min(previous_rejected, total_returns)
            previous_approved = total_returns - previous_rejected
            records.append(
                {
                    "total_orders": total_orders,
                    "total_returns": total_returns,
                    "return_ratio": round(total_returns / total_orders, 4),
                    "returns_last_7d": returns_7d,
                    "returns_last_30d": returns_30d,
                    "total_refunds": total_refunds,
                    "refund_ratio": round(total_refunds / total_orders, 4),
                    "repeated_reason_count": repeated_reason,
                    "days_since_delivery": days_since_delivery,
                    "is_returnable": is_returnable,
                    "evidence_count": evidence_count,
                    "previous_approved_returns": previous_approved,
                    "previous_rejected_returns": previous_rejected,
                    "previous_refunds": total_refunds,
                    "suspicious_label": label,
                }
            )

    rng.shuffle(records)
    frame = pd.DataFrame(records)
    filepath.parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(filepath, index=False)
    return frame


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--dataset",
        type=Path,
        default=DATA_FILE,
        help="CSV to train from (default: data/return_history.csv)",
    )
    parser.add_argument(
        "--generate-synthetic",
        action="store_true",
        help="Regenerate the deterministic synthetic dataset before training.",
    )
    parser.add_argument("--records", type=int, default=1000)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument(
        "--synthetic",
        action="store_true",
        help="Mark a custom input dataset as synthetic in model metadata.",
    )
    args = parser.parse_args()
    dataset_path = args.dataset.resolve()

    generated = args.generate_synthetic or (
        not dataset_path.exists() and dataset_path == DATA_FILE.resolve()
    )
    if generated:
        generate_synthetic_historical_data(dataset_path, args.records, args.seed)

    frame, validation_report, dataset_sha256 = load_training_dataset(dataset_path)
    synthetic = generated or args.synthetic or dataset_path == DATA_FILE.resolve()
    metadata = train_and_save(
        source=frame,
        dataset_name=str(dataset_path),
        dataset_sha256=dataset_sha256,
        validation_report=validation_report,
        synthetic=synthetic,
    )

    print(f"Validated {metadata['dataset']['total_records']} records.")
    print(f"Model saved to {MODEL_PATH}")
    print(f"Metadata saved to {MODEL_PATH.parent / 'model_metadata.json'}")
    print("Holdout metrics:")
    for metric in ("accuracy", "precision", "recall", "f1_score", "roc_auc"):
        print(f"  {metric}: {metadata['metrics'][metric]}")
    if synthetic:
        print("Dataset provenance: synthetic; metrics are not real-world performance claims.")


if __name__ == "__main__":
    main()
