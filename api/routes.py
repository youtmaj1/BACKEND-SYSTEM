"""
FastAPI routes for the API layer
"""
from typing import List, Optional
from fastapi import APIRouter, HTTPException, Query, Path, Depends
from fastapi.responses import JSONResponse

from .schemas import (
    UserCreate, UserResponse,
    ProductCreate, ProductResponse,
    OrderCreate, OrderResponse,
    PaginatedResponse,
    ErrorResponse
)
from .middleware import (
    ResourceNotFoundError,
    ResourceAlreadyExistsError,
    InsufficientStockError
)
from dependencies import get_user_service
from logic.services.user_service import UserService
from logic.services.exceptions import (
    UserAlreadyExistsError,
    UserNotFoundError,
    InvalidUserDataError,
    ValidationError
)

# Create router with version prefix
router = APIRouter(prefix="/v1", tags=["API v1"])

# Placeholder for business logic dependencies
async def get_product_service():
    """Dependency to get product service - placeholder for Module 2 integration"""
    # This will be replaced with actual business logic service
    return None

async def get_order_service():
    """Dependency to get order service - placeholder for Module 2 integration"""
    # This will be replaced with actual business logic service
    return None


# Test endpoint - simple user creation
@router.post("/users/simple")
async def create_user_simple(user_service: UserService = Depends(get_user_service)):
    """Simple test endpoint"""
    try:
        user = await user_service.create_user(
            email="test@example.com",
            first_name="Test",
            last_name="User"
        )
        return {"success": True, "user_id": user.id, "email": user.email}
    except Exception as e:
        return {"success": False, "error": str(e)}


# User Routes
@router.post(
    "/users",
    status_code=201,
    summary="Create a new user",
    description="Create a new user account with the provided information"
)
async def create_user(
    user_data: UserCreate,
    user_service: UserService = Depends(get_user_service)
):
    """
    Create a new user.
    
    - **email**: User's email address (must be unique)
    - **first_name**: User's first name
    - **last_name**: User's last name
    - **phone**: Optional phone number
    """
    try:
        user = await user_service.create_user(
            email=user_data.email,
            first_name=user_data.first_name,
            last_name=user_data.last_name,
            phone=user_data.phone,
            password=getattr(user_data, 'password', None)
        )
        
        # Return plain dict to avoid Pydantic serialization issues
        return {
            "id": user.id,
            "email": user.email,
            "first_name": user.first_name,
            "last_name": user.last_name,
            "phone": user.phone,
            "created_at": user.created_at.isoformat() if hasattr(user.created_at, 'isoformat') else str(user.created_at),
            "updated_at": user.updated_at.isoformat() if hasattr(user.updated_at, 'isoformat') else str(user.updated_at)
        }
    
    except UserAlreadyExistsError as e:
        raise HTTPException(status_code=409, detail=f"User with email {user_data.email} already exists")
    except (InvalidUserDataError, ValidationError) as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        import logging
        logging.error(f"Unexpected error creating user: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")


@router.get(
    "/users/{user_id}",
    response_model=UserResponse,
    summary="Get user by ID",
    description="Retrieve a user by their unique ID"
)
async def get_user(
    user_id: int = Path(..., gt=0, description="User ID"),
    user_service: UserService = Depends(get_user_service)
) -> UserResponse:
    """
    Get a user by ID.
    
    - **user_id**: The unique identifier of the user
    """
    try:
        user = await user_service.get_user(user_id)
        
        return UserResponse(
            id=user.id,
            email=user.email,
            first_name=user.first_name,
            last_name=user.last_name,
            phone=user.phone,
            created_at=user.created_at,
            updated_at=user.updated_at
        )
    
    except UserNotFoundError:
        raise ResourceNotFoundError("User", user_id)
    except InvalidUserDataError as e:
        raise HTTPException(status_code=400, detail=str(e))


