"""
Analytics event job handler
"""

import asyncio
import logging
from typing import Dict, Any, List
from datetime import datetime, timezone
import json

from ..consumer import JobHandler
from ..models import Message, JobResult, JobStatus

logger = logging.getLogger(__name__)


class AnalyticsStore:
    """Mock analytics store for demonstration"""
    
    def __init__(self):
        self.events = []  # In-memory store for testing
        self.fail_rate = 0.05  # 5% failure rate for testing
    
    async def store_event(
        self,
        event_name: str,
        event_data: Dict[str, Any],
        user_id: str = None,
        timestamp: datetime = None
    ) -> bool:
        """
        Store an analytics event
        
        Args:
            event_name: Name of the event
            event_data: Event data
            user_id: Optional user ID
            timestamp: Event timestamp
            
        Returns:
            bool: True if event was stored successfully
        """
        # Simulate network delay
        await asyncio.sleep(0.1)
        
        # Simulate occasional failures
        import random
        if random.random() < self.fail_rate:
            raise Exception(f"Analytics store connection failed for event {event_name}")
        
        # Store the event
        event_record = {
            "event_name": event_name,
            "event_data": event_data,
            "user_id": user_id,
            "timestamp": (timestamp or datetime.now(timezone.utc)).isoformat(),
            "stored_at": datetime.now(timezone.utc).isoformat()
        }
        
        self.events.append(event_record)
        logger.info(f"Analytics event stored: {event_name} for user {user_id}")
        return True
    
    async def batch_store_events(self, events: List[Dict[str, Any]]) -> bool:
        """
        Store multiple events in batch
        
        Args:
            events: List of event dictionaries
            
        Returns:
            bool: True if all events were stored successfully
        """
        # Simulate batch processing delay
        await asyncio.sleep(0.05 * len(events))
        
        # Simulate occasional failures
        import random
        if random.random() < self.fail_rate:
            raise Exception(f"Batch analytics store failed for {len(events)} events")
        
        for event in events:
            event["stored_at"] = datetime.now(timezone.utc).isoformat()
            self.events.append(event)
        
        logger.info(f"Batch stored {len(events)} analytics events")
        return True
    
    def get_events(self, user_id: str = None, event_name: str = None) -> List[Dict[str, Any]]:
        """Get events with optional filtering"""
        filtered_events = self.events
        
        if user_id:
            filtered_events = [e for e in filtered_events if e.get("user_id") == user_id]
        
        if event_name:
            filtered_events = [e for e in filtered_events if e.get("event_name") == event_name]
        
        return filtered_events.copy()
    
    def clear_events(self) -> None:
        """Clear all events (for testing)"""
        self.events.clear()
    
    def set_fail_rate(self, rate: float) -> None:
        """Set failure rate for testing"""
        self.fail_rate = max(0.0, min(1.0, rate))
    
    def get_event_count(self) -> int:
        """Get total number of stored events"""
        return len(self.events)


