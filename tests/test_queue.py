"""
Tests for the queueing/async layer
"""

import pytest
import asyncio
import json
from datetime import datetime, timezone
from unittest.mock import Mock, AsyncMock, patch
from typing import Dict, Any

from queueing.config import QueueConfig, KafkaConfig
from queueing.models import Message, JobResult, JobStatus, Topics
from queueing.producer import KafkaProducer, MessageProducer
from queueing.consumer import KafkaConsumer, MessageConsumer, JobHandler
from queueing.jobs.email_handler import EmailHandler, EmailService
from queueing.jobs.analytics_handler import AnalyticsHandler, AnalyticsStore
from queueing.jobs.order_handler import OrderHandler, OrderService


@pytest.fixture
def test_config():
    """Create test configuration"""
    kafka_config = KafkaConfig(
        bootstrap_servers=["localhost:10092"],
        client_id="test-client",
        consumer_group_id="test-group",
        max_retries=2,
        retry_backoff_seconds=0.1,
        retry_max_backoff_seconds=1.0,
        dlq_enabled=True
    )
    
    return QueueConfig(
        kafka=kafka_config,
        worker_concurrency=2,
        processing_timeout_seconds=10
    )


@pytest.fixture
def sample_message():
    """Create a sample message for testing"""
    return Message(
        id="test-msg-123",
        topic=Topics.ORDER_CREATED,
        payload={
            "event_type": "order.created",
            "order_id": "order-456",
            "user_id": "user-789",
            "amount": 99.99,
            "currency": "USD",
            "items": [
                {"product_id": "prod-1", "quantity": 2, "price": 49.99}
            ]
        },
        correlation_id="corr-123"
    )


@pytest.fixture
def email_message():
    """Create an email message for testing"""
    return Message(
        id="email-msg-123",
        topic=Topics.EMAIL_NOTIFICATION,
        payload={
            "event_type": "notification.email",
            "recipient_email": "test@example.com",
            "subject": "Test Email",
            "template_name": "order_confirmation",
            "template_data": {
                "order_id": "order-456",
                "customer_name": "John Doe",
                "amount": 99.99,
                "currency": "USD"
            },
            "priority": "normal"
        },
        correlation_id="email-corr-123"
    )


@pytest.fixture
def analytics_message():
    """Create an analytics message for testing"""
    return Message(
        id="analytics-msg-123",
        topic=Topics.ANALYTICS_EVENT,
        payload={
            "event_type": "analytics.event",
            "event_name": "order.created",
            "event_data": {
                "order_id": "order-456",
                "user_id": "user-789",
                "amount": 99.99,
                "category": "electronics"
            },
            "user_id": "user-789",
            "timestamp": datetime.now(timezone.utc).isoformat()
        },
        correlation_id="analytics-corr-123"
    )


class TestMessage:
    """Test Message model"""
    
    def test_message_creation(self):
        """Test creating a message"""
        message = Message(
            id="",  # Should be auto-generated
            topic="test.topic",
            payload={"key": "value"}
        )
        
        assert message.id != ""
        assert message.correlation_id is not None
        assert message.timestamp is not None
        assert message.retry_count == 0
        assert message.max_retries == 3
        assert message.headers is not None
    
    def test_message_serialization(self, sample_message):
        """Test message JSON serialization"""
        json_str = sample_message.to_json()
        parsed = json.loads(json_str)
        
        assert parsed["id"] == sample_message.id
        assert parsed["topic"] == sample_message.topic
        assert parsed["payload"] == sample_message.payload
        assert parsed["correlation_id"] == sample_message.correlation_id
    
    def test_message_deserialization(self, sample_message):
        """Test message JSON deserialization"""
        json_str = sample_message.to_json()
        restored_message = Message.from_json(json_str)
        
        assert restored_message.id == sample_message.id
        assert restored_message.topic == sample_message.topic
        assert restored_message.payload == sample_message.payload
        assert restored_message.correlation_id == sample_message.correlation_id
    
    def test_message_retry_logic(self, sample_message):
        """Test message retry logic"""
        # Initially should allow retries
        assert sample_message.should_retry() is True
        
        # Increment retry count
        retry_msg = sample_message.increment_retry()
        assert retry_msg.retry_count == 1
        assert retry_msg.should_retry() is True
        
        # Exhaust retries
        retry_msg.retry_count = retry_msg.max_retries
        assert retry_msg.should_retry() is False
    
    def test_dlq_topic_generation(self, sample_message):
        """Test DLQ topic name generation"""
        dlq_topic = sample_message.get_dlq_topic()
        assert dlq_topic == f"{sample_message.topic}.dlq"


