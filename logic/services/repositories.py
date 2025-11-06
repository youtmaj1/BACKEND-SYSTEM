"""
Repository interfaces for dependency injection
These define the contracts that the services expect from the data layer
"""
from abc import ABC, abstractmethod
from typing import List, Optional, Dict, Any
from datetime import datetime, UTC


# Base models (these would typically come from a models module)
class BaseEntity:
    """Base entity class"""
    def __init__(self, id: Optional[int] = None, created_at: Optional[datetime] = None, updated_at: Optional[datetime] = None):
        self.id = id
        self.created_at = created_at or datetime.now(UTC)
        self.updated_at = updated_at or datetime.now(UTC)


class User(BaseEntity):
    """User entity"""
    def __init__(self, email: str, first_name: str, last_name: str, phone: Optional[str] = None, 
                 password_hash: Optional[str] = None, **kwargs):
        super().__init__(**kwargs)
        self.email = email
        self.first_name = first_name
        self.last_name = last_name
        self.phone = phone
        self.password_hash = password_hash


class Product(BaseEntity):
    """Product entity"""
    def __init__(self, name: str, price: float, category: str, stock_quantity: int, 
                 description: Optional[str] = None, **kwargs):
        super().__init__(**kwargs)
        self.name = name
        self.description = description
        self.price = price
        self.category = category
        self.stock_quantity = stock_quantity


class OrderItem(BaseEntity):
    """Order item entity"""
    def __init__(self, order_id: int, product_id: int, product_name: str, 
                 quantity: int, unit_price: float, **kwargs):
        super().__init__(**kwargs)
        self.order_id = order_id
        self.product_id = product_id
        self.product_name = product_name
        self.quantity = quantity
        self.unit_price = unit_price
        self.total_price = quantity * unit_price


class Order(BaseEntity):
    """Order entity"""
    def __init__(self, user_id: int, status: str = "pending", 
                 items: Optional[List[OrderItem]] = None, notes: Optional[str] = None, 
                 total_amount: Optional[float] = None, **kwargs):
        super().__init__(**kwargs)
        self.user_id = user_id
        self.status = status
        self.items = items or []
        self.notes = notes
        # Calculate total_amount if not provided
        if total_amount is not None:
            self.total_amount = total_amount
        else:
            self.total_amount = sum(item.total_price for item in self.items)


# Repository interfaces
class IUserRepository(ABC):
    """User repository interface"""
    
    @abstractmethod
    async def create(self, user: User) -> User:
        """Create a new user"""
        pass
    
    @abstractmethod
    async def get_by_id(self, user_id: int) -> Optional[User]:
        """Get user by ID"""
        pass
    
    @abstractmethod
    async def get_by_email(self, email: str) -> Optional[User]:
        """Get user by email"""
        pass
    
    @abstractmethod
    async def update(self, user: User) -> User:
        """Update an existing user"""
        pass
    
    @abstractmethod
    async def delete(self, user_id: int) -> bool:
        """Delete a user"""
        pass
    
    @abstractmethod
    async def list_all(self, limit: int = 100, offset: int = 0) -> List[User]:
        """List all users with pagination"""
        pass


class IProductRepository(ABC):
    """Product repository interface"""
    
    @abstractmethod
    async def create(self, product: Product) -> Product:
        """Create a new product"""
        pass
    
    @abstractmethod
    async def get_by_id(self, product_id: int) -> Optional[Product]:
        """Get product by ID"""
        pass
    
    @abstractmethod
    async def get_by_name(self, name: str) -> Optional[Product]:
        """Get product by name"""
        pass
    
    @abstractmethod
    async def update(self, product: Product) -> Product:
        """Update an existing product"""
        pass
    
    @abstractmethod
    async def delete(self, product_id: int) -> bool:
        """Delete a product"""
        pass
    
    @abstractmethod
    async def list_all(self, limit: int = 100, offset: int = 0, category: Optional[str] = None) -> List[Product]:
        """List all products with pagination and optional category filter"""
        pass
    
    @abstractmethod
    async def update_stock(self, product_id: int, quantity_delta: int) -> Product:
        """Update product stock quantity (can be negative for reducing stock)"""
        pass
    
    @abstractmethod
    async def get_stock(self, product_id: int) -> int:
        """Get current stock quantity for a product"""
        pass


class IOrderRepository(ABC):
    """Order repository interface"""
    
    @abstractmethod
    async def create(self, order: Order) -> Order:
        """Create a new order"""
        pass
    
    @abstractmethod
    async def get_by_id(self, order_id: int) -> Optional[Order]:
        """Get order by ID"""
        pass
    
    @abstractmethod
    async def update(self, order: Order) -> Order:
        """Update an existing order"""
        pass
    
    @abstractmethod
    async def delete(self, order_id: int) -> bool:
        """Delete an order"""
        pass
    
    @abstractmethod
    async def list_by_user(self, user_id: int, limit: int = 100, offset: int = 0) -> List[Order]:
        """List all orders for a specific user"""
        pass
    
    @abstractmethod
    async def list_all(self, limit: int = 100, offset: int = 0, status: Optional[str] = None) -> List[Order]:
        """List all orders with pagination and optional status filter"""
        pass
    
    @abstractmethod
    async def update_status(self, order_id: int, status: str) -> Order:
        """Update order status"""
        pass
