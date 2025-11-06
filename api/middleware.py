"""
Middleware for logging and error handling
"""
import logging
import time
import traceback
from datetime import datetime
from typing import Dict, Any
from fastapi import Request, Response, HTTPException
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.types import ASGIApp

from .schemas import ErrorResponse

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class LoggingMiddleware(BaseHTTPMiddleware):
    """Middleware to log all incoming requests and outgoing responses"""
    
    def __init__(self, app: ASGIApp):
        super().__init__(app)
    
    async def dispatch(self, request: Request, call_next) -> Response:
        # Log request
        start_time = time.time()
        
        # Get request body for logging (if present)
        body = b""
        if request.method in ["POST", "PUT", "PATCH"]:
            try:
                body = await request.body()
                # Reset request stream for the actual handler
                request._body = body
            except Exception:
                pass
        
        logger.info(
            f"Request: {request.method} {request.url.path} "
            f"- Client: {request.client.host if request.client else 'unknown'} "
            f"- User-Agent: {request.headers.get('user-agent', 'unknown')}"
        )
        
        if body and len(body) < 1000:  # Only log small request bodies
            logger.debug(f"Request body: {body.decode('utf-8', errors='ignore')}")
        
        # Process request
        try:
            response = await call_next(request)
            
            # Calculate processing time
            process_time = time.time() - start_time
            
            # Log response
            logger.info(
                f"Response: {request.method} {request.url.path} "
                f"- Status: {response.status_code} "
                f"- Time: {process_time:.3f}s"
            )
            
            # Add processing time header
            response.headers["X-Process-Time"] = str(process_time)
            
            return response
            
        except Exception as e:
            process_time = time.time() - start_time
            logger.error(
                f"Error processing request: {request.method} {request.url.path} "
                f"- Error: {str(e)} "
                f"- Time: {process_time:.3f}s"
            )
            raise


def create_error_handler():
    """Create centralized error handling functions"""
    
    async def validation_exception_handler(request: Request, exc: HTTPException) -> JSONResponse:
        """Handle validation errors (422)"""
        logger.warning(f"Validation error on {request.url.path}: {exc.detail}")
        
        error_response = ErrorResponse(
            error="Validation Error",
            detail=str(exc.detail) if exc.detail else "Invalid input data"
        )
        
        return JSONResponse(
            status_code=422,
            content=error_response.model_dump()
        )
    
    async def http_exception_handler(request: Request, exc: HTTPException) -> JSONResponse:
        """Handle HTTP exceptions"""
        logger.warning(f"HTTP error on {request.url.path}: {exc.status_code} - {exc.detail}")
        
        error_response = ErrorResponse(
            error=f"HTTP {exc.status_code}",
            detail=str(exc.detail) if exc.detail else "An error occurred"
        )
        
        return JSONResponse(
            status_code=exc.status_code,
            content=error_response.model_dump()
        )
    
    async def general_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        """Handle general exceptions (500)"""
        logger.error(
            f"Internal server error on {request.url.path}: {str(exc)}\n"
            f"Traceback: {traceback.format_exc()}"
        )
        
        error_response = ErrorResponse(
            error="Internal Server Error",
            detail="An unexpected error occurred. Please try again later."
        )
        
        return JSONResponse(
            status_code=500,
            content=error_response.model_dump()
        )
    
    return {
        "validation_exception_handler": validation_exception_handler,
        "http_exception_handler": http_exception_handler,
        "general_exception_handler": general_exception_handler
    }


# Custom exceptions for business logic
class BusinessLogicError(Exception):
    """Base exception for business logic errors"""
    def __init__(self, message: str, status_code: int = 400):
        self.message = message
        self.status_code = status_code
        super().__init__(self.message)


class ResourceNotFoundError(BusinessLogicError):
    """Exception for when a resource is not found"""
    def __init__(self, resource_type: str, resource_id: Any):
        message = f"{resource_type} with ID {resource_id} not found"
        super().__init__(message, status_code=404)


class ResourceAlreadyExistsError(BusinessLogicError):
    """Exception for when a resource already exists"""
    def __init__(self, resource_type: str, identifier: str):
        message = f"{resource_type} with {identifier} already exists"
        super().__init__(message, status_code=409)


class InsufficientStockError(BusinessLogicError):
    """Exception for insufficient stock"""
    def __init__(self, product_name: str, available: int, requested: int):
        message = f"Insufficient stock for {product_name}. Available: {available}, Requested: {requested}"
        super().__init__(message, status_code=400)


async def business_logic_exception_handler(request: Request, exc: BusinessLogicError) -> JSONResponse:
    """Handle business logic exceptions"""
    logger.warning(f"Business logic error on {request.url.path}: {exc.message}")
    
    error_response = ErrorResponse(
        error="Business Logic Error",
        detail=exc.message
    )
    
    return JSONResponse(
        status_code=exc.status_code,
        content=error_response.model_dump()
    )
