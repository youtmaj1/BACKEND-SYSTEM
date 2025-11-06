"""
Cache Utility Functions
Provides high-level caching operations with metrics and error handling
"""

import json
import logging
from typing import Any, Optional, Union, Dict, List
from datetime import datetime, timedelta
import asyncio
from prometheus_client import Counter, Histogram, Gauge
import traceback

from .redis_client import get_redis_client, RedisClient

logger = logging.getLogger(__name__)

# Prometheus metrics
cache_hits = Counter('cache_hits_total', 'Total cache hits', ['namespace', 'operation'])
cache_misses = Counter('cache_misses_total', 'Total cache misses', ['namespace', 'operation'])
cache_errors = Counter('cache_errors_total', 'Total cache errors', ['namespace', 'operation', 'error_type'])
cache_operation_duration = Histogram('cache_operation_duration_seconds', 'Cache operation duration', ['namespace', 'operation'])
cache_memory_usage = Gauge('cache_memory_usage_bytes', 'Redis memory usage in bytes')


class CacheError(Exception):
    """Custom cache error"""
    pass


class CacheSerializer:
    """Handle serialization/deserialization of cache values"""
    
    @staticmethod
    def serialize(value: Any) -> str:
        """Serialize value to JSON string"""
        try:
            if isinstance(value, (str, int, float, bool)):
                return json.dumps({"value": value, "type": type(value).__name__})
            elif isinstance(value, (dict, list)):
                return json.dumps({"value": value, "type": type(value).__name__})
            elif hasattr(value, '__dict__'):
                # Handle Pydantic models and similar objects
                if hasattr(value, 'model_dump'):
                    # Pydantic v2
                    data = value.model_dump()
                elif hasattr(value, 'dict'):
                    # Pydantic v1
                    data = value.dict()
                else:
                    # Generic object
                    data = value.__dict__
                
                return json.dumps({
                    "value": data,
                    "type": "object",
                    "class": value.__class__.__name__
                })
            else:
                # Fallback to string representation
                return json.dumps({"value": str(value), "type": "string"})
                
        except Exception as e:
            logger.error(f"Failed to serialize cache value: {e}")
            raise CacheError(f"Serialization failed: {e}")
    
    @staticmethod
    def deserialize(data: str) -> Any:
        """Deserialize JSON string to original value"""
        try:
            parsed = json.loads(data)
            
            if not isinstance(parsed, dict) or "value" not in parsed:
                return data  # Return as-is if not our format
            
            value = parsed["value"]
            value_type = parsed.get("type", "str")
            
            # Return the value based on its original type
            if value_type in ("str", "string"):
                return str(value)
            elif value_type == "int":
                return int(value)
            elif value_type == "float":
                return float(value)
            elif value_type == "bool":
                return bool(value)
            elif value_type in ("dict", "list"):
                return value
            elif value_type == "object":
                return value  # Return as dict for objects
            else:
                return value
                
        except Exception as e:
            logger.error(f"Failed to deserialize cache value: {e}")
            # Return the raw data if deserialization fails
            return data