class TestJobResult:
    """Test JobResult model"""
    
    def test_job_result_creation(self):
        """Test creating a job result"""
        result = JobResult(
            message_id="msg-123",
            correlation_id="corr-123",
            status=JobStatus.COMPLETED,
            result={"processed": True}
        )
        
        assert result.message_id == "msg-123"
        assert result.correlation_id == "corr-123"
        assert result.status == JobStatus.COMPLETED
        assert result.timestamp is not None
        assert result.is_success() is True
        assert result.is_failure() is False
    
    def test_job_result_failure(self):
        """Test failed job result"""
        result = JobResult(
            message_id="msg-123",
            correlation_id="corr-123",
            status=JobStatus.FAILED,
            error="Processing failed"
        )
        
        assert result.is_success() is False
        assert result.is_failure() is True
        assert result.error == "Processing failed"


class TestKafkaProducer:
    """Test Kafka producer"""
    
    @pytest.mark.asyncio
    async def test_producer_initialization(self, test_config):
        """Test producer initialization"""
        producer = KafkaProducer(test_config)
        assert producer.config == test_config
        assert producer.producer is None
        assert producer.is_connected() is False
    
    @pytest.mark.asyncio
    async def test_producer_mock_publish(self, test_config, sample_message):
        """Test publishing with mocked Kafka"""
        producer = KafkaProducer(test_config)
        
        # Mock the Kafka producer
        mock_kafka_producer = AsyncMock()
        producer.producer = mock_kafka_producer
        producer._is_connected = True
        
        # Test publishing
        success = await producer.publish(sample_message)
        
        # Verify mock was called
        assert mock_kafka_producer.send_and_wait.called
        assert success is True
    
    @pytest.mark.asyncio
    async def test_producer_publish_failure(self, test_config, sample_message):
        """Test publish failure handling"""
        producer = KafkaProducer(test_config)
        
        # Mock failed Kafka producer
        mock_kafka_producer = AsyncMock()
        mock_kafka_producer.send_and_wait.side_effect = Exception("Kafka error")
        producer.producer = mock_kafka_producer
        producer._is_connected = True
        
        # Test publishing failure
        success = await producer.publish(sample_message)
        assert success is False
    
    @pytest.mark.asyncio
    async def test_producer_dlq_publish(self, test_config, sample_message):
        """Test publishing to DLQ"""
        producer = KafkaProducer(test_config)
        
        # Mock the Kafka producer
        mock_kafka_producer = AsyncMock()
        producer.producer = mock_kafka_producer
        producer._is_connected = True
        
        # Test DLQ publishing
        success = await producer.publish_to_dlq(sample_message, "Test error")
        
        # Verify DLQ message was sent
        assert mock_kafka_producer.send_and_wait.called
        call_args = mock_kafka_producer.send_and_wait.call_args[1]
        assert call_args['topic'] == sample_message.get_dlq_topic()
        assert success is True


