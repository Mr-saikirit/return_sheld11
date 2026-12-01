from sqlalchemy import Column, Integer, String, Boolean, ForeignKey, Float
from sqlalchemy.orm import relationship
from backend.app.database.session import Base
from backend.app.models.base import TimestampMixin


class User(Base, TimestampMixin):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String(255), unique=True, index=True, nullable=False)
    hashed_password = Column(String(255), nullable=False)
    full_name = Column(String(255), nullable=False)
    role = Column(String(50), default="customer", nullable=False)  # customer, merchant, admin
    is_active = Column(Boolean, default=True, nullable=False)

    customer_profile = relationship("CustomerProfile", back_populates="user", uselist=False)
    merchant_profile = relationship("MerchantProfile", back_populates="user", uselist=False)
    orders = relationship("Order", back_populates="user")
    return_requests = relationship("ReturnRequest", back_populates="user")


class CustomerProfile(Base, TimestampMixin):
    __tablename__ = "customer_profiles"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    total_orders = Column(Integer, default=0, nullable=False)
    return_count = Column(Integer, default=0, nullable=False)
    refund_count = Column(Integer, default=0, nullable=False)
    trust_score = Column(Float, default=100.0, nullable=False)

    user = relationship("User", back_populates="customer_profile")


class MerchantProfile(Base, TimestampMixin):
    __tablename__ = "merchant_profiles"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    store_name = Column(String(255), nullable=False)
    webhook_url = Column(String(500), nullable=True)

    user = relationship("User", back_populates="merchant_profile")
    api_keys = relationship("ApiKey", back_populates="merchant")
