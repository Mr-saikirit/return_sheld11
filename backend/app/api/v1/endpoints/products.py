from typing import List
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.app.database.session import get_db
from backend.app.schemas.product import ProductRead
from backend.app.services.product_service import get_all_products, get_product_by_id

router = APIRouter()


@router.get("", response_model=List[ProductRead])
def list_products(db: Session = Depends(get_db)) -> List[ProductRead]:
    """Retrieve catalog products with transparent return policy indicators."""
    return get_all_products(db)


@router.get("/{product_id}", response_model=ProductRead)
def retrieve_product(product_id: int, db: Session = Depends(get_db)) -> ProductRead:
    """Retrieve full product details including return eligibility and policy window."""
    return get_product_by_id(db, product_id)