class TestMessageProducer:
    """Test high-level message producer"""
    
    @pytest.mark.asyncio
    async def test_publish_order_created(self, test_config):
        """Test publishing order created event"""
        # Mock Kafka producer
        mock_kafka_producer = AsyncMock()
        mock_kafka_producer.publish.return_value = True
        
        message_producer = MessageProducer(mock_kafka_producer)
        
        # Test publishing
        success = await message_producer.publish_order_created(
            order_id="order-123",
            user_id="user-456",
            amount=99.99,
            currency="USD",
            items=[{"product_id": "prod-1", "quantity": 1}]
        )
        
        assert success is True
        assert mock_kafka_producer.publish.called
    
    @pytest.mark.asyncio
    async def test_publish_user_registered(self, test_config):
        """Test publishing user registered event"""
        # Mock Kafka producer
        mock_kafka_producer = AsyncMock()
        mock_kafka_producer.publish.return_value = True
        
        message_producer = MessageProducer(mock_kafka_producer)
        
        # Test publishing
        success = await message_producer.publish_user_registered(
            user_id="user-123",
            email="test@example.com",
            username="testuser",
            registration_source="web"
        )
        
        assert success is True
        assert mock_kafka_producer.publish.called
    
    @pytest.mark.asyncio
    async def test_publish_email_notification(self, test_config):
        """Test publishing email notification"""
        # Mock Kafka producer
        mock_kafka_producer = AsyncMock()
        mock_kafka_producer.publish.return_value = True
        
        message_producer = MessageProducer(mock_kafka_producer)
        
        # Test publishing
        success = await message_producer.publish_email_notification(
            recipient_email="test@example.com",
            subject="Test Subject",
            template_name="welcome",
            template_data={"name": "John"},
            priority="high"
        )
        
        assert success is True
        assert mock_kafka_producer.publish.called


class TestEmailHandler:
    """Test email job handler"""
    
    @pytest.mark.asyncio
    async def test_email_handler_success(self, email_message):
        """Test successful email handling"""
        # Mock email service
        mock_email_service = AsyncMock()
        mock_email_service.send_email.return_value = True
        
        handler = EmailHandler(mock_email_service)
        result = await handler.handle(email_message)
        
        assert result.status == JobStatus.COMPLETED
        assert result.is_success() is True
        assert result.error is None
        assert mock_email_service.send_email.called
    
    @pytest.mark.asyncio
    async def test_email_handler_failure(self, email_message):
        """Test email handling failure"""
        # Mock email service that fails
        mock_email_service = AsyncMock()
        mock_email_service.send_email.side_effect = Exception("SMTP error")
        
        handler = EmailHandler(mock_email_service)
        result = await handler.handle(email_message)
        
        assert result.status == JobStatus.FAILED
        assert result.is_failure() is True
        assert "SMTP error" in result.error
    
    @pytest.mark.asyncio
    async def test_email_handler_validation_error(self):
        """Test email handler with invalid message"""
        # Create invalid message (missing required fields)
        invalid_message = Message(
            id="invalid-msg",
            topic=Topics.EMAIL_NOTIFICATION,
            payload={"recipient_email": "test@example.com"}  # Missing required fields
        )
        
        handler = EmailHandler()
        result = await handler.handle(invalid_message)
        
        assert result.status == JobStatus.FAILED
        assert "Missing required fields" in result.error
    
    def test_email_service_mock(self):
        """Test email service mock functionality"""
        email_service = EmailService()
        
        # Test initial state
        assert len(email_service.get_sent_emails()) == 0
        
        # Test setting fail rate
        email_service.set_fail_rate(0.0)  # No failures
        assert email_service.fail_rate == 0.0
        
        # Test clearing emails
        email_service.clear_sent_emails()
        assert len(email_service.get_sent_emails()) == 0


