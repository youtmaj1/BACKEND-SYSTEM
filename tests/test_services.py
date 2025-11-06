"""
Comprehensive tests for business logic services
"""
import pytest
from unittest.mock import AsyncMock, Mock
from datetime import datetime, UTC
from typing import List, Optional

# Import services and entities
from logic.services.user_service import UserService
from logic.services.product_service import ProductService
from logic.services.order_service import OrderService
from logic.services.repositories import User, Product, Order, OrderItem
from logic.services.exceptions import (
    UserAlreadyExistsError,
    UserNotFoundError,
    InvalidUserDataError,
    ProductNotFoundError,
    ProductOutOfStockError,
    ProductAlreadyExistsError,
    InvalidProductDataError,
    OrderNotFoundError,
    InvalidOrderDataError,
    EmptyOrderError,
    InvalidOrderStatusError,
    ValidationError
)


# Test fixtures
@pytest.fixture
def mock_user_repo():
    """Mock user repository"""
    return AsyncMock()


@pytest.fixture
def mock_product_repo():
    """Mock product repository"""
    return AsyncMock()


@pytest.fixture
def mock_order_repo():
    """Mock order repository"""
    return AsyncMock()


@pytest.fixture
def user_service(mock_user_repo):
    """User service with mocked repository"""
    return UserService(mock_user_repo)


@pytest.fixture
def product_service(mock_product_repo):
    """Product service with mocked repository"""
    return ProductService(mock_product_repo)


@pytest.fixture
def order_service(mock_order_repo, mock_user_repo, mock_product_repo):
    """Order service with mocked repositories"""
    return OrderService(mock_order_repo, mock_user_repo, mock_product_repo)


@pytest.fixture
def sample_user():
    """Sample user entity"""
    return User(
        id=1,
        email="test@example.com",
        first_name="Test",
        last_name="User",
        phone="+1234567890",
        created_at=datetime.now(UTC),
        updated_at=datetime.now(UTC)
    )


@pytest.fixture
def sample_product():
    """Sample product entity"""
    return Product(
        id=1,
        name="Test Product",
        description="A test product",
        price=29.99,
        category="Electronics",
        stock_quantity=10,
        created_at=datetime.now(UTC),
        updated_at=datetime.now(UTC)
    )


@pytest.fixture
def sample_order_items():
    """Sample order items"""
    return [
        OrderItem(
            id=1,
            order_id=1,
            product_id=1,
            product_name="Test Product",
            quantity=2,
            unit_price=29.99
        )
    ]


@pytest.fixture
def sample_order(sample_order_items):
    """Sample order entity"""
    return Order(
        id=1,
        user_id=1,
        status="pending",
        items=sample_order_items,
        notes="Test order",
        created_at=datetime.now(UTC),
        updated_at=datetime.now(UTC)
    )


