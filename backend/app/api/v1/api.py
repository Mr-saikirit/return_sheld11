from fastapi import APIRouter
from backend.app.api.v1.endpoints import health, auth, products, orders, returns, evidence, analytics

api_router = APIRouter()

# Core health check
api_router.include_router(health.router, tags=["Health"])

# Authentication
api_router.include_router(auth.router, prefix="/auth", tags=["Authentication"])

# E-commerce Products
api_router.include_router(products.router, prefix="/products", tags=["Products"])

# E-commerce Orders
api_router.include_router(orders.router, prefix="/orders", tags=["Orders"])

# Return & Refund Requests
api_router.include_router(returns.router, prefix="/returns", tags=["Returns"])

# Evidence & Image Intelligence
api_router.include_router(evidence.router, prefix="/evidence", tags=["Evidence"])

# Merchant Analytics & Operational Intelligence
api_router.include_router(analytics.router, prefix="/analytics", tags=["Analytics"])