class TestAnalyticsHandler:
    """Test analytics job handler"""
    
    @pytest.mark.asyncio
    async def test_analytics_handler_success(self, analytics_message):
        """Test successful analytics handling"""
        # Mock analytics store
        mock_analytics_store = AsyncMock()
        mock_analytics_store.store_event.return_value = True
        
        handler = AnalyticsHandler(mock_analytics_store)
        result = await handler.handle(analytics_message)
        
        assert result.status == JobStatus.COMPLETED
        assert result.is_success() is True
        assert result.error is None
        assert mock_analytics_store.store_event.called
    
    @pytest.mark.asyncio
    async def test_analytics_handler_failure(self, analytics_message):
        """Test analytics handling failure"""
        # Mock analytics store that fails
        mock_analytics_store = AsyncMock()
        mock_analytics_store.store_event.side_effect = Exception("Database error")
        
        handler = AnalyticsHandler(mock_analytics_store)
        result = await handler.handle(analytics_message)
        
        assert result.status == JobStatus.FAILED
        assert result.is_failure() is True
        assert "Database error" in result.error
    
    @pytest.mark.asyncio
    async def test_analytics_handler_validation_error(self):
        """Test analytics handler with invalid message"""
        # Create invalid message (missing required fields)
        invalid_message = Message(
            id="invalid-msg",
            topic=Topics.ANALYTICS_EVENT,
            payload={"event_name": "test.event"}  # Missing event_data
        )
        
        handler = AnalyticsHandler()
        result = await handler.handle(invalid_message)
        
        assert result.status == JobStatus.FAILED
        assert "Missing required fields" in result.error
    
    def test_analytics_store_mock(self):
        """Test analytics store mock functionality"""
        store = AnalyticsStore()
        
        # Test initial state
        assert store.get_event_count() == 0
        
        # Test setting fail rate
        store.set_fail_rate(0.0)  # No failures
        assert store.fail_rate == 0.0
        
        # Test clearing events
        store.clear_events()
        assert store.get_event_count() == 0


class TestOrderHandler:
    """Test order job handler"""
    
    @pytest.mark.asyncio
    async def test_order_handler_success(self, sample_message):
        """Test successful order handling"""
        # Mock order service
        mock_order_service = AsyncMock()
        mock_order_service.process_order_created.return_value = {
            "order_id": "order-456",
            "status": "processing"
        }
        
        handler = OrderHandler(mock_order_service)
        result = await handler.handle(sample_message)
        
        assert result.status == JobStatus.COMPLETED
        assert result.is_success() is True
        assert result.error is None
        assert mock_order_service.process_order_created.called
    
    @pytest.mark.asyncio
    async def test_order_handler_failure(self, sample_message):
        """Test order handling failure"""
        # Mock order service that fails
        mock_order_service = AsyncMock()
        mock_order_service.process_order_created.side_effect = Exception("Order service error")
        
        handler = OrderHandler(mock_order_service)
        result = await handler.handle(sample_message)
        
        assert result.status == JobStatus.FAILED
        assert result.is_failure() is True
        assert "Order service error" in result.error
    
    @pytest.mark.asyncio
    async def test_order_handler_validation_error(self):
        """Test order handler with invalid message"""
        # Create invalid message (missing required fields)
        invalid_message = Message(
            id="invalid-msg",
            topic=Topics.ORDER_CREATED,
            payload={
                "event_type": "order.created",
                "order_id": "order-456"
                # Missing user_id, amount, currency
            }
        )
        
        handler = OrderHandler()
        result = await handler.handle(invalid_message)
        
        assert result.status == JobStatus.FAILED
        assert "Missing required fields" in result.error
    
    def test_order_service_mock(self):
        """Test order service mock functionality"""
        service = OrderService()
        
        # Test initial state
        assert len(service.get_processed_orders()) == 0
        
        # Test setting fail rate
        service.set_fail_rate(0.0)  # No failures
        assert service.fail_rate == 0.0
        
        # Test clearing orders
        service.clear_processed_orders()
        assert len(service.get_processed_orders()) == 0


class TestKafkaConsumer:
    """Test Kafka consumer"""
    
    @pytest.mark.asyncio
    async def test_consumer_initialization(self, test_config):
        """Test consumer initialization"""
        consumer = KafkaConsumer(test_config)
        assert consumer.config == test_config
        assert consumer.consumer is None
        assert consumer.is_running() is False
    
    @pytest.mark.asyncio
    async def test_consumer_message_processing(self, test_config, sample_message):
        """Test message processing with mocked handler"""
        consumer = KafkaConsumer(test_config)
        
        # Mock handler
        mock_handler = AsyncMock()
        mock_result = JobResult(
            message_id=sample_message.id,
            correlation_id=sample_message.correlation_id,
            status=JobStatus.COMPLETED
        )
        mock_handler.return_value = mock_result
        
        # Test processing
        result = await consumer._process_with_retry(sample_message, mock_handler)
        
        assert result.status == JobStatus.COMPLETED
        assert mock_handler.called


