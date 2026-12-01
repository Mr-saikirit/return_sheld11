from fastapi import APIRouter
from backend.app.database.crud import all_rows
router=APIRouter(prefix="/merchant",tags=["merchant"])
@router.get("/dashboard")
def dashboard():
    rows=all_rows("return_requests"); return {"total":len(rows),"high_risk":sum(r["risk_level"]=="HIGH" for r in rows),"requests":rows}
