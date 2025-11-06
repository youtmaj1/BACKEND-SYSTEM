"""
Order processing job handler
"""

import asyncio
import logging
from typing import Dict, Any, Optional
from datetime import datetime, timezone

from ..consumer import JobHandler
from ..models import Message, JobResult, JobStatus

logger = logging.getLogger(__name__)


class OrderService:
    """Mock order service for demonstration"""
    
    def __init__(self):
        self.processed_orders = []  # For testing
        self.fail_rate = 0.08  # 8% failure rate for testing
    
    async def process_order_created(
        self,
        order_id: str,
        user_id: str,
        amount: float,
        currency: str = "USD",
        items: Optional[list] = None
    ) -> Dict[str, Any]:
        """
        Process a newly created order
        
        Args:
            order_id: Order ID
            user_id: User ID
            amount: Order amount
            currency: Currency code
            items: Order items
            
        Returns:
            Dict: Processing result
        """
        # Simulate processing delay
        await asyncio.sleep(0.2)
        
        # Simulate occasional failures
        import random
        if random.random() < self.fail_rate:
            raise Exception(f"Order processing service unavailable for order {order_id}")
        
        # Process the order
        processing_result = {
            "order_id": order_id,
            "user_id": user_id,
            "amount": amount,
            "currency": currency,
            "items": items or [],
            "status": "processing",
            "processed_at": datetime.now(timezone.utc).isoformat(),
            "inventory_reserved": True,
            "payment_authorized": True,
            "fulfillment_scheduled": True
        }
        
        self.processed_orders.append(processing_result)
        logger.info(f"Order {order_id} processed successfully for user {user_id}")
        return processing_result
    
    async def send_confirmation_email(
        self,
        order_id: str,
        user_email: str,
        order_details: Dict[str, Any]
    ) -> bool:
        """
        Trigger confirmation email for order
        
        Args:
            order_id: Order ID
            user_email: User email
            order_details: Order details
            
        Returns:
            bool: True if email was triggered successfully
        """
        # Simulate email service call
        await asyncio.sleep(0.1)
        
        # In real implementation, this would call the email service
        # or publish to email notification queue
        logger.info(f"Confirmation email triggered for order {order_id} to {user_email}")
        return True
    
    async def update_analytics(
        self,
        order_id: str,
        user_id: str,
        order_data: Dict[str, Any]
    ) -> bool:
        """
        Update analytics with order information
        
        Args:
            order_id: Order ID
            user_id: User ID
            order_data: Order data
            
        Returns:
            bool: True if analytics were updated successfully
        """
        # Simulate analytics update
        await asyncio.sleep(0.05)
        
        # In real implementation, this would call analytics service
        # or publish to analytics queue
        logger.info(f"Analytics updated for order {order_id}")
        return True
    
    def get_processed_orders(self) -> list:
        """Get list of processed orders (for testing)"""
        return self.processed_orders.copy()
    
    def clear_processed_orders(self) -> None:
        """Clear processed orders list (for testing)"""
        self.processed_orders.clear()
    
    def set_fail_rate(self, rate: float) -> None:
        """Set failure rate for testing"""
        self.fail_rate = max(0.0, min(1.0, rate))


