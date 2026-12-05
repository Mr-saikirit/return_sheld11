import importlib.util
from datetime import datetime, timezone
from pathlib import Path

from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import create_engine, insert, select, func

from backend.app.models.product import Product
from backend.app.models.user import User, CustomerProfile
from backend.app.models.order import Order, OrderItem
from backend.app.models.return_request import ReturnRequest
from backend.app.models.risk_assessment import RiskAssessment


MIGRATION_FILE = (
    Path(__file__).resolve().parents[1]
    / "backend"
    / "migrations"
    / "versions"
    / "f3c7b2a1d9e4_seed_showcase_data.py"
)


def _load_migration():
    spec = importlib.util.spec_from_file_location("seed_showcase_data", MIGRATION_FILE)
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)
    return migration


def test_showcase_migration_is_synthetic_and_idempotent():
    engine = create_engine("sqlite:///:memory:")
    migration = _load_migration()
    timestamp = datetime.now(timezone.utc).replace(tzinfo=None)
    products = (
        ("SKU-MOB-001", 34999.0),
        ("SKU-AUD-002", 4999.0),
        ("SKU-ACC-003", 2499.0),
        ("SKU-FTW-004", 3299.0),
    )

    with engine.begin() as connection:
        for table in (
            User.__table__,
            Product.__table__,
            CustomerProfile.__table__,
            Order.__table__,
            OrderItem.__table__,
            ReturnRequest.__table__,
            RiskAssessment.__table__,
        ):
            table.create(connection)

        connection.execute(
            insert(Product.__table__),
            [
                {
                    "sku": sku,
                    "name": f"Demo {sku}",
                    "category": "Demo",
                    "price": price,
                    "description": "Synthetic showcase product",
                    "image_url": None,
                    "is_returnable": True,
                    "return_window_days": 30,
                    "stock": 10,
                    "is_active": True,
                    "created_at": timestamp,
                    "updated_at": timestamp,
                }
                for sku, price in products
            ],
        )

        context = MigrationContext.configure(connection)
        with Operations.context(context):
            migration.upgrade()
            migration.upgrade()

        counts = {
            "customers": connection.execute(
                select(func.count()).select_from(User.__table__).where(User.role == "customer")
            ).scalar_one(),
            "orders": connection.execute(select(func.count()).select_from(Order.__table__)).scalar_one(),
            "items": connection.execute(select(func.count()).select_from(OrderItem.__table__)).scalar_one(),
            "returns": connection.execute(select(func.count()).select_from(ReturnRequest.__table__)).scalar_one(),
            "assessments": connection.execute(select(func.count()).select_from(RiskAssessment.__table__)).scalar_one(),
        }
        demo_names = connection.execute(
            select(User.full_name).where(User.email.like("demo.customer%@example.com"))
        ).scalars().all()
        demo_references = connection.execute(
            select(ReturnRequest.return_reference)
        ).scalars().all()

    engine.dispose()
    assert counts == {
        "customers": 6,
        "orders": 10,
        "items": 10,
        "returns": 6,
        "assessments": 6,
    }
    assert len(demo_names) == 6
    assert all("(Demo)" in name for name in demo_names)
    assert all(reference.startswith("DEMO-RET-") for reference in demo_references)
