from typing import List, Any, Dict
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from backend.app.database.session import get_db
from backend.app.core.security import get_current_token_payload
from backend.app.schemas.order import OrderCreate, OrderRead, OrderItemRead
from backend.app.services.order_service import create_order, get_user_orders, get_order_by_id
from backend.app.models.order import Order

router = APIRouter()


def _format_order(order: Order) -> Dict[str, Any]:
    """Helper to transform Order model with line item product metadata."""
    items = []
    for item in order.items:
        items.append(
            OrderItemRead(
                id=item.id,
                product_id=item.product_id,
                product_name=item.product.name if item.product else f"Product #{item.product_id}",
                product_category=item.product.category if item.product else "General",
                quantity=item.quantity,
                unit_price=item.unit_price,
                is_returnable=item.product.is_returnable if item.product else False,
                return_window_days=item.product.return_window_days if item.product else 0,
                image_url=item.product.image_url if item.product else None,
            )
        )

    return {
        "id": order.id,
        "order_number": order.order_number,
        "user_id": order.user_id,
        "customer_name": order.user.full_name if order.user else None,
        "customer_email": order.user.email if order.user else None,
        "total_amount": order.total_amount,
        "status": order.status,
        "delivered_at": order.delivered_at,
        "created_at": order.created_at,
        "items": items,
    }


@router.post("", response_model=OrderRead, status_code=status.HTTP_201_CREATED)
def place_order(
    order_in: OrderCreate,
    token_payload: dict = Depends(get_current_token_payload),
    db: Session = Depends(get_db),
) -> Any:
    """Create a new order for the authenticated customer."""
    user_id = int(token_payload["sub"])
    order = create_order(db, user_id=user_id, order_in=order_in)
    return _format_order(order)


@router.get("", response_model=List[OrderRead])
def list_orders(
    token_payload: dict = Depends(get_current_token_payload),
    db: Session = Depends(get_db),
) -> Any:
    """Retrieve orders for the authenticated customer."""
    user_id = int(token_payload["sub"])
    orders = get_user_orders(db, user_id=user_id)
    return [_format_order(o) for o in orders]


@router.get("/{order_id}", response_model=OrderRead)
def retrieve_order(
    order_id: int,
    token_payload: dict = Depends(get_current_token_payload),
    db: Session = Depends(get_db),
) -> Any:
    """Retrieve single order details, enforcing customer isolation."""
    user_id = int(token_payload["sub"])
    is_merchant = token_payload.get("role") in ["merchant", "admin"]
    order = get_order_by_id(db, order_id=order_id, user_id=user_id, is_merchant=is_merchant)
    return _format_order(order)
