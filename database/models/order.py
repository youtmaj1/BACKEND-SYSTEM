"""
Order ORM Models
Handles order processing with order items
"""
from sqlalchemy import Column, Integer, String, Text, DateTime, Boolean, ForeignKey, Index, Numeric, Enum
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
from decimal import Decimal
from enum import Enum as PyEnum
from typing import List
from database.database import Base


class OrderStatus(PyEnum):
    """Order status enumeration"""
    PENDING = "pending"
    CONFIRMED = "confirmed"
    SHIPPED = "shipped"
    DELIVERED = "delivered"
    CANCELLED = "cancelled"


class Order(Base):
    """
    Order model for e-commerce transactions
    
    Fields:
    - id: Primary key
    - user_id: Foreign key to User
    - status: Order status (pending, confirmed, shipped, delivered, cancelled)
    - total_amount: Total order amount
    - notes: Optional order notes
    - created_at: Order creation timestamp
    - updated_at: Last update timestamp
    """
    
    __tablename__ = "orders"
    
    # Primary key
    id = Column(Integer, primary_key=True, index=True)
    
    # Foreign keys
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    
    # Order details
    status = Column(
        Enum(OrderStatus, name="order_status_enum"),
        nullable=False,
        default=OrderStatus.PENDING,
        index=True
    )
    total_amount = Column(Numeric(10, 2), nullable=False, default=0)
    notes = Column(Text, nullable=True)
    
    # Metadata
    created_at = Column(
        DateTime(timezone=True), 
        server_default=func.now(), 
        nullable=False
    )
    updated_at = Column(
        DateTime(timezone=True), 
        server_default=func.now(), 
        onupdate=func.now(), 
        nullable=False
    )
    
    # Relationships
    user = relationship("User", back_populates="orders", lazy="select")
    items = relationship("OrderItem", back_populates="order", lazy="select", cascade="all, delete-orphan")
    
    # Indexes for performance
    __table_args__ = (
        Index('idx_orders_user_status', 'user_id', 'status'),
        Index('idx_orders_created_at', 'created_at'),
        Index('idx_orders_status_created', 'status', 'created_at'),
        Index('idx_orders_total_amount', 'total_amount'),
    )
    
    def __repr__(self) -> str:
        return f"<Order(id={self.id}, user_id={self.user_id}, status={self.status.value}, total=${self.total_amount})>"
    
    @property
    def total_display(self) -> str:
        """Return formatted total for display"""
        return f"${self.total_amount:.2f}"
    
    @property
    def item_count(self) -> int:
        """Return total number of items in order"""
        return sum(item.quantity for item in self.items)
    
    def calculate_total(self) -> Decimal:
        """Calculate total amount from order items"""
        total = sum(item.total_price for item in self.items)
        self.total_amount = total
        return total
    
    def can_transition_to(self, new_status: OrderStatus) -> bool:
        """Check if status transition is valid"""
        valid_transitions = {
            OrderStatus.PENDING: [OrderStatus.CONFIRMED, OrderStatus.CANCELLED],
            OrderStatus.CONFIRMED: [OrderStatus.SHIPPED, OrderStatus.CANCELLED],
            OrderStatus.SHIPPED: [OrderStatus.DELIVERED],
            OrderStatus.DELIVERED: [],  # Final state
            OrderStatus.CANCELLED: [],  # Final state
        }
        return new_status in valid_transitions.get(self.status, [])
    
    def to_dict(self) -> dict:
        """Convert to dictionary"""
        return {
            "id": self.id,
            "user_id": self.user_id,
            "status": self.status.value,
            "total_amount": float(self.total_amount),
            "notes": self.notes,
            "item_count": self.item_count,
            "items": [item.to_dict() for item in self.items] if self.items else [],
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class OrderItem(Base):
    """
    Order item model for individual products in an order
    
    Fields:
    - id: Primary key
    - order_id: Foreign key to Order
    - product_id: Foreign key to Product
    - quantity: Number of units ordered
    - unit_price: Price per unit at time of order
    - total_price: Total price for this item (quantity * unit_price)
    """
    
    __tablename__ = "order_items"
    
    # Primary key
    id = Column(Integer, primary_key=True, index=True)
    
    # Foreign keys
    order_id = Column(Integer, ForeignKey("orders.id"), nullable=False, index=True)
    product_id = Column(Integer, ForeignKey("products.id"), nullable=False, index=True)
    
    # Item details
    quantity = Column(Integer, nullable=False)
    unit_price = Column(Numeric(10, 2), nullable=False)  # Price at time of order
    total_price = Column(Numeric(10, 2), nullable=False)  # quantity * unit_price
    
    # Metadata
    created_at = Column(
        DateTime(timezone=True), 
        server_default=func.now(), 
        nullable=False
    )
    
    # Relationships
    order = relationship("Order", back_populates="items", lazy="select")
    product = relationship("Product", back_populates="order_items", lazy="select")
    
    # Indexes for performance
    __table_args__ = (
        Index('idx_order_items_order_id', 'order_id'),
        Index('idx_order_items_product_id', 'product_id'),
        Index('idx_order_items_order_product', 'order_id', 'product_id'),
    )
    
    def __repr__(self) -> str:
        return f"<OrderItem(id={self.id}, order_id={self.order_id}, product_id={self.product_id}, qty={self.quantity})>"
    
    def calculate_total(self) -> Decimal:
        """Calculate total price from quantity and unit price"""
        self.total_price = self.quantity * self.unit_price
        return self.total_price
    
    def to_dict(self) -> dict:
        """Convert to dictionary"""
        return {
            "id": self.id,
            "order_id": self.order_id,
            "product_id": self.product_id,
            "quantity": self.quantity,
            "unit_price": float(self.unit_price),
            "total_price": float(self.total_price),
            "product": self.product.to_dict() if self.product else None,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
