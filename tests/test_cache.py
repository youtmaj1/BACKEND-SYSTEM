"""
Test suite for caching layer
Tests Redis client, cache utilities, and integration scenarios
"""

import pytest
import asyncio
import json
from unittest.mock import Mock, patch
from datetime import datetime, timedelta
import fakeredis.aioredis
from pydantic import BaseModel

from caching.redis_client import RedisClient, RedisConfig, get_redis_client
from caching.utils import CacheUtils, CacheSerializer, set_cache, get_cache, invalidate_cache
from caching import cache_hits, cache_misses, cache_errors


class TestModel(BaseModel):
    """Test Pydantic model for serialization tests"""
    id: int
    name: str
    email: str
    is_active: bool = True


@pytest.fixture
def fake_redis():
    """Create fake Redis instance for testing"""
    return fakeredis.aioredis.FakeRedis(decode_responses=True)


@pytest.fixture
def redis_client(fake_redis):
    """Create Redis client with fake Redis for testing"""
    config = RedisConfig(
        REDIS_HOST="localhost",
        REDIS_PORT=7379,
        REDIS_ENABLE_CACHE=True,
        REDIS_DEFAULT_TTL=3600,
        REDIS_KEY_PREFIX="test"
    )
    
    client = RedisClient(config)
    client._redis = fake_redis
    client._is_connected = True
    
    return client


@pytest.fixture
def cache_utils(redis_client):
    """Create cache utils with fake Redis client"""
    return CacheUtils(redis_client)


class TestRedisConfig:
    """Test Redis configuration"""
    
    def test_default_config(self):
        """Test default configuration values"""
        config = RedisConfig()
        
        assert config.REDIS_HOST == "localhost"
        assert config.REDIS_PORT == 7379
        assert config.REDIS_DEFAULT_TTL == 3600
        assert config.REDIS_ENABLE_CACHE is True
        assert config.REDIS_KEY_PREFIX == "backend_system"
    
    def test_custom_config(self):
        """Test custom configuration"""
        config = RedisConfig(
            REDIS_HOST="redis.example.com",
            REDIS_PORT=6380,
            REDIS_DEFAULT_TTL=7200,
            REDIS_KEY_PREFIX="custom_app"
        )
        
        assert config.REDIS_HOST == "redis.example.com"
        assert config.REDIS_PORT == 6380
        assert config.REDIS_DEFAULT_TTL == 7200
        assert config.REDIS_KEY_PREFIX == "custom_app"


class TestRedisClient:
    """Test Redis client functionality"""
    
    def test_key_building(self, redis_client):
        """Test cache key building with prefixes"""
        # Basic key
        key = redis_client.build_key("user:123")
        assert key == "test:user:123"
        
        # Key with namespace
        key = redis_client.build_key("123", "user")
        assert key == "test:user:123"
        
        # Complex key
        key = redis_client.build_key("search:results", "products")
        assert key == "test:products:search:results"
    
    def test_ttl_for_namespace(self, redis_client):
        """Test TTL selection based on namespace"""
        # User namespace
        ttl = redis_client.get_ttl_for_namespace("user")
        assert ttl == redis_client.config.REDIS_USER_TTL
        
        # Product namespace
        ttl = redis_client.get_ttl_for_namespace("product")
        assert ttl == redis_client.config.REDIS_PRODUCT_TTL
        
        # Unknown namespace
        ttl = redis_client.get_ttl_for_namespace("unknown")
        assert ttl == redis_client.config.REDIS_DEFAULT_TTL
    
    def test_connection_status(self, redis_client):
        """Test connection status checks"""
        assert redis_client.is_connected() is True
        
        redis_client._is_connected = False
        assert redis_client.is_connected() is False


