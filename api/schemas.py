"""
Pydantic schemas for request/response validation
"""
from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, Field, ConfigDict
from enum import Enum


class OrderStatus(str, Enum):
    pending = "pending"
    confirmed = "confirmed"
    shipped = "shipped"
    delivered = "delivered"
    cancelled = "cancelled"


# User Schemas
class UserCreate(BaseModel):
    email: str = Field(..., description="User email address", example="user@example.com")
    first_name: str = Field(..., min_length=1, max_length=50, description="First name")
    last_name: str = Field(..., min_length=1, max_length=50, description="Last name")
    phone: Optional[str] = Field(None, description="Phone number", example="+1234567890")

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "email": "john.doe@example.com",
                "first_name": "John",
                "last_name": "Doe",
                "phone": "+1234567890"
            }
        }
    )


class UserResponse(BaseModel):
    id: int = Field(..., description="User ID")
    email: str = Field(..., description="User email address")
    first_name: str = Field(..., description="First name")
    last_name: str = Field(..., description="Last name")
    phone: Optional[str] = Field(None, description="Phone number")
    created_at: datetime = Field(..., description="Creation timestamp")
    updated_at: datetime = Field(..., description="Last update timestamp")

    model_config = ConfigDict(
        from_attributes=True,
        json_schema_extra={
            "example": {
                "id": 1,
                "email": "john.doe@example.com",
                "first_name": "John",
                "last_name": "Doe",
                "phone": "+1234567890",
                "created_at": "2025-09-07T10:00:00Z",
                "updated_at": "2025-09-07T10:00:00Z"
            }
        }
    )


# Product Schemas
class ProductCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100, description="Product name")
    description: Optional[str] = Field(None, max_length=500, description="Product description")
    price: float = Field(..., gt=0, description="Product price", example=29.99)
    category: str = Field(..., min_length=1, max_length=50, description="Product category")
    stock_quantity: int = Field(..., ge=0, description="Available stock quantity")

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "name": "Wireless Headphones",
                "description": "High-quality wireless headphones with noise cancellation",
                "price": 199.99,
                "category": "Electronics",
                "stock_quantity": 50
            }
        }
    )


class ProductResponse(BaseModel):
    id: int = Field(..., description="Product ID")
    name: str = Field(..., description="Product name")
    description: Optional[str] = Field(None, description="Product description")
    price: float = Field(..., description="Product price")
    category: str = Field(..., description="Product category")
    stock_quantity: int = Field(..., description="Available stock quantity")
    created_at: datetime = Field(..., description="Creation timestamp")
    updated_at: datetime = Field(..., description="Last update timestamp")

    model_config = ConfigDict(
        from_attributes=True,
        json_schema_extra={
            "example": {
                "id": 1,
                "name": "Wireless Headphones",
                "description": "High-quality wireless headphones with noise cancellation",
                "price": 199.99,
                "category": "Electronics",
                "stock_quantity": 50,
                "created_at": "2025-09-07T10:00:00Z",
                "updated_at": "2025-09-07T10:00:00Z"
            }
        }
    )


# Order Schemas
class OrderItemCreate(BaseModel):
    product_id: int = Field(..., gt=0, description="Product ID")
    quantity: int = Field(..., gt=0, description="Quantity to order")


class OrderCreate(BaseModel):
    user_id: int = Field(..., gt=0, description="User ID placing the order")
    items: List[OrderItemCreate] = Field(..., min_length=1, description="Order items")
    notes: Optional[str] = Field(None, max_length=500, description="Order notes")

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "user_id": 1,
                "items": [
                    {"product_id": 1, "quantity": 2},
                    {"product_id": 2, "quantity": 1}
                ],
                "notes": "Please deliver after 5 PM"
            }
        }
    )


class OrderItemResponse(BaseModel):
    id: int = Field(..., description="Order item ID")
    product_id: int = Field(..., description="Product ID")
    product_name: str = Field(..., description="Product name")
    quantity: int = Field(..., description="Quantity ordered")
    unit_price: float = Field(..., description="Unit price at time of order")
    total_price: float = Field(..., description="Total price for this item")


class OrderResponse(BaseModel):
    id: int = Field(..., description="Order ID")
    user_id: int = Field(..., description="User ID who placed the order")
    status: OrderStatus = Field(..., description="Order status")
    items: List[OrderItemResponse] = Field(..., description="Order items")
    total_amount: float = Field(..., description="Total order amount")
    notes: Optional[str] = Field(None, description="Order notes")
    created_at: datetime = Field(..., description="Order creation timestamp")
    updated_at: datetime = Field(..., description="Last update timestamp")

    model_config = ConfigDict(
        from_attributes=True,
        json_schema_extra={
            "example": {
                "id": 1,
                "user_id": 1,
                "status": "pending",
                "items": [
                    {
                        "id": 1,
                        "product_id": 1,
                        "product_name": "Wireless Headphones",
                        "quantity": 2,
                        "unit_price": 199.99,
                        "total_price": 399.98
                    }
                ],
                "total_amount": 399.98,
                "notes": "Please deliver after 5 PM",
                "created_at": "2025-09-07T10:00:00Z",
                "updated_at": "2025-09-07T10:00:00Z"
            }
        }
    )


# Generic response schemas
class ErrorResponse(BaseModel):
    error: str = Field(..., description="Error message")
    detail: Optional[str] = Field(None, description="Detailed error information")
    timestamp: datetime = Field(default_factory=datetime.utcnow, description="Error timestamp")

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "error": "Resource not found",
                "detail": "User with ID 123 does not exist",
                "timestamp": "2025-09-07T10:00:00Z"
            }
        }
    )


class PaginatedResponse(BaseModel):
    items: List[dict] = Field(..., description="List of items")
    total: int = Field(..., description="Total number of items")
    page: int = Field(..., description="Current page number")
    size: int = Field(..., description="Items per page")
    pages: int = Field(..., description="Total number of pages")

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "items": [],
                "total": 100,
                "page": 1,
                "size": 10,
                "pages": 10
            }
        }
    )
