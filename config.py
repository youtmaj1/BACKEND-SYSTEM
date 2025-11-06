"""
Application Configuration
"""
import os
from typing import Optional
from pydantic_settings import BaseSettings


class DatabaseConfig(BaseSettings):
    """Database configuration"""
    host: str = "localhost"
    port: int = 6432
    name: str = "backend_system"
    user: str = "postgres"
    password: str = "postgres"
    
    @property
    def url(self) -> str:
        return f"postgresql://{self.user}:{self.password}@{self.host}:{self.port}/{self.name}"
    
    class Config:
        env_prefix = "DB_"


class RedisConfig(BaseSettings):
    """Redis configuration"""
    host: str = "localhost"
    port: int = 7379
    password: Optional[str] = None
    database: int = 0
    
    class Config:
        env_prefix = "REDIS_"


class AppConfig(BaseSettings):
    """Application configuration"""
    title: str = "Scalable Backend System"
    version: str = "1.0.0"
    debug: bool = False
    
    # Database settings
    database: DatabaseConfig = DatabaseConfig()
    
    # Redis settings
    redis: RedisConfig = RedisConfig()
    
    class Config:
        env_file = ".env"


# Global configuration instance
config = AppConfig()
