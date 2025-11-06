"""
API endpoint tests
"""
import pytest
from fastapi import status
from httpx import AsyncClient


class TestUserEndpoints:
    """Test user-related endpoints"""
    
    def test_create_user_success(self, client, sample_user_data):
        """Test successful user creation"""
        response = client.post("/api/v1/users", json=sample_user_data)
        
        assert response.status_code == status.HTTP_201_CREATED
        data = response.json()
        
        assert data["email"] == sample_user_data["email"]
        assert data["first_name"] == sample_user_data["first_name"]
        assert data["last_name"] == sample_user_data["last_name"]
        assert data["phone"] == sample_user_data["phone"]
        assert "id" in data
        assert "created_at" in data
        assert "updated_at" in data
    
    def test_create_user_invalid_email(self, client):
        """Test user creation with invalid email"""
        invalid_data = {
            "email": "invalid-email",
            "first_name": "Test",
            "last_name": "User"
        }
        
        response = client.post("/api/v1/users", json=invalid_data)
        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY
    
    def test_create_user_missing_fields(self, client):
        """Test user creation with missing required fields"""
        invalid_data = {
            "email": "test@example.com"
            # Missing first_name and last_name
        }
        
        response = client.post("/api/v1/users", json=invalid_data)
        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY
    
    def test_get_user_success(self, client):
        """Test successful user retrieval"""
        user_id = 1
        response = client.get(f"/api/v1/users/{user_id}")
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        
        assert data["id"] == user_id
        assert "email" in data
        assert "first_name" in data
        assert "last_name" in data
    
    def test_get_user_not_found(self, client):
        """Test user retrieval with non-existent ID"""
        user_id = 999
        response = client.get(f"/api/v1/users/{user_id}")
        
        assert response.status_code == status.HTTP_404_NOT_FOUND
        data = response.json()
        assert "error" in data
    
    def test_get_user_invalid_id(self, client):
        """Test user retrieval with invalid ID"""
        response = client.get("/api/v1/users/invalid")
        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY


class TestProductEndpoints:
    """Test product-related endpoints"""
    
    def test_list_products_success(self, client):
        """Test successful product listing"""
        response = client.get("/api/v1/products")
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        
        assert isinstance(data, list)
        if data:  # If there are products
            product = data[0]
            assert "id" in product
            assert "name" in product
            assert "price" in product
            assert "category" in product
    
    def test_list_products_with_pagination(self, client):
        """Test product listing with pagination"""
        response = client.get("/api/v1/products?page=1&size=5")
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert isinstance(data, list)
        assert len(data) <= 5
    
    def test_list_products_with_category_filter(self, client):
        """Test product listing with category filter"""
        response = client.get("/api/v1/products?category=Electronics")
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        
        assert isinstance(data, list)
        for product in data:
            assert product["category"] == "Electronics"
    
    def test_list_products_invalid_pagination(self, client):
        """Test product listing with invalid pagination parameters"""
        response = client.get("/api/v1/products?page=0&size=-1")
        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY
    
    def test_create_product_success(self, client, sample_product_data):
        """Test successful product creation"""
        response = client.post("/api/v1/products", json=sample_product_data)
        
        assert response.status_code == status.HTTP_201_CREATED
        data = response.json()
        
        assert data["name"] == sample_product_data["name"]
        assert data["price"] == sample_product_data["price"]
        assert data["category"] == sample_product_data["category"]
        assert data["stock_quantity"] == sample_product_data["stock_quantity"]
        assert "id" in data
    
    def test_create_product_invalid_price(self, client):
        """Test product creation with invalid price"""
        invalid_data = {
            "name": "Test Product",
            "price": -10.00,  # Invalid negative price
            "category": "Test",
            "stock_quantity": 10
        }
        
        response = client.post("/api/v1/products", json=invalid_data)
        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY
    
    def test_create_product_missing_fields(self, client):
        """Test product creation with missing required fields"""
        invalid_data = {
            "name": "Test Product"
            # Missing required fields
        }
        
        response = client.post("/api/v1/products", json=invalid_data)
        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY


