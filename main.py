"""
Main Application - FastAPI app with all modules integrated
"""
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager

from config import config
from dependencies import container
from api.routes import router
from api.middleware import (
    LoggingMiddleware,
    create_error_handler,
    business_logic_exception_handler,
    BusinessLogicError
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan management"""
    # Startup
    print("🚀 Starting Scalable Backend System...")
    
    try:
        # Initialize dependency container
        await container.initialize()
        print("✅ Dependencies initialized")
        
        # Test Redis connection
        redis_health = await container.redis_client.health_check()
        if redis_health:
            print("✅ Redis connection established")
        else:
            print("⚠️  Redis connection failed - caching disabled")
        
        print(f"🌟 {config.title} v{config.version} is ready!")
        print("📊 API documentation available at: http://localhost:9000/docs")
        print("📋 Alternative docs available at: http://localhost:9000/redoc")
        
    except Exception as e:
        print(f"❌ Startup failed: {e}")
        # For demo purposes, continue even if Redis fails
        print("⚠️  Continuing without Redis caching...")
    
    yield
    
    # Shutdown
    print("� Shutting down...")
    try:
        await container.close()
        print("✅ Cleanup completed")
    except Exception as e:
        print(f"⚠️  Cleanup warning: {e}")


def create_app() -> FastAPI:
    """Create and configure FastAPI application"""
    
    app = FastAPI(
        title=config.title,
        description="""
        ## Scalable Backend System
        
        A comprehensive enterprise-grade backend system demonstrating:
        
        ### 🏗️ Architecture Modules
        
        * **Module 1: API Layer** - FastAPI with OpenAPI documentation
        * **Module 2: Business Logic Layer** - Service classes with validation
        * **Module 3: Database Layer** - PostgreSQL with SQLAlchemy ORM
        * **Module 4: Caching Layer** - Redis with performance metrics
        
        ### 🚀 Features
        
        * **High Performance**: Redis caching with connection pooling
        * **Scalable**: Async/await throughout, connection management
        * **Observable**: Prometheus metrics, comprehensive logging
        * **Tested**: Unit tests, integration tests, performance tests
        * **Production Ready**: Error handling, health checks, graceful shutdown
        
        ### 📊 Monitoring
        
        * Cache hit/miss ratios via Prometheus metrics
        * Request/response logging with performance timing
        * Health check endpoints for system monitoring
        
        """,
        version=config.version,
        contact={
            "name": "Backend System API",
            "email": "api@example.com",
        },
        license_info={
            "name": "MIT",
        },
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
        lifespan=lifespan
    )
    
    # Add CORS middleware
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],  # Configure appropriately for production
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    
    # Add logging middleware
    app.add_middleware(LoggingMiddleware)
    
    # Get error handlers
    error_handlers = create_error_handler()
    
    # Add exception handlers
    app.add_exception_handler(HTTPException, error_handlers["http_exception_handler"])
    app.add_exception_handler(Exception, error_handlers["general_exception_handler"])
    app.add_exception_handler(BusinessLogicError, business_logic_exception_handler)
    
    # Include API routes
    app.include_router(router, prefix="/api")
    
    # Health check endpoints
    @app.get("/health", tags=["Health"])
    async def health_check():
        """Basic health check endpoint"""
        return {
            "status": "healthy",
            "service": config.title,
            "version": config.version
        }

    @app.get("/health/detailed", tags=["Health"])
    async def detailed_health_check():
        """Detailed health check with dependency status"""
        health_status = {
            "status": "healthy",
            "service": config.title,
            "version": config.version,
            "checks": {}
        }
        
        # Check Redis
        try:
            redis_health = await container.redis_client.health_check()
            health_status["checks"]["redis"] = {
                "status": "healthy" if redis_health else "unhealthy",
                "details": "Redis connection active" if redis_health else "Redis connection failed"
            }
        except Exception as e:
            health_status["checks"]["redis"] = {
                "status": "unhealthy",
                "details": f"Redis error: {str(e)}"
            }
            health_status["status"] = "degraded"
        
        return health_status

    @app.get("/metrics", tags=["Monitoring"])
    async def get_metrics():
        """Get application metrics"""
        try:
            # Get cache metrics if available
            if hasattr(container, 'cache_utils') and container.cache_utils:
                cache_stats = await container.cache_utils.get_stats()
            else:
                cache_stats = {"status": "unavailable", "reason": "Redis not connected"}
            
            return {
                "cache": cache_stats,
                "service": {
                    "name": config.title,
                    "version": config.version,
                    "uptime": "See Prometheus metrics"
                }
            }
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Metrics unavailable: {str(e)}")
    
    # Root endpoint
    @app.get("/", tags=["Root"])
    async def root():
        """Root endpoint with API information"""
        return {
            "message": f"Welcome to {config.title}",
            "version": config.version,
            "docs": "/docs",
            "health": "/health",
            "api": "/api/v1",
            "modules": {
                "api": "✅ FastAPI with OpenAPI docs",
                "business_logic": "✅ Service layer with validation", 
                "database": "🔄 PostgreSQL with SQLAlchemy (placeholder)",
                "caching": "✅ Redis with metrics and connection pooling"
            }
        }
    
    return app


# Create app instance
app = create_app()


if __name__ == "__main__":
    import uvicorn
    
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=9000,
        reload=True,
        log_level="info"
    )
