from typing import List, Dict, Any, Optional
from backend.app.schemas.risk import RiskSignalDetail


def generate_explanations(
    signals: List[RiskSignalDetail],
    features: Optional[Dict[str, Any]] = None,
    ml_probability: Optional[float] = None,
    ml_available: bool = True,
) -> List[str]:
    """
    Transforms triggered signals and ML predictions into prioritized, merchant-friendly explanations.
    Signals are prioritized in descending order of risk contribution so merchants
    immediately see the primary drivers behind the score.
    """
    reasons: List[str] = []

    if not signals:
        reasons.append(
            "Clean customer profile: No suspicious frequency, velocity, policy, or claim pattern indicators detected."
        )
    else:
        # Sort by score_contribution descending
        sorted_signals = sorted(signals, key=lambda s: s.score_contribution, reverse=True)
        reasons.extend([s.reason for s in sorted_signals])

    # Append ML model contribution narrative if evaluated
    if ml_probability is not None and ml_available:
        pct = int(round(ml_probability * 100))
        if ml_probability >= 0.70:
            reasons.append(
                f"Machine-learning model estimates elevated suspicious-return probability ({pct}%)."
            )
        elif ml_probability <= 0.30:
            reasons.append(
                f"Machine-learning model estimates low suspicious-return probability ({pct}%)."
            )
        else:
            reasons.append(
                f"Machine-learning model estimates moderate suspicious-return probability ({pct}%)."
            )
    elif not ml_available:
        reasons.append(
            "Machine-learning risk estimation unavailable; assessed using deterministic rule engine."
        )

    return reasons



def explain(score: int, level: str, reasons: List[str]) -> Dict[str, Any]:
    """
    Returns a top-level narrative summary and driver list.
    """
    return {
        "summary": f"{level} risk assessment with composite score {score}/100",
        "reasons": reasons or ["Standard return request with normal behavior patterns."],
    }
