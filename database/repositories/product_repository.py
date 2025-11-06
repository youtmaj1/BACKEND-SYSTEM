"""
Product Repository Implementation
Handles product catalog operations with inventory management
"""
from typing import Optional, List
from sqlalchemy import select, and_, or_, func, text
from sqlalchemy.ext.asyncio import AsyncSession
from decimal import Decimal
from database.models.product import Product
from database.repositories.base import BaseRepository
from logic.services.repositories import IProductRepository
from logic.services.repositories import Product as ProductEntity
from logic.services.exceptions import ProductNotFoundError, ProductAlreadyExistsError


class ProductRepository(BaseRepository[Product], IProductRepository):
    """
    Product repository implementing the IProductRepository interface
    Provides product-specific database operations
    """
    
    def __init__(self, session: AsyncSession):
        super().__init__(Product, session)
    
    async def create_product(
        self,
        name: str,
        price: float,
        category: str,
        stock_quantity: int = 0,
        description: Optional[str] = None,
        sku: Optional[str] = None,
        tags: Optional[List[str]] = None
    ) -> ProductEntity:
        """
        Create a new product
        Raises ProductAlreadyExistsError if name already exists
        """
        # Check if product name already exists
        existing_product = await self.get_by_name(name)
        if existing_product:
            raise ProductAlreadyExistsError(f"Product with name '{name}' already exists")
        
        # Generate SKU if not provided
        if not sku:
            sku = await self._generate_sku(name, category)
        
        # Create new product
        db_product = await self.create(
            name=name,
            sku=sku,
            price=Decimal(str(price)),
            category=category,
            stock_quantity=stock_quantity,
            description=description,
            tags=tags
        )
        
        # Update search vector for full-text search
        await self._update_search_vector(db_product.id)
        
        return self._to_entity(db_product)
    
    async def get_by_id(self, product_id: int) -> Optional[ProductEntity]:
        """Get product by ID"""
        db_product = await super().get_by_id(product_id)
        return self._to_entity(db_product) if db_product else None
    
    async def get_by_name(self, name: str) -> Optional[ProductEntity]:
        """Get product by name"""
        result = await self.session.execute(
            select(Product).where(Product.name == name)
        )
        db_product = result.scalar_one_or_none()
        return self._to_entity(db_product) if db_product else None
    
    async def get_by_sku(self, sku: str) -> Optional[ProductEntity]:
        """Get product by SKU"""
        result = await self.session.execute(
            select(Product).where(Product.sku == sku)
        )
        db_product = result.scalar_one_or_none()
        return self._to_entity(db_product) if db_product else None
    
    async def list_products(
        self,
        skip: int = 0,
        limit: int = 100,
        category: Optional[str] = None,
        active_only: bool = True,
        in_stock_only: bool = False
    ) -> List[ProductEntity]:
        """List products with filtering and pagination"""
        query = select(Product)
        
        # Apply filters
        conditions = []
        if active_only:
            conditions.append(Product.is_active == True)
        if category:
            conditions.append(Product.category == category)
        if in_stock_only:
            conditions.append(Product.stock_quantity > Product.reserved_stock)
        
        if conditions:
            query = query.where(and_(*conditions))
        
        # Apply ordering and pagination
        query = query.order_by(Product.created_at.desc()).offset(skip).limit(limit)
        
        result = await self.session.execute(query)
        db_products = result.scalars().all()
        
        return [self._to_entity(product) for product in db_products]
    
    async def search_products(
        self,
        search_term: str,
        category: Optional[str] = None,
        min_price: Optional[float] = None,
        max_price: Optional[float] = None,
        limit: int = 50
    ) -> List[ProductEntity]:
        """
        Search products using full-text search and filters
        """
        query = select(Product)
        conditions = [Product.is_active == True]
        
        # Full-text search
        if search_term:
            # Use PostgreSQL full-text search
            search_query = text(
                "search_vector @@ plainto_tsquery(:search_term) OR "
                "name ILIKE :pattern OR description ILIKE :pattern"
            )
            conditions.append(search_query)
        
        # Category filter
        if category:
            conditions.append(Product.category == category)
        
        # Price range filters
        if min_price is not None:
            conditions.append(Product.price >= Decimal(str(min_price)))
        if max_price is not None:
            conditions.append(Product.price <= Decimal(str(max_price)))
        
        query = query.where(and_(*conditions))
        
        # Order by relevance for text search, then by created_at
        if search_term:
            query = query.order_by(text("ts_rank(search_vector, plainto_tsquery(:search_term)) DESC"))
        else:
            query = query.order_by(Product.created_at.desc())
        
        query = query.limit(limit)
        
        # Execute with parameters
        params = {}
        if search_term:
            params['search_term'] = search_term
            params['pattern'] = f"%{search_term}%"
        
        result = await self.session.execute(query, params)
        db_products = result.scalars().all()
        
        return [self._to_entity(product) for product in db_products]
    
    async def update_stock(self, product_id: int, quantity: int) -> Optional[ProductEntity]:
        """Update product stock quantity"""
        db_product = await super().get_by_id(product_id)
        if not db_product:
            return None
        
        updated_product = await super().update(product_id, stock_quantity=quantity)
        return self._to_entity(updated_product) if updated_product else None
    
    async def reserve_stock(self, product_id: int, quantity: int) -> bool:
        """
        Reserve stock for an order
        Returns True if successful, False if insufficient stock
        """
        db_product = await super().get_by_id(product_id)
        if not db_product or not db_product.can_reserve(quantity):
            return False
        
        db_product.reserve_stock(quantity)
        await self.session.flush()
        return True
    
    async def release_stock(self, product_id: int, quantity: int) -> bool:
        """Release reserved stock"""
        db_product = await super().get_by_id(product_id)
        if not db_product:
            return False
        
        db_product.release_stock(quantity)
        await self.session.flush()
        return True
    
    async def reduce_stock(self, product_id: int, quantity: int) -> bool:
        """
        Reduce actual stock (when order is fulfilled)
        Returns True if successful, False if insufficient stock
        """
        db_product = await super().get_by_id(product_id)
        if not db_product or not db_product.reduce_stock(quantity):
            return False
        
        await self.session.flush()
        return True
    
    async def get_low_stock_products(self, threshold: int = 10) -> List[ProductEntity]:
        """Get products with stock below threshold"""
        result = await self.session.execute(
            select(Product).where(
                and_(
                    Product.is_active == True,
                    Product.stock_quantity <= threshold
                )
            ).order_by(Product.stock_quantity)
        )
        
        db_products = result.scalars().all()
        return [self._to_entity(product) for product in db_products]
    
    async def get_products_by_category(self, category: str) -> List[ProductEntity]:
        """Get all products in a specific category"""
        result = await self.session.execute(
            select(Product).where(
                and_(
                    Product.category == category,
                    Product.is_active == True
                )
            ).order_by(Product.name)
        )
        
        db_products = result.scalars().all()
        return [self._to_entity(product) for product in db_products]
    
    async def update_product(
        self,
        product_id: int,
        name: Optional[str] = None,
        price: Optional[float] = None,
        description: Optional[str] = None,
        category: Optional[str] = None,
        tags: Optional[List[str]] = None
    ) -> Optional[ProductEntity]:
        """Update product information"""
        # Check if product exists
        db_product = await super().get_by_id(product_id)
        if not db_product:
            return None
        
        # Check name uniqueness if name is being updated
        if name and name != db_product.name:
            existing_product = await self.get_by_name(name)
            if existing_product:
                raise ProductAlreadyExistsError(f"Product with name '{name}' already exists")
        
        # Prepare update data
        update_data = {}
        if name is not None:
            update_data['name'] = name
        if price is not None:
            update_data['price'] = Decimal(str(price))
        if description is not None:
            update_data['description'] = description
        if category is not None:
            update_data['category'] = category
        if tags is not None:
            update_data['tags'] = tags
        
        updated_product = await super().update(product_id, **update_data)
        
        # Update search vector if content changed
        if name or description or tags:
            await self._update_search_vector(product_id)
        
        return self._to_entity(updated_product) if updated_product else None
    
    async def _generate_sku(self, name: str, category: str) -> str:
        """Generate unique SKU for product"""
        # Create base SKU from category and name
        category_prefix = category[:3].upper()
        name_part = ''.join(c.upper() for c in name if c.isalnum())[:5]
        
        # Get count of products to ensure uniqueness
        count = await super().count() + 1
        
        return f"{category_prefix}-{name_part}-{count:04d}"
    
    async def _update_search_vector(self, product_id: int):
        """Update full-text search vector for a product"""
        await self.session.execute(
            text("""
                UPDATE products 
                SET search_vector = to_tsvector('english', 
                    COALESCE(name, '') || ' ' || 
                    COALESCE(description, '') || ' ' ||
                    COALESCE(array_to_string(tags, ' '), '')
                )
                WHERE id = :product_id
            """),
            {"product_id": product_id}
        )
        await self.session.flush()
    
    def _to_entity(self, db_product: Product) -> ProductEntity:
        """Convert database model to domain entity"""
        return ProductEntity(
            id=db_product.id,
            name=db_product.name,
            description=db_product.description,
            price=float(db_product.price),
            category=db_product.category,
            stock_quantity=db_product.stock_quantity,
            created_at=db_product.created_at,
            updated_at=db_product.updated_at
        )
