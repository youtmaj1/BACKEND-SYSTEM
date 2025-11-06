# Business Logic Layer - Module 2

This is Module 2 of the Scalable Backend System - the Business Logic Layer that contains all the core business rules and service implementations.

## 🎯 Overview

The Business Logic Layer is responsible for:
- **Business Rules Enforcement**: Validating and enforcing all business constraints
- **Service Orchestration**: Coordinating operations across different entities
- **Domain Logic**: Implementing core business functionality
- **Data Validation**: Ensuring data integrity and consistency
- **Exception Handling**: Managing domain-specific errors and exceptions

## 🏗️ Architecture

The layer follows the **Service Layer** pattern with:
- **Services**: Contain business logic and orchestrate operations
- **Repositories**: Abstract data access (dependency injection ready)
- **Entities**: Domain models representing business objects
- **Exceptions**: Domain-specific error handling

## 📁 Project Structure

```
logic/
├── __init__.py
└── services/
    ├── __init__.py
    ├── exceptions.py          # Domain-specific exceptions
    ├── repositories.py        # Repository interfaces & entities
    ├── user_service.py        # User business logic
    ├── product_service.py     # Product business logic
    └── order_service.py       # Order business logic

tests/
├── test_services.py          # Unit tests for services
├── test_integration.py       # Integration tests
└── mock_repositories.py      # Mock implementations for testing
```

## 🧩 Core Components

### Services

#### 👤 UserService
Handles user management with business rules:
- **User Creation**: Email uniqueness, data validation
- **User Retrieval**: By ID or email
- **User Updates**: Validation and conflict detection
- **Business Rules**:
  - Unique email addresses
  - Valid email format
  - Name format validation
  - Phone number validation

#### 📦 ProductService
Manages product catalog and inventory:
- **Product Creation**: Name uniqueness, category validation
- **Inventory Management**: Stock tracking and reservation
- **Product Search**: By name, category, or description
- **Business Rules**:
  - Unique product names
  - Valid categories only
  - Positive prices and stock quantities
  - Stock reservation for orders

#### 📋 OrderService
Orchestrates order processing:
- **Order Creation**: Multi-product validation, stock checking
- **Status Management**: Valid status transitions
- **Inventory Integration**: Stock reservation and release
- **Business Rules**:
  - Stock availability validation
  - Order status transition rules
  - Maximum items per order (50)
  - Maximum quantity per item (100)

### Exception Hierarchy

```
BusinessLogicException (base)
├── UserAlreadyExistsError
├── UserNotFoundError
├── InvalidUserDataError
├── ProductNotFoundError
├── ProductOutOfStockError
├── ProductAlreadyExistsError
├── InvalidProductDataError
├── OrderNotFoundError
├── InvalidOrderDataError
├── EmptyOrderError
├── InvalidOrderStatusError
├── OrderAlreadyProcessedError
├── ValidationError
└── RepositoryError
```

## 🔧 Usage Examples

### User Management

```python
from logic.services.user_service import UserService
from tests.mock_repositories import MockUserRepository

# Initialize service
user_repo = MockUserRepository()
user_service = UserService(user_repo)

# Create user
user = await user_service.create_user(
    email="john@example.com",
    first_name="John",
    last_name="Doe",
    phone="+1234567890"
)

# Get user
user = await user_service.get_user(user.id)
```

### Product Management

```python
from logic.services.product_service import ProductService
from tests.mock_repositories import MockProductRepository

# Initialize service
product_repo = MockProductRepository()
product_service = ProductService(product_repo)

# Create product
product = await product_service.create_product(
    name="Wireless Headphones",
    price=199.99,
    category="Electronics",
    stock_quantity=50,
    description="High-quality wireless headphones"
)

# Check availability
available = await product_service.check_product_availability(product.id, 5)

# Reserve stock
await product_service.reserve_stock(product.id, 5)
```

### Order Processing

```python
from logic.services.order_service import OrderService
from tests.mock_repositories import MockOrderRepository, MockUserRepository, MockProductRepository

# Initialize services
order_repo = MockOrderRepository()
user_repo = MockUserRepository()
product_repo = MockProductRepository()
order_service = OrderService(order_repo, user_repo, product_repo)

# Create order
order = await order_service.create_order(
    user_id=1,
    items=[
        {"product_id": 1, "quantity": 2},
        {"product_id": 2, "quantity": 1}
    ],
    notes="Please deliver after 5 PM"
)

# Update status
await order_service.update_order_status(order.id, "confirmed")
```

