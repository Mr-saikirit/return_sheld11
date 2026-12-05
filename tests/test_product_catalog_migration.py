import importlib.util
from datetime import datetime, timezone
from pathlib import Path

from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import create_engine, insert, select

from backend.app.models.product import Product


MIGRATION_FILE = (
    Path(__file__).resolve().parents[1]
    / "backend"
    / "migrations"
    / "versions"
    / "ce914e2b7a31_seed_product_catalog.py"
)


def _load_migration():
    spec = importlib.util.spec_from_file_location("seed_product_catalog", MIGRATION_FILE)
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)
    return migration


def test_product_catalog_migration_is_idempotent_and_preserves_existing_products():
    engine = create_engine("sqlite:///:memory:")
    migration = _load_migration()

    with engine.begin() as connection:
        Product.__table__.create(connection)
        connection.execute(
            insert(Product.__table__).values(
                sku="SKU-MOB-001",
                name="Existing custom phone",
                category="Custom",
                price=1.0,
                description=None,
                image_url=None,
                is_returnable=True,
                return_window_days=30,
                stock=1,
                is_active=True,
                created_at=datetime.now(timezone.utc),
                updated_at=datetime.now(timezone.utc),
            )
        )
        context = MigrationContext.configure(connection)
        with Operations.context(context):
            migration.upgrade()
            migration.upgrade()

        products = connection.execute(select(Product.__table__)).mappings().all()

    engine.dispose()
    assert len(products) == 8
    existing_phone = next(product for product in products if product["sku"] == "SKU-MOB-001")
    assert existing_phone["name"] == "Existing custom phone"
