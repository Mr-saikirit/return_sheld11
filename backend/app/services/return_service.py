import io
import hashlib
import uuid
import warnings
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import List, Tuple
from fastapi import HTTPException, status, UploadFile
from PIL import Image, UnidentifiedImageError
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from backend.app.models.order import Order, OrderItem
from backend.app.models.product import Product
from backend.app.models.return_request import ReturnRequest
from backend.app.models.evidence import EvidenceFile
from backend.app.schemas.return_request import ReturnCreate, ReturnStatusUpdate
from backend.app.core.config import settings
from backend.app.core.logging import logger
from backend.app.services.evidence_storage import (
    EvidenceStorageError,
    delete_evidence,
    store_evidence,
)

VALID_RETURN_REASONS = [
    "Damaged product",
    "Wrong product received",
    "Product not as described",
    "Missing item/accessory",
    "Defective product",
    "Size/fit issue",
    "Changed mind",
    "Other",
]

ALLOWED_EVIDENCE_EXTENSIONS = {".jpg", ".jpeg", ".png"}


from backend.app.models.decision import ReturnDecisionEvent
from backend.app.decision_engine.constants import (
    ACTION_RETURN_CREATED,
    ACTION_EVIDENCE_UPLOADED,
    STATE_PENDING,
    STATE_UNDER_REVIEW,
    STATE_ADDITIONAL_EVIDENCE_REQUIRED,
)


def validate_return_eligibility(
    db: Session,
    user_id: int,
    return_in: ReturnCreate,
) -> Tuple[Order, Product, OrderItem]:
    """
    Validates store policy return eligibility:
    1. Order exists
    2. Order belongs to authenticated customer
    3. Product belongs to that order
    4. Product is returnable
    5. Return window is still valid
    6. Return has not already been submitted for this product in this order
    """
    # 1. Does order exist?
    order = db.query(Order).filter(Order.id == return_in.order_id).first()
    if not order:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Order with ID {return_in.order_id} does not exist.",
        )

    # 2. Does order belong to authenticated customer?
    if order.user_id != user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to return items from this order.",
        )

    # 3. Does product belong to that order?
    order_item = (
        db.query(OrderItem)
        .filter(OrderItem.order_id == order.id, OrderItem.product_id == return_in.product_id)
        .first()
    )
    if not order_item:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Product with ID {return_in.product_id} is not part of Order #{order.order_number}.",
        )

    # 4. Is the product returnable?
    product = db.query(Product).filter(Product.id == return_in.product_id).first()
    if not product or not product.is_returnable:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Item '{product.name if product else return_in.product_id}' is classified as NON-RETURNABLE "
                f"under store policy and is not eligible for a standard return."
            ),
        )

    # 5. Has a return already been requested for that item in this order?
    existing_return = (
        db.query(ReturnRequest)
        .filter(
            ReturnRequest.order_id == order.id,
            ReturnRequest.product_id == product.id,
            ReturnRequest.status != "REJECTED",
        )
        .first()
    )
    if existing_return:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"A return request ({existing_return.return_reference}) has already been submitted "
                f"for this product with status '{existing_return.status}'."
            ),
        )

    # 6. Is the return window still valid?
    delivered_at = order.delivered_at or order.created_at
    if delivered_at.tzinfo is None:
        delivered_at = delivered_at.replace(tzinfo=timezone.utc)

    now = datetime.now(timezone.utc)
    expiry_date = delivered_at + timedelta(days=product.return_window_days)

    if now > expiry_date:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"The return window of {product.return_window_days} days for item '{product.name}' "
                f"expired on {expiry_date.strftime('%Y-%m-%d')}."
            ),
        )

    return order, product, order_item


def create_return_request(
    db: Session,
    user_id: int,
    return_in: ReturnCreate,
) -> ReturnRequest:
    """Evaluates policy eligibility and creates a return request with audit logging."""
    order, product, order_item = validate_return_eligibility(db, user_id, return_in)

    return_ref = f"RET-{uuid.uuid4().hex[:8].upper()}"
    refund_amount = round(order_item.unit_price * order_item.quantity, 2)

    return_request = ReturnRequest(
        return_reference=return_ref,
        order_id=order.id,
        user_id=user_id,
        product_id=product.id,
        reason=return_in.reason,
        reason_details=return_in.reason_details,
        status="PENDING",
        refund_status="PENDING",
        refund_amount=refund_amount,
        customer_message="Return request submitted. Awaiting merchant inspection.",
    )
    db.add(return_request)
    db.flush()

    # Log initial immutable audit event
    audit_event = ReturnDecisionEvent(
        return_request_id=return_request.id,
        actor_id=user_id,
        actor_role="customer",
        action=ACTION_RETURN_CREATED,
        previous_status=None,
        new_status="PENDING",
        reason=return_in.reason,
        note=f"Return request initiated for product: {product.name}",
    )
    db.add(audit_event)

    db.commit()
    db.refresh(return_request)
    logger.info(f"Created ReturnRequest #{return_request.id} ({return_ref}) for user {user_id}")
    return return_request


