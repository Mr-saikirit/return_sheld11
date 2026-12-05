"""seed synthetic merchant showcase data

Revision ID: f3c7b2a1d9e4
Revises: ce914e2b7a31
Create Date: 2026-12-05
"""
from datetime import datetime, timedelta, timezone
from secrets import token_urlsafe

from alembic import op
import sqlalchemy as sa

from backend.app.core.security import get_password_hash


revision = "f3c7b2a1d9e4"
down_revision = "ce914e2b7a31"
branch_labels = None
depends_on = None


CUSTOMERS = (
    {
        "email": "demo.customer01@example.com",
        "full_name": "Avery Stone (Demo)",
        "total_orders": 2,
        "return_count": 1,
        "refund_count": 1,
        "trust_score": 94.0,
    },
    {
        "email": "demo.customer02@example.com",
        "full_name": "Jordan Lee (Demo)",
        "total_orders": 2,
        "return_count": 2,
        "refund_count": 0,
        "trust_score": 71.0,
    },
    {
        "email": "demo.customer03@example.com",
        "full_name": "Sam Rivera (Demo)",
        "total_orders": 1,
        "return_count": 0,
        "refund_count": 0,
        "trust_score": 100.0,
    },
    {
        "email": "demo.customer04@example.com",
        "full_name": "Morgan Chen (Demo)",
        "total_orders": 2,
        "return_count": 1,
        "refund_count": 0,
        "trust_score": 86.0,
    },
    {
        "email": "demo.customer05@example.com",
        "full_name": "Taylor Brooks (Demo)",
        "total_orders": 1,
        "return_count": 1,
        "refund_count": 0,
        "trust_score": 82.0,
    },
    {
        "email": "demo.customer06@example.com",
        "full_name": "Casey Patel (Demo)",
        "total_orders": 2,
        "return_count": 1,
        "refund_count": 1,
        "trust_score": 96.0,
    },
)


ORDERS = (
    ("DEMO-ORD-1001", "demo.customer01@example.com", "SKU-MOB-001", 20),
    ("DEMO-ORD-1002", "demo.customer01@example.com", "SKU-AUD-002", 8),
    ("DEMO-ORD-1003", "demo.customer02@example.com", "SKU-FTW-004", 25),
    ("DEMO-ORD-1004", "demo.customer02@example.com", "SKU-ACC-003", 4),
    ("DEMO-ORD-1005", "demo.customer03@example.com", "SKU-ACC-003", 12),
    ("DEMO-ORD-1006", "demo.customer04@example.com", "SKU-MOB-001", 10),
    ("DEMO-ORD-1007", "demo.customer04@example.com", "SKU-AUD-002", 3),
    ("DEMO-ORD-1008", "demo.customer05@example.com", "SKU-FTW-004", 14),
    ("DEMO-ORD-1009", "demo.customer06@example.com", "SKU-AUD-002", 7),
    ("DEMO-ORD-1010", "demo.customer06@example.com", "SKU-ACC-003", 3),
)


