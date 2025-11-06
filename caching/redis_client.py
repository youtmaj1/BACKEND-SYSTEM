"""
Redis Client Configuration and Connection Management
Provides async Redis connection pool with enterprise-grade configuration
"""

import asyncio
import logging
from typing import Optional, Any
try:
    import aioredis
    from aioredis import Redis
except ImportError:
    # Fallback to fakeredis for testing
    import fakeredis.aioredis as aioredis
    from fakeredis.aioredis import FakeRedis as Redis
from pydantic_settings import BaseSettings
from pydantic import Field
import json

logger = logging.getLogger(__name__)


class RedisConfig(BaseSettings):
    """Redis configuration settings"""
    
    # Connection settings
    REDIS_HOST: str = Field(default="localhost", description="Redis host")
    REDIS_PORT: int = Field(default=7379, description="Redis port")
    REDIS_PASSWORD: Optional[str] = Field(default=None, description="Redis password")
    REDIS_DB: int = Field(default=0, description="Redis database number")
    
    # Connection pool settings
    REDIS_MAX_CONNECTIONS: int = Field(default=20, description="Maximum connections in pool")
    REDIS_RETRY_ON_TIMEOUT: bool = Field(default=True, description="Retry on timeout")
    REDIS_HEALTH_CHECK_INTERVAL: int = Field(default=30, description="Health check interval in seconds")
    
    # Timeout settings
    REDIS_CONNECT_TIMEOUT: int = Field(default=5, description="Connection timeout in seconds")
    REDIS_SOCKET_TIMEOUT: int = Field(default=5, description="Socket timeout in seconds")
    
    # Default TTL settings
    REDIS_DEFAULT_TTL: int = Field(default=3600, description="Default TTL in seconds (1 hour)")
    REDIS_USER_TTL: int = Field(default=1800, description="User cache TTL in seconds (30 minutes)")
    REDIS_PRODUCT_TTL: int = Field(default=7200, description="Product cache TTL in seconds (2 hours)")
    REDIS_ORDER_TTL: int = Field(default=900, description="Order cache TTL in seconds (15 minutes)")
    
    # Environment-specific settings
    REDIS_ENABLE_CACHE: bool = Field(default=True, description="Enable/disable caching")
    REDIS_KEY_PREFIX: str = Field(default="backend_system", description="Key prefix for all cache keys")
    
    class Config:
        env_file = ".env"
        case_sensitive = True


class RedisClient:
    """
    Async Redis client with connection pooling and enterprise features
    """
    
    def __init__(self, config: Optional[RedisConfig] = None):
        self.config = config or RedisConfig()
        self._redis: Optional[Redis] = None
        self._connection_pool = None
        self._is_connected = False
        
    async def connect(self) -> None:
        """Establish Redis connection with pool"""
        try:
            if not self.config.REDIS_ENABLE_CACHE:
                logger.info("Redis caching is disabled")
                return
                
            # Create connection pool
            self._connection_pool = aioredis.ConnectionPool.from_url(
                f"redis://{self.config.REDIS_HOST}:{self.config.REDIS_PORT}",
                password=self.config.REDIS_PASSWORD,
                db=self.config.REDIS_DB,
                max_connections=self.config.REDIS_MAX_CONNECTIONS,
                retry_on_timeout=self.config.REDIS_RETRY_ON_TIMEOUT,
                health_check_interval=self.config.REDIS_HEALTH_CHECK_INTERVAL,
                socket_connect_timeout=self.config.REDIS_CONNECT_TIMEOUT,
                socket_timeout=self.config.REDIS_SOCKET_TIMEOUT,
                encoding="utf-8",
                decode_responses=True
            )
            
            # Create Redis client
            self._redis = aioredis.Redis(connection_pool=self._connection_pool)
            
            # Test connection
            await self._redis.ping()
            self._is_connected = True
            
            logger.info(
                f"Redis connected successfully to {self.config.REDIS_HOST}:{self.config.REDIS_PORT}"
            )
            
        except Exception as e:
            logger.error(f"Failed to connect to Redis: {e}")
            self._is_connected = False
            raise
    
    async def disconnect(self) -> None:
        """Close Redis connection and cleanup"""
        try:
            if self._redis:
                await self._redis.close()
                
            if self._connection_pool:
                await self._connection_pool.disconnect()
                
            self._is_connected = False
            logger.info("Redis connection closed")
            
        except Exception as e:
            logger.error(f"Error closing Redis connection: {e}")
    
    async def health_check(self) -> bool:
        """Check Redis connection health"""
        try:
            if not self._redis or not self.config.REDIS_ENABLE_CACHE:
                return False
                
            await self._redis.ping()
            return True
            
        except Exception as e:
            logger.error(f"Redis health check failed: {e}")
            self._is_connected = False
            return False
    
    def is_connected(self) -> bool:
        """Check if Redis is connected"""
        return self._is_connected and self.config.REDIS_ENABLE_CACHE
    
    def get_redis(self) -> Optional[Redis]:
        """Get Redis client instance"""
        if not self.is_connected():
            return None
        return self._redis
    
    def build_key(self, key: str, namespace: Optional[str] = None) -> str:
        """Build prefixed cache key"""
        parts = [self.config.REDIS_KEY_PREFIX]
        
        if namespace:
            parts.append(namespace)
            
        parts.append(key)
        
        return ":".join(parts)
    
    def get_ttl_for_namespace(self, namespace: str) -> int:
        """Get TTL based on namespace"""
        ttl_map = {
            "user": self.config.REDIS_USER_TTL,
            "users": self.config.REDIS_USER_TTL,
            "product": self.config.REDIS_PRODUCT_TTL,
            "products": self.config.REDIS_PRODUCT_TTL,
            "order": self.config.REDIS_ORDER_TTL,
            "orders": self.config.REDIS_ORDER_TTL,
        }
        
        return ttl_map.get(namespace.lower(), self.config.REDIS_DEFAULT_TTL)


# Global Redis client instance
_redis_client: Optional[RedisClient] = None


async def get_redis_client() -> RedisClient:
    """Get or create Redis client instance"""
    global _redis_client
    
    if _redis_client is None:
        _redis_client = RedisClient()
        await _redis_client.connect()
    
    return _redis_client


async def close_redis_client() -> None:
    """Close global Redis client"""
    global _redis_client
    
    if _redis_client:
        await _redis_client.disconnect()
        _redis_client = None


# For testing purposes
async def get_test_redis_client(fake_redis=None) -> RedisClient:
    """Get Redis client for testing with fakeredis"""
    client = RedisClient()
    
    if fake_redis:
        client._redis = fake_redis
        client._is_connected = True
    else:
        await client.connect()
    
    return client