class AnalyticsHandler(JobHandler):
    """Handler for analytics event messages"""
    
    def __init__(self, analytics_store: AnalyticsStore = None):
        self.analytics_store = analytics_store or AnalyticsStore()
        logger.info("AnalyticsHandler initialized")
    
    async def handle(self, message: Message) -> JobResult:
        """
        Handle analytics event message
        
        Args:
            message: Analytics event message
            
        Returns:
            JobResult: Result of analytics processing
        """
        start_time = datetime.now(timezone.utc)
        
        try:
            payload = message.payload
            
            # Validate required fields
            required_fields = ["event_name", "event_data"]
            missing_fields = [field for field in required_fields if field not in payload]
            
            if missing_fields:
                error_msg = f"Missing required fields: {missing_fields}"
                logger.error(f"Analytics message {message.id} validation failed: {error_msg}")
                return JobResult(
                    message_id=message.id,
                    correlation_id=message.correlation_id,
                    status=JobStatus.FAILED,
                    error=error_msg,
                    processing_time_seconds=(datetime.now(timezone.utc) - start_time).total_seconds()
                )
            
            # Extract analytics data
            event_name = payload["event_name"]
            event_data = payload["event_data"]
            user_id = payload.get("user_id")
            timestamp_str = payload.get("timestamp")
            
            # Parse timestamp if provided
            timestamp = None
            if timestamp_str:
                try:
                    timestamp = datetime.fromisoformat(timestamp_str.replace('Z', '+00:00'))
                except ValueError:
                    logger.warning(f"Invalid timestamp format: {timestamp_str}, using current time")
            
            # Validate event data
            if not isinstance(event_data, dict):
                error_msg = f"event_data must be a dictionary, got {type(event_data)}"
                logger.error(f"Analytics message {message.id} validation failed: {error_msg}")
                return JobResult(
                    message_id=message.id,
                    correlation_id=message.correlation_id,
                    status=JobStatus.FAILED,
                    error=error_msg,
                    processing_time_seconds=(datetime.now(timezone.utc) - start_time).total_seconds()
                )
            
            # Enrich event data with metadata
            enriched_event_data = {
                **event_data,
                "_metadata": {
                    "message_id": message.id,
                    "correlation_id": message.correlation_id,
                    "processing_timestamp": datetime.now(timezone.utc).isoformat(),
                    "retry_count": message.retry_count
                }
            }
            
            # Store analytics event
            logger.info(f"Storing analytics event {event_name} for user {user_id}")
            
            success = await self.analytics_store.store_event(
                event_name=event_name,
                event_data=enriched_event_data,
                user_id=user_id,
                timestamp=timestamp
            )
            
            if success:
                processing_time = (datetime.now(timezone.utc) - start_time).total_seconds()
                logger.info(f"Analytics event stored successfully for message {message.id} in {processing_time:.2f}s")
                
                return JobResult(
                    message_id=message.id,
                    correlation_id=message.correlation_id,
                    status=JobStatus.COMPLETED,
                    result={
                        "event_stored": True,
                        "event_name": event_name,
                        "user_id": user_id,
                        "data_size": len(json.dumps(enriched_event_data))
                    },
                    processing_time_seconds=processing_time
                )
            else:
                error_msg = "Analytics store returned failure"
                logger.error(f"Analytics storage failed for message {message.id}: {error_msg}")
                return JobResult(
                    message_id=message.id,
                    correlation_id=message.correlation_id,
                    status=JobStatus.FAILED,
                    error=error_msg,
                    processing_time_seconds=(datetime.now(timezone.utc) - start_time).total_seconds()
                )
        
        except Exception as e:
            error_msg = f"Analytics handler error: {str(e)}"
            logger.error(f"Analytics handler failed for message {message.id}: {error_msg}")
            return JobResult(
                message_id=message.id,
                correlation_id=message.correlation_id,
                status=JobStatus.FAILED,
                error=error_msg,
                processing_time_seconds=(datetime.now(timezone.utc) - start_time).total_seconds()
            )
    
    def get_name(self) -> str:
        """Get handler name"""
        return "AnalyticsHandler"


# Common analytics event types
class AnalyticsEvents:
    """Common analytics event names and schemas"""
    
    # User events
    USER_REGISTERED = "user.registered"
    USER_LOGIN = "user.login"
    USER_LOGOUT = "user.logout"
    USER_PROFILE_UPDATED = "user.profile_updated"
    
    # Order events
    ORDER_CREATED = "order.created"
    ORDER_COMPLETED = "order.completed"
    ORDER_CANCELLED = "order.cancelled"
    ORDER_REFUNDED = "order.refunded"
    
    # Product events
    PRODUCT_VIEWED = "product.viewed"
    PRODUCT_ADDED_TO_CART = "product.added_to_cart"
    PRODUCT_REMOVED_FROM_CART = "product.removed_from_cart"
    
    # Page events
    PAGE_VIEWED = "page.viewed"
    BUTTON_CLICKED = "button.clicked"
    FORM_SUBMITTED = "form.submitted"
    
    # Custom events
    FEATURE_USED = "feature.used"
    ERROR_OCCURRED = "error.occurred"
    
    @classmethod
    def get_event_schema(cls, event_name: str) -> Dict[str, Any]:
        """Get expected schema for an event type"""
        schemas = {
            cls.USER_REGISTERED: {
                "required": ["user_id", "email", "registration_source"],
                "optional": ["username", "utm_source", "utm_medium"]
            },
            cls.ORDER_CREATED: {
                "required": ["order_id", "user_id", "amount", "currency"],
                "optional": ["items", "discount_code", "payment_method"]
            },
            cls.PRODUCT_VIEWED: {
                "required": ["product_id", "user_id"],
                "optional": ["category", "price", "source_page"]
            },
            cls.PAGE_VIEWED: {
                "required": ["page_url", "user_id"],
                "optional": ["referrer", "utm_source", "session_id"]
            }
        }
        return schemas.get(event_name, {"required": [], "optional": []})
    
    @classmethod
    def validate_event_data(cls, event_name: str, event_data: Dict[str, Any]) -> List[str]:
        """Validate event data against schema"""
        schema = cls.get_event_schema(event_name)
        errors = []
        
        # Check required fields
        for field in schema.get("required", []):
            if field not in event_data:
                errors.append(f"Missing required field: {field}")
        
        return errors
