"""
Kafka Consumer for processing messages from topics
"""

import asyncio
import logging
import time
from typing import Dict, List, Optional, Callable, Any
from aiokafka import AIOKafkaConsumer
from aiokafka.errors import KafkaError
import json
import traceback
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

from .config import get_config, QueueConfig
from .models import Message, JobResult, JobStatus, Topics
from .producer import KafkaProducer
from prometheus_client import Counter, Histogram, Gauge

# Metrics
messages_processed_total = Counter(
    'queue_messages_processed_total',
    'Total number of messages processed',
    ['topic', 'status']
)

message_processing_duration = Histogram(
    'queue_message_processing_duration_seconds',
    'Time spent processing messages',
    ['topic', 'handler']
)

active_consumers = Gauge(
    'queue_active_consumers',
    'Number of active consumers',
    ['topic']
)

consumer_lag = Gauge(
    'queue_consumer_lag',
    'Consumer lag by topic',
    ['topic', 'partition']
)

logger = logging.getLogger(__name__)


class JobHandler:
    """Base class for job handlers"""
    
    async def handle(self, message: Message) -> JobResult:
        """
        Handle a message and return result
        
        Args:
            message: Message to process
            
        Returns:
            JobResult: Result of processing
        """
        raise NotImplementedError("Subclasses must implement handle method")
    
    def get_name(self) -> str:
        """Get handler name for metrics"""
        return self.__class__.__name__


class MessageConsumer:
    """High-level message consumer with job handlers"""
    
    def __init__(self, consumer: 'KafkaConsumer'):
        self.consumer = consumer
        self.handlers: Dict[str, JobHandler] = {}
    
    def register_handler(self, topic: str, handler: JobHandler) -> None:
        """Register a job handler for a topic"""
        self.handlers[topic] = handler
        logger.info(f"Registered handler {handler.get_name()} for topic {topic}")
    
    async def start_consuming(self, topics: List[str]) -> None:
        """Start consuming messages from topics"""
        # Register default handlers if not already registered
        await self._register_default_handlers()
        
        # Start consuming
        await self.consumer.start_consuming(topics, self._handle_message)
    
    async def _register_default_handlers(self) -> None:
        """Register default handlers for known topics"""
        from .jobs.email_handler import EmailHandler
        from .jobs.analytics_handler import AnalyticsHandler
        from .jobs.order_handler import OrderHandler
        
        if Topics.EMAIL_NOTIFICATION not in self.handlers:
            self.register_handler(Topics.EMAIL_NOTIFICATION, EmailHandler())
        
        if Topics.ANALYTICS_EVENT not in self.handlers:
            self.register_handler(Topics.ANALYTICS_EVENT, AnalyticsHandler())
        
        if Topics.ORDER_CREATED not in self.handlers:
            self.register_handler(Topics.ORDER_CREATED, OrderHandler())
    
    async def _handle_message(self, message: Message) -> JobResult:
        """Handle a message using the appropriate handler"""
        handler = self.handlers.get(message.topic)
        
        if not handler:
            error_msg = f"No handler registered for topic {message.topic}"
            logger.error(error_msg)
            return JobResult(
                message_id=message.id,
                correlation_id=message.correlation_id,
                status=JobStatus.FAILED,
                error=error_msg
            )
        
        try:
            with message_processing_duration.labels(
                topic=message.topic, 
                handler=handler.get_name()
            ).time():
                result = await handler.handle(message)
                logger.info(
                    f"Handler {handler.get_name()} processed message {message.id} "
                    f"with status {result.status.value}"
                )
                return result
                
        except Exception as e:
            error_msg = f"Handler {handler.get_name()} failed: {str(e)}"
            logger.error(f"{error_msg}\n{traceback.format_exc()}")
            return JobResult(
                message_id=message.id,
                correlation_id=message.correlation_id,
                status=JobStatus.FAILED,
                error=error_msg
            )


