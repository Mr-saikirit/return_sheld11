from backend.app.fraud_engine.feature_engineering import build_features
from backend.app.fraud_engine.risk_scoring import calculate_risk
from backend.app.fraud_engine.explainability import explain
def analyze(payload):
    f=build_features(payload); score,level,action,reasons=calculate_risk(f); return {"risk_score":score,"risk_level":level,"action":action,"reasons":explain(score,level,reasons)["reasons"],"risk_factors":reasons}