RETURNS = (
    {
        "reference": "DEMO-RET-1001",
        "order": "DEMO-ORD-1001",
        "email": "demo.customer01@example.com",
        "sku": "SKU-MOB-001",
        "days_ago": 16,
        "reason": "DAMAGED_ON_ARRIVAL",
        "details": "DEMO DATA: Fictional customer reports a damaged package on arrival.",
        "status": "APPROVED",
        "refund_status": "COMPLETED",
        "refund_amount": 34999.0,
        "risk_score": 18,
        "risk_level": "LOW",
        "recommended_action": "AUTO_APPROVE_RECOMMENDED",
        "ml_probability": 0.12,
        "reasons": ["Low historical return activity", "Evidence details are consistent"],
    },
    {
        "reference": "DEMO-RET-1003",
        "order": "DEMO-ORD-1003",
        "email": "demo.customer02@example.com",
        "sku": "SKU-FTW-004",
        "days_ago": 18,
        "reason": "ITEM_NOT_AS_DESCRIBED",
        "details": "DEMO DATA: Fictional claim has inconsistent product and order details.",
        "status": "REJECTED",
        "refund_status": "REJECTED",
        "refund_amount": 3299.0,
        "risk_score": 88,
        "risk_level": "HIGH",
        "recommended_action": "MANUAL_REVIEW",
        "ml_probability": 0.88,
        "reasons": ["Repeated return activity", "Claim details need manual review"],
    },
    {
        "reference": "DEMO-RET-1004",
        "order": "DEMO-ORD-1004",
        "email": "demo.customer02@example.com",
        "sku": "SKU-ACC-003",
        "days_ago": 1,
        "reason": "WRONG_ITEM",
        "details": "DEMO DATA: Fictional customer says the delivered item was incorrect.",
        "status": "PENDING",
        "refund_status": "PENDING",
        "refund_amount": 2499.0,
        "risk_score": 82,
        "risk_level": "HIGH",
        "recommended_action": "MANUAL_REVIEW",
        "ml_probability": 0.81,
        "reasons": ["Multiple recent claims", "High-value claim requires review"],
    },
    {
        "reference": "DEMO-RET-1006",
        "order": "DEMO-ORD-1006",
        "email": "demo.customer04@example.com",
        "sku": "SKU-MOB-001",
        "days_ago": 6,
        "reason": "DAMAGED_ON_ARRIVAL",
        "details": "DEMO DATA: Fictional damage claim is awaiting additional evidence.",
        "status": "ADDITIONAL_EVIDENCE_REQUIRED",
        "refund_status": "PENDING",
        "refund_amount": 34999.0,
        "risk_score": 61,
        "risk_level": "MEDIUM",
        "recommended_action": "ADDITIONAL_REVIEW",
        "ml_probability": 0.59,
        "reasons": ["Evidence is incomplete", "Claim value warrants a closer look"],
    },
    {
        "reference": "DEMO-RET-1008",
        "order": "DEMO-ORD-1008",
        "email": "demo.customer05@example.com",
        "sku": "SKU-FTW-004",
        "days_ago": 9,
        "reason": "SIZE_TOO_SMALL",
        "details": "DEMO DATA: Fictional sizing claim is escalated for specialist review.",
        "status": "ESCALATED",
        "refund_status": "PENDING",
        "refund_amount": 3299.0,
        "risk_score": 72,
        "risk_level": "HIGH",
        "recommended_action": "MANUAL_REVIEW",
        "ml_probability": 0.73,
        "reasons": ["Conflicting return signals", "Specialist review requested"],
    },
    {
        "reference": "DEMO-RET-1009",
        "order": "DEMO-ORD-1009",
        "email": "demo.customer06@example.com",
        "sku": "SKU-AUD-002",
        "days_ago": 5,
        "reason": "POOR_AUDIO_QUALITY",
        "details": "DEMO DATA: Fictional audio-quality claim was approved after review.",
        "status": "APPROVED",
        "refund_status": "COMPLETED",
        "refund_amount": 4999.0,
        "risk_score": 24,
        "risk_level": "LOW",
        "recommended_action": "STANDARD_REVIEW",
        "ml_probability": 0.21,
        "reasons": ["Low risk signals", "Customer history is consistent"],
    },
)


def _table(name, *columns):
    return sa.table(name, *columns)


