import os
import sys
from datetime import datetime, timezone, timedelta
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend.app.database.session import engine, Base, SessionLocal
from backend.app.core.security import get_password_hash
from backend.app.models.user import User, CustomerProfile, MerchantProfile
from backend.app.models.product import Product
from backend.app.models.order import Order, OrderItem
from backend.app.models.return_request import ReturnRequest
from backend.app.models.risk_assessment import RiskAssessment
from backend.app.models.evidence import EvidenceFile


def seed_database():
    """Resets and populates the database with realistic development data."""
    print("Dropping existing tables and rebuilding schema...")
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()

    try:
        print("Seeding Users...")
        # 1. Customers
        customer_1 = User(
            email="customer@returnshield.com",
            hashed_password=get_password_hash("Customer123!"),
            full_name="Vikram Mehta",
            role="customer",
            is_active=True,
        )
        customer_2 = User(
            email="customer2@returnshield.com",
            hashed_password=get_password_hash("Customer123!"),
            full_name="Priya Sharma",
            role="customer",
            is_active=True,
        )
        # 2. Merchant
        merchant = User(
            email="merchant@returnshield.com",
            hashed_password=get_password_hash("Merchant123!"),
            full_name="Risk Operations Manager",
            role="merchant",
            is_active=True,
        )
        db.add_all([customer_1, customer_2, merchant])
        db.flush()

        db.add(CustomerProfile(user_id=customer_1.id, total_orders=5, return_count=2, trust_score=88.0))
        db.add(CustomerProfile(user_id=customer_2.id, total_orders=12, return_count=1, trust_score=96.0))
        db.add(MerchantProfile(user_id=merchant.id, store_name="Return Shield Protected Electronics"))
        db.commit()

        print("Seeding Products (Returnable & Non-Returnable)...")
        products = [
            # Returnable items
            Product(
                sku="SKU-MOB-001",
                name="NeoTech Pro 5G Flagship",
                category="Smartphones",
                price=34999.0,
                description="Snapdragon 8 Gen 2, 144Hz AMOLED Display, 120W FlashCharge with certified unboxing guarantee.",
                image_url="https://images.unsplash.com/photo-1511707171634-5f897ff02aa9?w=800",
                is_returnable=True,
                return_window_days=14,
                stock=45,
            ),
            Product(
                sku="SKU-AUD-002",
                name="Studio ANC Wireless Headphones",
                category="Audio",
                price=4999.0,
                description="High-fidelity 40mm drivers with active noise cancellation and 40-hour battery life.",
                image_url="https://images.unsplash.com/photo-1505740420928-5e560c06d30e?w=800",
                is_returnable=True,
                return_window_days=14,
                stock=120,
            ),
            Product(
                sku="SKU-ACC-003",
                name="Trailblazer Weatherproof Backpack",
                category="Accessories",
                price=2499.0,
                description="Ergonomic water-resistant 28L commuter backpack with padded 16-inch laptop compartment.",
                image_url="https://images.unsplash.com/photo-1553062407-98eeb64c6a62?w=800",
                is_returnable=True,
                return_window_days=30,
                stock=85,
            ),
            Product(
                sku="SKU-FTW-004",
                name="AeroStride Mesh Running Shoes",
                category="Footwear",
                price=3299.0,
                description="Breathable responsive running footwear engineered with impact-absorbing foam soles.",
                image_url="https://images.unsplash.com/photo-1542291026-7eec264c27ff?w=800",
                is_returnable=True,
                return_window_days=15,
                stock=60,
            ),
            # Non-returnable items (Core fraud / policy verification test cases)
            Product(
                sku="SKU-PRZ-005",
                name="Custom Monogram Leather Wallet",
                category="Personalized",
                price=1999.0,
                description="Handcrafted full-grain leather wallet with custom engraved initials. Personalized items are strictly non-returnable.",
                image_url="https://images.unsplash.com/photo-1627123424574-724758594e93?w=800",
                is_returnable=False,
                return_window_days=0,
                stock=30,
            ),
            Product(
                sku="SKU-HYG-006",
                name="Sonic Dental Hygiene Care Kit",
                category="Personal Care",
                price=1499.0,
                description="Rechargeable sonic oral cleaner with UV sanitizing case. Sealed hygiene item, non-returnable once package is opened.",
                image_url="https://images.unsplash.com/photo-1559591937-e105325ff23b?w=800",
                is_returnable=False,
                return_window_days=0,
                stock=90,
            ),
            Product(
                sku="SKU-DIG-007",
                name="Cloud Developer Software License Key",
                category="Digital Goods",
                price=7999.0,
                description="Instant electronic delivery of professional IDE and cloud runtime license key. Non-returnable digital product.",
                image_url="https://images.unsplash.com/photo-1618005182384-a83a8bd57fbe?w=800",
                is_returnable=False,
                return_window_days=0,
                stock=999,
            ),
            Product(
                sku="SKU-CON-008",
                name="Artisan Gourmet Roast Coffee Beans",
                category="Consumables",
                price=1299.0,
                description="500g whole bean Arabica blend roasted fresh to order. Perishable grocery consumable, non-returnable.",
                image_url="https://images.unsplash.com/photo-1559056199-641a0ac8b55e?w=800",
                is_returnable=False,
                return_window_days=0,
                stock=150,
            ),
        ]
        db.add_all(products)
        db.flush()

        prod_headphones = products[1]
        prod_shoes = products[3]
        prod_wallet = products[4]
        prod_phone = products[0]

        now = datetime.now(timezone.utc)

        print("Seeding Orders...")
        # Order 1: Recent delivered order with Returnable item (eligible for return)
        order_1 = Order(
            order_number="ORD-2026-1001",
            user_id=customer_1.id,
            total_amount=prod_headphones.price,
            status="DELIVERED",
            delivered_at=now - timedelta(days=2),
        )
        db.add(order_1)
        db.flush()
        db.add(OrderItem(order_id=order_1.id, product_id=prod_headphones.id, quantity=1, unit_price=prod_headphones.price))

        # Order 2: Recent delivered order with Non-Returnable item (for testing policy rejection)
        order_2 = Order(
            order_number="ORD-2026-1002",
            user_id=customer_1.id,
            total_amount=prod_wallet.price,
            status="DELIVERED",
            delivered_at=now - timedelta(days=3),
        )
        db.add(order_2)
        db.flush()
        db.add(OrderItem(order_id=order_2.id, product_id=prod_wallet.id, quantity=1, unit_price=prod_wallet.price))

        # Order 3: Delivered order with expired return window (for testing window rejection)
        order_3 = Order(
            order_number="ORD-2026-1003",
            user_id=customer_1.id,
            total_amount=prod_shoes.price,
            status="DELIVERED",
            delivered_at=now - timedelta(days=45),  # window is 15 days
        )
        db.add(order_3)
        db.flush()
        db.add(OrderItem(order_id=order_3.id, product_id=prod_shoes.id, quantity=1, unit_price=prod_shoes.price))

        # Order 4: Delivered order for customer 2
        order_4 = Order(
            order_number="ORD-2026-1004",
            user_id=customer_2.id,
            total_amount=prod_phone.price,
            status="DELIVERED",
            delivered_at=now - timedelta(days=1),
        )
        db.add(order_4)
        db.flush()
        db.add(OrderItem(order_id=order_4.id, product_id=prod_phone.id, quantity=1, unit_price=prod_phone.price))
        db.commit()

        print("Seeding Sample Return Requests...")
        ret_1 = ReturnRequest(
            return_reference="RET-2026-0001",
            order_id=order_1.id,
            user_id=customer_1.id,
            product_id=prod_headphones.id,
            reason="Defective product",
            reason_details="The left earcup audio cut out after 1 hour of listening.",
            status="UNDER_REVIEW",
            refund_status="PENDING",
            refund_amount=prod_headphones.price,
        )
        ret_2 = ReturnRequest(
            return_reference="RET-2026-0002",
            order_id=order_4.id,
            user_id=customer_2.id,
            product_id=prod_phone.id,
            reason="Wrong product received",
            reason_details="Ordered Black model but received Blue colorway in the parcel.",
            status="APPROVED",
            refund_status="APPROVED",
            refund_amount=prod_phone.price,
        )
        db.add_all([ret_1, ret_2])
        db.commit()

        print("Database seeded successfully with realistic e-commerce and return test data!")
    finally:
        db.close()


if __name__ == "__main__":
    seed_database()