class TestUserService:
    """Test cases for UserService"""
    
    @pytest.mark.asyncio
    async def test_create_user_success(self, user_service, mock_user_repo, sample_user):
        """Test successful user creation"""
        # Mock repository responses
        mock_user_repo.get_by_email.return_value = None  # User doesn't exist
        mock_user_repo.create.return_value = sample_user
        
        # Create user
        result = await user_service.create_user(
            email="test@example.com",
            first_name="Test",
            last_name="User",
            phone="+1234567890"
        )
        
        # Assertions
        assert result.email == "test@example.com"
        assert result.first_name == "Test"
        assert result.last_name == "User"
        mock_user_repo.get_by_email.assert_called_once_with("test@example.com")
        mock_user_repo.create.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_create_user_already_exists(self, user_service, mock_user_repo, sample_user):
        """Test user creation when user already exists"""
        # Mock repository responses
        mock_user_repo.get_by_email.return_value = sample_user
        
        # Attempt to create user
        with pytest.raises(UserAlreadyExistsError) as exc_info:
            await user_service.create_user(
                email="test@example.com",
                first_name="Test",
                last_name="User"
            )
        
        assert exc_info.value.email == "test@example.com"
        mock_user_repo.create.assert_not_called()
    
    @pytest.mark.asyncio
    async def test_create_user_invalid_email(self, user_service, mock_user_repo):
        """Test user creation with invalid email"""
        with pytest.raises(InvalidUserDataError) as exc_info:
            await user_service.create_user(
                email="invalid-email",
                first_name="Test",
                last_name="User"
            )
        
        assert exc_info.value.field == "email"
        mock_user_repo.get_by_email.assert_not_called()
        mock_user_repo.create.assert_not_called()
    
    @pytest.mark.asyncio
    async def test_create_user_empty_name(self, user_service, mock_user_repo):
        """Test user creation with empty name"""
        with pytest.raises(InvalidUserDataError) as exc_info:
            await user_service.create_user(
                email="test@example.com",
                first_name="",
                last_name="User"
            )
        
        assert exc_info.value.field == "first_name"
    
    @pytest.mark.asyncio
    async def test_get_user_success(self, user_service, mock_user_repo, sample_user):
        """Test successful user retrieval"""
        mock_user_repo.get_by_id.return_value = sample_user
        
        result = await user_service.get_user(1)
        
        assert result.id == 1
        assert result.email == "test@example.com"
        mock_user_repo.get_by_id.assert_called_once_with(1)
    
    @pytest.mark.asyncio
    async def test_get_user_not_found(self, user_service, mock_user_repo):
        """Test user retrieval when user doesn't exist"""
        mock_user_repo.get_by_id.return_value = None
        
        with pytest.raises(UserNotFoundError) as exc_info:
            await user_service.get_user(999)
        
        assert exc_info.value.user_id == 999
    
    @pytest.mark.asyncio
    async def test_get_user_invalid_id(self, user_service, mock_user_repo):
        """Test user retrieval with invalid ID"""
        with pytest.raises(InvalidUserDataError):
            await user_service.get_user(-1)
        
        mock_user_repo.get_by_id.assert_not_called()


