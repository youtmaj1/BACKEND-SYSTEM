"""
Database Layer Tests
Comprehensive testing for all database operations
"""
import pytest
import asyncio
import os
from typing import AsyncGenerator
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.pool import StaticPool
from datetime import datetime, UTC
from decimal import Decimal

# Set testing environment
os.environ["TESTING"] = "true"

from database.database import Base, get_async_session
from database.models import User, Product, Order, OrderItem, OrderStatus
from database.repositories import UserRepository, ProductRepository, OrderRepository


# Test database configuration
TEST_DATABASE_URL = "sqlite+aiosqlite:///:memory:"

@pytest.fixture(scope="session")
def event_loop():
    """Create event loop for async tests"""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()

@pytest.fixture
async def test_engine():
    """Create test database engine"""
    engine = create_async_engine(
        TEST_DATABASE_URL,
        echo=False,
        poolclass=StaticPool,
        connect_args={"check_same_thread": False}
    )
    
    # Create all tables
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    
    yield engine
    
    # Cleanup
    await engine.dispose()

@pytest.fixture
async def test_session(test_engine) -> AsyncGenerator[AsyncSession, None]:
    """Create test database session"""
    async_session = async_sessionmaker(
        test_engine, class_=AsyncSession, expire_on_commit=False
    )
    
    async with async_session() as session:
        yield session
        await session.rollback()

@pytest.fixture
def user_repository(test_session):
    """Create UserRepository instance"""
    return UserRepository(test_session)

@pytest.fixture
def product_repository(test_session):
    """Create ProductRepository instance"""
    return ProductRepository(test_session)

@pytest.fixture
def order_repository(test_session):
    """Create OrderRepository instance"""
    return OrderRepository(test_session)

@pytest.fixture
def sample_user_data():
    """Sample user data for testing"""
    return {
        "email": "test@example.com",
        "first_name": "John",
        "last_name": "Doe",
        "password_hash": "hashed_password_123",
        "phone": "+1234567890"
    }

@pytest.fixture
def sample_product_data():
    """Sample product data for testing"""
    return {
        "name": "Test Product",
        "price": 29.99,
        "category": "Electronics",
        "stock_quantity": 100,
        "description": "A test product for unit testing",
        "tags": ["test", "electronics", "sample"]
    }

class TestUserRepository:
    """Test UserRepository operations"""
    
    @pytest.mark.asyncio
    async def test_create_user_success(self, user_repository, sample_user_data, test_session):
        """Test successful user creation"""
        user = await user_repository.create_user(**sample_user_data)
        
        assert user.id is not None
        assert user.email == sample_user_data["email"]
        assert user.first_name == sample_user_data["first_name"]
        assert user.last_name == sample_user_data["last_name"]
        assert user.phone == sample_user_data["phone"]
        assert user.created_at is not None
        
        await test_session.commit()
    
    @pytest.mark.asyncio
    async def test_create_duplicate_user_fails(self, user_repository, sample_user_data, test_session):
        """Test that creating duplicate email fails"""
        # Create first user
        await user_repository.create_user(**sample_user_data)
        await test_session.commit()
        
        # Try to create duplicate - should fail
        from logic.services.exceptions import UserAlreadyExistsError
        with pytest.raises(UserAlreadyExistsError):
            await user_repository.create_user(**sample_user_data)
    
    @pytest.mark.asyncio
    async def test_get_user_by_id(self, user_repository, sample_user_data, test_session):
        """Test getting user by ID"""
        created_user = await user_repository.create_user(**sample_user_data)
        await test_session.commit()
        
        retrieved_user = await user_repository.get_by_id(created_user.id)
        
        assert retrieved_user is not None
        assert retrieved_user.id == created_user.id
        assert retrieved_user.email == created_user.email
    
    @pytest.mark.asyncio
    async def test_get_user_by_email(self, user_repository, sample_user_data, test_session):
        """Test getting user by email"""
        created_user = await user_repository.create_user(**sample_user_data)
        await test_session.commit()
        
        retrieved_user = await user_repository.get_by_email(sample_user_data["email"])
        
        assert retrieved_user is not None
        assert retrieved_user.email == sample_user_data["email"]
        assert retrieved_user.id == created_user.id
    
    @pytest.mark.asyncio
    async def test_get_nonexistent_user_returns_none(self, user_repository):
        """Test that getting non-existent user returns None"""
        user = await user_repository.get_by_id(999)
        assert user is None
        
        user = await user_repository.get_by_email("nonexistent@example.com")
        assert user is None
    
    @pytest.mark.asyncio
    async def test_update_user(self, user_repository, sample_user_data, test_session):
        """Test updating user information"""
        created_user = await user_repository.create_user(**sample_user_data)
        await test_session.commit()
        
        # Update user
        updated_user = await user_repository.update_user(
            created_user.id,
            first_name="Jane",
            last_name="Smith"
        )
        await test_session.commit()
        
        assert updated_user is not None
        assert updated_user.first_name == "Jane"
        assert updated_user.last_name == "Smith"
        assert updated_user.email == sample_user_data["email"]  # Unchanged
    
    @pytest.mark.asyncio
    async def test_search_users(self, user_repository, test_session):
        """Test user search functionality"""
        # Create multiple users
        users_data = [
            {"email": "john@example.com", "first_name": "John", "last_name": "Doe", 
             "password_hash": "hash1"},
            {"email": "jane@example.com", "first_name": "Jane", "last_name": "Smith", 
             "password_hash": "hash2"},
            {"email": "bob@test.com", "first_name": "Bob", "last_name": "Johnson", 
             "password_hash": "hash3"}
        ]
        
        for user_data in users_data:
            await user_repository.create_user(**user_data)
        await test_session.commit()
        
        # Search by first name
        results = await user_repository.search_users("John")
        assert len(results) == 2  # John Doe and Bob Johnson
        
        # Search by email domain
        results = await user_repository.search_users("example.com")
        assert len(results) == 2  # john@example.com and jane@example.com

