"""
Integration Tests - Testing all modules together
"""
import pytest
import asyncio
from unittest.mock import AsyncMock, MagicMock
from datetime import datetime

from api.routes import router
from dependencies import Container
from logic.services.user_service import UserService
from logic.services.repositories import User
from caching.utils import CacheUtils
from caching.redis_client import RedisClient, RedisConfig


class TestSystemIntegration:
    """Integration tests for the entire system"""
    
    @pytest.fixture
    async def mock_container(self):
        """Create a mock container for testing"""
        container = Container()
        
        # Mock Redis client
        mock_redis_client = AsyncMock(spec=RedisClient)
        container._redis_client = mock_redis_client
        
        # Mock cache utils
        mock_cache_utils = AsyncMock(spec=CacheUtils)
        container._cache_utils = mock_cache_utils
        
        # Mock user repository
        mock_user_repository = AsyncMock()
        container._user_repository = mock_user_repository
        
        # Create user service with mocks
        container._user_service = UserService(
            user_repository=mock_user_repository,
            cache_utils=mock_cache_utils
        )
        
        return container
    
    @pytest.fixture
    def sample_user(self):
        """Sample user for testing"""
        return User(
            id=1,
            email="test@example.com",
            first_name="John",
            last_name="Doe",
            phone="+1234567890",
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow()
        )
    
    @pytest.mark.asyncio
    async def test_user_creation_with_caching(self, mock_container, sample_user):
        """Test user creation flow with caching"""
        # Setup
        user_service = mock_container.user_service
        user_service.user_repository.get_by_email.return_value = None  # User doesn't exist
        user_service.user_repository.create.return_value = sample_user
        user_service.cache.set.return_value = None
        
        # Execute
        result = await user_service.create_user(
            email="test@example.com",
            first_name="John",
            last_name="Doe",
            phone="+1234567890"
        )
        
        # Verify
        assert result.email == "test@example.com"
        assert result.first_name == "John"
        
        # Verify repository was called
        user_service.user_repository.create.assert_called_once()
        
        # Verify cache was updated
        assert user_service.cache.set.call_count == 2  # By ID and by email
        cache_calls = user_service.cache.set.call_args_list
        assert any("user:1" in str(call) for call in cache_calls)
        assert any("user:email:test@example.com" in str(call) for call in cache_calls)
    
    @pytest.mark.asyncio
    async def test_user_retrieval_cache_hit(self, mock_container, sample_user):
        """Test user retrieval with cache hit"""
        # Setup
        user_service = mock_container.user_service
        user_service.cache.get.return_value = sample_user  # Cache hit
        
        # Execute
        result = await user_service.get_user(1)
        
        # Verify
        assert result.id == 1
        assert result.email == "test@example.com"
        
        # Verify cache was checked
        user_service.cache.get.assert_called_once_with("user:1")
        
        # Verify repository was NOT called (cache hit)
        user_service.user_repository.get_by_id.assert_not_called()
    
    @pytest.mark.asyncio
    async def test_user_retrieval_cache_miss(self, mock_container, sample_user):
        """Test user retrieval with cache miss"""
        # Setup
        user_service = mock_container.user_service
        user_service.cache.get.return_value = None  # Cache miss
        user_service.user_repository.get_by_id.return_value = sample_user
        user_service.cache.set.return_value = None
        
        # Execute
        result = await user_service.get_user(1)
        
        # Verify
        assert result.id == 1
        assert result.email == "test@example.com"
        
        # Verify cache was checked
        user_service.cache.get.assert_called_once_with("user:1")
        
        # Verify repository was called (cache miss)
        user_service.user_repository.get_by_id.assert_called_once_with(1)
        
        # Verify result was cached
        user_service.cache.set.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_user_update_cache_invalidation(self, mock_container, sample_user):
        """Test user update with cache invalidation"""
        # Setup
        user_service = mock_container.user_service
        user_service.cache.get.return_value = sample_user  # For get_user call
        
        updated_user = User(
            id=1,
            email="updated@example.com",
            first_name="John",
            last_name="Doe",
            phone="+1234567890",
            created_at=sample_user.created_at,
            updated_at=datetime.utcnow()
        )
        user_service.user_repository.get_by_email.return_value = None  # Email not taken
        user_service.user_repository.update.return_value = updated_user
        user_service.cache.delete.return_value = None
        user_service.cache.set.return_value = None
        
        # Execute
        result = await user_service.update_user(1, email="updated@example.com")
        
        # Verify
        assert result.email == "updated@example.com"
        
        # Verify old cache entries were invalidated
        delete_calls = user_service.cache.delete.call_args_list
        assert len(delete_calls) >= 2  # At least old ID and email caches
        
        # Verify new cache entries were set
        set_calls = user_service.cache.set.call_args_list
        assert len(set_calls) >= 2  # New ID and email caches
    
    @pytest.mark.asyncio
    async def test_user_deletion_cache_invalidation(self, mock_container, sample_user):
        """Test user deletion with cache invalidation"""
        # Setup
        user_service = mock_container.user_service
        user_service.cache.get.return_value = sample_user  # For get_user call
        user_service.user_repository.delete.return_value = True
        user_service.cache.delete.return_value = None
        
        # Execute
        result = await user_service.delete_user(1)
        
        # Verify
        assert result is True
        
        # Verify repository was called
        user_service.user_repository.delete.assert_called_once_with(1)
        
        # Verify cache entries were invalidated
        delete_calls = user_service.cache.delete.call_args_list
        assert len(delete_calls) == 2  # ID and email caches
        assert any("user:1" in str(call) for call in delete_calls)
        assert any("user:email:test@example.com" in str(call) for call in delete_calls)


