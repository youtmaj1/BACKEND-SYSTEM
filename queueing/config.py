"""
Queue Configuration for Kafka and messaging system
"""

import os
from dataclasses import dataclass
from typing import List, Optional


@dataclass
class KafkaConfig:
    """Kafka broker configuration"""
    bootstrap_servers: List[str]
    client_id: str = "backend-system"
    security_protocol: str = "PLAINTEXT"
    sasl_mechanism: Optional[str] = None
    sasl_username: Optional[str] = None
    sasl_password: Optional[str] = None
    
    # Producer settings
    producer_acks: str = "all"  # Wait for all replicas
    producer_retries: int = 3
    producer_batch_size: int = 16384
    producer_linger_ms: int = 10
    
    # Consumer settings
    consumer_group_id: str = "backend-consumers"
    consumer_auto_offset_reset: str = "earliest"
    consumer_enable_auto_commit: bool = False
    consumer_max_poll_records: int = 500
    
    # Retry settings
    max_retries: int = 3
    retry_backoff_seconds: float = 1.0
    retry_max_backoff_seconds: float = 60.0
    
    # Dead letter queue settings
    dlq_suffix: str = ".dlq"
    dlq_enabled: bool = True


@dataclass
class QueueConfig:
    """Overall queue system configuration"""
    kafka: KafkaConfig
    
    # Topic configuration
    default_partitions: int = 3
    default_replication_factor: int = 1
    
    # Processing settings
    worker_concurrency: int = 10
    heartbeat_interval_seconds: int = 30
    processing_timeout_seconds: int = 300
    
    # Monitoring
    metrics_enabled: bool = True
    log_level: str = "INFO"
    
    @classmethod
    def from_env(cls) -> "QueueConfig":
        """Create configuration from environment variables"""
        bootstrap_servers = os.getenv(
            "KAFKA_BOOTSTRAP_SERVERS", 
            "localhost:10092"
        ).split(",")
        
        kafka_config = KafkaConfig(
            bootstrap_servers=bootstrap_servers,
            client_id=os.getenv("KAFKA_CLIENT_ID", "backend-system"),
            security_protocol=os.getenv("KAFKA_SECURITY_PROTOCOL", "PLAINTEXT"),
            sasl_mechanism=os.getenv("KAFKA_SASL_MECHANISM"),
            sasl_username=os.getenv("KAFKA_SASL_USERNAME"),
            sasl_password=os.getenv("KAFKA_SASL_PASSWORD"),
            
            producer_acks=os.getenv("KAFKA_PRODUCER_ACKS", "all"),
            producer_retries=int(os.getenv("KAFKA_PRODUCER_RETRIES", "3")),
            
            consumer_group_id=os.getenv("KAFKA_CONSUMER_GROUP_ID", "backend-consumers"),
            consumer_auto_offset_reset=os.getenv("KAFKA_CONSUMER_AUTO_OFFSET_RESET", "earliest"),
            
            max_retries=int(os.getenv("QUEUE_MAX_RETRIES", "3")),
            retry_backoff_seconds=float(os.getenv("QUEUE_RETRY_BACKOFF_SECONDS", "1.0")),
            retry_max_backoff_seconds=float(os.getenv("QUEUE_RETRY_MAX_BACKOFF_SECONDS", "60.0")),
            
            dlq_enabled=os.getenv("QUEUE_DLQ_ENABLED", "true").lower() == "true",
        )
        
        return cls(
            kafka=kafka_config,
            default_partitions=int(os.getenv("KAFKA_DEFAULT_PARTITIONS", "3")),
            default_replication_factor=int(os.getenv("KAFKA_DEFAULT_REPLICATION_FACTOR", "1")),
            worker_concurrency=int(os.getenv("QUEUE_WORKER_CONCURRENCY", "10")),
            heartbeat_interval_seconds=int(os.getenv("QUEUE_HEARTBEAT_INTERVAL_SECONDS", "30")),
            processing_timeout_seconds=int(os.getenv("QUEUE_PROCESSING_TIMEOUT_SECONDS", "300")),
            metrics_enabled=os.getenv("QUEUE_METRICS_ENABLED", "true").lower() == "true",
            log_level=os.getenv("QUEUE_LOG_LEVEL", "INFO"),
        )


# Global configuration instance
_config: Optional[QueueConfig] = None


def get_config() -> QueueConfig:
    """Get the global queue configuration"""
    global _config
    if _config is None:
        _config = QueueConfig.from_env()
    return _config


def set_config(config: QueueConfig) -> None:
    """Set the global queue configuration"""
    global _config
    _config = config