def get_return_requests(
    db: Session,
    user_id: int,
    is_merchant: bool = False,
) -> List[ReturnRequest]:
    """Retrieve return requests: merchants see all, customers see their own."""
    query = db.query(ReturnRequest)
    if not is_merchant:
        query = query.filter(ReturnRequest.user_id == user_id)
    return query.order_by(ReturnRequest.created_at.desc()).all()


def get_return_by_id(
    db: Session,
    return_id: int,
    user_id: int,
    is_merchant: bool = False,
) -> ReturnRequest:
    """Retrieve return request by id with ownership enforcement."""
    return_request = db.query(ReturnRequest).filter(ReturnRequest.id == return_id).first()
    if not return_request:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Return request with ID {return_id} not found.",
        )
    if not is_merchant and return_request.user_id != user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to view this return request.",
        )
    return return_request


def update_return_status(
    db: Session,
    return_id: int,
    update_in: ReturnStatusUpdate,
) -> ReturnRequest:
    """Merchant status update for a return request."""
    return_request = db.query(ReturnRequest).filter(ReturnRequest.id == return_id).first()
    if not return_request:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Return request with ID {return_id} not found.",
        )

    prev_status = return_request.status
    if update_in.status:
        return_request.status = update_in.status
    if update_in.refund_status:
        return_request.refund_status = update_in.refund_status

    db.commit()
    db.refresh(return_request)
    logger.info(f"Updated ReturnRequest #{return_id} status from '{prev_status}' to '{return_request.status}'")
    return return_request


async def attach_evidence(
    db: Session,
    return_id: int,
    user_id: int,
    file: UploadFile,
    is_merchant: bool = False,
) -> EvidenceFile:
    """Uploads, validates, and links an evidence file to a return request with audit logging."""
    return_request = get_return_by_id(db, return_id, user_id, is_merchant)

    # Validate file extension
    ext = Path(file.filename or "").suffix.lower()
    if ext not in ALLOWED_EVIDENCE_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid file type '{ext}'. Supported file types: JPG, JPEG, PNG.",
        )

    content = await file.read(settings.MAX_EVIDENCE_FILE_SIZE_BYTES + 1)
    file_size = len(content)

    if file_size == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty.",
        )
    if file_size > settings.MAX_EVIDENCE_FILE_SIZE_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"Evidence files must not exceed {settings.MAX_EVIDENCE_FILE_SIZE_BYTES} bytes.",
        )

    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(content)) as image:
                image_format = image.format
                image.verify()
    except (
        UnidentifiedImageError,
        OSError,
        Image.DecompressionBombError,
        Image.DecompressionBombWarning,
    ) as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is not a valid, readable JPEG or PNG image.",
        ) from exc

    if image_format not in {"JPEG", "PNG"}:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file must contain a valid JPEG or PNG image.",
        )
    if (image_format == "JPEG" and ext not in {".jpg", ".jpeg"}) or (
        image_format == "PNG" and ext != ".png"
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The file extension does not match the image content.",
        )

    # Compute SHA-256 hash for future duplication/tamper analysis
    file_hash = hashlib.sha256(content).hexdigest()

    saved_filename = f"return_{return_id}_{uuid.uuid4().hex}{ext}"
    storage_key = f"evidence/{saved_filename}"
    mime_type = "image/jpeg" if image_format == "JPEG" else "image/png"
    try:
        stored_path = await run_in_threadpool(store_evidence, storage_key, content, mime_type)
    except EvidenceStorageError as exc:
        logger.exception("Evidence storage failed for return %s.", return_id)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Evidence storage is temporarily unavailable.",
        ) from exc

    evidence_file = EvidenceFile(
        return_request_id=return_request.id,
        file_name=file.filename or saved_filename,
        file_path=stored_path,
        file_hash=file_hash,
        file_size_bytes=file_size,
        mime_type=mime_type,
        meta_info={"original_name": file.filename},
    )
    db.add(evidence_file)

    # Advance status from PENDING or ADDITIONAL_EVIDENCE_REQUIRED to UNDER_REVIEW once evidence is attached
    prev_status = return_request.status
    if return_request.status in [STATE_PENDING, STATE_ADDITIONAL_EVIDENCE_REQUIRED]:
        return_request.status = STATE_UNDER_REVIEW
        return_request.customer_message = "Additional evidence received. Return is currently under review."

    # Record immutable audit log
    audit_event = ReturnDecisionEvent(
        return_request_id=return_request.id,
        actor_id=user_id,
        actor_role="merchant" if is_merchant else "customer",
        action=ACTION_EVIDENCE_UPLOADED,
        previous_status=prev_status,
        new_status=return_request.status,
        note=f"Evidence photo attached: {file.filename or saved_filename}",
    )
    db.add(audit_event)

    try:
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        try:
            await run_in_threadpool(delete_evidence, stored_path)
        except EvidenceStorageError:
            logger.exception("Could not clean up stored evidence after database failure.")
        raise
    db.refresh(evidence_file)
    logger.info(f"Attached evidence #{evidence_file.id} to ReturnRequest #{return_id}")
    return evidence_file

