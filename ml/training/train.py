"""Compatibility entrypoint for the canonical model training command."""

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT))

from scripts.train_model import main


if __name__ == "__main__":
    main()
