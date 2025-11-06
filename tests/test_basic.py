"""
Simple test to validate basic functionality
"""
def test_basic():
    """Basic test to ensure pytest works"""
    assert True

def test_imports():
    """Test that we can import our modules"""
    import fastapi
    import main
    from api import routes, schemas, middleware
    assert True
