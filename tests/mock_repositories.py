"""
Mock repository implementations for testing
"""
from typing import List, Optional, Dict, Any
from datetime import datetime, UTC

from logic.services.repositories import (
    IUserRepository, IProductRepository, IOrderRepository,
    User, Product, Order, OrderItem
)
from logic.services.exceptions import RepositoryError


class MockUserRepository(IUserRepository):
    """Mock implementation of user repository for testing"""
    
    def __init__(self):
        self.users: Dict[int, User] = {}
        self.users_by_email: Dict[str, User] = {}
        self.next_id = 1
    
    async def create(self, user: User) -> User:
        """Create a new user"""
        user.id = self.next_id
        user.created_at = datetime.now(UTC)
        user.updated_at = datetime.now(UTC)
        
        self.users[user.id] = user
        self.users_by_email[user.email] = user
        self.next_id += 1
        
        return user
    
    async def get_by_id(self, user_id: int) -> Optional[User]:
        """Get user by ID"""
        return self.users.get(user_id)
    
    async def get_by_email(self, email: str) -> Optional[User]:
        """Get user by email"""
        return self.users_by_email.get(email)
    
    async def update(self, user: User) -> User:
        """Update an existing user"""
        if user.id not in self.users:
            raise RepositoryError("update", "user", f"User {user.id} not found")
        
        # Update email index if email changed
        old_user = self.users[user.id]
        if old_user.email != user.email:
            del self.users_by_email[old_user.email]
            self.users_by_email[user.email] = user
        
        user.updated_at = datetime.now(UTC)
        self.users[user.id] = user
        return user
    
    async def delete(self, user_id: int) -> bool:
        """Delete a user"""
        if user_id not in self.users:
            return False
        
        user = self.users[user_id]
        del self.users[user_id]
        del self.users_by_email[user.email]
        return True
    
    async def list_all(self, limit: int = 100, offset: int = 0) -> List[User]:
        """List all users with pagination"""
        all_users = list(self.users.values())
        return all_users[offset:offset + limit]


class MockProductRepository(IProductRepository):
    """Mock implementation of product repository for testing"""
    
    def __init__(self):
        self.products: Dict[int, Product] = {}
        self.products_by_name: Dict[str, Product] = {}
        self.next_id = 1
    
    async def create(self, product: Product) -> Product:
        """Create a new product"""
        product.id = self.next_id
        product.created_at = datetime.now(UTC)
        product.updated_at = datetime.now(UTC)
        
        self.products[product.id] = product
        self.products_by_name[product.name] = product
        self.next_id += 1
        
        return product
    
    async def get_by_id(self, product_id: int) -> Optional[Product]:
        """Get product by ID"""
        return self.products.get(product_id)
    
    async def get_by_name(self, name: str) -> Optional[Product]:
        """Get product by name"""
        return self.products_by_name.get(name)
    
    async def update(self, product: Product) -> Product:
        """Update an existing product"""
        if product.id not in self.products:
            raise RepositoryError("update", "product", f"Product {product.id} not found")
        
        # Update name index if name changed
        old_product = self.products[product.id]
        if old_product.name != product.name:
            del self.products_by_name[old_product.name]
            self.products_by_name[product.name] = product
        
        product.updated_at = datetime.now(UTC)
        self.products[product.id] = product
        return product
    
    async def delete(self, product_id: int) -> bool:
        """Delete a product"""
        if product_id not in self.products:
            return False
        
        product = self.products[product_id]
        del self.products[product_id]
        del self.products_by_name[product.name]
        return True
    
    async def list_all(self, limit: int = 100, offset: int = 0, 
                      category: Optional[str] = None) -> List[Product]:
        """List all products with pagination and optional category filter"""
        all_products = list(self.products.values())
        
        if category:
            all_products = [p for p in all_products if p.category == category]
        
        return all_products[offset:offset + limit]
    
    async def update_stock(self, product_id: int, quantity_delta: int) -> Product:
        """Update product stock quantity"""
        if product_id not in self.products:
            raise RepositoryError("update_stock", "product", f"Product {product_id} not found")
        
        product = self.products[product_id]
        product.stock_quantity += quantity_delta
        product.updated_at = datetime.now(UTC)
        
        return product
    
    async def get_stock(self, product_id: int) -> int:
        """Get current stock quantity for a product"""
        if product_id not in self.products:
            raise RepositoryError("get_stock", "product", f"Product {product_id} not found")
        
        return self.products[product_id].stock_quantity


class MockOrderRepository(IOrderRepository):
    """Mock implementation of order repository for testing"""
    
    def __init__(self):
        self.orders: Dict[int, Order] = {}
        self.next_id = 1
    
    async def create(self, order: Order) -> Order:
        """Create a new order"""
        order.id = self.next_id
        order.created_at = datetime.now(UTC)
        order.updated_at = datetime.now(UTC)
        
        # Set order_id for all items
        for item in order.items:
            item.order_id = order.id
        
        self.orders[order.id] = order
        self.next_id += 1
        
        return order
    
    async def get_by_id(self, order_id: int) -> Optional[Order]:
        """Get order by ID"""
        return self.orders.get(order_id)
    
    async def update(self, order: Order) -> Order:
        """Update an existing order"""
        if order.id not in self.orders:
            raise RepositoryError("update", "order", f"Order {order.id} not found")
        
        order.updated_at = datetime.now(UTC)
        self.orders[order.id] = order
        return order
    
    async def delete(self, order_id: int) -> bool:
        """Delete an order"""
        if order_id not in self.orders:
            return False
        
        del self.orders[order_id]
        return True
    
    async def list_by_user(self, user_id: int, limit: int = 100, 
                          offset: int = 0) -> List[Order]:
        """List all orders for a specific user"""
        user_orders = [order for order in self.orders.values() if order.user_id == user_id]
        return user_orders[offset:offset + limit]
    
    async def list_all(self, limit: int = 100, offset: int = 0, 
                      status: Optional[str] = None) -> List[Order]:
        """List all orders with pagination and optional status filter"""
        all_orders = list(self.orders.values())
        
        if status:
            all_orders = [order for order in all_orders if order.status == status]
        
        return all_orders[offset:offset + limit]
    
    async def update_status(self, order_id: int, status: str) -> Order:
        """Update order status"""
        if order_id not in self.orders:
            raise RepositoryError("update_status", "order", f"Order {order_id} not found")
        
        order = self.orders[order_id]
        order.status = status
        order.updated_at = datetime.now(UTC)
        
        return order