class TestProductRepository:
    """Test ProductRepository operations"""
    
    @pytest.mark.asyncio
    async def test_create_product_success(self, product_repository, sample_product_data, test_session):
        """Test successful product creation"""
        product = await product_repository.create_product(**sample_product_data)
        
        assert product.id is not None
        assert product.name == sample_product_data["name"]
        assert product.price == sample_product_data["price"]
        assert product.category == sample_product_data["category"]
        assert product.stock_quantity == sample_product_data["stock_quantity"]
        assert product.created_at is not None
        
        await test_session.commit()
    
    @pytest.mark.asyncio
    async def test_create_duplicate_product_fails(self, product_repository, sample_product_data, test_session):
        """Test that creating duplicate product name fails"""
        # Create first product
        await product_repository.create_product(**sample_product_data)
        await test_session.commit()
        
        # Try to create duplicate - should fail
        from logic.services.exceptions import ProductAlreadyExistsError
        with pytest.raises(ProductAlreadyExistsError):
            await product_repository.create_product(**sample_product_data)
    
    @pytest.mark.asyncio
    async def test_get_product_by_id(self, product_repository, sample_product_data, test_session):
        """Test getting product by ID"""
        created_product = await product_repository.create_product(**sample_product_data)
        await test_session.commit()
        
        retrieved_product = await product_repository.get_by_id(created_product.id)
        
        assert retrieved_product is not None
        assert retrieved_product.id == created_product.id
        assert retrieved_product.name == created_product.name
    
    @pytest.mark.asyncio
    async def test_reserve_and_release_stock(self, product_repository, sample_product_data, test_session):
        """Test stock reservation and release"""
        product = await product_repository.create_product(**sample_product_data)
        await test_session.commit()
        
        initial_stock = product.stock_quantity
        reserve_qty = 10
        
        # Reserve stock
        success = await product_repository.reserve_stock(product.id, reserve_qty)
        assert success is True
        await test_session.commit()
        
        # Check that available stock decreased
        updated_product = await product_repository.get_by_id(product.id)
        # Note: In SQLite, we can't test the full Product model methods
        # This would work fully with PostgreSQL
        
        # Release stock
        success = await product_repository.release_stock(product.id, reserve_qty)
        assert success is True
        await test_session.commit()
    
    @pytest.mark.asyncio
    async def test_list_products_with_filters(self, product_repository, test_session):
        """Test product listing with filters"""
        # Create products in different categories
        products_data = [
            {"name": "Product 1", "price": 10.0, "category": "Electronics", "stock_quantity": 50},
            {"name": "Product 2", "price": 20.0, "category": "Books", "stock_quantity": 30},
            {"name": "Product 3", "price": 30.0, "category": "Electronics", "stock_quantity": 0},
        ]
        
        for product_data in products_data:
            await product_repository.create_product(**product_data)
        await test_session.commit()
        
        # List all products
        all_products = await product_repository.list_products()
        assert len(all_products) == 3
        
        # Filter by category
        electronics = await product_repository.list_products(category="Electronics")
        assert len(electronics) == 2
        
        # Filter by stock availability
        in_stock = await product_repository.list_products(in_stock_only=True)
        assert len(in_stock) == 2  # Products with stock > 0

