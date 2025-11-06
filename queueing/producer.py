"""
Kafka Producer for publishing messages to topics
"""

import asyncio
import logging
from typing import Dict, Optional, Any
from aiokafka import AIOKafkaProducer
from aiokafka.errors import KafkaError
import json

from .config import get_config, QueueConfig
from .models import Message, Topics
from prometheus_client import Counter, Histogram

# Metrics
messages_published_total = Counter(
    'queue_messages_published_total',
    'Total number of messages published',
    ['topic', 'status']
)

message_publish_duration = Histogram(
    'queue_message_publish_duration_seconds',
    'Time spent publishing messages',
    ['topic']
)

logger = logging.getLogger(__name__)


class MessageProducer:
    """High-level message producer interface"""
    
    def __init__(self, producer: 'KafkaProducer'):
        self.producer = producer
    
    async def publish_order_created(
        self,
        order_id: str,
        user_id: str,
        amount: float,
        currency: str = "USD",
        items: Optional[list] = None,
        correlation_id: Optional[str] = None
    ) -> bool:
        """Publish order created event"""
        from .models import OrderCreatedPayload
        from datetime import datetime, timezone
        
        payload = OrderCreatedPayload(
            event_type="order.created",
            timestamp=datetime.now(timezone.utc),
            order_id=order_id,
            user_id=user_id,
            amount=amount,
            currency=currency,
            items=items or []
        )
        
        message = Message(
            id="",  # Will be auto-generated
            topic=Topics.ORDER_CREATED,
            payload=payload.__dict__,
            correlation_id=correlation_id
        )
        
        return await self.producer.publish(message)
    
    async def publish_user_registered(
        self,
        user_id: str,
        email: str,
        username: str,
        registration_source: str = "web",
        correlation_id: Optional[str] = None
    ) -> bool:
        """Publish user registered event"""
        from .models import UserRegisteredPayload
        from datetime import datetime, timezone
        
        payload = UserRegisteredPayload(
            event_type="user.registered",
            timestamp=datetime.now(timezone.utc),
            user_id=user_id,
            email=email,
            username=username,
            registration_source=registration_source
        )
        
        message = Message(
            id="",  # Will be auto-generated
            topic=Topics.USER_REGISTERED,
            payload=payload.__dict__,
            correlation_id=correlation_id
        )
        
        return await self.producer.publish(message)
    
    async def publish_email_notification(
        self,
        recipient_email: str,
        subject: str,
        template_name: str,
        template_data: Dict[str, Any],
        priority: str = "normal",
        correlation_id: Optional[str] = None
    ) -> bool:
        """Publish email notification event"""
        from .models import EmailNotificationPayload
        from datetime import datetime, timezone
        
        payload = EmailNotificationPayload(
            event_type="notification.email",
            timestamp=datetime.now(timezone.utc),
            recipient_email=recipient_email,
            subject=subject,
            template_name=template_name,
            template_data=template_data,
            priority=priority
        )
        
        message = Message(
            id="",  # Will be auto-generated
            topic=Topics.EMAIL_NOTIFICATION,
            payload=payload.__dict__,
            correlation_id=correlation_id
        )
        
        return await self.producer.publish(message)
    
    async def publish_analytics_event(
        self,
        event_name: str,
        event_data: Dict[str, Any],
        user_id: Optional[str] = None,
        correlation_id: Optional[str] = None
    ) -> bool:
        """Publish analytics event"""
        from datetime import datetime, timezone
        
        payload = {
            "event_type": "analytics.event",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "event_name": event_name,
            "event_data": event_data,
            "user_id": user_id
        }
        
        message = Message(
            id="",  # Will be auto-generated
            topic=Topics.ANALYTICS_EVENT,
            payload=payload,
            correlation_id=correlation_id
        )
        
        return await self.producer.publish(message)