class TestOrderEndpoints:
    """Test order-related endpoints"""
    
    def test_create_order_success(self, client, sample_order_data):
        """Test successful order creation"""
        response = client.post("/api/v1/orders", json=sample_order_data)
        
        assert response.status_code == status.HTTP_201_CREATED
        data = response.json()
        
        assert data["user_id"] == sample_order_data["user_id"]
        assert data["status"] == "pending"
        assert len(data["items"]) == len(sample_order_data["items"])
        assert "id" in data
        assert "total_amount" in data
    
    def test_create_order_invalid_user_id(self, client):
        """Test order creation with invalid user ID"""
        invalid_data = {
            "user_id": -1,  # Invalid user ID
            "items": [{"product_id": 1, "quantity": 1}]
        }
        
        response = client.post("/api/v1/orders", json=invalid_data)
        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY
    
    def test_create_order_empty_items(self, client):
        """Test order creation with empty items list"""
        invalid_data = {
            "user_id": 1,
            "items": []  # Empty items list
        }
        
        response = client.post("/api/v1/orders", json=invalid_data)
        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY
    
    def test_create_order_invalid_quantity(self, client):
        """Test order creation with invalid quantity"""
        invalid_data = {
            "user_id": 1,
            "items": [{"product_id": 1, "quantity": 0}]  # Invalid quantity
        }
        
        response = client.post("/api/v1/orders", json=invalid_data)
        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY
    
    def test_get_order_success(self, client):
        """Test successful order retrieval"""
        order_id = 1
        response = client.get(f"/api/v1/orders/{order_id}")
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        
        assert data["id"] == order_id
        assert "user_id" in data
        assert "status" in data
        assert "items" in data
        assert "total_amount" in data
    
    def test_get_order_not_found(self, client):
        """Test order retrieval with non-existent ID"""
        order_id = 999
        response = client.get(f"/api/v1/orders/{order_id}")
        
        assert response.status_code == status.HTTP_404_NOT_FOUND
        data = response.json()
        assert "error" in data
    
    def test_get_order_invalid_id(self, client):
        """Test order retrieval with invalid ID"""
        response = client.get("/api/v1/orders/invalid")
        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY


class TestHealthCheck:
    """Test health check endpoint"""
    
    def test_health_check(self, client):
        """Test health check endpoint"""
        response = client.get("/api/v1/health")
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        
        assert data["status"] == "healthy"
        assert "timestamp" in data
        assert "version" in data


class TestRootEndpoint:
    """Test root endpoint"""
    
    def test_root_endpoint(self, client):
        """Test root endpoint"""
        response = client.get("/")
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        
        assert "name" in data
        assert "version" in data
        assert "docs_url" in data
        assert data["status"] == "active"


class TestDocumentation:
    """Test API documentation endpoints"""
    
    def test_openapi_docs(self, client):
        """Test OpenAPI documentation endpoint"""
        response = client.get("/docs")
        assert response.status_code == status.HTTP_200_OK
        assert "text/html" in response.headers["content-type"]
    
    def test_redoc_docs(self, client):
        """Test ReDoc documentation endpoint"""
        response = client.get("/redoc")
        assert response.status_code == status.HTTP_200_OK
        assert "text/html" in response.headers["content-type"]
    
    def test_openapi_json(self, client):
        """Test OpenAPI JSON schema endpoint"""
        response = client.get("/openapi.json")
        assert response.status_code == status.HTTP_200_OK
        assert response.headers["content-type"] == "application/json"
        
        data = response.json()
        assert "openapi" in data
        assert "info" in data
        assert "paths" in data


@pytest.mark.asyncio
class TestAsyncEndpoints:
    """Test endpoints using async client"""
    
    async def test_async_create_user(self, async_client, sample_user_data):
        """Test user creation with async client"""
        response = await async_client.post("/api/v1/users", json=sample_user_data)
        
        assert response.status_code == status.HTTP_201_CREATED
        data = response.json()
        assert data["email"] == sample_user_data["email"]
    
    async def test_async_list_products(self, async_client):
        """Test product listing with async client"""
        response = await async_client.get("/api/v1/products")
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert isinstance(data, list)


# Integration tests
class TestEndpointIntegration:
    """Test endpoint integration scenarios"""
    
    def test_user_order_flow(self, client, sample_user_data, sample_order_data):
        """Test complete user and order creation flow"""
        # Create user
        user_response = client.post("/api/v1/users", json=sample_user_data)
        assert user_response.status_code == status.HTTP_201_CREATED
        
        # Create order for the user
        order_response = client.post("/api/v1/orders", json=sample_order_data)
        assert order_response.status_code == status.HTTP_201_CREATED
        
        # Verify order was created
        order_data = order_response.json()
        order_id = order_data["id"]
        
        get_order_response = client.get(f"/api/v1/orders/{order_id}")
        assert get_order_response.status_code == status.HTTP_200_OK
