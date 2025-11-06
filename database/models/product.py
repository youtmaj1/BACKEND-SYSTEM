"""
Product ORM Model
Handles product catalog with inventory management
"""
from sqlalchemy import Column, Integer, String, Text, DateTime, Boolean, Index, ARRAY, Numeric
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.postgresql import UUID, TSVECTOR
from datetime import datetime, UTC
from decimal import Decimal
import uuid
from database.database import Base


class Product(Base):
    """
    Product model for e-commerce catalog
    
    Fields:
    - id: Primary key
    - sku: Stock Keeping Unit (unique identifier)
    - name: Product name
    - description: Product description
    - category: Product category
    - price: Product price (stored as Decimal for precision)
    - stock_quantity: Available inventory
    - is_active: Product availability status
    - tags: Array of search tags
    - search_vector: Full-text search vector (PostgreSQL-specific)
    - created_at: Product creation timestamp
    - updated_at: Last update timestamp
    """
    
    __tablename__ = "products"
    
    # Primary key
    id = Column(Integer, primary_key=True, index=True)
    
    # Product identification
    sku = Column(String(50), unique=True, nullable=False, index=True)
    name = Column(String(255), nullable=False, index=True)
    description = Column(Text, nullable=True)
    category = Column(String(100), nullable=False, index=True)
    
    # Pricing and inventory
    price = Column(Numeric(10, 2), nullable=False)  # Precise decimal for money
    stock_quantity = Column(Integer, nullable=False, default=0)
    reserved_stock = Column(Integer, nullable=False, default=0)  # For pending orders
    
    # Product status
    is_active = Column(Boolean, default=True, nullable=False, index=True)
    
    # Search optimization
    tags = Column(ARRAY(String), nullable=True)  # PostgreSQL array for tags
    search_vector = Column(TSVECTOR, nullable=True)  # Full-text search
    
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
    order_items = relationship("OrderItem", back_populates="product", lazy="select")
    
    # Indexes for performance
    __table_args__ = (
        Index('idx_products_category_active', 'category', 'is_active'),
        Index('idx_products_price_range', 'price'),
        Index('idx_products_stock', 'stock_quantity'),
        Index('idx_products_search', 'search_vector', postgresql_using='gin'),  # GIN index for full-text search
        Index('idx_products_tags', 'tags', postgresql_using='gin'),  # GIN index for array search
        Index('idx_products_created_at', 'created_at'),
        Index('idx_products_name_category', 'name', 'category'),
    )
    
    def __repr__(self) -> str:
        return f"<Product(id={self.id}, sku='{self.sku}', name='{self.name}', stock={self.available_stock})>"
    
    @property
    def available_stock(self) -> int:
        """Return available stock (total - reserved)"""
        return max(0, self.stock_quantity - self.reserved_stock)
    
    @property
    def is_in_stock(self) -> bool:
        """Check if product is in stock"""
        return self.available_stock > 0
    
    @property
    def price_display(self) -> str:
        """Return formatted price for display"""
        return f"${self.price:.2f}"
    
    def can_reserve(self, quantity: int) -> bool:
        """Check if we can reserve the specified quantity"""
        return self.available_stock >= quantity
    
    def reserve_stock(self, quantity: int) -> bool:
        """Reserve stock for an order"""
        if self.can_reserve(quantity):
            self.reserved_stock += quantity
            return True
        return False
    
    def release_stock(self, quantity: int) -> None:
        """Release reserved stock"""
        self.reserved_stock = max(0, self.reserved_stock - quantity)
    
    def reduce_stock(self, quantity: int) -> bool:
        """Reduce actual stock (when order is fulfilled)"""
        if self.stock_quantity >= quantity:
            self.stock_quantity -= quantity
            self.reserved_stock = max(0, self.reserved_stock - quantity)
            return True
        return False
    
    def to_dict(self) -> dict:
        """Convert to dictionary"""
        return {
            "id": self.id,
            "sku": self.sku,
            "name": self.name,
            "description": self.description,
            "category": self.category,
            "price": float(self.price),
            "stock_quantity": self.stock_quantity,
            "reserved_stock": self.reserved_stock,
            "available_stock": self.available_stock,
            "is_active": self.is_active,
            "is_in_stock": self.is_in_stock,
            "tags": self.tags,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