class TestCacheSerializer:
    """Test cache serialization/deserialization"""
    
    def test_serialize_basic_types(self):
        """Test serialization of basic Python types"""
        serializer = CacheSerializer()
        
        # String
        result = serializer.serialize("hello")
        assert json.loads(result) == {"value": "hello", "type": "str"}
        
        # Integer
        result = serializer.serialize(42)
        assert json.loads(result) == {"value": 42, "type": "int"}
        
        # Float
        result = serializer.serialize(3.14)
        assert json.loads(result) == {"value": 3.14, "type": "float"}
        
        # Boolean
        result = serializer.serialize(True)
        assert json.loads(result) == {"value": True, "type": "bool"}
    
    def test_serialize_complex_types(self):
        """Test serialization of complex types"""
        serializer = CacheSerializer()
        
        # Dictionary
        data = {"name": "John", "age": 30}
        result = serializer.serialize(data)
        parsed = json.loads(result)
        assert parsed["value"] == data
        assert parsed["type"] == "dict"
        
        # List
        data = [1, 2, 3, "test"]
        result = serializer.serialize(data)
        parsed = json.loads(result)
        assert parsed["value"] == data
        assert parsed["type"] == "list"
    
    def test_serialize_pydantic_model(self):
        """Test serialization of Pydantic models"""
        serializer = CacheSerializer()
        
        model = TestModel(id=1, name="John Doe", email="john@example.com")
        result = serializer.serialize(model)
        parsed = json.loads(result)
        
        assert parsed["type"] == "object"
        assert parsed["class"] == "TestModel"
        assert parsed["value"]["id"] == 1
        assert parsed["value"]["name"] == "John Doe"
        assert parsed["value"]["email"] == "john@example.com"
    
    def test_deserialize_basic_types(self):
        """Test deserialization of basic types"""
        serializer = CacheSerializer()
        
        # String
        data = json.dumps({"value": "hello", "type": "str"})
        result = serializer.deserialize(data)
        assert result == "hello"
        assert isinstance(result, str)
        
        # Integer
        data = json.dumps({"value": 42, "type": "int"})
        result = serializer.deserialize(data)
        assert result == 42
        assert isinstance(result, int)
        
        # Boolean
        data = json.dumps({"value": True, "type": "bool"})
        result = serializer.deserialize(data)
        assert result is True
        assert isinstance(result, bool)
    
    def test_deserialize_complex_types(self):
        """Test deserialization of complex types"""
        serializer = CacheSerializer()
        
        # Dictionary
        original = {"name": "John", "age": 30}
        data = json.dumps({"value": original, "type": "dict"})
        result = serializer.deserialize(data)
        assert result == original
        assert isinstance(result, dict)
        
        # List
        original = [1, 2, 3, "test"]
        data = json.dumps({"value": original, "type": "list"})
        result = serializer.deserialize(data)
        assert result == original
        assert isinstance(result, list)
    
    def test_round_trip_serialization(self):
        """Test complete round-trip serialization"""
        serializer = CacheSerializer()
        
        test_values = [
            "hello world",
            42,
            3.14159,
            True,
            False,
            {"key": "value", "number": 123},
            [1, "two", 3.0, {"nested": True}],
            TestModel(id=999, name="Test User", email="test@test.com")
        ]
        
        for original in test_values:
            serialized = serializer.serialize(original)
            deserialized = serializer.deserialize(serialized)
            
            if isinstance(original, TestModel):
                # For Pydantic models, compare the dict representation
                assert deserialized == original.model_dump()
            else:
                assert deserialized == original