class TestProductService:
    """Test cases for ProductService"""
    
    @pytest.mark.asyncio
    async def test_create_product_success(self, product_service, mock_product_repo, sample_product):
        """Test successful product creation"""
        # Mock repository responses
        mock_product_repo.get_by_name.return_value = None  # Product doesn't exist
        mock_product_repo.create.return_value = sample_product
        
        # Create product
        result = await product_service.create_product(
            name="Test Product",
            price=29.99,
            category="Electronics",
            stock_quantity=10,
            description="A test product"
        )
        
        # Assertions
        assert result.name == "Test Product"
        assert result.price == 29.99
        assert result.category == "Electronics"
        mock_product_repo.get_by_name.assert_called_once_with("Test Product")
        mock_product_repo.create.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_create_product_already_exists(self, product_service, mock_product_repo, sample_product):
        """Test product creation when product already exists"""
        mock_product_repo.get_by_name.return_value = sample_product
        
        with pytest.raises(ProductAlreadyExistsError) as exc_info:
            await product_service.create_product(
                name="Test Product",
                price=29.99,
                category="Electronics",
                stock_quantity=10
            )
        
        assert exc_info.value.name == "Test Product"
        mock_product_repo.create.assert_not_called()
    
    @pytest.mark.asyncio
    async def test_create_product_invalid_price(self, product_service, mock_product_repo):
        """Test product creation with invalid price"""
        with pytest.raises(InvalidProductDataError) as exc_info:
            await product_service.create_product(
                name="Test Product",
                price=-10.00,
                category="Electronics",
                stock_quantity=10
            )
        
        assert exc_info.value.field == "price"
    
    @pytest.mark.asyncio
    async def test_create_product_invalid_category(self, product_service, mock_product_repo):
        """Test product creation with invalid category"""
        with pytest.raises(ValidationError) as exc_info:
            await product_service.create_product(
                name="Test Product",
                price=29.99,
                category="InvalidCategory",
                stock_quantity=10
            )
        
        assert exc_info.value.rule == "category_validation"
    
    @pytest.mark.asyncio
    async def test_get_product_success(self, product_service, mock_product_repo, sample_product):
        """Test successful product retrieval"""
        mock_product_repo.get_by_id.return_value = sample_product
        
        result = await product_service.get_product(1)
        
        assert result.id == 1
        assert result.name == "Test Product"
        mock_product_repo.get_by_id.assert_called_once_with(1)
    
    @pytest.mark.asyncio
    async def test_get_product_not_found(self, product_service, mock_product_repo):
        """Test product retrieval when product doesn't exist"""
        mock_product_repo.get_by_id.return_value = None
        
        with pytest.raises(ProductNotFoundError) as exc_info:
            await product_service.get_product(999)
        
        assert exc_info.value.product_id == 999
    
    @pytest.mark.asyncio
    async def test_check_product_availability_sufficient_stock(self, product_service, mock_product_repo, sample_product):
        """Test product availability check with sufficient stock"""
        mock_product_repo.get_by_id.return_value = sample_product
        
        result = await product_service.check_product_availability(1, 5)
        
        assert result is True
    
    @pytest.mark.asyncio
    async def test_check_product_availability_insufficient_stock(self, product_service, mock_product_repo, sample_product):
        """Test product availability check with insufficient stock"""
        mock_product_repo.get_by_id.return_value = sample_product
        
        result = await product_service.check_product_availability(1, 15)
        
        assert result is False
    
    @pytest.mark.asyncio
    async def test_reserve_stock_success(self, product_service, mock_product_repo, sample_product):
        """Test successful stock reservation"""
        mock_product_repo.get_by_id.return_value = sample_product
        updated_product = Product(**sample_product.__dict__)
        updated_product.stock_quantity = 5
        mock_product_repo.update_stock.return_value = updated_product
        
        result = await product_service.reserve_stock(1, 5)
        
        assert result.stock_quantity == 5
        mock_product_repo.update_stock.assert_called_once_with(1, -5)
    
    @pytest.mark.asyncio
    async def test_reserve_stock_insufficient(self, product_service, mock_product_repo, sample_product):
        """Test stock reservation with insufficient stock"""
        mock_product_repo.get_by_id.return_value = sample_product
        
        with pytest.raises(ProductOutOfStockError) as exc_info:
            await product_service.reserve_stock(1, 15)
        
        assert exc_info.value.product_id == 1
        assert exc_info.value.available == 10
        assert exc_info.value.requested == 15
        mock_product_repo.update_stock.assert_not_called()