class KafkaProducer:
    """Kafka producer wrapper with retry logic and monitoring"""
    
    def __init__(self, config: Optional[QueueConfig] = None):
        self.config = config or get_config()
        self.producer: Optional[AIOKafkaProducer] = None
        self._is_connected = False
        logger.info(f"Initialized Kafka producer with brokers: {self.config.kafka.bootstrap_servers}")
    
    async def start(self) -> None:
        """Start the Kafka producer"""
        try:
            self.producer = AIOKafkaProducer(
                bootstrap_servers=self.config.kafka.bootstrap_servers,
                client_id=self.config.kafka.client_id,
                security_protocol=self.config.kafka.security_protocol,
                acks=self.config.kafka.producer_acks,
                retries=self.config.kafka.producer_retries,
                batch_size=self.config.kafka.producer_batch_size,
                linger_ms=self.config.kafka.producer_linger_ms,
                value_serializer=lambda v: json.dumps(v).encode('utf-8'),
                key_serializer=lambda k: k.encode('utf-8') if k else None,
            )
            
            await self.producer.start()
            self._is_connected = True
            logger.info("Kafka producer started successfully")
            
        except Exception as e:
            logger.error(f"Failed to start Kafka producer: {e}")
            self._is_connected = False
            raise
    
    async def stop(self) -> None:
        """Stop the Kafka producer"""
        if self.producer:
            await self.producer.stop()
            self._is_connected = False
            logger.info("Kafka producer stopped")
    
    async def publish(
        self,
        message: Message,
        key: Optional[str] = None,
        partition: Optional[int] = None
    ) -> bool:
        """
        Publish a message to Kafka topic
        
        Args:
            message: Message to publish
            key: Optional partition key
            partition: Optional specific partition
            
        Returns:
            bool: True if message was published successfully
        """
        if not self._is_connected or not self.producer:
            logger.error("Producer is not connected")
            messages_published_total.labels(topic=message.topic, status="error").inc()
            return False
        
        try:
            with message_publish_duration.labels(topic=message.topic).time():
                # Add headers for tracing
                headers = {
                    "correlation_id": message.correlation_id or "",
                    "message_id": message.id,
                    "retry_count": str(message.retry_count),
                    "timestamp": message.timestamp.isoformat() if message.timestamp else ""
                }
                
                # Convert message to dict for serialization
                message_dict = {
                    "id": message.id,
                    "topic": message.topic,
                    "payload": message.payload,
                    "correlation_id": message.correlation_id,
                    "timestamp": message.timestamp.isoformat() if message.timestamp else None,
                    "retry_count": message.retry_count,
                    "max_retries": message.max_retries,
                    "headers": message.headers
                }
                
                # Send message
                await self.producer.send_and_wait(
                    topic=message.topic,
                    value=message_dict,
                    key=key,
                    partition=partition,
                    headers=[(k, v.encode('utf-8')) for k, v in headers.items()]
                )
                
                messages_published_total.labels(topic=message.topic, status="success").inc()
                logger.debug(f"Published message {message.id} to topic {message.topic}")
                return True
                
        except KafkaError as e:
            logger.error(f"Kafka error publishing message {message.id}: {e}")
            messages_published_total.labels(topic=message.topic, status="error").inc()
            return False
        except Exception as e:
            logger.error(f"Unexpected error publishing message {message.id}: {e}")
            messages_published_total.labels(topic=message.topic, status="error").inc()
            return False
    
    async def publish_to_dlq(self, message: Message, error: str) -> bool:
        """
        Publish a failed message to the dead letter queue
        
        Args:
            message: Original message that failed
            error: Error description
            
        Returns:
            bool: True if message was published to DLQ successfully
        """
        if not self.config.kafka.dlq_enabled:
            logger.warning(f"DLQ is disabled, dropping message {message.id}")
            return False
        
        dlq_topic = message.get_dlq_topic()
        
        # Create DLQ message with error information
        dlq_message = Message(
            id=message.id,
            topic=dlq_topic,
            payload={
                **message.payload,
                "_dlq_metadata": {
                    "original_topic": message.topic,
                    "error": error,
                    "final_retry_count": message.retry_count,
                    "dlq_timestamp": message.timestamp.isoformat() if message.timestamp else None
                }
            },
            correlation_id=message.correlation_id,
            timestamp=message.timestamp,
            retry_count=message.retry_count,
            max_retries=message.max_retries,
            headers=message.headers
        )
        
        success = await self.publish(dlq_message)
        if success:
            logger.warning(f"Message {message.id} sent to DLQ: {dlq_topic}")
        else:
            logger.error(f"Failed to send message {message.id} to DLQ: {dlq_topic}")
        
        return success
    
    def is_connected(self) -> bool:
        """Check if producer is connected"""
        return self._is_connected
    
    async def flush(self) -> None:
        """Flush any pending messages"""
        if self.producer:
            await self.producer.flush()
    
    async def __aenter__(self):
        """Async context manager entry"""
        await self.start()
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit"""
        await self.stop()


# Global producer instance
_producer: Optional[KafkaProducer] = None


async def get_producer() -> KafkaProducer:
    """Get the global producer instance"""
    global _producer
    if _producer is None:
        _producer = KafkaProducer()
        await _producer.start()
    return _producer


async def get_message_producer() -> MessageProducer:
    """Get the high-level message producer"""
    producer = await get_producer()
    return MessageProducer(producer)
