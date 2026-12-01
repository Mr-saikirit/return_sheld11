import uuid
from datetime import datetime, timezone
from typing import List
from fastapi import HTTPException, status
from sqlalchemy.orm import Session
from backend.app.models.order import Order, OrderItem
from backend.app.models.product import Product
from backend.app.schemas.order import OrderCreate


def create_order(db: Session, user_id: int, order_in: OrderCreate) -> Order:
    """Creates a customer order with items, total calculations, and sets delivered status for immediate return testing."""
    if not order_in.items:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Order must contain at least one item.",
        )

    total_amount = 0.0
    order_items_to_create = []

    for item_in in order_in.items:
        product = db.query(Product).filter(Product.id == item_in.product_id).first()
        if not product:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Product with ID {item_in.product_id} not found.",
            )
        if not product.is_active:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Product '{product.name}' is currently inactive.",
            )

        line_total = product.price * item_in.quantity
        total_amount += line_total

        order_items_to_create.append(
            OrderItem(
                product_id=product.id,
                quantity=item_in.quantity,
                unit_price=product.price,
            )
        )

    now = datetime.now(timezone.utc)
    order_number = f"ORD-{uuid.uuid4().hex[:8].upper()}"

    order = Order(
        order_number=order_number,
        user_id=user_id,
        total_amount=round(total_amount, 2),
        status="DELIVERED",
        delivered_at=now,
    )
    db.add(order)
    db.flush()

    for oi in order_items_to_create:
        oi.order_id = order.id
        db.add(oi)

    db.commit()
    db.refresh(order)
    return order


def get_user_orders(db: Session, user_id: int) -> List[Order]:
    """Retrieve all orders placed by an authenticated user."""
    return (
        db.query(Order)
        .filter(Order.user_id == user_id)
        .order_by(Order.created_at.desc())
        .all()
    )


def get_order_by_id(
    db: Session,
    order_id: int,
    user_id: int,
    is_merchant: bool = False,
) -> Order:
    """Retrieve single order, enforcing customer ownership isolation unless user is a merchant."""
    order = db.query(Order).filter(Order.id == order_id).first()
    if not order:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Order with ID {order_id} not found.",
        )
    if not is_merchant and order.user_id != user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to view this order.",
        )
    return order
