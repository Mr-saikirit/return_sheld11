"""Compatibility access to the canonical validated training dataset."""

from pathlib import Path
from typing import Optional, Union

import pandas as pd

from backend.app.ml.dataset import load_training_dataset

REPO_ROOT = Path(__file__).resolve().parents[2]
DATA_FILE = REPO_ROOT / "data" / "return_history.csv"


def load(path: Optional[Union[str, Path]] = None) -> pd.DataFrame:
    """Load and validate the canonical training dataset."""
    frame, _, _ = load_training_dataset(Path(path) if path else DATA_FILE)
    return frame