class CacheUtils:
    """High-level cache utility functions"""
    
    def __init__(self, redis_client: Optional[RedisClient] = None):
        self.redis_client = redis_client
        self.serializer = CacheSerializer()
    
    async def _get_client(self) -> Optional[RedisClient]:
        """Get Redis client instance"""
        if self.redis_client:
            return self.redis_client
        return await get_redis_client()
    
    async def set_cache(
        self,
        key: str,
        value: Any,
        ttl: Optional[int] = None,
        namespace: Optional[str] = None
    ) -> bool:
        """
        Set cache value with optional TTL
        
        Args:
            key: Cache key
            value: Value to cache (will be JSON serialized)
            ttl: Time to live in seconds (optional)
            namespace: Cache namespace for key prefixing
            
        Returns:
            True if successful, False otherwise
        """
        start_time = datetime.utcnow()
        operation = "set"
        
        try:
            client = await self._get_client()
            if not client or not client.is_connected():
                cache_errors.labels(namespace=namespace or "unknown", operation=operation, error_type="no_connection").inc()
                return False
            
            redis = client.get_redis()
            if not redis:
                cache_errors.labels(namespace=namespace or "unknown", operation=operation, error_type="no_redis").inc()
                return False
            
            # Build cache key
            cache_key = client.build_key(key, namespace)
            
            # Serialize value
            serialized_value = self.serializer.serialize(value)
            
            # Determine TTL
            if ttl is None:
                ttl = client.get_ttl_for_namespace(namespace or "default")
            
            # Set cache with TTL
            await redis.setex(cache_key, ttl, serialized_value)
            
            # Record metrics
            duration = (datetime.utcnow() - start_time).total_seconds()
            cache_operation_duration.labels(namespace=namespace or "unknown", operation=operation).observe(duration)
            
            logger.debug(f"Cache set: {cache_key} (TTL: {ttl}s)")
            return True
            
        except Exception as e:
            cache_errors.labels(namespace=namespace or "unknown", operation=operation, error_type="exception").inc()
            logger.error(f"Cache set error for key {key}: {e}")
            logger.debug(traceback.format_exc())
            return False
    
    async def get_cache(
        self,
        key: str,
        namespace: Optional[str] = None
    ) -> Optional[Any]:
        """
        Get cache value
        
        Args:
            key: Cache key
            namespace: Cache namespace for key prefixing
            
        Returns:
            Cached value if exists, None otherwise
        """
        start_time = datetime.utcnow()
        operation = "get"
        
        try:
            client = await self._get_client()
            if not client or not client.is_connected():
                cache_misses.labels(namespace=namespace or "unknown", operation=operation).inc()
                return None
            
            redis = client.get_redis()
            if not redis:
                cache_misses.labels(namespace=namespace or "unknown", operation=operation).inc()
                return None
            
            # Build cache key
            cache_key = client.build_key(key, namespace)
            
            # Get from cache
            cached_data = await redis.get(cache_key)
            
            # Record metrics
            duration = (datetime.utcnow() - start_time).total_seconds()
            cache_operation_duration.labels(namespace=namespace or "unknown", operation=operation).observe(duration)
            
            if cached_data is None:
                cache_misses.labels(namespace=namespace or "unknown", operation=operation).inc()
                logger.debug(f"Cache miss: {cache_key}")
                return None
            
            # Deserialize and return
            value = self.serializer.deserialize(cached_data)
            cache_hits.labels(namespace=namespace or "unknown", operation=operation).inc()
            logger.debug(f"Cache hit: {cache_key}")
            return value
            
        except Exception as e:
            cache_errors.labels(namespace=namespace or "unknown", operation=operation, error_type="exception").inc()
            cache_misses.labels(namespace=namespace or "unknown", operation=operation).inc()
            logger.error(f"Cache get error for key {key}: {e}")
            logger.debug(traceback.format_exc())
            return None
    
    async def invalidate_cache(
        self,
        key: str,
        namespace: Optional[str] = None
    ) -> bool:
        """
        Invalidate (delete) cache key
        
        Args:
            key: Cache key to invalidate
            namespace: Cache namespace for key prefixing
            
        Returns:
            True if successful, False otherwise
        """
        start_time = datetime.utcnow()
        operation = "delete"
        
        try:
            client = await self._get_client()
            if not client or not client.is_connected():
                cache_errors.labels(namespace=namespace or "unknown", operation=operation, error_type="no_connection").inc()
                return False
            
            redis = client.get_redis()
            if not redis:
                cache_errors.labels(namespace=namespace or "unknown", operation=operation, error_type="no_redis").inc()
                return False
            
            # Build cache key
            cache_key = client.build_key(key, namespace)
            
            # Delete from cache
            result = await redis.delete(cache_key)
            
            # Record metrics
            duration = (datetime.utcnow() - start_time).total_seconds()
            cache_operation_duration.labels(namespace=namespace or "unknown", operation=operation).observe(duration)
            
            logger.debug(f"Cache invalidated: {cache_key} (existed: {result > 0})")
            return True
            
        except Exception as e:
            cache_errors.labels(namespace=namespace or "unknown", operation=operation, error_type="exception").inc()
            logger.error(f"Cache invalidate error for key {key}: {e}")
            logger.debug(traceback.format_exc())
            return False
    
    async def invalidate_pattern(
        self,
        pattern: str,
        namespace: Optional[str] = None
    ) -> int:
        """
        Invalidate cache keys matching pattern
        
        Args:
            pattern: Key pattern (supports wildcards)
            namespace: Cache namespace for key prefixing
            
        Returns:
            Number of keys deleted
        """
        start_time = datetime.utcnow()
        operation = "delete_pattern"
        
        try:
            client = await self._get_client()
            if not client or not client.is_connected():
                cache_errors.labels(namespace=namespace or "unknown", operation=operation, error_type="no_connection").inc()
                return 0
            
            redis = client.get_redis()
            if not redis:
                cache_errors.labels(namespace=namespace or "unknown", operation=operation, error_type="no_redis").inc()
                return 0
            
            # Build pattern with prefix
            cache_pattern = client.build_key(pattern, namespace)
            
            # Find matching keys
            keys = await redis.keys(cache_pattern)
            
            if not keys:
                logger.debug(f"No keys found for pattern: {cache_pattern}")
                return 0
            
            # Delete all matching keys
            result = await redis.delete(*keys)
            
            # Record metrics
            duration = (datetime.utcnow() - start_time).total_seconds()
            cache_operation_duration.labels(namespace=namespace or "unknown", operation=operation).observe(duration)
            
            logger.debug(f"Cache pattern invalidated: {cache_pattern} ({result} keys deleted)")
            return result
            
        except Exception as e:
            cache_errors.labels(namespace=namespace or "unknown", operation=operation, error_type="exception").inc()
            logger.error(f"Cache pattern invalidate error for pattern {pattern}: {e}")
            logger.debug(traceback.format_exc())
            return 0
    
    async def get_cache_info(self) -> Dict[str, Any]:
        """
        Get cache statistics and information
        
        Returns:
            Dictionary with cache information
        """
        try:
            client = await self._get_client()
            if not client or not client.is_connected():
                return {"status": "disconnected"}
            
            redis = client.get_redis()
            if not redis:
                return {"status": "no_redis"}
            
            # Get Redis info
            info = await redis.info()
            
            return {
                "status": "connected",
                "redis_version": info.get("redis_version"),
                "used_memory": info.get("used_memory"),
                "used_memory_human": info.get("used_memory_human"),
                "connected_clients": info.get("connected_clients"),
                "total_commands_processed": info.get("total_commands_processed"),
                "keyspace": info.get("db0", {}),
            }
            
        except Exception as e:
            logger.error(f"Error getting cache info: {e}")
            return {"status": "error", "error": str(e)}
    
    async def flush_cache(self, namespace: Optional[str] = None) -> bool:
        """
        Flush cache for specific namespace or all cache
        
        Args:
            namespace: Specific namespace to flush (None = flush all)
            
        Returns:
            True if successful
        """
        try:
            client = await self._get_client()
            if not client or not client.is_connected():
                return False
            
            redis = client.get_redis()
            if not redis:
                return False
            
            if namespace:
                # Flush specific namespace
                pattern = client.build_key("*", namespace)
                keys = await redis.keys(pattern)
                
                if keys:
                    await redis.delete(*keys)
                    logger.info(f"Flushed {len(keys)} keys from namespace: {namespace}")
                else:
                    logger.info(f"No keys found in namespace: {namespace}")
            else:
                # Flush all cache
                await redis.flushdb()
                logger.info("Flushed all cache")
            
            return True
            
        except Exception as e:
            logger.error(f"Error flushing cache: {e}")
            return False


# Global cache utils instance
_cache_utils: Optional[CacheUtils] = None


async def get_cache_utils() -> CacheUtils:
    """Get or create cache utils instance"""
    global _cache_utils
    
    if _cache_utils is None:
        _cache_utils = CacheUtils()
    
    return _cache_utils


# Convenience functions for direct use
async def set_cache(key: str, value: Any, ttl: Optional[int] = None, namespace: Optional[str] = None) -> bool:
    """Set cache value (convenience function)"""
    utils = await get_cache_utils()
    return await utils.set_cache(key, value, ttl, namespace)


async def get_cache(key: str, namespace: Optional[str] = None) -> Optional[Any]:
    """Get cache value (convenience function)"""
    utils = await get_cache_utils()
    return await utils.get_cache(key, namespace)


async def invalidate_cache(key: str, namespace: Optional[str] = None) -> bool:
    """Invalidate cache key (convenience function)"""
    utils = await get_cache_utils()
    return await utils.invalidate_cache(key, namespace)


async def invalidate_pattern(pattern: str, namespace: Optional[str] = None) -> int:
    """Invalidate cache pattern (convenience function)"""
    utils = await get_cache_utils()
    return await utils.invalidate_pattern(pattern, namespace)
