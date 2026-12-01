"""Compatibility inference wrapper around the active backend model service."""

from typing import Any, Dict, Optional

from backend.app.ml.model_service import model_service


def predict(features: Dict[str, Any]) -> Optional[float]:
    """Return suspicious probability as a percentage, or None if unavailable."""
    probability = model_service.predict_probability(features)
    if probability is None:
        return None
    return round(probability * 100, 2)
