"""
Return Shield Model Service — Phase 4 ML Risk Prediction.

Provides cached loading, input validation, and probability prediction for the
RandomForest return fraud classification model.

Handles model loading gracefully:
- If model file is absent or corrupted, falls back without raising unhandled exceptions.
- Caches the model in memory to prevent reloading overhead on each API request.
"""

from pathlib import Path
from typing import Dict, Any, Optional
import logging
import joblib
import numpy as np

from backend.app.ml.feature_engineering import (
    prepare_features_for_ml,
    FEATURE_COLUMNS,
)

logger = logging.getLogger(__name__)

# Versioned active model artifact; older artifacts remain available for rollback.
REPO_ROOT = Path(__file__).resolve().parent.parent.parent.parent
DEFAULT_MODEL_PATH = REPO_ROOT / "models" / "return_fraud_model_v1_1_0.joblib"


class MLModelService:
    """
    Service for serving ML return risk predictions.
    Loads and caches the model artifact in memory.
    """

    def __init__(self, model_path: Optional[Path] = None):
        self.model_path = Path(model_path) if model_path else DEFAULT_MODEL_PATH
        self._model = None
        self._is_loaded = False
        self._load_error: Optional[str] = None

    def load_model(self, force_reload: bool = False) -> bool:
        """
        Loads model into memory if not already loaded.
        Returns True if model is loaded and ready, False otherwise.
        """
        if self._is_loaded and not force_reload:
            return True

        if not self.model_path.exists():
            self._model = None
            self._is_loaded = False
            self._load_error = f"Model file not found at: {self.model_path}"
            logger.warning(self._load_error)
            return False

        try:
            model = joblib.load(self.model_path)
            feature_names = getattr(model, "feature_names_in_", None)
            if feature_names is None or list(feature_names) != FEATURE_COLUMNS:
                raise ValueError("Model artifact feature names do not match the active schema.")
            if getattr(model, "n_features_in_", None) != len(FEATURE_COLUMNS):
                raise ValueError("Model artifact feature count does not match the active schema.")
            if 1 not in list(getattr(model, "classes_", [])):
                raise ValueError("Model artifact does not provide the suspicious class.")
            self._model = model
            self._is_loaded = True
            self._load_error = None
            logger.info(f"Loaded Return Shield ML model from {self.model_path}")
            return True
        except Exception as e:
            self._model = None
            self._is_loaded = False
            self._load_error = str(e)
            logger.error(f"Failed to load Return Shield ML model from {self.model_path}: {e}")
            return False

    def is_available(self) -> bool:
        """Checks if model is successfully loaded and ready for prediction."""
        if not self._is_loaded:
            self.load_model()
        return self._is_loaded and self._model is not None

    def predict_probability(self, features: Dict[str, Any]) -> Optional[float]:
        """
        Predicts the suspicious return probability (0.0 to 1.0) given a feature dictionary.
        Returns None if model is unavailable or prediction encounters an error.
        """
        if not self.is_available():
            logger.warning(f"ML model unavailable for prediction: {self._load_error}")
            return None

        try:
            # 1. Transform and order features
            feature_df = prepare_features_for_ml(features)

            # 2. Predict probability for class 1 (suspicious_label = 1)
            probabilities = self._model.predict_proba(feature_df)

            # Locate probability for class 1
            if hasattr(self._model, "classes_") and len(self._model.classes_) == 2:
                prob_idx = 1 if self._model.classes_[1] == 1 else 0
                prob = float(probabilities[0][prob_idx])
            else:
                prob = float(probabilities[0][1])

            # Clamp between 0.0 and 1.0
            clamped_prob = max(0.0, min(1.0, prob))
            return round(clamped_prob, 4)
        except Exception as exc:
            logger.error(f"ML prediction failed: {exc}", exc_info=True)
            return None


# Global singleton instance
model_service = MLModelService()
