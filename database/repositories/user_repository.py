"""
User Repository Implementation
Handles user data operations with authentication support
"""
from typing import Optional, List
from sqlalchemy import select, and_, or_
from sqlalchemy.ext.asyncio import AsyncSession
from database.models.user import User
from database.repositories.base import BaseRepository
from logic.services.repositories import IUserRepository
from logic.services.repositories import User as UserEntity
from logic.services.exceptions import UserNotFoundError, UserAlreadyExistsError


class UserRepository(BaseRepository[User], IUserRepository):
    """
    User repository implementing the IUserRepository interface
    Provides user-specific database operations
    """
    
    def __init__(self, session: AsyncSession):
        super().__init__(User, session)
    
    async def create_user(
        self,
        email: str,
        first_name: str,
        last_name: str,
        password_hash: str,
        phone: Optional[str] = None
    ) -> UserEntity:
        """
        Create a new user
        Raises UserAlreadyExistsError if email already exists
        """
        # Check if user already exists
        existing_user = await self.get_by_email(email)
        if existing_user:
            raise UserAlreadyExistsError(f"User with email '{email}' already exists")
        
        # Create new user
        db_user = await self.create(
            email=email,
            first_name=first_name,
            last_name=last_name,
            password_hash=password_hash,
            phone=phone
        )
        
        return self._to_entity(db_user)
    
    async def get_by_id(self, user_id: int) -> Optional[UserEntity]:
        """Get user by ID"""
        db_user = await super().get_by_id(user_id)
        return self._to_entity(db_user) if db_user else None
    
    async def get_by_email(self, email: str) -> Optional[UserEntity]:
        """Get user by email address"""
        result = await self.session.execute(
            select(User).where(User.email == email)
        )
        db_user = result.scalar_one_or_none()
        return self._to_entity(db_user) if db_user else None
    
    async def update_user(
        self,
        user_id: int,
        email: Optional[str] = None,
        first_name: Optional[str] = None,
        last_name: Optional[str] = None,
        phone: Optional[str] = None,
        password_hash: Optional[str] = None
    ) -> Optional[UserEntity]:
        """
        Update user information
        Raises UserAlreadyExistsError if email already exists for another user
        """
        # Check if user exists
        db_user = await super().get_by_id(user_id)
        if not db_user:
            return None
        
        # Check email uniqueness if email is being updated
        if email and email != db_user.email:
            existing_user = await self.get_by_email(email)
            if existing_user:
                raise UserAlreadyExistsError(f"User with email '{email}' already exists")
        
        # Update user
        update_data = {}
        if email is not None:
            update_data['email'] = email
        if first_name is not None:
            update_data['first_name'] = first_name
        if last_name is not None:
            update_data['last_name'] = last_name
        if phone is not None:
            update_data['phone'] = phone
        if password_hash is not None:
            update_data['password_hash'] = password_hash
        
        updated_user = await super().update(user_id, **update_data)
        return self._to_entity(updated_user) if updated_user else None
    
    async def delete_user(self, user_id: int) -> bool:
        """Delete user by ID"""
        return await super().delete(user_id)
    
    async def list_users(
        self,
        skip: int = 0,
        limit: int = 100,
        active_only: bool = True
    ) -> List[UserEntity]:
        """List users with pagination"""
        filters = {}
        if active_only:
            filters['is_active'] = True
        
        db_users = await super().get_all(
            skip=skip,
            limit=limit,
            filters=filters,
            order_by='created_at'
        )
        
        return [self._to_entity(user) for user in db_users]
    
    async def search_users(self, search_term: str, limit: int = 50) -> List[UserEntity]:
        """
        Search users by name or email
        """
        search_pattern = f"%{search_term.lower()}%"
        
        result = await self.session.execute(
            select(User).where(
                or_(
                    User.email.ilike(search_pattern),
                    User.first_name.ilike(search_pattern),
                    User.last_name.ilike(search_pattern)
                )
            ).limit(limit)
        )
        
        db_users = result.scalars().all()
        return [self._to_entity(user) for user in db_users]
    
    async def activate_user(self, user_id: int) -> Optional[UserEntity]:
        """Activate user account"""
        updated_user = await super().update(user_id, is_active=True)
        return self._to_entity(updated_user) if updated_user else None
    
    async def deactivate_user(self, user_id: int) -> Optional[UserEntity]:
        """Deactivate user account"""
        updated_user = await super().update(user_id, is_active=False)
        return self._to_entity(updated_user) if updated_user else None
    
    async def verify_user(self, user_id: int) -> Optional[UserEntity]:
        """Mark user as verified"""
        updated_user = await super().update(user_id, is_verified=True)
        return self._to_entity(updated_user) if updated_user else None
    
    def _to_entity(self, db_user: User) -> UserEntity:
        """Convert database model to domain entity"""
        return UserEntity(
            id=db_user.id,
            email=db_user.email,
            first_name=db_user.first_name,
            last_name=db_user.last_name,
            phone=db_user.phone,
            created_at=db_user.created_at,
            updated_at=db_user.updated_at
        )
