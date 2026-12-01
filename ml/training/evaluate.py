"""Evaluate the active model using the canonical dataset and holdout split."""

import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT))

from backend.app.ml.dataset import load_training_dataset
from backend.app.ml.training import evaluate_saved_model

DATA_FILE = REPO_ROOT / "data" / "return_history.csv"


def main() -> None:
    frame, _, _ = load_training_dataset(DATA_FILE)
    metrics = evaluate_saved_model(frame)
    print(json.dumps(metrics, indent=2))


if __name__ == "__main__":
    main()
