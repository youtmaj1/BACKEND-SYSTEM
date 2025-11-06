"""
Test configuration and fixtures
"""
import pytest
from fastapi.testclient import TestClient
from httpx import AsyncClient

from main import create_app


@pytest.fixture
def app():
    """Create FastAPI app for testing"""
    return create_app()


@pytest.fixture
def client(app):
    """Create test client"""
    return TestClient(app)


@pytest.fixture
async def async_client(app):
    """Create async test client"""
    async with AsyncClient(app=app, base_url="http://test") as ac:
        yield ac


# Test data fixtures
@pytest.fixture
def sample_user_data():
    """Sample user data for testing"""
    return {
        "email": "test@example.com",
        "first_name": "Test",
        "last_name": "User",
        "phone": "+1234567890"
    }


@pytest.fixture
def sample_product_data():
    """Sample product data for testing"""
    return {
        "name": "Test Product",
        "description": "A test product",
        "price": 29.99,
        "category": "Test",
        "stock_quantity": 10
    }


@pytest.fixture
def sample_order_data():
    """Sample order data for testing"""
    return {
        "user_id": 1,
        "items": [
            {"product_id": 1, "quantity": 2}
        ],
        "notes": "Test order"
    }
