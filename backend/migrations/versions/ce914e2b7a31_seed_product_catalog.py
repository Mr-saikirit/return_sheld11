"""seed the example product catalog

Revision ID: ce914e2b7a31
Revises: a5a4ad1fd1c0
Create Date: 2026-12-05
"""
from datetime import datetime, timezone

from alembic import op
import sqlalchemy as sa


revision = "ce914e2b7a31"
down_revision = "a5a4ad1fd1c0"
branch_labels = None
depends_on = None


PRODUCTS = (
    {
        "sku": "SKU-MOB-001",
        "name": "NeoTech Pro 5G Flagship",
        "category": "Smartphones",
        "price": 34999.0,
        "description": "Snapdragon 8 Gen 2, 144Hz AMOLED Display, 120W FlashCharge with certified unboxing guarantee.",
        "image_url": "https://images.unsplash.com/photo-1511707171634-5f897ff02aa9?w=800",
        "is_returnable": True,
        "return_window_days": 14,
        "stock": 45,
    },
    {
        "sku": "SKU-AUD-002",
        "name": "Studio ANC Wireless Headphones",
        "category": "Audio",
        "price": 4999.0,
        "description": "High-fidelity 40mm drivers with active noise cancellation and 40-hour battery life.",
        "image_url": "https://images.unsplash.com/photo-1505740420928-5e560c06d30e?w=800",
        "is_returnable": True,
        "return_window_days": 14,
        "stock": 120,
    },
    {
        "sku": "SKU-ACC-003",
        "name": "Trailblazer Weatherproof Backpack",
        "category": "Accessories",
        "price": 2499.0,
        "description": "Ergonomic water-resistant 28L commuter backpack with padded 16-inch laptop compartment.",
        "image_url": "https://images.unsplash.com/photo-1553062407-98eeb64c6a62?w=800",
        "is_returnable": True,
        "return_window_days": 30,
        "stock": 85,
    },
    {
        "sku": "SKU-FTW-004",
        "name": "AeroStride Mesh Running Shoes",
        "category": "Footwear",
        "price": 3299.0,
        "description": "Breathable responsive running footwear engineered with impact-absorbing foam soles.",
        "image_url": "https://images.unsplash.com/photo-1542291026-7eec264c27ff?w=800",
        "is_returnable": True,
        "return_window_days": 15,
        "stock": 60,
    },
    {
        "sku": "SKU-PRZ-005",
        "name": "Custom Monogram Leather Wallet",
        "category": "Personalized",
        "price": 1999.0,
        "description": "Handcrafted full-grain leather wallet with custom engraved initials. Personalized items are strictly non-returnable.",
        "image_url": "https://images.unsplash.com/photo-1627123424574-724758594e93?w=800",
        "is_returnable": False,
        "return_window_days": 0,
        "stock": 30,
    },
    {
        "sku": "SKU-HYG-006",
        "name": "Sonic Dental Hygiene Care Kit",
        "category": "Personal Care",
        "price": 1499.0,
        "description": "Rechargeable sonic oral cleaner with UV sanitizing case. Sealed hygiene item, non-returnable once package is opened.",
        "image_url": "https://images.unsplash.com/photo-1559591937-e105325ff23b?w=800",
        "is_returnable": False,
        "return_window_days": 0,
        "stock": 90,
    },
    {
        "sku": "SKU-DIG-007",
        "name": "Cloud Developer Software License Key",
        "category": "Digital Goods",
        "price": 7999.0,
        "description": "Instant electronic delivery of professional IDE and cloud runtime license key. Non-returnable digital product.",
        "image_url": "https://images.unsplash.com/photo-1618005182384-a83a8bd57fbe?w=800",
        "is_returnable": False,
        "return_window_days": 0,
        "stock": 999,
    },
    {
        "sku": "SKU-CON-008",
        "name": "Artisan Gourmet Roast Coffee Beans",
        "category": "Consumables",
        "price": 1299.0,
        "description": "500g whole bean Arabica blend roasted fresh to order. Perishable grocery consumable, non-returnable.",
        "image_url": "https://images.unsplash.com/photo-1559056199-641a0ac8b55e?w=800",
        "is_returnable": False,
        "return_window_days": 0,
        "stock": 150,
    },
)


def upgrade():
    bind = op.get_bind()
    products = sa.table(
        "products",
        sa.column("sku", sa.String()),
        sa.column("name", sa.String()),
        sa.column("category", sa.String()),
        sa.column("price", sa.Float()),
        sa.column("description", sa.Text()),
        sa.column("image_url", sa.String()),
        sa.column("is_returnable", sa.Boolean()),
        sa.column("return_window_days", sa.Integer()),
        sa.column("stock", sa.Integer()),
        sa.column("is_active", sa.Boolean()),
        sa.column("created_at", sa.DateTime()),
        sa.column("updated_at", sa.DateTime()),
    )
    existing_skus = set(bind.execute(sa.select(products.c.sku)).scalars())
    timestamp = datetime.now(timezone.utc).replace(tzinfo=None)
    missing_products = [
        {
            **product,
            "is_active": True,
            "created_at": timestamp,
            "updated_at": timestamp,
        }
        for product in PRODUCTS
        if product["sku"] not in existing_skus
    ]
    if missing_products:
        bind.execute(products.insert(), missing_products)


def downgrade():
    # Keep catalog rows so existing orders and returns remain intact.
    pass