class TestCacheUtils:
    """Test cache utility functions"""
    
    @pytest.mark.asyncio
    async def test_set_and_get_cache(self, cache_utils):
        """Test basic set and get operations"""
        # Set cache
        success = await cache_utils.set_cache("test_key", "test_value", namespace="test")
        assert success is True
        
        # Get cache
        result = await cache_utils.get_cache("test_key", namespace="test")
        assert result == "test_value"
    
    @pytest.mark.asyncio
    async def test_cache_with_complex_data(self, cache_utils):
        """Test caching with complex data structures"""
        data = {
            "user_id": 123,
            "name": "John Doe",
            "preferences": {
                "theme": "dark",
                "notifications": True
            },
            "tags": ["premium", "verified"]
        }
        
        # Set cache
        success = await cache_utils.set_cache("user:123", data, namespace="users")
        assert success is True
        
        # Get cache
        result = await cache_utils.get_cache("user:123", namespace="users")
        assert result == data
    
    @pytest.mark.asyncio
    async def test_cache_with_pydantic_model(self, cache_utils):
        """Test caching with Pydantic models"""
        user = TestModel(id=456, name="Jane Smith", email="jane@example.com")
        
        # Set cache
        success = await cache_utils.set_cache("user:456", user, namespace="users")
        assert success is True
        
        # Get cache (returns dict representation)
        result = await cache_utils.get_cache("user:456", namespace="users")
        assert result["id"] == 456
        assert result["name"] == "Jane Smith"
        assert result["email"] == "jane@example.com"
        assert result["is_active"] is True
    
    @pytest.mark.asyncio
    async def test_cache_miss(self, cache_utils):
        """Test cache miss scenario"""
        result = await cache_utils.get_cache("nonexistent_key", namespace="test")
        assert result is None
    
    @pytest.mark.asyncio
    async def test_cache_invalidation(self, cache_utils):
        """Test cache invalidation"""
        # Set cache
        await cache_utils.set_cache("temp_key", "temp_value", namespace="test")
        
        # Verify it exists
        result = await cache_utils.get_cache("temp_key", namespace="test")
        assert result == "temp_value"
        
        # Invalidate
        success = await cache_utils.invalidate_cache("temp_key", namespace="test")
        assert success is True
        
        # Verify it's gone
        result = await cache_utils.get_cache("temp_key", namespace="test")
        assert result is None
    
    @pytest.mark.asyncio
    async def test_pattern_invalidation(self, cache_utils):
        """Test pattern-based cache invalidation"""
        # Clear any existing keys first
        await cache_utils.redis_client._redis.flushall()
        
        # Set multiple cache entries
        await cache_utils.set_cache("user:1", {"id": 1}, namespace="users")
        await cache_utils.set_cache("user:2", {"id": 2}, namespace="users")
        await cache_utils.set_cache("user:3", {"id": 3}, namespace="users")
        await cache_utils.set_cache("product:1", {"id": 1}, namespace="products")
        
        # Invalidate user pattern
        count = await cache_utils.invalidate_pattern("user:*", namespace="users")
        assert count == 3
        
        # Verify users are gone but product remains
        assert await cache_utils.get_cache("user:1", namespace="users") is None
        assert await cache_utils.get_cache("user:2", namespace="users") is None
        assert await cache_utils.get_cache("user:3", namespace="users") is None
        assert await cache_utils.get_cache("product:1", namespace="products") is not None
    
    @pytest.mark.asyncio
    async def test_cache_with_custom_ttl(self, cache_utils, fake_redis):
        """Test cache with custom TTL"""
        # Set cache with short TTL
        success = await cache_utils.set_cache("short_lived", "value", ttl=1, namespace="test")
        assert success is True
        
        # Verify TTL is set
        ttl = await fake_redis.ttl("test:test:short_lived")
        assert ttl == 1
    
    @pytest.mark.asyncio
    async def test_cache_info(self, cache_utils):
        """Test cache information retrieval"""
        info = await cache_utils.get_cache_info()
        assert "status" in info
        # Note: fakeredis might not provide all Redis info fields
    
    @pytest.mark.asyncio
    async def test_flush_cache(self, cache_utils):
        """Test cache flushing"""
        # Set some cache entries
        await cache_utils.set_cache("key1", "value1", namespace="test1")
        await cache_utils.set_cache("key2", "value2", namespace="test2")
        
        # Flush specific namespace
        success = await cache_utils.flush_cache(namespace="test1")
        assert success is True
        
        # Verify only test1 namespace is flushed
        assert await cache_utils.get_cache("key1", namespace="test1") is None
        assert await cache_utils.get_cache("key2", namespace="test2") is not None


class TestConvenienceFunctions:
    """Test convenience functions"""
    
    @pytest.mark.asyncio
    async def test_global_cache_functions(self, fake_redis):
        """Test global convenience functions"""
        # Mock the global cache utils to use our fake redis
        with patch('caching.utils.get_cache_utils') as mock_get_utils:
            utils = CacheUtils()
            utils.redis_client = RedisClient()
            utils.redis_client._redis = fake_redis
            utils.redis_client._is_connected = True
            mock_get_utils.return_value = utils
            
            # Test set
            success = await set_cache("global_key", "global_value", namespace="global")
            assert success is True
            
            # Test get
            result = await get_cache("global_key", namespace="global")
            assert result == "global_value"
            
            # Test invalidate
            success = await invalidate_cache("global_key", namespace="global")
            assert success is True
            
            # Verify it's gone
            result = await get_cache("global_key", namespace="global")
            assert result is None


