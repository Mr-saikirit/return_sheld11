from fastapi import APIRouter
from backend.app.database.crud import all_rows
router=APIRouter(prefix="/products",tags=["products"])
@router.get("/")
def products(): return all_rows("products")