class TestOrderService:
    """Test cases for OrderService"""
    
    @pytest.mark.asyncio
    async def test_create_order_success(self, order_service, mock_order_repo, mock_user_repo, 
                                      mock_product_repo, sample_user, sample_product, sample_order):
        """Test successful order creation"""
        # Mock repository responses
        mock_user_repo.get_by_id.return_value = sample_user
        mock_product_repo.get_by_id.return_value = sample_product
        mock_product_repo.get_stock.return_value = 10
        mock_product_repo.update_stock.return_value = sample_product
        mock_order_repo.create.return_value = sample_order
        
        # Order items
        items = [{"product_id": 1, "quantity": 2}]
        
        # Create order
        result = await order_service.create_order(
            user_id=1,
            items=items,
            notes="Test order"
        )
        
        # Assertions
        assert result.user_id == 1
        assert result.status == "pending"
        assert len(result.items) == 1
        mock_user_repo.get_by_id.assert_called_once_with(1)
        mock_product_repo.get_by_id.assert_called_once_with(1)
        mock_product_repo.update_stock.assert_called_once_with(1, -2)
        mock_order_repo.create.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_create_order_user_not_found(self, order_service, mock_user_repo):
        """Test order creation when user doesn't exist"""
        mock_user_repo.get_by_id.return_value = None
        
        items = [{"product_id": 1, "quantity": 2}]
        
        with pytest.raises(UserNotFoundError) as exc_info:
            await order_service.create_order(
                user_id=999,
                items=items
            )
        
        assert exc_info.value.user_id == 999
    
    @pytest.mark.asyncio
    async def test_create_order_product_not_found(self, order_service, mock_user_repo, 
                                                 mock_product_repo, sample_user):
        """Test order creation when product doesn't exist"""
        mock_user_repo.get_by_id.return_value = sample_user
        mock_product_repo.get_by_id.return_value = None
        
        items = [{"product_id": 999, "quantity": 2}]
        
        with pytest.raises(ProductNotFoundError) as exc_info:
            await order_service.create_order(
                user_id=1,
                items=items
            )
        
        assert exc_info.value.product_id == 999
    
    @pytest.mark.asyncio
    async def test_create_order_insufficient_stock(self, order_service, mock_user_repo, 
                                                  mock_product_repo, sample_user, sample_product):
        """Test order creation with insufficient stock"""
        mock_user_repo.get_by_id.return_value = sample_user
        mock_product_repo.get_by_id.return_value = sample_product
        mock_product_repo.get_stock.return_value = 5  # Less than requested
        
        items = [{"product_id": 1, "quantity": 15}]  # More than available
        
        with pytest.raises(ProductOutOfStockError) as exc_info:
            await order_service.create_order(
                user_id=1,
                items=items
            )
        
        assert exc_info.value.product_id == 1
        assert exc_info.value.available == 5
        assert exc_info.value.requested == 15
    
    @pytest.mark.asyncio
    async def test_create_order_empty_items(self, order_service, mock_user_repo, sample_user):
        """Test order creation with empty items list"""
        mock_user_repo.get_by_id.return_value = sample_user
        
        with pytest.raises(EmptyOrderError):
            await order_service.create_order(
                user_id=1,
                items=[]
            )
    
    @pytest.mark.asyncio
    async def test_create_order_invalid_user_id(self, order_service):
        """Test order creation with invalid user ID"""
        items = [{"product_id": 1, "quantity": 2}]
        
        with pytest.raises(InvalidOrderDataError):
            await order_service.create_order(
                user_id=-1,
                items=items
            )
    
    @pytest.mark.asyncio
    async def test_get_order_success(self, order_service, mock_order_repo, sample_order):
        """Test successful order retrieval"""
        mock_order_repo.get_by_id.return_value = sample_order
        
        result = await order_service.get_order(1)
        
        assert result.id == 1
        assert result.user_id == 1
        mock_order_repo.get_by_id.assert_called_once_with(1)
    
    @pytest.mark.asyncio
    async def test_get_order_not_found(self, order_service, mock_order_repo):
        """Test order retrieval when order doesn't exist"""
        mock_order_repo.get_by_id.return_value = None
        
        with pytest.raises(OrderNotFoundError) as exc_info:
            await order_service.get_order(999)
        
        assert exc_info.value.order_id == 999
    
    @pytest.mark.asyncio
    async def test_update_order_status_success(self, order_service, mock_order_repo, sample_order):
        """Test successful order status update"""
        mock_order_repo.get_by_id.return_value = sample_order
        updated_order = Order(**sample_order.__dict__)
        updated_order.status = "confirmed"
        mock_order_repo.update_status.return_value = updated_order
        
        result = await order_service.update_order_status(1, "confirmed")
        
        assert result.status == "confirmed"
        mock_order_repo.update_status.assert_called_once_with(1, "confirmed")
    
    @pytest.mark.asyncio
    async def test_update_order_status_invalid_transition(self, order_service, mock_order_repo, sample_order):
        """Test order status update with invalid transition"""
        sample_order.status = "delivered"
        mock_order_repo.get_by_id.return_value = sample_order
        
        with pytest.raises(InvalidOrderStatusError) as exc_info:
            await order_service.update_order_status(1, "pending")
        
        assert exc_info.value.current_status == "delivered"
        assert exc_info.value.new_status == "pending"
    
    @pytest.mark.asyncio
    async def test_calculate_order_total(self, order_service, mock_product_repo, sample_product):
        """Test order total calculation"""
        mock_product_repo.get_by_id.return_value = sample_product
        
        items = [{"product_id": 1, "quantity": 3}]
        
        result = await order_service.calculate_order_total(items)
        
        expected_total = 29.99 * 3
        assert result == round(expected_total, 2)


if __name__ == "__main__":
    # Run with: python -m pytest tests/test_services.py -v
    pass
