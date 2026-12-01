from fastapi import APIRouter,Depends
from backend.app.core.security import require_api_key
from backend.app.database.crud import all_rows
router=APIRouter(prefix="/customers",tags=["customers"])
@router.get("/",dependencies=[Depends(require_api_key)])
def customers(): return all_rows("customers")
