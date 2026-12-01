from typing import List, Optional
from fastapi import HTTPException, status
from sqlalchemy.orm import Session
from backend.app.models.product import Product


def get_all_products(db: Session, active_only: bool = True) -> List[Product]:
    """Retrieve catalog products."""
    query = db.query(Product)
    if active_only:
        query = query.filter(Product.is_active == True)
    return query.order_by(Product.id.asc()).all()


def get_product_by_id(db: Session, product_id: int) -> Product:
    """Retrieve single product by id or raise 404."""
    product = db.query(Product).filter(Product.id == product_id).first()
    if not product:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Product with ID {product_id} not found.",
        )
    return product
