from fastapi import APIRouter
from backend.app.schemas.auth import LoginRequest
router=APIRouter(prefix="/auth",tags=["auth"])
@router.post("/login")
def login(x:LoginRequest): return {"token":"demo-token","email":x.email,"role":"customer"}
