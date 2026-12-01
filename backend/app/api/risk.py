from fastapi import APIRouter,Depends
from backend.app.core.security import require_api_key
from backend.app.schemas.return_schema import ReturnRequest
from backend.app.services.risk_service import analyze
router=APIRouter(prefix="/risk",tags=["risk"])
@router.post("/return-risk",dependencies=[Depends(require_api_key)])
def risk(x:ReturnRequest): return analyze(x.model_dump())
