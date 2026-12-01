from fastapi import APIRouter
from backend.app.database.crud import all_rows
router=APIRouter(prefix="/orders",tags=["orders"])
@router.get("/")
def orders(): return all_rows("orders")