# Product Routes
@router.get(
    "/products",
    response_model=List[ProductResponse],
    summary="List all products",
    description="Retrieve a list of all available products with optional pagination"
)
async def list_products(
    page: int = Query(1, ge=1, description="Page number"),
    size: int = Query(10, ge=1, le=100, description="Items per page"),
    category: Optional[str] = Query(None, description="Filter by category"),
    product_service=Depends(get_product_service)
) -> List[ProductResponse]:
    """
    List products with optional filtering and pagination.
    
    - **page**: Page number (starts from 1)
    - **size**: Number of items per page (max 100)
    - **category**: Optional category filter
    """
    # Placeholder implementation - will integrate with Module 2
    from datetime import datetime
    
    mock_products = [
        ProductResponse(
            id=1,
            name="Wireless Headphones",
            description="High-quality wireless headphones with noise cancellation",
            price=199.99,
            category="Electronics",
            stock_quantity=50,
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow()
        ),
        ProductResponse(
            id=2,
            name="Coffee Mug",
            description="Ceramic coffee mug with company logo",
            price=15.99,
            category="Accessories",
            stock_quantity=100,
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow()
        )
    ]
    
    # Apply category filter if provided
    if category:
        mock_products = [p for p in mock_products if p.category.lower() == category.lower()]
    
    # Apply pagination (simplified)
    start = (page - 1) * size
    end = start + size
    return mock_products[start:end]


@router.post(
    "/products",
    response_model=ProductResponse,
    status_code=201,
    summary="Create a new product",
    description="Create a new product in the catalog"
)
async def create_product(
    product_data: ProductCreate,
    product_service=Depends(get_product_service)
) -> ProductResponse:
    """
    Create a new product.
    
    - **name**: Product name
    - **description**: Optional product description
    - **price**: Product price (must be positive)
    - **category**: Product category
    - **stock_quantity**: Available stock quantity
    """
    # Placeholder implementation - will integrate with Module 2
    from datetime import datetime
    
    mock_product = ProductResponse(
        id=3,
        name=product_data.name,
        description=product_data.description,
        price=product_data.price,
        category=product_data.category,
        stock_quantity=product_data.stock_quantity,
        created_at=datetime.utcnow(),
        updated_at=datetime.utcnow()
    )
    
    return mock_product


# Order Routes
@router.post(
    "/orders",
    response_model=OrderResponse,
    status_code=201,
    summary="Create a new order",
    description="Create a new order with the specified items"
)
async def create_order(
    order_data: OrderCreate,
    order_service=Depends(get_order_service)
) -> OrderResponse:
    """
    Create a new order.
    
    - **user_id**: ID of the user placing the order
    - **items**: List of products and quantities to order
    - **notes**: Optional order notes
    """
    # Placeholder implementation - will integrate with Module 2
    from datetime import datetime
    
    # Mock order item
    mock_order_item = {
        "id": 1,
        "product_id": order_data.items[0].product_id,
        "product_name": "Wireless Headphones",
        "quantity": order_data.items[0].quantity,
        "unit_price": 199.99,
        "total_price": 199.99 * order_data.items[0].quantity
    }
    
    mock_order = OrderResponse(
        id=1,
        user_id=order_data.user_id,
        status="pending",
        items=[mock_order_item],
        total_amount=mock_order_item["total_price"],
        notes=order_data.notes,
        created_at=datetime.utcnow(),
        updated_at=datetime.utcnow()
    )
    
    return mock_order


@router.get(
    "/orders/{order_id}",
    response_model=OrderResponse,
    summary="Get order by ID",
    description="Retrieve an order by its unique ID"
)
async def get_order(
    order_id: int = Path(..., gt=0, description="Order ID"),
    order_service=Depends(get_order_service)
) -> OrderResponse:
    """
    Get an order by ID.
    
    - **order_id**: The unique identifier of the order
    """
    # Placeholder implementation - will integrate with Module 2
    if order_id != 1:  # Mock condition
        raise ResourceNotFoundError("Order", order_id)
    
    from datetime import datetime
    
    mock_order_item = {
        "id": 1,
        "product_id": 1,
        "product_name": "Wireless Headphones",
        "quantity": 2,
        "unit_price": 199.99,
        "total_price": 399.98
    }
    
    mock_order = OrderResponse(
        id=order_id,
        user_id=1,
        status="pending",
        items=[mock_order_item],
        total_amount=399.98,
        notes="Please deliver after 5 PM",
        created_at=datetime.utcnow(),
        updated_at=datetime.utcnow()
    )
    
    return mock_order


# Health check endpoint
@router.get(
    "/health",
    summary="Health check",
    description="Check if the API is running and healthy"
)
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "timestamp": "2025-09-07T10:00:00Z",
        "version": "1.0.0"
    }