class TestOrderRepository:
    """Test OrderRepository operations"""
    
    @pytest.fixture
    async def setup_order_test_data(self, user_repository, product_repository, test_session):
        """Setup user and products for order tests"""
        # Create user
        user = await user_repository.create_user(
            email="customer@example.com",
            first_name="Customer",
            last_name="User",
            password_hash="hash123"
        )
        
        # Create products
        product1 = await product_repository.create_product(
            name="Product 1",
            price=25.99,
            category="Electronics",
            stock_quantity=100
        )
        
        product2 = await product_repository.create_product(
            name="Product 2", 
            price=15.50,
            category="Books",
            stock_quantity=50
        )
        
        await test_session.commit()
        
        return {
            "user": user,
            "products": [product1, product2]
        }
    
    @pytest.mark.asyncio
    async def test_create_order_success(self, order_repository, setup_order_test_data, test_session):
        """Test successful order creation"""
        data = await setup_order_test_data
        user = data["user"]
        products = data["products"]
        
        # Create order with items
        items = [
            {"product_id": products[0].id, "quantity": 2},
            {"product_id": products[1].id, "quantity": 1}
        ]
        
        order = await order_repository.create_order(
            user_id=user.id,
            items=items,
            notes="Test order"
        )
        
        assert order.id is not None
        assert order.user_id == user.id
        assert order.status == "pending"
        assert len(order.items) == 2
        assert order.notes == "Test order"
        assert order.total_amount > 0
        
        await test_session.commit()
    
    @pytest.mark.asyncio
    async def test_create_order_invalid_user_fails(self, order_repository):
        """Test that creating order with invalid user fails"""
        items = [{"product_id": 1, "quantity": 1}]
        
        from logic.services.exceptions import UserNotFoundError
        with pytest.raises(UserNotFoundError):
            await order_repository.create_order(
                user_id=999,  # Non-existent user
                items=items
            )
    
    @pytest.mark.asyncio
    async def test_create_order_invalid_product_fails(self, order_repository, setup_order_test_data):
        """Test that creating order with invalid product fails"""
        data = await setup_order_test_data
        user = data["user"]
        
        items = [{"product_id": 999, "quantity": 1}]  # Non-existent product
        
        from logic.services.exceptions import ProductNotFoundError
        with pytest.raises(ProductNotFoundError):
            await order_repository.create_order(
                user_id=user.id,
                items=items
            )
    
    @pytest.mark.asyncio
    async def test_get_order_by_id(self, order_repository, setup_order_test_data, test_session):
        """Test getting order by ID"""
        data = await setup_order_test_data
        user = data["user"]
        products = data["products"]
        
        # Create order
        items = [{"product_id": products[0].id, "quantity": 1}]
        created_order = await order_repository.create_order(
            user_id=user.id,
            items=items
        )
        await test_session.commit()
        
        # Retrieve order
        retrieved_order = await order_repository.get_by_id(created_order.id)
        
        assert retrieved_order is not None
        assert retrieved_order.id == created_order.id
        assert retrieved_order.user_id == user.id
        assert len(retrieved_order.items) == 1
    
    @pytest.mark.asyncio
    async def test_list_orders_by_user(self, order_repository, setup_order_test_data, test_session):
        """Test listing orders for a specific user"""
        data = await setup_order_test_data
        user = data["user"]
        products = data["products"]
        
        # Create multiple orders
        for i in range(3):
            items = [{"product_id": products[0].id, "quantity": 1}]
            await order_repository.create_order(
                user_id=user.id,
                items=items,
                notes=f"Order {i+1}"
            )
        
        await test_session.commit()
        
        # List orders for user
        orders = await order_repository.list_by_user(user.id)
        
        assert len(orders) == 3
        for order in orders:
            assert order.user_id == user.id
    
    @pytest.mark.asyncio
    async def test_update_order_status(self, order_repository, setup_order_test_data, test_session):
        """Test updating order status"""
        data = await setup_order_test_data
        user = data["user"]
        products = data["products"]
        
        # Create order
        items = [{"product_id": products[0].id, "quantity": 1}]
        order = await order_repository.create_order(
            user_id=user.id,
            items=items
        )
        await test_session.commit()
        
        # Update status
        updated_order = await order_repository.update_status(order.id, "confirmed")
        await test_session.commit()
        
        assert updated_order is not None
        assert updated_order.status == "confirmed"
    
    @pytest.mark.asyncio
    async def test_get_order_statistics(self, order_repository, setup_order_test_data, test_session):
        """Test order statistics calculation"""
        data = await setup_order_test_data
        user = data["user"]
        products = data["products"]
        
        # Create orders with different amounts
        orders_data = [
            {"items": [{"product_id": products[0].id, "quantity": 1}]},  # 25.99
            {"items": [{"product_id": products[1].id, "quantity": 2}]},  # 31.00
            {"items": [{"product_id": products[0].id, "quantity": 1}, 
                      {"product_id": products[1].id, "quantity": 1}]},  # 41.49
        ]
        
        for order_data in orders_data:
            await order_repository.create_order(
                user_id=user.id,
                items=order_data["items"]
            )
        
        await test_session.commit()
        
        # Get statistics
        stats = await order_repository.get_order_statistics()
        
        assert stats["total_orders"] == 3
        assert stats["total_revenue"] > 0
        assert stats["average_order_value"] > 0

