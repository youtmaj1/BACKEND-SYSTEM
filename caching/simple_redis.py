"""
Simple Redis Client - Works with or without Redis server
"""
import logging
from typing import Optional, Any, Dict
from pydantic_settings import BaseSettings
from pydantic import Field

logger = logging.getLogger(__name__)


class RedisConfig(BaseSettings):
    """Redis configuration settings"""
    
    # Connection settings
    REDIS_HOST: str = Field(default="localhost", description="Redis host")
    REDIS_PORT: int = Field(default=7379, description="Redis port") 
    REDIS_PASSWORD: Optional[str] = Field(default=None, description="Redis password")
    REDIS_DB: int = Field(default=0, description="Redis database number")
    REDIS_ENABLE_CACHE: bool = Field(default=True, description="Enable/disable caching")
    
    model_config = {"extra": "ignore"}


class SimpleRedisClient:
    """Simple Redis client that falls back to in-memory storage"""
    
    def __init__(self, config: RedisConfig):
        self.config = config
        self._storage: Dict[str, Any] = {}  # In-memory fallback
        self.logger = logging.getLogger(__name__)
        self._connected = False
    
    async def connect(self) -> None:
        """Initialize Redis connection (or fallback to memory)"""
        try:
            # Try to import and use real Redis
            import redis.asyncio as redis
            
            self._client = redis.Redis(
                host=self.config.REDIS_HOST,
                port=self.config.REDIS_PORT,
                password=self.config.REDIS_PASSWORD,
                db=self.config.REDIS_DB,
                decode_responses=True
            )
            
            # Test connection
            await self._client.ping()
            self._connected = True
            self.logger.info(f"Connected to Redis at {self.config.REDIS_HOST}:{self.config.REDIS_PORT}")
            
        except Exception as e:
            # Fall back to in-memory storage
            self._client = None
            self._connected = False
            self.logger.warning(f"Redis unavailable, using in-memory cache: {e}")
    
    async def close(self) -> None:
        """Close Redis connection"""
        if hasattr(self, '_client') and self._client:
            await self._client.close()
        self._connected = False
        self.logger.info("Redis connection closed")
    
    async def health_check(self) -> bool:
        """Check Redis connection health"""
        if not self._connected:
            return False
        
        try:
            if self._client:
                result = await self._client.ping()
                return result is True
            return False
        except Exception:
            return False
    
    async def get(self, key: str) -> Optional[str]:
        """Get value by key"""
        if self._client and self._connected:
            try:
                return await self._client.get(key)
            except Exception as e:
                self.logger.warning(f"Redis get failed, falling back to memory: {e}")
        
        # Fallback to memory
        return self._storage.get(key)
    
    async def set(self, key: str, value: str, ex: Optional[int] = None) -> bool:
        """Set key-value pair"""
        if self._client and self._connected:
            try:
                return await self._client.set(key, value, ex=ex)
            except Exception as e:
                self.logger.warning(f"Redis set failed, falling back to memory: {e}")
        
        # Fallback to memory
        self._storage[key] = value
        return True
    
    async def delete(self, *keys: str) -> int:
        """Delete keys"""
        if self._client and self._connected:
            try:
                return await self._client.delete(*keys)
            except Exception as e:
                self.logger.warning(f"Redis delete failed, falling back to memory: {e}")
        
        # Fallback to memory
        count = 0
        for key in keys:
            if key in self._storage:
                del self._storage[key]
                count += 1
        return count
    
    async def exists(self, *keys: str) -> int:
        """Check if keys exist"""
        if self._client and self._connected:
            try:
                return await self._client.exists(*keys)
            except Exception as e:
                self.logger.warning(f"Redis exists failed, falling back to memory: {e}")
        
        # Fallback to memory
        return sum(1 for key in keys if key in self._storage)


# Alias for compatibility
RedisClient = SimpleRedisClient
