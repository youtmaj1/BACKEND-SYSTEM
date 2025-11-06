"""
User Service - Business logic for user management
"""
import re
from typing import List, Optional
from datetime import datetime

from .repositories import IUserRepository, User
from .exceptions import (
    UserAlreadyExistsError,
    UserNotFoundError,
    InvalidUserDataError,
    ValidationError
)
from caching.utils import CacheUtils


class UserService:
    """Service class for user business logic with caching"""
    
    def __init__(self, user_repository: IUserRepository, cache_utils: Optional[CacheUtils] = None):
        self.user_repository = user_repository
        self.cache = cache_utils
        self.cache_ttl = 3600  # 1 hour cache TTL
    
    async def create_user(self, email: str, first_name: str, last_name: str, 
                         phone: Optional[str] = None, password: Optional[str] = None) -> User:
        """
        Create a new user with business rule validation
        
        Args:
            email: User email address
            first_name: User first name
            last_name: User last name
            phone: Optional phone number
            password: Optional password (will use default if not provided)
            
        Returns:
            Created user
            
        Raises:
            UserAlreadyExistsError: If user with email already exists
            InvalidUserDataError: If user data is invalid
            ValidationError: If business rules are violated
        """
        # Validate input data
        self._validate_user_data(email, first_name, last_name, phone)
        
        # Check if user already exists
        existing_user = await self.user_repository.get_by_email(email)
        if existing_user:
            raise UserAlreadyExistsError(email)
        
        # Generate password hash (simple placeholder - use bcrypt in production)
        import hashlib
        password_plain = password or "temp_default_password"
        password_hash = hashlib.sha256(password_plain.encode()).hexdigest()
        
        # Create user entity
        user = User(
            email=email.lower().strip(),
            first_name=first_name.strip(),
            last_name=last_name.strip(),
            phone=phone.strip() if phone else None,
            password_hash=password_hash
        )
        
        # Save to repository
        created_user = await self.user_repository.create(user)
        
        # Cache the created user
        if self.cache:
            await self.cache.set(
                f"user:{created_user.id}",
                created_user,
                ttl=self.cache_ttl
            )
            await self.cache.set(
                f"user:email:{created_user.email}",
                created_user,
                ttl=self.cache_ttl
            )
        
        return created_user
    
    async def get_user(self, user_id: int) -> User:
        """
        Get user by ID with caching
        
        Args:
            user_id: User ID
            
        Returns:
            User entity
            
        Raises:
            UserNotFoundError: If user doesn't exist
        """
        if user_id <= 0:
            raise InvalidUserDataError("user_id", "must be positive")
        
        # Try to get from cache first
        cache_key = f"user:{user_id}"
        if self.cache:
            cached_user = await self.cache.get(cache_key)
            if cached_user:
                return cached_user
        
        # Get from repository
        user = await self.user_repository.get_by_id(user_id)
        if not user:
            raise UserNotFoundError(user_id)
        
        # Cache the result
        if self.cache:
            await self.cache.set(cache_key, user, ttl=self.cache_ttl)
        
        return user
    
    async def get_user_by_email(self, email: str) -> User:
        """
        Get user by email with caching
        
        Args:
            email: User email address
            
        Returns:
            User entity
            
        Raises:
            UserNotFoundError: If user doesn't exist
            InvalidUserDataError: If email is invalid
        """
        if not self._is_valid_email(email):
            raise InvalidUserDataError("email", "invalid email format")
        
        normalized_email = email.lower().strip()
        cache_key = f"user:email:{normalized_email}"
        
        # Try to get from cache first
        if self.cache:
            cached_user = await self.cache.get(cache_key)
            if cached_user:
                return cached_user
        
        # Get from repository
        user = await self.user_repository.get_by_email(normalized_email)
        if not user:
            raise UserNotFoundError(f"User with email '{email}' not found")
        
        # Cache the result
        if self.cache:
            await self.cache.set(cache_key, user, ttl=self.cache_ttl)
            # Also cache by ID for consistency
            await self.cache.set(f"user:{user.id}", user, ttl=self.cache_ttl)
        
        return user
    
    async def update_user(self, user_id: int, email: Optional[str] = None, 
                         first_name: Optional[str] = None, last_name: Optional[str] = None,
                         phone: Optional[str] = None) -> User:
        """
        Update user information with cache invalidation
        
        Args:
            user_id: User ID
            email: New email (optional)
            first_name: New first name (optional)
            last_name: New last name (optional)
            phone: New phone (optional)
            
        Returns:
            Updated user
            
        Raises:
            UserNotFoundError: If user doesn't exist
            UserAlreadyExistsError: If email is already taken
            InvalidUserDataError: If data is invalid
        """
        # Get existing user
        user = await self.get_user(user_id)
        old_email = user.email  # Store old email for cache invalidation
        
        # Validate and update fields
        if email is not None:
            email = email.lower().strip()
            if not self._is_valid_email(email):
                raise InvalidUserDataError("email", "invalid email format")
            
            # Check if email is already taken by another user
            if email != user.email:
                existing_user = await self.user_repository.get_by_email(email)
                if existing_user and existing_user.id != user_id:
                    raise UserAlreadyExistsError(email)
            
            user.email = email
        
        if first_name is not None:
            if not first_name.strip():
                raise InvalidUserDataError("first_name", "cannot be empty")
            user.first_name = first_name.strip()
        
        if last_name is not None:
            if not last_name.strip():
                raise InvalidUserDataError("last_name", "cannot be empty")
            user.last_name = last_name.strip()
        
        if phone is not None:
            if phone and not self._is_valid_phone(phone):
                raise InvalidUserDataError("phone", "invalid phone format")
            user.phone = phone.strip() if phone else None
        
        user.updated_at = datetime.utcnow()
        
        # Update in repository
        updated_user = await self.user_repository.update(user)
        
        # Invalidate and update cache
        if self.cache:
            # Invalidate old caches
            await self.cache.delete(f"user:{user_id}")
            await self.cache.delete(f"user:email:{old_email}")
            
            # If email changed, also invalidate new email cache
            if email and email != old_email:
                await self.cache.delete(f"user:email:{email}")
            
            # Cache the updated user
            await self.cache.set(f"user:{user_id}", updated_user, ttl=self.cache_ttl)
            await self.cache.set(f"user:email:{updated_user.email}", updated_user, ttl=self.cache_ttl)
        
        return updated_user
    
    async def delete_user(self, user_id: int) -> bool:
        """
        Delete a user with cache invalidation
        
        Args:
            user_id: User ID
            
        Returns:
            True if deleted successfully
            
        Raises:
            UserNotFoundError: If user doesn't exist
        """
        # Get user to delete (also for getting email for cache invalidation)
        user = await self.get_user(user_id)
        
        # Delete user from repository
        deleted = await self.user_repository.delete(user_id)
        
        # Invalidate cache
        if deleted and self.cache:
            await self.cache.delete(f"user:{user_id}")
            await self.cache.delete(f"user:email:{user.email}")
        
        return deleted
    
    async def list_users(self, limit: int = 100, offset: int = 0) -> List[User]:
        """
        List users with pagination
        
        Args:
            limit: Maximum number of users to return
            offset: Number of users to skip
            
        Returns:
            List of users
            
        Raises:
            InvalidUserDataError: If pagination parameters are invalid
        """
        if limit <= 0 or limit > 1000:
            raise InvalidUserDataError("limit", "must be between 1 and 1000")
        
        if offset < 0:
            raise InvalidUserDataError("offset", "must be non-negative")
        
        return await self.user_repository.list_all(limit=limit, offset=offset)
    
    async def search_users_by_name(self, name_query: str, limit: int = 100) -> List[User]:
        """
        Search users by name (first or last name)
        
        Args:
            name_query: Name to search for
            limit: Maximum number of results
            
        Returns:
            List of matching users
        """
        if not name_query.strip():
            raise InvalidUserDataError("name_query", "cannot be empty")
        
        # This is a simplified implementation
        # In a real application, this would use database search capabilities
        all_users = await self.user_repository.list_all(limit=1000)
        
        name_query = name_query.lower().strip()
        matching_users = [
            user for user in all_users
            if (name_query in user.first_name.lower() or 
                name_query in user.last_name.lower() or
                name_query in f"{user.first_name} {user.last_name}".lower())
        ]
        
        return matching_users[:limit]
    
    def _validate_user_data(self, email: str, first_name: str, last_name: str, 
                           phone: Optional[str] = None) -> None:
        """Validate user data according to business rules"""
        
        # Email validation
        if not email or not email.strip():
            raise InvalidUserDataError("email", "email is required")
        
        if not self._is_valid_email(email):
            raise InvalidUserDataError("email", "invalid email format")
        
        # Name validation
        if not first_name or not first_name.strip():
            raise InvalidUserDataError("first_name", "first name is required")
        
        if not last_name or not last_name.strip():
            raise InvalidUserDataError("last_name", "last name is required")
        
        if len(first_name.strip()) > 50:
            raise InvalidUserDataError("first_name", "first name too long (max 50 characters)")
        
        if len(last_name.strip()) > 50:
            raise InvalidUserDataError("last_name", "last name too long (max 50 characters)")
        
        # Phone validation (if provided)
        if phone and not self._is_valid_phone(phone):
            raise InvalidUserDataError("phone", "invalid phone format")
        
        # Business rule: Names should contain only letters, spaces, hyphens, and apostrophes
        name_pattern = re.compile(r"^[a-zA-Z\s\-']+$")
        if not name_pattern.match(first_name.strip()):
            raise ValidationError("name_format", "first name contains invalid characters")
        
        if not name_pattern.match(last_name.strip()):
            raise ValidationError("name_format", "last name contains invalid characters")
    
    def _is_valid_email(self, email: str) -> bool:
        """Validate email format"""
        email_pattern = re.compile(
            r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
        )
        return bool(email_pattern.match(email.strip()))
    
    def _is_valid_phone(self, phone: str) -> bool:
        """Validate phone format (simple validation)"""
        # Remove all non-digit characters
        digits_only = re.sub(r'\D', '', phone)
        
        # Check if it has between 10 and 15 digits
        return 10 <= len(digits_only) <= 15
