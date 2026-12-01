"""
Return Shield Fraud Risk Engine — Phase 4 Combined Scoring.

Orchestrates multi-layer fraud evaluation:
1. Feature Extraction (customer history, return velocity, refund metrics)
2. Deterministic Rule Engine (auditable governance, safety bounds, policy)
3. Machine Learning Model (probabilistic behavioral classification)
4. Combined Risk Consensus (70% Rule Score / 30% ML Score)
5. Explainable Reasoning & Action Recommendation

GOVERNANCE RATIONALE FOR 70/30 WEIGHTING:
The rule engine serves as the legal, regulatory, and policy baseline (enforcing non-returnable
goods, single-signal bounds, and strict merchant terms). The ML model acts as an auxiliary
pattern-recognition layer. A 70% rule / 30% ML weighting guarantees that the ML model cannot
silently override strong deterministic evidence, while empowering it to appropriately elevate
or attenuate borderline risk assessments.
"""

from datetime import datetime, timezone
from typing import List, Tuple, Dict, Any, Optional
import logging
from sqlalchemy.orm import Session

from backend.app.schemas.risk import RiskSignalDetail
from backend.app.models.risk_assessment import RiskAssessment
from backend.app.models.return_request import ReturnRequest
from backend.app.ml.model_service import model_service
from .feature_engineering import extract_return_risk_features
from .rules import evaluate_rules
from .explainability import generate_explanations

logger = logging.getLogger(__name__)

# Centralized Scoring Weights
RULE_WEIGHT: float = 0.70
ML_WEIGHT: float = 0.30


def calculate_risk_score(signals: List[RiskSignalDetail]) -> Tuple[int, str, str]:
    """
    Computes deterministic rule-based risk score (0-100), tier, and recommended action.
    Sum of signals is clamped between 0 and 100.
    
    Risk Level Boundaries:
      - 0 - 29: LOW
      - 30 - 69: MEDIUM
      - 70 - 100: HIGH
      
    Action Mapping:
      - LOW: AUTO_APPROVE (score <= 15) or STANDARD_REVIEW (score 16-29)
      - MEDIUM: ADDITIONAL_REVIEW
      - HIGH: MANUAL_REVIEW
    """
    raw_score = sum(s.score_contribution for s in signals)
    score = max(0, min(100, raw_score))

    if score <= 29:
        risk_level = "LOW"
        action = "AUTO_APPROVE" if score <= 15 else "STANDARD_REVIEW"
    elif score <= 69:
        risk_level = "MEDIUM"
        action = "ADDITIONAL_REVIEW"
    else:
        risk_level = "HIGH"
        action = "MANUAL_REVIEW"

    return score, risk_level, action


def calculate_combined_risk(
    rule_score: int,
    ml_probability: Optional[float],
) -> Tuple[int, Optional[int], bool, str, str]:
    """
    Combines rule-based score (70%) with ML probability score (30%).
    Formula:
        ml_score = round(ml_probability * 100)
        final_score = round((rule_score * 0.70) + (ml_score * 0.30))
        final_score clamped to 0 - 100.

    If ML is unavailable or ml_probability is None, cleanly falls back
    to rule_score with ml_available=False.

    Returns:
        (final_score, ml_score, ml_available, risk_level, recommended_action)
    """
    if ml_probability is not None and 0.0 <= ml_probability <= 1.0:
        ml_score = int(round(ml_probability * 100))
        final_score = int(round((rule_score * RULE_WEIGHT) + (ml_score * ML_WEIGHT)))
        final_score = max(0, min(100, final_score))
        ml_available = True
    else:
        ml_score = None
        final_score = max(0, min(100, rule_score))
        ml_available = False

    # Risk level boundaries based on final composite score
    if final_score <= 29:
        risk_level = "LOW"
        action = "AUTO_APPROVE" if final_score <= 15 else "STANDARD_REVIEW"
    elif final_score <= 69:
        risk_level = "MEDIUM"
        action = "ADDITIONAL_REVIEW"
    else:
        risk_level = "HIGH"
        action = "MANUAL_REVIEW"

    return final_score, ml_score, ml_available, risk_level, action


def evaluate_return_risk(db: Session, return_id: int) -> RiskAssessment:
    """
    Orchestrates the Return Shield Phase 4 Combined Risk Pipeline:
    1. Fetches return request context
    2. Extracts historical, situational, and behavioral features
    3. Evaluates deterministic multi-signal rules (Rule Score)
    4. Evaluates ML RandomForest classifier (ML Probability)
    5. Combines Rule Score (70%) and ML Score (30%)
    6. Generates explainable merchant reasons
    7. Persists enriched assessment in the database
    """
    return_req = (
        db.query(ReturnRequest).filter(ReturnRequest.id == return_id).first()
    )
    if not return_req:
        raise ValueError(f"Return request with ID {return_id} does not exist.")

    # 1. Feature Engineering
    features = extract_return_risk_features(db, return_req)

    # 2. Rule Evaluation
    signals = evaluate_rules(features)

    # 3. Deterministic Rule Score
    rule_score, _, _ = calculate_risk_score(signals)

    # 4. ML Prediction (with graceful fallback if model file unavailable)
    ml_probability = None
    try:
        if model_service.is_available():
            ml_probability = model_service.predict_probability(features)
    except Exception as exc:
        logger.warning(f"ML risk prediction encountered error: {exc}. Falling back to rule engine.")
        ml_probability = None

    # 5. Combined Risk Decision
    final_score, ml_score, ml_available, risk_level, action = calculate_combined_risk(
        rule_score=rule_score,
        ml_probability=ml_probability,
    )

    # 6. Explainability Narrative
    reasons = generate_explanations(
        signals=signals,
        features=features,
        ml_probability=ml_probability,
        ml_available=ml_available,
    )

    signals_data = [s.model_dump() for s in signals]
    engine_version = "2.0.0-rules+ml" if ml_available else "2.0.0-rules-fallback"

    # 7. Persist or Update RiskAssessment
    assessment = (
        db.query(RiskAssessment)
        .filter(RiskAssessment.return_request_id == return_id)
        .first()
    )
    if assessment:
        assessment.risk_score = final_score
        assessment.rule_score = rule_score
        assessment.ml_probability = ml_probability
        assessment.ml_score = ml_score
        assessment.ml_available = ml_available
        assessment.risk_level = risk_level
        assessment.recommended_action = action
        assessment.reasons = reasons
        assessment.signals = signals_data
        assessment.engine_version = engine_version
        assessment.evaluated_at = datetime.now(timezone.utc)
    else:
        assessment = RiskAssessment(
            return_request_id=return_req.id,
            customer_id=return_req.user_id,
            risk_score=final_score,
            rule_score=rule_score,
            ml_probability=ml_probability,
            ml_score=ml_score,
            ml_available=ml_available,
            risk_level=risk_level,
            recommended_action=action,
            reasons=reasons,
            signals=signals_data,
            engine_version=engine_version,
            evaluated_at=datetime.now(timezone.utc),
        )
        db.add(assessment)

    db.commit()
    db.refresh(assessment)
    return assessment
