"""
Order Service - Business logic for order management
"""
from typing import List, Optional, Dict, Any
from datetime import datetime

from .repositories import IOrderRepository, IUserRepository, IProductRepository, Order, OrderItem
from .exceptions import (
    OrderNotFoundError,
    InvalidOrderDataError,
    EmptyOrderError,
    InvalidOrderStatusError,
    OrderAlreadyProcessedError,
    UserNotFoundError,
    ProductNotFoundError,
    ProductOutOfStockError,
    ValidationError
)


class OrderService:
    """Service class for order business logic"""
    
    # Valid order status transitions
    VALID_STATUS_TRANSITIONS = {
        "pending": ["confirmed", "cancelled"],
        "confirmed": ["shipped", "cancelled"],
        "shipped": ["delivered"],
        "delivered": [],
        "cancelled": []
    }
    
    def __init__(self, order_repository: IOrderRepository, 
                 user_repository: IUserRepository,
                 product_repository: IProductRepository):
        self.order_repository = order_repository
        self.user_repository = user_repository
        self.product_repository = product_repository
    
    async def create_order(self, user_id: int, items: List[Dict[str, Any]], 
                          notes: Optional[str] = None) -> Order:
        """
        Create a new order with business rule validation
        
        Args:
            user_id: ID of the user placing the order
            items: List of order items with product_id and quantity
            notes: Optional order notes
            
        Returns:
            Created order
            
        Raises:
            UserNotFoundError: If user doesn't exist
            ProductNotFoundError: If any product doesn't exist
            ProductOutOfStockError: If insufficient stock for any product
            EmptyOrderError: If no items provided
            InvalidOrderDataError: If order data is invalid
            ValidationError: If business rules are violated
        """
        # Validate input data
        self._validate_order_data(user_id, items, notes)
        
        # Verify user exists
        user = await self.user_repository.get_by_id(user_id)
        if not user:
            raise UserNotFoundError(user_id)
        
        # Process and validate order items
        order_items = await self._process_order_items(items)
        
        # Check stock availability for all items
        await self._check_stock_availability(order_items)
        
        # Reserve stock for all items
        await self._reserve_order_stock(order_items)
        
        try:
            # Create order entity
            order = Order(
                user_id=user_id,
                status="pending",
                items=order_items,
                notes=notes.strip() if notes else None
            )
            
            # Calculate total amount
            order.total_amount = sum(item.total_price for item in order_items)
            
            # Save to repository
            created_order = await self.order_repository.create(order)
            
            return created_order
            
        except Exception:
            # If order creation fails, release reserved stock
            await self._release_order_stock(order_items)
            raise
    
    async def get_order(self, order_id: int) -> Order:
        """
        Get order by ID
        
        Args:
            order_id: Order ID
            
        Returns:
            Order entity
            
        Raises:
            OrderNotFoundError: If order doesn't exist
        """
        if order_id <= 0:
            raise InvalidOrderDataError("order_id must be positive")
        
        order = await self.order_repository.get_by_id(order_id)
        if not order:
            raise OrderNotFoundError(order_id)
        
        return order
    
    async def update_order_status(self, order_id: int, new_status: str) -> Order:
        """
        Update order status with business rule validation
        
        Args:
            order_id: Order ID
            new_status: New status
            
        Returns:
            Updated order
            
        Raises:
            OrderNotFoundError: If order doesn't exist
            InvalidOrderStatusError: If status transition is invalid
            OrderAlreadyProcessedError: If order cannot be modified
        """
        # Get existing order
        order = await self.get_order(order_id)
        
        # Validate status transition
        self._validate_status_transition(order.status, new_status)
        
        # Handle status-specific logic
        if new_status == "cancelled":
            await self._handle_order_cancellation(order)
        elif new_status == "confirmed":
            await self._handle_order_confirmation(order)
        elif new_status == "shipped":
            await self._handle_order_shipment(order)
        elif new_status == "delivered":
            await self._handle_order_delivery(order)
        
        # Update order
        return await self.order_repository.update_status(order_id, new_status)
    
    async def cancel_order(self, order_id: int) -> Order:
        """
        Cancel an order
        
        Args:
            order_id: Order ID
            
        Returns:
            Cancelled order
            
        Raises:
            OrderNotFoundError: If order doesn't exist
            OrderAlreadyProcessedError: If order cannot be cancelled
        """
        order = await self.get_order(order_id)
        
        # Check if order can be cancelled
        if order.status in ["shipped", "delivered"]:
            raise OrderAlreadyProcessedError(order_id, order.status)
        
        return await self.update_order_status(order_id, "cancelled")
    
    async def get_user_orders(self, user_id: int, limit: int = 100, 
                            offset: int = 0) -> List[Order]:
        """
        Get all orders for a specific user
        
        Args:
            user_id: User ID
            limit: Maximum number of orders to return
            offset: Number of orders to skip
            
        Returns:
            List of user orders
            
        Raises:
            UserNotFoundError: If user doesn't exist
            InvalidOrderDataError: If pagination parameters are invalid
        """
        # Verify user exists
        user = await self.user_repository.get_by_id(user_id)
        if not user:
            raise UserNotFoundError(user_id)
        
        if limit <= 0 or limit > 1000:
            raise InvalidOrderDataError("limit must be between 1 and 1000")
        
        if offset < 0:
            raise InvalidOrderDataError("offset must be non-negative")
        
        return await self.order_repository.list_by_user(user_id, limit=limit, offset=offset)
    
    async def list_orders(self, limit: int = 100, offset: int = 0, 
                         status: Optional[str] = None) -> List[Order]:
        """
        List all orders with pagination and optional status filter
        
        Args:
            limit: Maximum number of orders to return
            offset: Number of orders to skip
            status: Optional status filter
            
        Returns:
            List of orders
            
        Raises:
            InvalidOrderDataError: If pagination parameters are invalid
        """
        if limit <= 0 or limit > 1000:
            raise InvalidOrderDataError("limit must be between 1 and 1000")
        
        if offset < 0:
            raise InvalidOrderDataError("offset must be non-negative")
        
        if status and status not in self.VALID_STATUS_TRANSITIONS.keys():
            raise InvalidOrderDataError(f"invalid status: {status}")
        
        return await self.order_repository.list_all(limit=limit, offset=offset, status=status)
    
    async def calculate_order_total(self, items: List[Dict[str, Any]]) -> float:
        """
        Calculate total amount for order items
        
        Args:
            items: List of order items with product_id and quantity
            
        Returns:
            Total order amount
            
        Raises:
            ProductNotFoundError: If any product doesn't exist
            InvalidOrderDataError: If item data is invalid
        """
        total = 0.0
        
        for item in items:
            if "product_id" not in item or "quantity" not in item:
                raise InvalidOrderDataError("each item must have product_id and quantity")
            
            product = await self.product_repository.get_by_id(item["product_id"])
            if not product:
                raise ProductNotFoundError(item["product_id"])
            
            if item["quantity"] <= 0:
                raise InvalidOrderDataError("quantity must be positive")
            
            total += product.price * item["quantity"]
        
        return round(total, 2)
    
    async def _process_order_items(self, items: List[Dict[str, Any]]) -> List[OrderItem]:
        """Process and validate order items"""
        order_items = []
        
        for item in items:
            product = await self.product_repository.get_by_id(item["product_id"])
            if not product:
                raise ProductNotFoundError(item["product_id"])
            
            order_item = OrderItem(
                order_id=0,  # Will be set when order is created
                product_id=product.id,
                product_name=product.name,
                quantity=item["quantity"],
                unit_price=product.price
            )
            
            order_items.append(order_item)
        
        return order_items
    
    async def _check_stock_availability(self, order_items: List[OrderItem]) -> None:
        """Check if all products have sufficient stock"""
        for item in order_items:
            current_stock = await self.product_repository.get_stock(item.product_id)
            if current_stock < item.quantity:
                raise ProductOutOfStockError(
                    item.product_id,
                    item.product_name,
                    current_stock,
                    item.quantity
                )
    
    async def _reserve_order_stock(self, order_items: List[OrderItem]) -> None:
        """Reserve stock for all order items"""
        for item in order_items:
            await self.product_repository.update_stock(item.product_id, -item.quantity)
    
    async def _release_order_stock(self, order_items: List[OrderItem]) -> None:
        """Release reserved stock for all order items"""
        for item in order_items:
            try:
                await self.product_repository.update_stock(item.product_id, item.quantity)
            except Exception:
                # Log error but continue releasing other items
                pass
    
    async def _handle_order_cancellation(self, order: Order) -> None:
        """Handle order cancellation logic"""
        # Release reserved stock
        await self._release_order_stock(order.items)
    
    async def _handle_order_confirmation(self, order: Order) -> None:
        """Handle order confirmation logic"""
        # Business rule: Confirmed orders cannot be modified
        # Stock is already reserved, no additional action needed
        pass
    
    async def _handle_order_shipment(self, order: Order) -> None:
        """Handle order shipment logic"""
        # Business rule: Add shipping timestamp, notify customer, etc.
        pass
    
    async def _handle_order_delivery(self, order: Order) -> None:
        """Handle order delivery logic"""
        # Business rule: Add delivery timestamp, finalize payment, etc.
        pass
    
    def _validate_order_data(self, user_id: int, items: List[Dict[str, Any]], 
                           notes: Optional[str] = None) -> None:
        """Validate order data according to business rules"""
        
        # User ID validation
        if user_id <= 0:
            raise InvalidOrderDataError("user_id must be positive")
        
        # Items validation
        if not items:
            raise EmptyOrderError()
        
        if len(items) > 50:  # Business rule: max 50 items per order
            raise ValidationError("order_size", "maximum 50 items allowed per order")
        
        # Validate each item
        product_ids = set()
        for item in items:
            if not isinstance(item, dict):
                raise InvalidOrderDataError("each item must be a dictionary")
            
            if "product_id" not in item:
                raise InvalidOrderDataError("each item must have product_id")
            
            if "quantity" not in item:
                raise InvalidOrderDataError("each item must have quantity")
            
            if not isinstance(item["product_id"], int) or item["product_id"] <= 0:
                raise InvalidOrderDataError("product_id must be a positive integer")
            
            if not isinstance(item["quantity"], int) or item["quantity"] <= 0:
                raise InvalidOrderDataError("quantity must be a positive integer")
            
            if item["quantity"] > 100:  # Business rule: max 100 of any single item
                raise ValidationError("item_quantity", "maximum 100 quantity allowed per item")
            
            # Check for duplicate products in the same order
            if item["product_id"] in product_ids:
                raise ValidationError("duplicate_products", "duplicate products not allowed in the same order")
            
            product_ids.add(item["product_id"])
        
        # Notes validation
        if notes and len(notes.strip()) > 500:
            raise InvalidOrderDataError("notes too long (max 500 characters)")
    
    def _validate_status_transition(self, current_status: str, new_status: str) -> None:
        """Validate if status transition is allowed"""
        if current_status == new_status:
            return  # No change needed
        
        if current_status not in self.VALID_STATUS_TRANSITIONS:
            raise InvalidOrderStatusError(current_status, new_status)
        
        if new_status not in self.VALID_STATUS_TRANSITIONS[current_status]:
            raise InvalidOrderStatusError(current_status, new_status)
