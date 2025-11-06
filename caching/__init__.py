"""
Caching Module
Provides Redis-based caching layer for the enterprise backend system
"""

from .redis_client import (
    RedisClient,
    RedisConfig,
    get_redis_client,
    close_redis_client,
    get_test_redis_client
)

from .utils import (
    CacheUtils,
    CacheError,
    CacheSerializer,
    get_cache_utils,
    set_cache,
    get_cache,
    invalidate_cache,
    invalidate_pattern,
    # Prometheus metrics
    cache_hits,
    cache_misses,
    cache_errors,
    cache_operation_duration,
    cache_memory_usage
)

__all__ = [
    # Redis client
    "RedisClient",
    "RedisConfig", 
    "get_redis_client",
    "close_redis_client",
    "get_test_redis_client",
    
    # Cache utilities
    "CacheUtils",
    "CacheError",
    "CacheSerializer",
    "get_cache_utils",
    
    # Convenience functions
    "set_cache",
    "get_cache", 
    "invalidate_cache",
    "invalidate_pattern",
    
    # Metrics
    "cache_hits",
    "cache_misses", 
    "cache_errors",
    "cache_operation_duration",
    "cache_memory_usage"
]
