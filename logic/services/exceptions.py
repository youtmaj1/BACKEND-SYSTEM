"""
Domain-specific exceptions for the Business Logic Layer
"""
from typing import Optional


class BusinessLogicException(Exception):
    """Base exception for business logic errors"""
    
    def __init__(self, message: str, error_code: Optional[str] = None):
        self.message = message
        self.error_code = error_code
        super().__init__(self.message)
    
    def __str__(self):
        return self.message


# User-related exceptions
class UserAlreadyExistsError(BusinessLogicException):
    """Raised when attempting to create a user that already exists"""
    
    def __init__(self, email: str):
        message = f"User with email '{email}' already exists"
        super().__init__(message, "USER_ALREADY_EXISTS")
        self.email = email


class UserNotFoundError(BusinessLogicException):
    """Raised when a user cannot be found"""
    
    def __init__(self, user_id: int):
        message = f"User with ID {user_id} not found"
        super().__init__(message, "USER_NOT_FOUND")
        self.user_id = user_id


class InvalidUserDataError(BusinessLogicException):
    """Raised when user data is invalid"""
    
    def __init__(self, field: str, reason: str):
        message = f"Invalid user data for field '{field}': {reason}"
        super().__init__(message, "INVALID_USER_DATA")
        self.field = field
        self.reason = reason


# Product-related exceptions
class ProductNotFoundError(BusinessLogicException):
    """Raised when a product cannot be found"""
    
    def __init__(self, product_id: int):
        message = f"Product with ID {product_id} not found"
        super().__init__(message, "PRODUCT_NOT_FOUND")
        self.product_id = product_id


class ProductOutOfStockError(BusinessLogicException):
    """Raised when a product is out of stock or insufficient stock"""
    
    def __init__(self, product_id: int, product_name: str, available: int, requested: int):
        message = f"Insufficient stock for product '{product_name}' (ID: {product_id}). Available: {available}, Requested: {requested}"
        super().__init__(message, "PRODUCT_OUT_OF_STOCK")
        self.product_id = product_id
        self.product_name = product_name
        self.available = available
        self.requested = requested


class InvalidProductDataError(BusinessLogicException):
    """Raised when product data is invalid"""
    
    def __init__(self, field: str, reason: str):
        message = f"Invalid product data for field '{field}': {reason}"
        super().__init__(message, "INVALID_PRODUCT_DATA")
        self.field = field
        self.reason = reason


class ProductAlreadyExistsError(BusinessLogicException):
    """Raised when attempting to create a product that already exists"""
    
    def __init__(self, name: str):
        message = f"Product with name '{name}' already exists"
        super().__init__(message, "PRODUCT_ALREADY_EXISTS")
        self.name = name


# Order-related exceptions
class OrderNotFoundError(BusinessLogicException):
    """Raised when an order cannot be found"""
    
    def __init__(self, order_id: int):
        message = f"Order with ID {order_id} not found"
        super().__init__(message, "ORDER_NOT_FOUND")
        self.order_id = order_id


class InvalidOrderDataError(BusinessLogicException):
    """Raised when order data is invalid"""
    
    def __init__(self, reason: str):
        message = f"Invalid order data: {reason}"
        super().__init__(message, "INVALID_ORDER_DATA")
        self.reason = reason


class EmptyOrderError(BusinessLogicException):
    """Raised when attempting to create an order without items"""
    
    def __init__(self):
        message = "Cannot create an order without items"
        super().__init__(message, "EMPTY_ORDER")


class InvalidOrderStatusError(BusinessLogicException):
    """Raised when attempting an invalid status transition"""
    
    def __init__(self, current_status: str, new_status: str):
        message = f"Cannot change order status from '{current_status}' to '{new_status}'"
        super().__init__(message, "INVALID_STATUS_TRANSITION")
        self.current_status = current_status
        self.new_status = new_status


class OrderAlreadyProcessedError(BusinessLogicException):
    """Raised when attempting to modify a processed order"""
    
    def __init__(self, order_id: int, status: str):
        message = f"Order {order_id} with status '{status}' cannot be modified"
        super().__init__(message, "ORDER_ALREADY_PROCESSED")
        self.order_id = order_id
        self.status = status


# Repository-related exceptions
class RepositoryError(BusinessLogicException):
    """Raised when there's an error in the repository layer"""
    
    def __init__(self, operation: str, entity: str, reason: str):
        message = f"Repository error during {operation} on {entity}: {reason}"
        super().__init__(message, "REPOSITORY_ERROR")
        self.operation = operation
        self.entity = entity
        self.reason = reason


class DatabaseConnectionError(BusinessLogicException):
    """Raised when there's a database connection error"""
    
    def __init__(self, reason: str):
        message = f"Database connection error: {reason}"
        super().__init__(message, "DATABASE_CONNECTION_ERROR")
        self.reason = reason


# Validation exceptions
class ValidationError(BusinessLogicException):
    """Raised when business rule validation fails"""
    
    def __init__(self, rule: str, details: str):
        message = f"Business rule violation - {rule}: {details}"
        super().__init__(message, "VALIDATION_ERROR")
        self.rule = rule
        self.details = details


class ConcurrencyError(BusinessLogicException):
    """Raised when there's a concurrency conflict"""
    
    def __init__(self, entity: str, entity_id: int):
        message = f"Concurrency conflict detected for {entity} with ID {entity_id}"
        super().__init__(message, "CONCURRENCY_ERROR")
        self.entity = entity
        self.entity_id = entity_id
