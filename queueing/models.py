"""
Message and job models for the queueing system
"""

import uuid
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, Optional, Union
from dataclasses import dataclass, asdict
import json


class JobStatus(Enum):
    """Job processing status"""
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    RETRYING = "retrying"
    DEAD_LETTER = "dead_letter"


@dataclass
class Message:
    """Message structure for queue communication"""
    id: str
    topic: str
    payload: Dict[str, Any]
    correlation_id: Optional[str] = None
    timestamp: Optional[datetime] = None
    retry_count: int = 0
    max_retries: int = 3
    headers: Optional[Dict[str, str]] = None
    
    def __post_init__(self):
        if not self.id:
            self.id = str(uuid.uuid4())
        if not self.correlation_id:
            self.correlation_id = str(uuid.uuid4())
        if not self.timestamp:
            self.timestamp = datetime.now(timezone.utc)
        if not self.headers:
            self.headers = {}
    
    def to_json(self) -> str:
        """Serialize message to JSON string"""
        data = asdict(self)
        # Convert datetime to ISO string
        if self.timestamp:
            data['timestamp'] = self.timestamp.isoformat()
        # Handle nested datetime objects in payload
        if isinstance(data.get('payload'), dict):
            for key, value in data['payload'].items():
                if isinstance(value, datetime):
                    data['payload'][key] = value.isoformat()
        return json.dumps(data)
    
    @classmethod
    def from_json(cls, json_str: str) -> "Message":
        """Deserialize message from JSON string"""
        data = json.loads(json_str)
        # Convert ISO string back to datetime
        if data.get('timestamp'):
            data['timestamp'] = datetime.fromisoformat(data['timestamp'].replace('Z', '+00:00'))
        # Handle nested datetime objects in payload
        if isinstance(data.get('payload'), dict):
            for key, value in data['payload'].items():
                if isinstance(value, str) and 'T' in value and ('Z' in value or '+' in value):
                    try:
                        data['payload'][key] = datetime.fromisoformat(value.replace('Z', '+00:00'))
                    except ValueError:
                        pass  # Keep as string if not a valid datetime
        return cls(**data)
    
    def increment_retry(self) -> "Message":
        """Create a new message with incremented retry count"""
        return Message(
            id=self.id,
            topic=self.topic,
            payload=self.payload,
            correlation_id=self.correlation_id,
            timestamp=self.timestamp,
            retry_count=self.retry_count + 1,
            max_retries=self.max_retries,
            headers=self.headers.copy() if self.headers else None
        )
    
    def should_retry(self) -> bool:
        """Check if message should be retried"""
        return self.retry_count < self.max_retries
    
    def get_dlq_topic(self) -> str:
        """Get dead letter queue topic name"""
        return f"{self.topic}.dlq"


@dataclass
class JobResult:
    """Result of job processing"""
    message_id: str
    correlation_id: str
    status: JobStatus
    result: Optional[Any] = None
    error: Optional[str] = None
    processing_time_seconds: Optional[float] = None
    timestamp: Optional[datetime] = None
    retry_count: int = 0
    
    def __post_init__(self):
        if not self.timestamp:
            self.timestamp = datetime.now(timezone.utc)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for logging/metrics"""
        data = asdict(self)
        if self.timestamp:
            data['timestamp'] = self.timestamp.isoformat()
        data['status'] = self.status.value
        return data
    
    def is_success(self) -> bool:
        """Check if job was successful"""
        return self.status == JobStatus.COMPLETED
    
    def is_failure(self) -> bool:
        """Check if job failed"""
        return self.status in [JobStatus.FAILED, JobStatus.DEAD_LETTER]


@dataclass
class EventPayload:
    """Base class for event payloads"""
    event_type: str
    source: str = "backend-system"
    timestamp: Optional[datetime] = None
    
    def __post_init__(self):
        if not self.timestamp:
            self.timestamp = datetime.now(timezone.utc)


@dataclass
class OrderCreatedPayload:
    """Payload for order created events"""
    order_id: str
    user_id: str
    amount: float
    currency: str = "USD"
    items: Optional[list] = None
    event_type: str = "order.created"
    source: str = "backend-system"
    timestamp: Optional[datetime] = None
    
    def __post_init__(self):
        self.event_type = "order.created"
        if not self.timestamp:
            self.timestamp = datetime.now(timezone.utc)


@dataclass
class UserRegisteredPayload:
    """Payload for user registered events"""
    user_id: str
    email: str
    username: str
    registration_source: str = "web"
    event_type: str = "user.registered"
    source: str = "backend-system"
    timestamp: Optional[datetime] = None
    
    def __post_init__(self):
        self.event_type = "user.registered"
        if not self.timestamp:
            self.timestamp = datetime.now(timezone.utc)


@dataclass
class EmailNotificationPayload:
    """Payload for email notification events"""
    recipient_email: str
    subject: str
    template_name: str
    template_data: Dict[str, Any]
    priority: str = "normal"  # low, normal, high
    event_type: str = "notification.email"
    source: str = "backend-system"
    timestamp: Optional[datetime] = None
    
    def __post_init__(self):
        self.event_type = "notification.email"
        if not self.timestamp:
            self.timestamp = datetime.now(timezone.utc)


# Topic constants
class Topics:
    """Standard topic names"""
    ORDER_CREATED = "orders.created"
    USER_REGISTERED = "users.registered"
    EMAIL_NOTIFICATION = "notifications.email"
    ANALYTICS_EVENT = "analytics.event"
    
    # System topics
    HEALTH_CHECK = "system.health_check"
    WORKER_HEARTBEAT = "system.worker_heartbeat"
    
    @classmethod
    def get_dlq_topic(cls, topic: str) -> str:
        """Get dead letter queue topic for a given topic"""
        return f"{topic}.dlq"
    
    @classmethod
    def get_retry_topic(cls, topic: str) -> str:
        """Get retry topic for a given topic"""
        return f"{topic}.retry"