## 📋 Business Rules

### User Rules
- ✅ Email addresses must be unique
- ✅ Email format validation
- ✅ Names cannot be empty
- ✅ Names can only contain letters, spaces, hyphens, apostrophes
- ✅ Phone numbers must be 10-15 digits

### Product Rules
- ✅ Product names must be unique
- ✅ Categories must be from predefined list
- ✅ Prices must be positive
- ✅ Stock quantities cannot be negative
- ✅ Products with stock cannot be deleted

### Order Rules
- ✅ Orders cannot be empty
- ✅ Maximum 50 items per order
- ✅ Maximum 100 quantity per item
- ✅ Stock must be available for all items
- ✅ Valid status transitions only:
  - `pending` → `confirmed`, `cancelled`
  - `confirmed` → `shipped`, `cancelled`
  - `shipped` → `delivered`
  - `delivered` → (final state)
  - `cancelled` → (final state)
- ✅ Stock released on cancellation

## 🧪 Testing

### Running Tests

```bash
# Unit tests
python -m pytest tests/test_services.py -v

# Integration tests
python -m pytest tests/test_integration.py -v

# All business logic tests
python -m pytest tests/ -k "test_services or test_integration" -v

# With coverage
python -m pytest tests/ --cov=logic --cov-report=html
```

### Test Categories

1. **Unit Tests** (`test_services.py`):
   - Individual service method testing
   - Mock repository usage
   - Exception handling validation
   - Business rule enforcement

2. **Integration Tests** (`test_integration.py`):
   - Multi-service workflows
   - End-to-end scenarios
   - Cross-service validation
   - Complete business processes

### Mock Repositories

For testing, use the provided mock implementations:
- `MockUserRepository`
- `MockProductRepository`
- `MockOrderRepository`

These provide in-memory storage and implement all repository interfaces.

## 🔌 Integration with API Layer

The services are designed to integrate seamlessly with the API Layer (Module 1):

```python
# In API routes (api/routes.py)
from logic.services.user_service import UserService
from logic.services.exceptions import UserAlreadyExistsError

async def get_user_service():
    # This will be replaced with actual repository implementations
    user_repo = get_user_repository()  # From Module 3 (Data Layer)
    return UserService(user_repo)

@router.post("/users", response_model=UserResponse, status_code=201)
async def create_user(
    user_data: UserCreate,
    user_service: UserService = Depends(get_user_service)
):
    try:
        user = await user_service.create_user(
            email=user_data.email,
            first_name=user_data.first_name,
            last_name=user_data.last_name,
            phone=user_data.phone
        )
        return UserResponse.from_orm(user)
    except UserAlreadyExistsError as e:
        raise HTTPException(status_code=409, detail=e.message)
```

## 🚀 Performance Considerations

### Optimization Strategies
- **Bulk Operations**: Services support batch processing where applicable
- **Lazy Loading**: Repository interfaces support efficient data loading
- **Caching**: Ready for repository-level caching implementation
- **Async Operations**: All service methods are async for better concurrency

### Monitoring Points
- Service method execution times
- Exception rates by type
- Business rule violation frequencies
- Repository operation performance

## 🔐 Security Features

### Data Validation
- Input sanitization in all services
- Business rule enforcement
- Type safety with proper validation

### Access Control Ready
- Services accept user context (extensible for authorization)
- Audit trail support in repository interfaces
- Operation logging for security monitoring

## 🔄 Next Steps

1. **Module 3**: Implement actual repository implementations (Database Layer)
2. **Caching**: Add Redis/Memcached for performance
3. **Events**: Add domain events for decoupling
4. **Workflows**: Implement complex business workflows
5. **Monitoring**: Add business metrics and alerting

## 🤝 Contributing

### Adding New Services
1. Create service class inheriting business logic patterns
2. Define repository interface
3. Implement business rules and validations
4. Add comprehensive unit tests
5. Update integration tests

### Business Rule Changes
1. Update service validation methods
2. Add/modify exception types if needed
3. Update tests to reflect new rules
4. Document rule changes

## 📄 License

This project is licensed under the MIT License - same as the overall backend system.