class TestMessageConsumer:
    """Test high-level message consumer"""
    
    @pytest.mark.asyncio
    async def test_message_consumer_handler_registration(self, test_config):
        """Test handler registration"""
        # Mock Kafka consumer
        mock_kafka_consumer = AsyncMock()
        message_consumer = MessageConsumer(mock_kafka_consumer)
        
        # Test handler registration
        handler = EmailHandler()
        message_consumer.register_handler(Topics.EMAIL_NOTIFICATION, handler)
        
        assert Topics.EMAIL_NOTIFICATION in message_consumer.handlers
        assert message_consumer.handlers[Topics.EMAIL_NOTIFICATION] == handler
    
    @pytest.mark.asyncio
    async def test_message_consumer_message_handling(self, test_config, email_message):
        """Test message handling through consumer"""
        # Mock Kafka consumer
        mock_kafka_consumer = AsyncMock()
        message_consumer = MessageConsumer(mock_kafka_consumer)
        
        # Register mock handler
        mock_handler = AsyncMock()
        mock_result = JobResult(
            message_id=email_message.id,
            correlation_id=email_message.correlation_id,
            status=JobStatus.COMPLETED
        )
        mock_handler.handle.return_value = mock_result
        message_consumer.register_handler(email_message.topic, mock_handler)
        
        # Test message handling
        result = await message_consumer._handle_message(email_message)
        
        assert result.status == JobStatus.COMPLETED
        assert mock_handler.handle.called
    
    @pytest.mark.asyncio
    async def test_message_consumer_no_handler(self, test_config, sample_message):
        """Test message handling when no handler is registered"""
        # Mock Kafka consumer
        mock_kafka_consumer = AsyncMock()
        message_consumer = MessageConsumer(mock_kafka_consumer)
        
        # Test message handling without registered handler
        result = await message_consumer._handle_message(sample_message)
        
        assert result.status == JobStatus.FAILED
        assert "No handler registered" in result.error


class TestIntegration:
    """Integration tests for the queueing system"""
    
    @pytest.mark.asyncio
    async def test_producer_consumer_integration(self, test_config):
        """Test producer-consumer integration with mocks"""
        # Create producer
        producer = KafkaProducer(test_config)
        
        # Mock Kafka producer
        mock_kafka_producer = AsyncMock()
        producer.producer = mock_kafka_producer
        producer._is_connected = True
        
        # Create message
        message = Message(
            id="integration-test",
            topic=Topics.EMAIL_NOTIFICATION,
            payload={
                "recipient_email": "test@example.com",
                "subject": "Integration Test",
                "template_name": "test",
                "template_data": {"name": "Test"}
            }
        )
        
        # Test publishing
        success = await producer.publish(message)
        assert success is True
        assert mock_kafka_producer.send_and_wait.called
    
    @pytest.mark.asyncio
    async def test_end_to_end_message_flow(self, test_config):
        """Test end-to-end message flow"""
        # Create message producer
        mock_kafka_producer = AsyncMock()
        mock_kafka_producer.publish.return_value = True
        message_producer = MessageProducer(mock_kafka_producer)
        
        # Publish email notification
        success = await message_producer.publish_email_notification(
            recipient_email="customer@example.com",
            subject="Order Confirmation",
            template_name="order_confirmation",
            template_data={
                "order_id": "order-789",
                "customer_name": "Jane Doe",
                "amount": 149.99,
                "currency": "USD"
            }
        )
        
        assert success is True
        
        # Verify message was published
        assert mock_kafka_producer.publish.called
        call_args = mock_kafka_producer.publish.call_args[0]
        published_message = call_args[0]
        
        assert published_message.topic == Topics.EMAIL_NOTIFICATION
        assert published_message.payload["recipient_email"] == "customer@example.com"
        assert published_message.payload["template_name"] == "order_confirmation"
