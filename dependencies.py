"""
Dependency Injection Container
"""
from typing import Optional
import asyncio

from config import config
from caching.simple_redis import RedisClient, RedisConfig
from caching.utils import CacheUtils
from database.models import User
from tests.mock_repositories import MockUserRepository
from logic.services.user_service import UserService


class Container:
    """Dependency injection container"""
    
    def __init__(self):
        self._redis_client: Optional[RedisClient] = None
        self._cache_utils: Optional[CacheUtils] = None
        self._user_repository: Optional[MockUserRepository] = None
        self._user_service: Optional[UserService] = None
    
    async def initialize(self):
        """Initialize all dependencies"""
        # Initialize Redis client
        redis_config = RedisConfig()
        self._redis_client = RedisClient(redis_config)
        await self._redis_client.connect()
        
        # Initialize cache utils
        self._cache_utils = CacheUtils(self._redis_client)
        
        # Note: In a real application, you would also initialize the database here
        # For now, we'll create a mock repository for demonstration
        self._user_repository = MockUserRepository()
        
        # Initialize user service with caching
        self._user_service = UserService(
            user_repository=self._user_repository,
            cache_utils=self._cache_utils
        )
    
    async def close(self):
        """Clean up resources"""
        if self._redis_client:
            await self._redis_client.close()
    
    @property
    def redis_client(self) -> RedisClient:
        """Get Redis client"""
        if not self._redis_client:
            raise RuntimeError("Container not initialized")
        return self._redis_client
    
    @property
    def cache_utils(self) -> CacheUtils:
        """Get cache utils"""
        if not self._cache_utils:
            raise RuntimeError("Container not initialized")
        return self._cache_utils
    
    @property
    def user_repository(self) -> MockUserRepository:
        """Get user repository"""
        if not self._user_repository:
            raise RuntimeError("Container not initialized")
        return self._user_repository
    
    @property
    def user_service(self) -> UserService:
        """Get user service"""
        if not self._user_service:
            raise RuntimeError("Container not initialized")
        return self._user_service


# Global container instance
container = Container()


# FastAPI dependency functions
async def get_container() -> Container:
    """Get the dependency container"""
    return container


async def get_user_service() -> UserService:
    """Get user service dependency"""
    return container.user_service


async def get_cache_utils() -> CacheUtils:
    """Get cache utils dependency"""
    return container.cache_utils
