"""
Order Repository Implementation
Handles order processing with complex business logic
"""
from typing import Optional, List, Dict, Any
from sqlalchemy import select, and_, or_, func
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession
from decimal import Decimal
from database.models.order import Order, OrderItem, OrderStatus
from database.models.user import User
from database.models.product import Product
from database.repositories.base import BaseRepository
from logic.services.repositories import IOrderRepository
from logic.services.repositories import Order as OrderEntity, OrderItem as OrderItemEntity
from logic.services.exceptions import OrderNotFoundError, UserNotFoundError, ProductNotFoundError


class OrderRepository(BaseRepository[Order], IOrderRepository):
    """
    Order repository implementing the IOrderRepository interface
    Provides order-specific database operations
    """
    
    def __init__(self, session: AsyncSession):
        super().__init__(Order, session)
    
    async def create_order(
        self,
        user_id: int,
        items: List[Dict[str, Any]],
        notes: Optional[str] = None
    ) -> OrderEntity:
        """
        Create a new order with items
        items format: [{"product_id": int, "quantity": int}, ...]
        """
        # Verify user exists
        user_result = await self.session.execute(
            select(User).where(User.id == user_id)
        )
        if not user_result.scalar_one_or_none():
            raise UserNotFoundError(f"User with ID {user_id} not found")
        
        # Create order
        db_order = await self.create(
            user_id=user_id,
            status=OrderStatus.PENDING,
            total_amount=Decimal('0'),
            notes=notes
        )
        
        # Create order items
        total_amount = Decimal('0')
        for item_data in items:
            product_id = item_data["product_id"]
            quantity = item_data["quantity"]
            
            # Get product
            product_result = await self.session.execute(
                select(Product).where(Product.id == product_id)
            )
            product = product_result.scalar_one_or_none()
            if not product:
                raise ProductNotFoundError(f"Product with ID {product_id} not found")
            
            # Create order item
            unit_price = product.price
            total_price = quantity * unit_price
            
            order_item = OrderItem(
                order_id=db_order.id,
                product_id=product_id,
                quantity=quantity,
                unit_price=unit_price,
                total_price=total_price
            )
            
            self.session.add(order_item)
            total_amount += total_price
        
        # Update order total
        db_order.total_amount = total_amount
        await self.session.flush()
        
        # Refresh to get all relationships
        await self.session.refresh(db_order)
        
        return await self._to_entity_with_items(db_order)
    
    async def get_by_id(self, order_id: int) -> Optional[OrderEntity]:
        """Get order by ID with items"""
        result = await self.session.execute(
            select(Order)
            .options(selectinload(Order.items).selectinload(OrderItem.product))
            .where(Order.id == order_id)
        )
        db_order = result.scalar_one_or_none()
        
        if not db_order:
            return None
        
        return await self._to_entity_with_items(db_order)
    
    async def list_by_user(
        self,
        user_id: int,
        skip: int = 0,
        limit: int = 100,
        status: Optional[str] = None
    ) -> List[OrderEntity]:
        """List orders for a specific user"""
        query = (
            select(Order)
            .options(selectinload(Order.items).selectinload(OrderItem.product))
            .where(Order.user_id == user_id)
        )
        
        # Filter by status if provided
        if status:
            try:
                order_status = OrderStatus(status)
                query = query.where(Order.status == order_status)
            except ValueError:
                # Invalid status, return empty list
                return []
        
        # Apply ordering and pagination
        query = query.order_by(Order.created_at.desc()).offset(skip).limit(limit)
        
        result = await self.session.execute(query)
        db_orders = result.scalars().all()
        
        return [await self._to_entity_with_items(order) for order in db_orders]
    
    async def list_orders(
        self,
        skip: int = 0,
        limit: int = 100,
        status: Optional[str] = None,
        user_id: Optional[int] = None
    ) -> List[OrderEntity]:
        """List all orders with optional filtering"""
        query = (
            select(Order)
            .options(selectinload(Order.items).selectinload(OrderItem.product))
        )
        
        # Apply filters
        conditions = []
        if status:
            try:
                order_status = OrderStatus(status)
                conditions.append(Order.status == order_status)
            except ValueError:
                return []
        
        if user_id:
            conditions.append(Order.user_id == user_id)
        
        if conditions:
            query = query.where(and_(*conditions))
        
        # Apply ordering and pagination
        query = query.order_by(Order.created_at.desc()).offset(skip).limit(limit)
        
        result = await self.session.execute(query)
        db_orders = result.scalars().all()
        
        return [await self._to_entity_with_items(order) for order in db_orders]
    
    async def update_status(self, order_id: int, status: str) -> Optional[OrderEntity]:
        """Update order status"""
        db_order = await self.session.execute(
            select(Order).where(Order.id == order_id)
        )
        order = db_order.scalar_one_or_none()
        
        if not order:
            return None
        
        try:
            new_status = OrderStatus(status)
            order.status = new_status
            await self.session.flush()
            await self.session.refresh(order)
            
            return await self._to_entity_with_items(order)
        except ValueError:
            return None
    
    async def add_order_item(
        self,
        order_id: int,
        product_id: int,
        quantity: int
    ) -> Optional[OrderEntity]:
        """Add item to existing order"""
        # Get order
        order_result = await self.session.execute(
            select(Order).where(Order.id == order_id)
        )
        order = order_result.scalar_one_or_none()
        if not order:
            return None
        
        # Get product
        product_result = await self.session.execute(
            select(Product).where(Product.id == product_id)
        )
        product = product_result.scalar_one_or_none()
        if not product:
            return None
        
        # Create order item
        unit_price = product.price
        total_price = quantity * unit_price
        
        order_item = OrderItem(
            order_id=order_id,
            product_id=product_id,
            quantity=quantity,
            unit_price=unit_price,
            total_price=total_price
        )
        
        self.session.add(order_item)
        
        # Update order total
        order.total_amount += total_price
        await self.session.flush()
        
        # Refresh to get updated relationships
        await self.session.refresh(order)
        
        return await self._to_entity_with_items(order)
    
    async def remove_order_item(self, order_id: int, item_id: int) -> Optional[OrderEntity]:
        """Remove item from order"""
        # Get order item
        item_result = await self.session.execute(
            select(OrderItem).where(
                and_(OrderItem.id == item_id, OrderItem.order_id == order_id)
            )
        )
        order_item = item_result.scalar_one_or_none()
        
        if not order_item:
            return None
        
        # Get order
        order_result = await self.session.execute(
            select(Order).where(Order.id == order_id)
        )
        order = order_result.scalar_one_or_none()
        
        if not order:
            return None
        
        # Update order total
        order.total_amount -= order_item.total_price
        
        # Remove item
        await self.session.delete(order_item)
        await self.session.flush()
        
        # Refresh order
        await self.session.refresh(order)
        
        return await self._to_entity_with_items(order)
    
    async def get_order_statistics(
        self,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None
    ) -> Dict[str, Any]:
        """Get order statistics"""
        query = select(
            func.count(Order.id).label('total_orders'),
            func.sum(Order.total_amount).label('total_revenue'),
            func.avg(Order.total_amount).label('average_order_value')
        )
        
        # Add date filters if provided
        conditions = []
        if start_date:
            conditions.append(Order.created_at >= start_date)
        if end_date:
            conditions.append(Order.created_at <= end_date)
        
        if conditions:
            query = query.where(and_(*conditions))
        
        result = await self.session.execute(query)
        stats = result.first()
        
        return {
            "total_orders": stats.total_orders or 0,
            "total_revenue": float(stats.total_revenue or 0),
            "average_order_value": float(stats.average_order_value or 0)
        }
    
    async def get_orders_by_status(self) -> Dict[str, int]:
        """Get order count by status"""
        result = await self.session.execute(
            select(Order.status, func.count(Order.id))
            .group_by(Order.status)
        )
        
        status_counts = {}
        for status, count in result.all():
            status_counts[status.value] = count
        
        return status_counts
    
    async def _to_entity_with_items(self, db_order: Order) -> OrderEntity:
        """Convert database model to domain entity with items"""
        # Load items if not already loaded
        if not db_order.items:
            items_result = await self.session.execute(
                select(OrderItem)
                .options(selectinload(OrderItem.product))
                .where(OrderItem.order_id == db_order.id)
            )
            db_order.items = items_result.scalars().all()
        
        # Convert items
        items = []
        for db_item in db_order.items:
            item_entity = OrderItemEntity(
                product_id=db_item.product_id,
                quantity=db_item.quantity,
                unit_price=float(db_item.unit_price)
            )
            items.append(item_entity)
        
        return OrderEntity(
            id=db_order.id,
            user_id=db_order.user_id,
            status=db_order.status.value,
            items=items,
            notes=db_order.notes,
            total_amount=float(db_order.total_amount),
            created_at=db_order.created_at,
            updated_at=db_order.updated_at
        )