class OrderHandler(JobHandler):
    """Handler for order-related messages"""
    
    def __init__(self, order_service: OrderService = None):
        self.order_service = order_service or OrderService()
        logger.info("OrderHandler initialized")
    
    async def handle(self, message: Message) -> JobResult:
        """
        Handle order message
        
        Args:
            message: Order message
            
        Returns:
            JobResult: Result of order processing
        """
        start_time = datetime.now(timezone.utc)
        
        try:
            payload = message.payload
            event_type = payload.get("event_type", "")
            
            # Route to appropriate handler based on event type
            if event_type == "order.created":
                return await self._handle_order_created(message, start_time)
            else:
                error_msg = f"Unknown order event type: {event_type}"
                logger.error(f"Order message {message.id} failed: {error_msg}")
                return JobResult(
                    message_id=message.id,
                    correlation_id=message.correlation_id,
                    status=JobStatus.FAILED,
                    error=error_msg,
                    processing_time_seconds=(datetime.now(timezone.utc) - start_time).total_seconds()
                )
        
        except Exception as e:
            error_msg = f"Order handler error: {str(e)}"
            logger.error(f"Order handler failed for message {message.id}: {error_msg}")
            return JobResult(
                message_id=message.id,
                correlation_id=message.correlation_id,
                status=JobStatus.FAILED,
                error=error_msg,
                processing_time_seconds=(datetime.now(timezone.utc) - start_time).total_seconds()
            )
    
    async def _handle_order_created(self, message: Message, start_time: datetime) -> JobResult:
        """Handle order created event"""
        payload = message.payload
        
        # Validate required fields
        required_fields = ["order_id", "user_id", "amount", "currency"]
        missing_fields = [field for field in required_fields if field not in payload]
        
        if missing_fields:
            error_msg = f"Missing required fields: {missing_fields}"
            logger.error(f"Order created message {message.id} validation failed: {error_msg}")
            return JobResult(
                message_id=message.id,
                correlation_id=message.correlation_id,
                status=JobStatus.FAILED,
                error=error_msg,
                processing_time_seconds=(datetime.now(timezone.utc) - start_time).total_seconds()
            )
        
        # Extract order data
        order_id = payload["order_id"]
        user_id = payload["user_id"]
        amount = payload["amount"]
        currency = payload["currency"]
        items = payload.get("items", [])
        
        # Validate amount
        if not isinstance(amount, (int, float)) or amount <= 0:
            error_msg = f"Invalid order amount: {amount}"
            logger.error(f"Order created message {message.id} validation failed: {error_msg}")
            return JobResult(
                message_id=message.id,
                correlation_id=message.correlation_id,
                status=JobStatus.FAILED,
                error=error_msg,
                processing_time_seconds=(datetime.now(timezone.utc) - start_time).total_seconds()
            )
        
        try:
            # Process the order
            logger.info(f"Processing order {order_id} for user {user_id} amount {amount} {currency}")
            
            processing_result = await self.order_service.process_order_created(
                order_id=order_id,
                user_id=user_id,
                amount=amount,
                currency=currency,
                items=items
            )
            
            # Trigger confirmation email (async, don't wait)
            asyncio.create_task(
                self.order_service.send_confirmation_email(
                    order_id=order_id,
                    user_email=f"user_{user_id}@example.com",  # In real app, lookup user email
                    order_details=processing_result
                )
            )
            
            # Update analytics (async, don't wait)
            asyncio.create_task(
                self.order_service.update_analytics(
                    order_id=order_id,
                    user_id=user_id,
                    order_data=processing_result
                )
            )
            
            processing_time = (datetime.now(timezone.utc) - start_time).total_seconds()
            logger.info(f"Order {order_id} processed successfully in {processing_time:.2f}s")
            
            return JobResult(
                message_id=message.id,
                correlation_id=message.correlation_id,
                status=JobStatus.COMPLETED,
                result={
                    "order_processed": True,
                    "order_id": order_id,
                    "user_id": user_id,
                    "amount": amount,
                    "currency": currency,
                    "items_count": len(items),
                    "processing_details": processing_result
                },
                processing_time_seconds=processing_time
            )
        
        except Exception as e:
            error_msg = f"Order processing failed: {str(e)}"
            logger.error(f"Order processing failed for message {message.id}: {error_msg}")
            return JobResult(
                message_id=message.id,
                correlation_id=message.correlation_id,
                status=JobStatus.FAILED,
                error=error_msg,
                processing_time_seconds=(datetime.now(timezone.utc) - start_time).total_seconds()
            )
    
    def get_name(self) -> str:
        """Get handler name"""
        return "OrderHandler"


# Order processing utilities
class OrderProcessor:
    """Utility class for order processing operations"""
    
    @staticmethod
    async def validate_order_data(order_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Validate order data
        
        Args:
            order_data: Order data to validate
            
        Returns:
            Dict: Validation result with errors if any
        """
        errors = []
        
        # Check required fields
        required_fields = ["order_id", "user_id", "amount", "currency"]
        for field in required_fields:
            if field not in order_data:
                errors.append(f"Missing required field: {field}")
        
        # Validate amount
        amount = order_data.get("amount")
        if amount is not None:
            if not isinstance(amount, (int, float)):
                errors.append("Amount must be a number")
            elif amount <= 0:
                errors.append("Amount must be positive")
        
        # Validate currency
        currency = order_data.get("currency")
        if currency is not None:
            valid_currencies = ["USD", "EUR", "GBP", "CAD", "AUD", "JPY"]
            if currency not in valid_currencies:
                errors.append(f"Invalid currency: {currency}")
        
        # Validate items if provided
        items = order_data.get("items")
        if items is not None:
            if not isinstance(items, list):
                errors.append("Items must be a list")
            else:
                for i, item in enumerate(items):
                    if not isinstance(item, dict):
                        errors.append(f"Item {i} must be a dictionary")
                        continue
                    
                    item_required = ["product_id", "quantity"]
                    for field in item_required:
                        if field not in item:
                            errors.append(f"Item {i} missing required field: {field}")
        
        return {
            "valid": len(errors) == 0,
            "errors": errors
        }
    
    @staticmethod
    def calculate_order_metrics(order_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Calculate order metrics
        
        Args:
            order_data: Order data
            
        Returns:
            Dict: Order metrics
        """
        items = order_data.get("items", [])
        
        metrics = {
            "total_items": len(items),
            "total_quantity": sum(item.get("quantity", 0) for item in items),
            "average_item_price": 0,
            "order_complexity": "simple"
        }
        
        if items:
            total_item_value = sum(
                item.get("price", 0) * item.get("quantity", 0) 
                for item in items
            )
            metrics["average_item_price"] = total_item_value / len(items) if items else 0
            
            if len(items) > 10:
                metrics["order_complexity"] = "complex"
            elif len(items) > 5:
                metrics["order_complexity"] = "medium"
        
        return metrics
