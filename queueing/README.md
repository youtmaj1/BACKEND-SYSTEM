# Module 5: Queueing / Async Layer

## Overview

The Queueing/Async Layer provides enterprise-grade asynchronous job processing with Kafka for event streaming and message queuing. This module enables the system to handle time-consuming tasks asynchronously, improving API response times and system resilience.

## Architecture

### Components

```
queueing/
├── __init__.py          # Module exports
├── config.py            # Kafka and queue configuration
├── models.py            # Message and job result models
├── producer.py          # Kafka producer implementation
├── consumer.py          # Kafka consumer with retry logic
└── jobs/               # Job handlers
    ├── __init__.py
    ├── email_handler.py    # Email notification processor
    ├── analytics_handler.py # Analytics event processor
    └── order_handler.py    # Order processing handler
```

### Key Features

- **Kafka Integration**: High-throughput event streaming with aiokafka
- **Producer-Consumer Pattern**: Reliable message publishing and processing
- **Retry Logic**: Exponential backoff with configurable retry limits
- **Dead Letter Queue (DLQ)**: Failed messages isolation for manual review
- **Idempotent Processing**: Safe message reprocessing
- **Monitoring**: Prometheus metrics for observability
- **Job Handlers**: Pluggable processors for different message types

## Configuration

### Environment Variables

```bash
# Kafka Configuration
KAFKA_BOOTSTRAP_SERVERS=localhost:9092
KAFKA_CLIENT_ID=backend-system
KAFKA_CONSUMER_GROUP_ID=backend-consumers
KAFKA_SECURITY_PROTOCOL=PLAINTEXT

# Retry Configuration
QUEUE_MAX_RETRIES=3
QUEUE_RETRY_BACKOFF_SECONDS=1.0
QUEUE_RETRY_MAX_BACKOFF_SECONDS=60.0

# DLQ Configuration
QUEUE_DLQ_ENABLED=true

# Worker Configuration
QUEUE_WORKER_CONCURRENCY=10
QUEUE_PROCESSING_TIMEOUT_SECONDS=300
```

### Topics

| Topic | Description | Partitions |
|-------|-------------|------------|
| `orders.created` | New order events | 3 |
| `users.registered` | User registration events | 3 |
| `notifications.email` | Email notification requests | 3 |
| `analytics.event` | Analytics events | 3 |
| `*.dlq` | Dead letter queues for failed messages | 3 |

## Usage

### Publishing Messages

#### High-Level Producer API

```python
from queueing.producer import get_message_producer

async def example_publish():
    producer = await get_message_producer()
    
    # Publish order created event
    success = await producer.publish_order_created(
        order_id="order-123",
        user_id="user-456",
        amount=99.99,
        currency="USD",
        items=[{"product_id": "prod-1", "quantity": 2}]
    )
    
    # Publish email notification
    success = await producer.publish_email_notification(
        recipient_email="customer@example.com",
        subject="Order Confirmation",
        template_name="order_confirmation",
        template_data={
            "order_id": "order-123",
            "customer_name": "John Doe",
            "amount": 99.99
        }
    )
    
    # Publish analytics event
    success = await producer.publish_analytics_event(
        event_name="order.created",
        event_data={
            "order_id": "order-123",
            "category": "electronics",
            "revenue": 99.99
        },
        user_id="user-456"
    )
```

#### Low-Level Producer API

```python
from queueing.producer import KafkaProducer
from queueing.models import Message, Topics

async def low_level_publish():
    async with KafkaProducer() as producer:
        message = Message(
            id="",  # Auto-generated
            topic=Topics.ORDER_CREATED,
            payload={
                "event_type": "order.created",
                "order_id": "order-123",
                "user_id": "user-456",
                "amount": 99.99
            }
        )
        
        success = await producer.publish(message)
```

### Consuming Messages

#### Running the Worker

```python
# Start queue worker
python queue_worker.py
```

#### Custom Job Handler

```python
from queueing.consumer import JobHandler
from queueing.models import Message, JobResult, JobStatus

class CustomHandler(JobHandler):
    async def handle(self, message: Message) -> JobResult:
        try:
            # Process the message
            payload = message.payload
            
            # Your business logic here
            result = await process_custom_logic(payload)
            
            return JobResult(
                message_id=message.id,
                correlation_id=message.correlation_id,
                status=JobStatus.COMPLETED,
                result=result
            )
            
        except Exception as e:
            return JobResult(
                message_id=message.id,
                correlation_id=message.correlation_id,
                status=JobStatus.FAILED,
                error=str(e)
            )
    
    def get_name(self) -> str:
        return "CustomHandler"

# Register handler
from queueing.consumer import get_message_consumer

async def setup_custom_consumer():
    consumer = await get_message_consumer()
    consumer.register_handler("custom.topic", CustomHandler())
    await consumer.start_consuming(["custom.topic"])
```

## Message Processing Flow

### 1. Message Publishing
```
API Request → Producer → Kafka Topic → Consumer → Job Handler → Result
```

### 2. Retry Logic
```
Failed Message → Retry Queue → Exponential Backoff → Retry Processing
```

### 3. Dead Letter Queue
```
Max Retries Exceeded → DLQ Topic → Manual Review/Recovery
```

## Job Handlers

### Email Handler
Processes email notification requests:
- Validates email data
- Sends emails via SMTP (mocked in demo)
- Supports templates and priorities
- Records sent emails for audit

### Analytics Handler
Processes analytics events:
- Validates event data structure
- Enriches events with metadata
- Stores in analytics data store
- Supports batch processing