def upgrade():
    bind = op.get_bind()
    users = _table(
        "users",
        sa.column("id", sa.Integer()),
        sa.column("email", sa.String()),
        sa.column("hashed_password", sa.String()),
        sa.column("full_name", sa.String()),
        sa.column("role", sa.String()),
        sa.column("is_active", sa.Boolean()),
        sa.column("created_at", sa.DateTime()),
        sa.column("updated_at", sa.DateTime()),
    )
    profiles = _table(
        "customer_profiles",
        sa.column("id", sa.Integer()),
        sa.column("user_id", sa.Integer()),
        sa.column("total_orders", sa.Integer()),
        sa.column("return_count", sa.Integer()),
        sa.column("refund_count", sa.Integer()),
        sa.column("trust_score", sa.Float()),
        sa.column("created_at", sa.DateTime()),
        sa.column("updated_at", sa.DateTime()),
    )
    products = _table(
        "products",
        sa.column("id", sa.Integer()),
        sa.column("sku", sa.String()),
        sa.column("price", sa.Float()),
    )
    orders = _table(
        "orders",
        sa.column("id", sa.Integer()),
        sa.column("order_number", sa.String()),
        sa.column("user_id", sa.Integer()),
        sa.column("total_amount", sa.Float()),
        sa.column("status", sa.String()),
        sa.column("delivered_at", sa.DateTime()),
        sa.column("created_at", sa.DateTime()),
        sa.column("updated_at", sa.DateTime()),
    )
    order_items = _table(
        "order_items",
        sa.column("id", sa.Integer()),
        sa.column("order_id", sa.Integer()),
        sa.column("product_id", sa.Integer()),
        sa.column("quantity", sa.Integer()),
        sa.column("unit_price", sa.Float()),
        sa.column("created_at", sa.DateTime()),
        sa.column("updated_at", sa.DateTime()),
    )
    return_requests = _table(
        "return_requests",
        sa.column("id", sa.Integer()),
        sa.column("return_reference", sa.String()),
        sa.column("order_id", sa.Integer()),
        sa.column("user_id", sa.Integer()),
        sa.column("product_id", sa.Integer()),
        sa.column("reason", sa.String()),
        sa.column("reason_details", sa.Text()),
        sa.column("status", sa.String()),
        sa.column("refund_status", sa.String()),
        sa.column("refund_amount", sa.Float()),
        sa.column("customer_message", sa.Text()),
        sa.column("created_at", sa.DateTime()),
        sa.column("updated_at", sa.DateTime()),
    )
    risk_assessments = _table(
        "risk_assessments",
        sa.column("id", sa.Integer()),
        sa.column("return_request_id", sa.Integer()),
        sa.column("customer_id", sa.Integer()),
        sa.column("risk_score", sa.Integer()),
        sa.column("rule_score", sa.Integer()),
        sa.column("ml_probability", sa.Float()),
        sa.column("ml_score", sa.Integer()),
        sa.column("ml_available", sa.Boolean()),
        sa.column("risk_level", sa.String()),
        sa.column("recommended_action", sa.String()),
        sa.column("reasons", sa.JSON()),
        sa.column("signals", sa.JSON()),
        sa.column("evaluated_at", sa.DateTime()),
        sa.column("engine_version", sa.String()),
        sa.column("created_at", sa.DateTime()),
        sa.column("updated_at", sa.DateTime()),
    )

    product_rows = bind.execute(sa.select(products.c.sku, products.c.id, products.c.price)).all()
    product_map = {row.sku: (row.id, row.price) for row in product_rows}
    required_skus = {order[2] for order in ORDERS}
    missing_skus = required_skus - product_map.keys()
    if missing_skus:
        raise RuntimeError(f"Showcase data requires catalog SKUs: {', '.join(sorted(missing_skus))}")

    now = datetime.now(timezone.utc).replace(tzinfo=None)
    existing_customers = {
        row.email: row
        for row in bind.execute(
            sa.select(users.c.id, users.c.email, users.c.role).where(
                users.c.email.in_([customer["email"] for customer in CUSTOMERS])
            )
        ).all()
    }
    new_customers = [
        customer for customer in CUSTOMERS if customer["email"] not in existing_customers
    ]
    password_hash = get_password_hash(token_urlsafe(32)) if new_customers else None
    customer_ids = {}

    for customer in CUSTOMERS:
        existing = existing_customers.get(customer["email"])
        if existing and existing.role != "customer":
            raise RuntimeError(f"Showcase email is already assigned to a non-customer: {customer['email']}")
        if not existing:
            bind.execute(
                users.insert().values(
                    email=customer["email"],
                    hashed_password=password_hash,
                    full_name=customer["full_name"],
                    role="customer",
                    is_active=True,
                    created_at=now,
                    updated_at=now,
                )
            )
        customer_id = bind.execute(
            sa.select(users.c.id).where(users.c.email == customer["email"])
        ).scalar_one()
        customer_ids[customer["email"]] = customer_id

        profile_exists = bind.execute(
            sa.select(profiles.c.id).where(profiles.c.user_id == customer_id)
        ).first()
        if not profile_exists:
            bind.execute(
                profiles.insert().values(
                    user_id=customer_id,
                    total_orders=customer["total_orders"],
                    return_count=customer["return_count"],
                    refund_count=customer["refund_count"],
                    trust_score=customer["trust_score"],
                    created_at=now,
                    updated_at=now,
                )
            )

    order_ids = {}
    for order_number, email, sku, days_ago in ORDERS:
        product_id, unit_price = product_map[sku]
        customer_id = customer_ids[email]
        created_at = now - timedelta(days=days_ago)
        existing_order = bind.execute(
            sa.select(orders.c.id).where(orders.c.order_number == order_number)
        ).first()
        if not existing_order:
            bind.execute(
                orders.insert().values(
                    order_number=order_number,
                    user_id=customer_id,
                    total_amount=unit_price,
                    status="DELIVERED",
                    delivered_at=created_at + timedelta(days=2),
                    created_at=created_at,
                    updated_at=created_at,
                )
            )
        order_id = bind.execute(
            sa.select(orders.c.id).where(orders.c.order_number == order_number)
        ).scalar_one()
        order_ids[order_number] = order_id

        item_exists = bind.execute(
            sa.select(order_items.c.id).where(
                order_items.c.order_id == order_id,
                order_items.c.product_id == product_id,
            )
        ).first()
        if not item_exists:
            bind.execute(
                order_items.insert().values(
                    order_id=order_id,
                    product_id=product_id,
                    quantity=1,
                    unit_price=unit_price,
                    created_at=created_at,
                    updated_at=created_at,
                )
            )

    for demo_return in RETURNS:
        product_id, _ = product_map[demo_return["sku"]]
        customer_id = customer_ids[demo_return["email"]]
        created_at = now - timedelta(days=demo_return["days_ago"])
        existing_return = bind.execute(
            sa.select(return_requests.c.id).where(
                return_requests.c.return_reference == demo_return["reference"]
            )
        ).first()
        if not existing_return:
            bind.execute(
                return_requests.insert().values(
                    return_reference=demo_return["reference"],
                    order_id=order_ids[demo_return["order"]],
                    user_id=customer_id,
                    product_id=product_id,
                    reason=demo_return["reason"],
                    reason_details=demo_return["details"],
                    status=demo_return["status"],
                    refund_status=demo_return["refund_status"],
                    refund_amount=demo_return["refund_amount"],
                    customer_message="Fictional demo record for showcase use.",
                    created_at=created_at,
                    updated_at=created_at,
                )
            )
        return_id = bind.execute(
            sa.select(return_requests.c.id).where(
                return_requests.c.return_reference == demo_return["reference"]
            )
        ).scalar_one()

        assessment_exists = bind.execute(
            sa.select(risk_assessments.c.id).where(
                risk_assessments.c.return_request_id == return_id
            )
        ).first()
        if not assessment_exists:
            bind.execute(
                risk_assessments.insert().values(
                    return_request_id=return_id,
                    customer_id=customer_id,
                    risk_score=demo_return["risk_score"],
                    rule_score=demo_return["risk_score"],
                    ml_probability=demo_return["ml_probability"],
                    ml_score=round(demo_return["ml_probability"] * 100),
                    ml_available=False,
                    risk_level=demo_return["risk_level"],
                    recommended_action=demo_return["recommended_action"],
                    reasons=demo_return["reasons"],
                    signals=[
                        {
                            "name": "showcase_seed",
                            "score_contribution": demo_return["risk_score"],
                            "severity": demo_return["risk_level"],
                            "reason": "Fictional showcase assessment; not a live prediction.",
                            "raw_value": "synthetic",
                        }
                    ],
                    evaluated_at=created_at,
                    engine_version="demo-seed-v1",
                    created_at=created_at,
                    updated_at=created_at,
                )
            )


def downgrade():
    # Keep showcase records if users have already interacted with them.
    pass
