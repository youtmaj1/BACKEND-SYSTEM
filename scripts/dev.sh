#!/bin/bash

# Development scripts for the API Layer

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Function to print colored output
print_status() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

print_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

print_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

print_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# Function to check if virtual environment exists
check_venv() {
    if [ ! -d "venv" ]; then
        print_warning "Virtual environment not found. Creating one..."
        python3 -m venv venv
        print_success "Virtual environment created"
    fi
}

# Function to activate virtual environment
activate_venv() {
    if [ -f "venv/bin/activate" ]; then
        source venv/bin/activate
        print_success "Virtual environment activated"
    else
        print_error "Could not activate virtual environment"
        exit 1
    fi
}

# Function to install dependencies
install_deps() {
    print_status "Installing dependencies..."
    pip install -r requirements.txt
    print_success "Dependencies installed"
}

# Function to run tests
run_tests() {
    print_status "Running tests..."
    pytest -v --cov=api --cov-report=term-missing
    if [ $? -eq 0 ]; then
        print_success "All tests passed!"
    else
        print_error "Some tests failed"
        exit 1
    fi
}

# Function to run the development server
run_server() {
    print_status "Starting FastAPI development server..."
    print_status "API will be available at: http://localhost:8000"
    print_status "Documentation at: http://localhost:8000/docs"
    print_status "Press Ctrl+C to stop the server"
    python main.py
}

# Function to format code
format_code() {
    print_status "Formatting code with black..."
    black api/ tests/ main.py
    print_status "Sorting imports with isort..."
    isort api/ tests/ main.py
    print_success "Code formatted"
}

# Function to lint code
lint_code() {
    print_status "Linting code with flake8..."
    flake8 api/ tests/ main.py --max-line-length=88 --extend-ignore=E203,W503
    print_status "Type checking with mypy..."
    mypy api/ --ignore-missing-imports
    print_success "Linting completed"
}

# Function to show help
show_help() {
    echo "FastAPI Backend System - Development Scripts"
    echo ""
    echo "Usage: ./scripts/dev.sh [command]"
    echo ""
    echo "Commands:"
    echo "  setup     - Set up development environment"
    echo "  install   - Install dependencies"
    echo "  test      - Run tests"
    echo "  run       - Start development server"
    echo "  format    - Format code with black and isort"
    echo "  lint      - Lint code with flake8 and mypy"
    echo "  check     - Run tests and linting"
    echo "  clean     - Clean up generated files"
    echo "  help      - Show this help message"
    echo ""
}

# Function to set up development environment
setup_env() {
    print_status "Setting up development environment..."
    check_venv
    activate_venv
    install_deps
    print_success "Development environment set up successfully!"
    print_status "Run './scripts/dev.sh run' to start the server"
}

# Function to run full check (tests + linting)
run_check() {
    print_status "Running full check (tests + linting)..."
    run_tests
    lint_code
    print_success "All checks passed!"
}

# Function to clean up
clean_up() {
    print_status "Cleaning up generated files..."
    rm -rf __pycache__/
    rm -rf api/__pycache__/
    rm -rf tests/__pycache__/
    rm -rf .pytest_cache/
    rm -rf htmlcov/
    rm -rf .coverage
    rm -rf dist/
    rm -rf build/
    rm -rf *.egg-info/
    print_success "Cleanup completed"
}

# Main script logic
case "${1:-help}" in
    setup)
        setup_env
        ;;
    install)
        check_venv
        activate_venv
        install_deps
        ;;
    test)
        check_venv
        activate_venv
        run_tests
        ;;
    run)
        check_venv
        activate_venv
        run_server
        ;;
    format)
        check_venv
        activate_venv
        format_code
        ;;
    lint)
        check_venv
        activate_venv
        lint_code
        ;;
    check)
        check_venv
        activate_venv
        run_check
        ;;
    clean)
        clean_up
        ;;
    help)
        show_help
        ;;
    *)
        print_error "Unknown command: $1"
        show_help
        exit 1
        ;;
esac