### Order Handler
Processes order events:
- Validates order data
- Reserves inventory
- Authorizes payment
- Triggers confirmation emails
- Updates analytics

## Monitoring

### Metrics

The system exposes Prometheus metrics:

```python
# Message processing metrics
queue_messages_published_total{topic, status}
queue_messages_processed_total{topic, status}
queue_message_processing_duration_seconds{topic, handler}

# Consumer metrics
queue_active_consumers{topic}
queue_consumer_lag{topic, partition}
```

### Health Checks

```python
from queueing.consumer import get_consumer

async def health_check():
    consumer = await get_consumer()
    return {
        "queue_healthy": consumer.is_running(),
        "kafka_connected": consumer.producer.is_connected()
    }
```

## Testing

### Running Tests

```bash
# Run all queue tests
pytest tests/test_queue.py -v

# Run simple demo (no Kafka required)
python queue_demo.py --simple

# Run full demo (requires Kafka)
docker-compose -f docker-compose.kafka.yml up -d
python queue_demo.py
```

### Test Coverage

The test suite covers:
- Message serialization/deserialization
- Producer publishing with mocks
- Consumer processing with retry logic
- Job handler functionality
- Error handling and DLQ routing
- Integration scenarios

## Docker Compose Setup

### Start Kafka Infrastructure

```bash
# Start Kafka, Zookeeper, and management UI
docker-compose -f docker-compose.kafka.yml up -d

# View Kafka UI (optional)
open http://localhost:8080
```

### Topics Created Automatically
- All required topics with proper partitions
- DLQ topics for error handling
- System topics for health monitoring

## Error Handling

### Retry Strategy
1. **Immediate Retry**: First failure triggers immediate retry
2. **Exponential Backoff**: Subsequent retries use exponential delay
3. **Max Retries**: Configurable maximum retry attempts
4. **DLQ Routing**: Messages exceeding retries go to DLQ

### Error Types
- **Transient Errors**: Network issues, temporary service unavailability
- **Permanent Errors**: Invalid data format, missing required fields
- **Timeout Errors**: Processing exceeds configured timeout

### Recovery
- DLQ messages can be manually reviewed and replayed
- Failed handlers can be restarted with corrected logic
- Metrics help identify recurring error patterns

## Best Practices

### Message Design
- **Idempotent**: Messages should be safe to process multiple times
- **Immutable**: Avoid modifying message content during processing
- **Correlation IDs**: Always include for request tracing
- **Versioning**: Include schema version for compatibility

### Performance
- **Batch Processing**: Group related operations where possible
- **Parallel Workers**: Scale consumers based on load
- **Partitioning**: Use message keys for ordered processing
- **Monitoring**: Track processing times and error rates

### Security
- **Authentication**: Configure SASL for Kafka if needed
- **Encryption**: Use TLS for data in transit
- **Authorization**: Restrict topic access by consumer group
- **Audit Logging**: Log all message processing activities

## Integration

### With Other Modules

```python
# Integration with API layer
from api.routes import router
from queueing.producer import get_message_producer

@router.post("/orders")
async def create_order(order_data: OrderCreate):
    # Create order in database
    order = await create_order_in_db(order_data)
    
    # Publish async event
    producer = await get_message_producer()
    await producer.publish_order_created(
        order_id=order.id,
        user_id=order.user_id,
        amount=order.amount
    )
    
    return order

# Integration with business logic
from business.services import OrderService
from queueing.models import Message

class AsyncOrderService(OrderService):
    async def process_order(self, order_id: str):
        # Sync processing
        order = await super().process_order(order_id)
        
        # Async notifications
        await self.publish_order_events(order)
        
        return order
```

## Troubleshooting

### Common Issues

1. **Connection Errors**
   ```bash
   # Check Kafka is running
   docker-compose -f docker-compose.kafka.yml ps
   
   # Check network connectivity
   telnet localhost 9092
   ```

2. **High Consumer Lag**
   ```bash
   # Check consumer group status
   kafka-consumer-groups --bootstrap-server localhost:9092 --describe --group backend-consumers
   
   # Scale up workers
   export QUEUE_WORKER_CONCURRENCY=20
   python queue_worker.py
   ```

3. **DLQ Messages**
   ```bash
   # Check DLQ topics
   kafka-topics --bootstrap-server localhost:9092 --list | grep dlq
   
   # Consume DLQ messages for analysis
   kafka-console-consumer --bootstrap-server localhost:9092 --topic orders.created.dlq
   ```

### Debugging

```python
import logging

# Enable debug logging
logging.getLogger('queueing').setLevel(logging.DEBUG)
logging.getLogger('aiokafka').setLevel(logging.DEBUG)

# Check message content
from queueing.models import Message

def debug_message(message: Message):
    print(f"Message ID: {message.id}")
    print(f"Topic: {message.topic}")
    print(f"Payload: {message.payload}")
    print(f"Retry Count: {message.retry_count}")
```

## Deployment

### Production Considerations

1. **Kafka Cluster**: Use multi-broker setup for high availability
2. **Consumer Groups**: Deploy multiple consumer instances
3. **Monitoring**: Set up alerts on key metrics
4. **Backup**: Regular topic data backup
5. **Security**: Enable authentication and encryption

### Scaling

- **Horizontal**: Add more consumer instances
- **Vertical**: Increase worker concurrency per instance  
- **Partitioning**: Increase topic partitions for parallel processing
- **Optimization**: Tune batch sizes and timeouts

---

Module 5 provides a robust foundation for asynchronous processing, enabling the backend system to handle high-throughput scenarios while maintaining reliability and observability.