class KafkaConsumer:
    """Kafka consumer wrapper with retry logic and monitoring"""
    
    def __init__(self, config: Optional[QueueConfig] = None):
        self.config = config or get_config()
        self.consumer: Optional[AIOKafkaConsumer] = None
        self.producer: Optional[KafkaProducer] = None  # For DLQ and retries
        self._is_running = False
        self._tasks: List[asyncio.Task] = []
        logger.info(f"Initialized Kafka consumer with brokers: {self.config.kafka.bootstrap_servers}")
    
    async def start(self) -> None:
        """Start the Kafka consumer"""
        try:
            self.consumer = AIOKafkaConsumer(
                bootstrap_servers=self.config.kafka.bootstrap_servers,
                client_id=self.config.kafka.client_id,
                group_id=self.config.kafka.consumer_group_id,
                security_protocol=self.config.kafka.security_protocol,
                auto_offset_reset=self.config.kafka.consumer_auto_offset_reset,
                enable_auto_commit=self.config.kafka.consumer_enable_auto_commit,
                max_poll_records=self.config.kafka.consumer_max_poll_records,
                value_deserializer=lambda m: json.loads(m.decode('utf-8')),
                key_deserializer=lambda k: k.decode('utf-8') if k else None,
            )
            
            # Initialize producer for DLQ and retries
            self.producer = KafkaProducer(self.config)
            await self.producer.start()
            
            await self.consumer.start()
            self._is_running = True
            logger.info("Kafka consumer started successfully")
            
        except Exception as e:
            logger.error(f"Failed to start Kafka consumer: {e}")
            self._is_running = False
            raise
    
    async def stop(self) -> None:
        """Stop the Kafka consumer"""
        self._is_running = False
        
        # Cancel all running tasks
        for task in self._tasks:
            task.cancel()
        
        if self._tasks:
            await asyncio.gather(*self._tasks, return_exceptions=True)
        
        if self.consumer:
            await self.consumer.stop()
        
        if self.producer:
            await self.producer.stop()
        
        logger.info("Kafka consumer stopped")
    
    async def start_consuming(
        self, 
        topics: List[str], 
        message_handler: Callable[[Message], JobResult]
    ) -> None:
        """
        Start consuming messages from topics
        
        Args:
            topics: List of topics to subscribe to
            message_handler: Function to handle messages
        """
        if not self._is_running:
            raise RuntimeError("Consumer not started")
        
        # Subscribe to topics
        self.consumer.subscribe(topics)
        logger.info(f"Subscribed to topics: {topics}")
        
        # Update metrics
        for topic in topics:
            active_consumers.labels(topic=topic).inc()
        
        try:
            async for msg in self.consumer:
                if not self._is_running:
                    break
                
                # Create task for concurrent processing
                task = asyncio.create_task(
                    self._process_message(msg, message_handler)
                )
                self._tasks.append(task)
                
                # Clean up completed tasks
                self._tasks = [t for t in self._tasks if not t.done()]
                
                # Limit concurrent tasks
                if len(self._tasks) >= self.config.worker_concurrency:
                    # Wait for at least one task to complete
                    done, pending = await asyncio.wait(
                        self._tasks, 
                        return_when=asyncio.FIRST_COMPLETED
                    )
                    self._tasks = list(pending)
        
        except Exception as e:
            logger.error(f"Error in message consumption loop: {e}")
            raise
        finally:
            # Update metrics
            for topic in topics:
                active_consumers.labels(topic=topic).dec()
    
    async def _process_message(
        self, 
        kafka_msg, 
        message_handler: Callable[[Message], JobResult]
    ) -> None:
        """Process a single message with retry logic"""
        try:
            # Parse message
            message_data = kafka_msg.value
            message = Message(
                id=message_data.get("id", ""),
                topic=message_data.get("topic", kafka_msg.topic),
                payload=message_data.get("payload", {}),
                correlation_id=message_data.get("correlation_id"),
                timestamp=message_data.get("timestamp"),
                retry_count=message_data.get("retry_count", 0),
                max_retries=message_data.get("max_retries", self.config.kafka.max_retries),
                headers=message_data.get("headers", {})
            )
            
            logger.debug(f"Processing message {message.id} from topic {message.topic}")
            
            # Process message with retry logic
            result = await self._process_with_retry(message, message_handler)
            
            # Handle result
            if result.is_success():
                messages_processed_total.labels(topic=message.topic, status="success").inc()
                await self.consumer.commit()
                logger.debug(f"Successfully processed message {message.id}")
            else:
                await self._handle_failure(message, result)
            
        except Exception as e:
            logger.error(f"Unexpected error processing message: {e}\n{traceback.format_exc()}")
            messages_processed_total.labels(topic=kafka_msg.topic, status="error").inc()
    
    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=60),
        retry=retry_if_exception_type(Exception)
    )
    async def _process_with_retry(
        self, 
        message: Message, 
        message_handler: Callable[[Message], JobResult]
    ) -> JobResult:
        """Process message with built-in retry logic"""
        start_time = time.time()
        
        try:
            result = await asyncio.wait_for(
                message_handler(message),
                timeout=self.config.processing_timeout_seconds
            )
            
            result.processing_time_seconds = time.time() - start_time
            return result
            
        except asyncio.TimeoutError:
            error_msg = f"Message processing timed out after {self.config.processing_timeout_seconds}s"
            logger.warning(f"Timeout processing message {message.id}: {error_msg}")
            return JobResult(
                message_id=message.id,
                correlation_id=message.correlation_id,
                status=JobStatus.FAILED,
                error=error_msg,
                processing_time_seconds=time.time() - start_time
            )
        except Exception as e:
            error_msg = f"Message processing failed: {str(e)}"
            logger.error(f"Error processing message {message.id}: {error_msg}")
            return JobResult(
                message_id=message.id,
                correlation_id=message.correlation_id,
                status=JobStatus.FAILED,
                error=error_msg,
                processing_time_seconds=time.time() - start_time
            )
    
    async def _handle_failure(self, message: Message, result: JobResult) -> None:
        """Handle failed message processing"""
        messages_processed_total.labels(topic=message.topic, status="failed").inc()
        
        if message.should_retry():
            # Increment retry count and republish
            retry_message = message.increment_retry()
            retry_message.headers["last_error"] = result.error or "Unknown error"
            
            logger.warning(
                f"Retrying message {message.id} (attempt {retry_message.retry_count}/"
                f"{retry_message.max_retries})"
            )
            
            # Exponential backoff delay
            delay = min(
                self.config.kafka.retry_backoff_seconds * (2 ** message.retry_count),
                self.config.kafka.retry_max_backoff_seconds
            )
            
            await asyncio.sleep(delay)
            
            success = await self.producer.publish(retry_message)
            if success:
                messages_processed_total.labels(topic=message.topic, status="retried").inc()
                await self.consumer.commit()
            else:
                logger.error(f"Failed to republish retry message {message.id}")
        else:
            # Send to DLQ
            logger.error(
                f"Message {message.id} exhausted retries, sending to DLQ. "
                f"Final error: {result.error}"
            )
            
            success = await self.producer.publish_to_dlq(
                message, 
                result.error or "Max retries exceeded"
            )
            
            if success:
                messages_processed_total.labels(topic=message.topic, status="dlq").inc()
                await self.consumer.commit()
            else:
                logger.error(f"Failed to send message {message.id} to DLQ")
    
    def is_running(self) -> bool:
        """Check if consumer is running"""
        return self._is_running
    
    async def __aenter__(self):
        """Async context manager entry"""
        await self.start()
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit"""
        await self.stop()


# Global consumer instance
_consumer: Optional[KafkaConsumer] = None


async def get_consumer() -> KafkaConsumer:
    """Get the global consumer instance"""
    global _consumer
    if _consumer is None:
        _consumer = KafkaConsumer()
        await _consumer.start()
    return _consumer


async def get_message_consumer() -> MessageConsumer:
    """Get the high-level message consumer"""
    consumer = await get_consumer()
    return MessageConsumer(consumer)
