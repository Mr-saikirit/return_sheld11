from fastapi import APIRouter
from backend.app.schemas.return_schema import ReturnRequest
from backend.app.services.return_service import create_return
from backend.app.database.crud import all_rows
router=APIRouter(prefix="/returns",tags=["returns"])
@router.post("/")
def request_return(x:ReturnRequest): return create_return(x.model_dump())
@router.get("/")
def returns(): return all_rows("return_requests")
