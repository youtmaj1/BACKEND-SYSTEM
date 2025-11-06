"""
Product Service - Business logic for product management
"""
from typing import List, Optional
from datetime import datetime
from decimal import Decimal

from .repositories import IProductRepository, Product
from .exceptions import (
    ProductNotFoundError,
    ProductAlreadyExistsError,
    InvalidProductDataError,
    ProductOutOfStockError,
    ValidationError
)


class ProductService:
    """Service class for product business logic"""
    
    def __init__(self, product_repository: IProductRepository):
        self.product_repository = product_repository
    
    async def create_product(self, name: str, price: float, category: str, 
                           stock_quantity: int, description: Optional[str] = None) -> Product:
        """
        Create a new product with business rule validation
        
        Args:
            name: Product name
            price: Product price
            category: Product category
            stock_quantity: Initial stock quantity
            description: Optional product description
            
        Returns:
            Created product
            
        Raises:
            ProductAlreadyExistsError: If product with name already exists
            InvalidProductDataError: If product data is invalid
            ValidationError: If business rules are violated
        """
        # Validate input data
        self._validate_product_data(name, price, category, stock_quantity, description)
        
        # Check if product already exists
        existing_product = await self.product_repository.get_by_name(name.strip())
        if existing_product:
            raise ProductAlreadyExistsError(name)
        
        # Create product entity
        product = Product(
            name=name.strip(),
            description=description.strip() if description else None,
            price=round(float(price), 2),  # Ensure proper price precision
            category=category.strip(),
            stock_quantity=stock_quantity
        )
        
        # Save to repository
        return await self.product_repository.create(product)
    
    async def get_product(self, product_id: int) -> Product:
        """
        Get product by ID
        
        Args:
            product_id: Product ID
            
        Returns:
            Product entity
            
        Raises:
            ProductNotFoundError: If product doesn't exist
        """
        if product_id <= 0:
            raise InvalidProductDataError("product_id", "must be positive")
        
        product = await self.product_repository.get_by_id(product_id)
        if not product:
            raise ProductNotFoundError(product_id)
        
        return product
    
    async def get_product_by_name(self, name: str) -> Product:
        """
        Get product by name
        
        Args:
            name: Product name
            
        Returns:
            Product entity
            
        Raises:
            ProductNotFoundError: If product doesn't exist
        """
        if not name or not name.strip():
            raise InvalidProductDataError("name", "product name cannot be empty")
        
        product = await self.product_repository.get_by_name(name.strip())
        if not product:
            raise ProductNotFoundError(f"Product with name '{name}' not found")
        
        return product
    
    async def update_product(self, product_id: int, name: Optional[str] = None,
                           price: Optional[float] = None, category: Optional[str] = None,
                           stock_quantity: Optional[int] = None, 
                           description: Optional[str] = None) -> Product:
        """
        Update product information
        
        Args:
            product_id: Product ID
            name: New name (optional)
            price: New price (optional)
            category: New category (optional)
            stock_quantity: New stock quantity (optional)
            description: New description (optional)
            
        Returns:
            Updated product
            
        Raises:
            ProductNotFoundError: If product doesn't exist
            ProductAlreadyExistsError: If name is already taken
            InvalidProductDataError: If data is invalid
        """
        # Get existing product
        product = await self.get_product(product_id)
        
        # Validate and update fields
        if name is not None:
            name = name.strip()
            if not name:
                raise InvalidProductDataError("name", "product name cannot be empty")
            
            # Check if name is already taken by another product
            if name != product.name:
                existing_product = await self.product_repository.get_by_name(name)
                if existing_product and existing_product.id != product_id:
                    raise ProductAlreadyExistsError(name)
            
            product.name = name
        
        if price is not None:
            if price <= 0:
                raise InvalidProductDataError("price", "must be positive")
            if price > 999999.99:
                raise InvalidProductDataError("price", "exceeds maximum allowed price")
            product.price = round(float(price), 2)
        
        if category is not None:
            if not category.strip():
                raise InvalidProductDataError("category", "category cannot be empty")
            product.category = category.strip()
        
        if stock_quantity is not None:
            if stock_quantity < 0:
                raise InvalidProductDataError("stock_quantity", "cannot be negative")
            product.stock_quantity = stock_quantity
        
        if description is not None:
            product.description = description.strip() if description else None
        
        product.updated_at = datetime.utcnow()
        
        return await self.product_repository.update(product)
    
    async def delete_product(self, product_id: int) -> bool:
        """
        Delete a product
        
        Args:
            product_id: Product ID
            
        Returns:
            True if deleted successfully
            
        Raises:
            ProductNotFoundError: If product doesn't exist
            ValidationError: If product cannot be deleted (has active orders)
        """
        # Verify product exists
        product = await self.get_product(product_id)
        
        # Business rule: Can only delete products with zero stock
        # (In a real system, you'd also check for active orders)
        if product.stock_quantity > 0:
            raise ValidationError(
                "product_deletion",
                f"Cannot delete product '{product.name}' with remaining stock ({product.stock_quantity})"
            )
        
        # Delete product
        return await self.product_repository.delete(product_id)
    
    async def list_products(self, limit: int = 100, offset: int = 0, 
                          category: Optional[str] = None) -> List[Product]:
        """
        List products with pagination and optional category filter
        
        Args:
            limit: Maximum number of products to return
            offset: Number of products to skip
            category: Optional category filter
            
        Returns:
            List of products
            
        Raises:
            InvalidProductDataError: If pagination parameters are invalid
        """
        if limit <= 0 or limit > 1000:
            raise InvalidProductDataError("limit", "must be between 1 and 1000")
        
        if offset < 0:
            raise InvalidProductDataError("offset", "must be non-negative")
        
        return await self.product_repository.list_all(
            limit=limit, 
            offset=offset, 
            category=category.strip() if category else None
        )
    
    async def check_product_availability(self, product_id: int, requested_quantity: int) -> bool:
        """
        Check if enough stock is available for a product
        
        Args:
            product_id: Product ID
            requested_quantity: Quantity requested
            
        Returns:
            True if enough stock is available
            
        Raises:
            ProductNotFoundError: If product doesn't exist
            InvalidProductDataError: If quantity is invalid
        """
        if requested_quantity <= 0:
            raise InvalidProductDataError("quantity", "must be positive")
        
        product = await self.get_product(product_id)
        return product.stock_quantity >= requested_quantity
    
    async def reserve_stock(self, product_id: int, quantity: int) -> Product:
        """
        Reserve stock for a product (reduce available stock)
        
        Args:
            product_id: Product ID
            quantity: Quantity to reserve
            
        Returns:
            Updated product
            
        Raises:
            ProductNotFoundError: If product doesn't exist
            ProductOutOfStockError: If insufficient stock
            InvalidProductDataError: If quantity is invalid
        """
        if quantity <= 0:
            raise InvalidProductDataError("quantity", "must be positive")
        
        product = await self.get_product(product_id)
        
        # Check if enough stock is available
        if product.stock_quantity < quantity:
            raise ProductOutOfStockError(
                product_id, 
                product.name, 
                product.stock_quantity, 
                quantity
            )
        
        # Update stock
        return await self.product_repository.update_stock(product_id, -quantity)
    
    async def release_stock(self, product_id: int, quantity: int) -> Product:
        """
        Release reserved stock (increase available stock)
        
        Args:
            product_id: Product ID
            quantity: Quantity to release
            
        Returns:
            Updated product
            
        Raises:
            ProductNotFoundError: If product doesn't exist
            InvalidProductDataError: If quantity is invalid
        """
        if quantity <= 0:
            raise InvalidProductDataError("quantity", "must be positive")
        
        # Verify product exists
        await self.get_product(product_id)
        
        # Update stock
        return await self.product_repository.update_stock(product_id, quantity)
    
    async def get_products_by_category(self, category: str, limit: int = 100) -> List[Product]:
        """
        Get all products in a specific category
        
        Args:
            category: Category name
            limit: Maximum number of products to return
            
        Returns:
            List of products in the category
        """
        if not category or not category.strip():
            raise InvalidProductDataError("category", "category cannot be empty")
        
        return await self.list_products(limit=limit, category=category)
    
    async def search_products(self, search_query: str, limit: int = 100) -> List[Product]:
        """
        Search products by name or description
        
        Args:
            search_query: Search term
            limit: Maximum number of results
            
        Returns:
            List of matching products
        """
        if not search_query.strip():
            raise InvalidProductDataError("search_query", "cannot be empty")
        
        # This is a simplified implementation
        # In a real application, this would use database search capabilities
        all_products = await self.product_repository.list_all(limit=1000)
        
        search_query = search_query.lower().strip()
        matching_products = [
            product for product in all_products
            if (search_query in product.name.lower() or 
                (product.description and search_query in product.description.lower()))
        ]
        
        return matching_products[:limit]
    
    def _validate_product_data(self, name: str, price: float, category: str,
                             stock_quantity: int, description: Optional[str] = None) -> None:
        """Validate product data according to business rules"""
        
        # Name validation
        if not name or not name.strip():
            raise InvalidProductDataError("name", "product name is required")
        
        if len(name.strip()) > 100:
            raise InvalidProductDataError("name", "product name too long (max 100 characters)")
        
        # Price validation
        if price <= 0:
            raise InvalidProductDataError("price", "price must be positive")
        
        if price > 999999.99:
            raise InvalidProductDataError("price", "price exceeds maximum allowed (999999.99)")
        
        # Category validation
        if not category or not category.strip():
            raise InvalidProductDataError("category", "category is required")
        
        if len(category.strip()) > 50:
            raise InvalidProductDataError("category", "category too long (max 50 characters)")
        
        # Stock validation
        if stock_quantity < 0:
            raise InvalidProductDataError("stock_quantity", "stock quantity cannot be negative")
        
        if stock_quantity > 999999:
            raise InvalidProductDataError("stock_quantity", "stock quantity exceeds maximum (999999)")
        
        # Description validation
        if description and len(description.strip()) > 500:
            raise InvalidProductDataError("description", "description too long (max 500 characters)")
        
        # Business rule: Validate category against allowed categories
        allowed_categories = [
            "Electronics", "Clothing", "Books", "Home", "Sports", "Toys",
            "Beauty", "Automotive", "Health", "Garden", "Food", "Other"
        ]
        
        if category.strip() not in allowed_categories:
            raise ValidationError(
                "category_validation",
                f"Category '{category}' not allowed. Must be one of: {', '.join(allowed_categories)}"
            )
