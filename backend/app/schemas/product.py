from typing import Optional
from pydantic import BaseModel, ConfigDict, Field


class ProductBase(BaseModel):
    sku: str = Field(..., description="Stock Keeping Unit")
    name: str = Field(..., min_length=2)
    category: str = Field(...)
    price: float = Field(..., ge=0.0)
    description: Optional[str] = None
    image_url: Optional[str] = None
    is_returnable: bool = Field(default=True, description="Whether product can be returned")
    return_window_days: int = Field(default=30, ge=0, description="Eligible return period in days")
    stock: int = Field(default=50, ge=0)


class ProductCreate(ProductBase):
    pass


class ProductRead(ProductBase):
    id: int
    is_active: bool

    model_config = ConfigDict(from_attributes=True)