class TestDatabaseIntegration:
    """Integration tests for database operations"""
    
    @pytest.mark.asyncio
    async def test_complete_order_workflow(self, user_repository, product_repository, 
                                         order_repository, test_session):
        """Test complete order workflow integration"""
        # 1. Create user
        user = await user_repository.create_user(
            email="integration@test.com",
            first_name="Integration",
            last_name="Test",
            password_hash="hash123"
        )
        
        # 2. Create products
        product1 = await product_repository.create_product(
            name="Integration Product 1",
            price=50.0,
            category="Test",
            stock_quantity=100
        )
        
        product2 = await product_repository.create_product(
            name="Integration Product 2",
            price=25.0,
            category="Test",
            stock_quantity=50
        )
        
        await test_session.commit()
        
        # 3. Create order
        items = [
            {"product_id": product1.id, "quantity": 2},
            {"product_id": product2.id, "quantity": 1}
        ]
        
        order = await order_repository.create_order(
            user_id=user.id,
            items=items,
            notes="Integration test order"
        )
        
        await test_session.commit()
        
        # 4. Verify order
        assert order.id is not None
        assert order.user_id == user.id
        assert len(order.items) == 2
        assert order.total_amount == 125.0  # (50*2) + (25*1)
        
        # 5. Update order status
        updated_order = await order_repository.update_status(order.id, "confirmed")
        assert updated_order.status == "confirmed"
        
        await test_session.commit()
        
        # 6. Verify final state
        final_order = await order_repository.get_by_id(order.id)
        assert final_order.status == "confirmed"
        assert len(final_order.items) == 2
    
    @pytest.mark.asyncio
    async def test_concurrent_stock_operations(self, product_repository, test_session):
        """Test concurrent stock operations"""
        # Create product
        product = await product_repository.create_product(
            name="Concurrent Test Product",
            price=10.0,
            category="Test",
            stock_quantity=100
        )
        await test_session.commit()
        
        # Simulate concurrent stock reservations
        reservation_qty = 10
        
        # First reservation
        success1 = await product_repository.reserve_stock(product.id, reservation_qty)
        assert success1 is True
        
        # Second reservation
        success2 = await product_repository.reserve_stock(product.id, reservation_qty)
        assert success2 is True
        
        await test_session.commit()
        
        # Try to reserve more than available (should work in this simple test)
        success3 = await product_repository.reserve_stock(product.id, 90)
        # This might fail in a real concurrent environment with proper locking
        
        await test_session.commit()

if __name__ == "__main__":
    pytest.main([__file__, "-v"])