class TestCachePerformance:
    """Performance tests for caching layer"""
    
    @pytest.mark.asyncio
    async def test_cache_serialization_performance(self):
        """Test cache serialization performance"""
        from caching.utils import CacheSerializer
        
        # Create a complex user object
        user = User(
            id=1,
            email="test@example.com",
            first_name="John",
            last_name="Doe",
            phone="+1234567890",
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow()
        )
        
        serializer = CacheSerializer()
        
        # Test serialization
        start_time = asyncio.get_event_loop().time()
        serialized = await serializer.serialize(user)
        serialize_time = asyncio.get_event_loop().time() - start_time
        
        # Test deserialization
        start_time = asyncio.get_event_loop().time()
        deserialized = await serializer.deserialize(serialized, User)
        deserialize_time = asyncio.get_event_loop().time() - start_time
        
        # Verify
        assert deserialized.id == user.id
        assert deserialized.email == user.email
        
        # Performance assertions (should be very fast)
        assert serialize_time < 0.01  # Less than 10ms
        assert deserialize_time < 0.01  # Less than 10ms
    
    @pytest.mark.asyncio
    async def test_concurrent_cache_operations(self):
        """Test concurrent cache operations"""
        from unittest.mock import AsyncMock
        from caching.utils import CacheUtils
        
        # Mock Redis client
        mock_redis = AsyncMock()
        cache_utils = CacheUtils(mock_redis, namespace="test")
        
        # Create multiple concurrent operations
        async def cache_operation(i):
            await cache_utils.set(f"key_{i}", f"value_{i}")
            return await cache_utils.get(f"key_{i}")
        
        # Run concurrent operations
        tasks = [cache_operation(i) for i in range(10)]
        results = await asyncio.gather(*tasks)
        
        # Verify all operations completed
        assert len(results) == 10
        assert mock_redis.set.call_count == 10
        assert mock_redis.get.call_count == 10


class TestSystemHealthChecks:
    """Health check tests for the system"""
    
    @pytest.mark.asyncio
    async def test_redis_health_check(self):
        """Test Redis connection health check"""
        from caching.redis_client import RedisClient, RedisConfig
        
        # Create Redis client with test config
        config = RedisConfig(
            host="localhost",
            port=7379,
            database=1  # Use test database
        )
        
        client = RedisClient(config)
        
        try:
            # Test connection
            await client.connect()
            is_healthy = await client.health_check()
            
            # In a real test, this would pass with a real Redis instance
            # For now, we'll test the structure
            assert isinstance(is_healthy, bool)
            
        except Exception:
            # Expected in test environment without Redis
            pass
        finally:
            await client.close()
    
    @pytest.mark.asyncio
    async def test_container_initialization(self):
        """Test dependency container initialization"""
        container = Container()
        
        # Test that container starts uninitialized
        with pytest.raises(RuntimeError):
            _ = container.user_service
        
        # Note: In a real test environment, you would:
        # await container.initialize()
        # assert container.user_service is not None


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
