"""
Queueing / Async Layer for Backend System

This module provides:
- Kafka producer for publishing messages
- Consumer workers for processing messages
- Job handlers for specific business logic
- Retry mechanisms with exponential backoff
- Dead letter queue handling
- Monitoring and metrics
"""

from .producer import KafkaProducer, MessageProducer
from .consumer import KafkaConsumer, MessageConsumer
from .config import QueueConfig
from .models import Message, JobResult, JobStatus

__all__ = [
    "KafkaProducer",
    "MessageProducer", 
    "KafkaConsumer",
    "MessageConsumer",
    "QueueConfig",
    "Message",
    "JobResult",
    "JobStatus",
]