class TestCacheIntegration:
    """Integration tests for caching scenarios"""
    
    @pytest.mark.asyncio
    async def test_user_service_cache_pattern(self, cache_utils):
        """Test typical user service caching pattern"""
        user_id = 123
        user_data = {
            "id": user_id,
            "name": "John Doe",
            "email": "john@example.com",
            "created_at": "2023-01-01T00:00:00Z"
        }
        
        # Simulate first request (cache miss, load from DB)
        cached_user = await cache_utils.get_cache(f"user:{user_id}", namespace="users")
        assert cached_user is None  # Cache miss
        
        # Simulate loading from database and caching
        await cache_utils.set_cache(f"user:{user_id}", user_data, namespace="users")
        
        # Simulate second request (cache hit)
        cached_user = await cache_utils.get_cache(f"user:{user_id}", namespace="users")
        assert cached_user == user_data  # Cache hit
        
        # Simulate user update (invalidate cache)
        await cache_utils.invalidate_cache(f"user:{user_id}", namespace="users")
        
        # Verify cache is invalidated
        cached_user = await cache_utils.get_cache(f"user:{user_id}", namespace="users")
        assert cached_user is None  # Cache miss after invalidation
    
    @pytest.mark.asyncio
    async def test_product_list_cache_pattern(self, cache_utils):
        """Test product list caching pattern"""
        products_data = [
            {"id": 1, "name": "Product 1", "price": 10.0},
            {"id": 2, "name": "Product 2", "price": 20.0},
            {"id": 3, "name": "Product 3", "price": 30.0}
        ]
        
        # Cache product list
        await cache_utils.set_cache("products:all", products_data, namespace="products")
        
        # Retrieve cached product list
        cached_products = await cache_utils.get_cache("products:all", namespace="products")
        assert cached_products == products_data
        
        # Simulate product update (invalidate related caches)
        await cache_utils.invalidate_pattern("products:*", namespace="products")
        
        # Verify all product caches are invalidated
        cached_products = await cache_utils.get_cache("products:all", namespace="products")
        assert cached_products is None


class TestErrorHandling:
    """Test error handling scenarios"""
    
    @pytest.mark.asyncio
    async def test_cache_with_disconnected_redis(self):
        """Test cache operations when Redis is disconnected"""
        # Create cache utils with disconnected Redis
        utils = CacheUtils()
        utils.redis_client = RedisClient()
        utils.redis_client._is_connected = False
        
        # All operations should fail gracefully
        assert await utils.set_cache("key", "value") is False
        assert await utils.get_cache("key") is None
        assert await utils.invalidate_cache("key") is False
    
    def test_serialization_error_handling(self):
        """Test serialization error handling"""
        serializer = CacheSerializer()
        
        # Test with non-serializable object
        class NonSerializable:
            def __init__(self):
                # Create circular reference
                self.self_ref = self
        
        obj = NonSerializable()
        
        with pytest.raises(Exception):  # Should raise CacheError or similar
            serializer.serialize(obj)
    
    def test_deserialization_error_handling(self):
        """Test deserialization error handling"""
        serializer = CacheSerializer()
        
        # Test with invalid JSON
        invalid_json = "invalid json string"
        result = serializer.deserialize(invalid_json)
        assert result == invalid_json  # Should return as-is
        
        # Test with malformed cache data
        malformed_data = '{"invalid": "format"}'
        result = serializer.deserialize(malformed_data)
        assert result == malformed_data  # Should return as-is


@pytest.mark.asyncio
async def test_cache_metrics():
    """Test that cache metrics are being recorded"""
    # Create fake redis and cache utils
    fake_redis = fakeredis.aioredis.FakeRedis(decode_responses=True)
    utils = CacheUtils()
    utils.redis_client = RedisClient()
    utils.redis_client._redis = fake_redis
    utils.redis_client._is_connected = True
    
    # Test cache miss (should increment miss counter)
    result = await utils.get_cache("nonexistent", namespace="test")
    assert result is None
    
    # Test cache hit (should increment hit counter)
    await utils.set_cache("test_key", "test_value", namespace="test")
    result = await utils.get_cache("test_key", namespace="test")
    assert result == "test_value"
    
    # In a real environment, you would verify the metrics endpoints
    # For now, just verify the operations worked correctly
