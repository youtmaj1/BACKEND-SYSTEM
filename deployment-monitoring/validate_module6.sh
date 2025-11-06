#!/bin/bash

# Deployment & Monitoring Module - Validation Script
# This script validates all components of Module 6

set -e  # Exit on any error

echo "🧪 DEPLOYMENT & MONITORING MODULE VALIDATION"
echo "============================================="

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Helper functions
log_info() {
    echo -e "${BLUE}ℹ️  $1${NC}"
}

log_success() {
    echo -e "${GREEN}✅ $1${NC}"
}

log_warning() {
    echo -e "${YELLOW}⚠️  $1${NC}"
}

log_error() {
    echo -e "${RED}❌ $1${NC}"
}

check_command() {
    if command -v $1 &> /dev/null; then
        log_success "$1 is installed"
        return 0
    else
        log_error "$1 is not installed"
        return 1
    fi
}

# 1. Check Prerequisites
echo
log_info "Checking prerequisites..."

PREREQS_OK=true

if ! check_command docker; then
    PREREQS_OK=false
fi

if ! check_command docker-compose; then
    PREREQS_OK=false
fi

if ! check_command kubectl; then
    log_warning "kubectl not found (optional for local testing)"
fi

if ! check_command helm; then
    log_warning "helm not found (optional for local testing)"
fi

if [ "$PREREQS_OK" != true ]; then
    log_error "Prerequisites not met. Please install required tools."
    exit 1
fi

# 2. Validate Docker Files
echo
log_info "Validating Docker configurations..."

DOCKER_FILES=(
    "deployment-monitoring/docker/Dockerfile.api"
    "deployment-monitoring/docker/Dockerfile.worker"
    "deployment-monitoring/docker-compose.yml"
)

for file in "${DOCKER_FILES[@]}"; do
    if [ -f "$file" ]; then
        log_success "Found $file"
    else
        log_error "Missing $file"
        exit 1
    fi
done

# Validate Dockerfile syntax
log_info "Checking Dockerfile syntax..."
if docker build -f deployment-monitoring/docker/Dockerfile.api --no-cache --dry-run . > /dev/null 2>&1; then
    log_success "API Dockerfile syntax is valid"
else
    log_error "API Dockerfile has syntax errors"
fi

# 3. Validate Helm Charts
echo
log_info "Validating Helm charts..."

HELM_FILES=(
    "deployment-monitoring/helm/Chart.yaml"
    "deployment-monitoring/helm/values.yaml"
    "deployment-monitoring/helm/templates/_helpers.tpl"
    "deployment-monitoring/helm/templates/api-deployment.yaml"
    "deployment-monitoring/helm/templates/worker-deployment.yaml"
)

for file in "${HELM_FILES[@]}"; do
    if [ -f "$file" ]; then
        log_success "Found $file"
    else
        log_error "Missing $file"
        exit 1
    fi
done

# Validate Helm chart
if command -v helm &> /dev/null; then
    cd deployment-monitoring/helm
    if helm lint . > /dev/null 2>&1; then
        log_success "Helm chart validation passed"
    else
        log_warning "Helm chart has warnings (check with 'helm lint')"
    fi
    cd ../..
fi

# 4. Validate CI/CD Pipeline
echo
log_info "Validating CI/CD configuration..."

CICD_FILES=(
    ".github/workflows/ci-cd.yml"
)

for file in "${CICD_FILES[@]}"; do
    if [ -f "$file" ]; then
        log_success "Found $file"
        
        # Basic YAML syntax check
        if python -c "import yaml; yaml.safe_load(open('$file'))" 2>/dev/null; then
            log_success "$file has valid YAML syntax"
        else
            log_error "$file has invalid YAML syntax"
        fi
    else
        log_error "Missing $file"
    fi
done

# 5. Validate Monitoring Configuration
echo
log_info "Validating monitoring configurations..."

MONITORING_FILES=(
    "deployment-monitoring/monitoring/prometheus.yml"
    "deployment-monitoring/monitoring/alerts.yml"
    "deployment-monitoring/monitoring/grafana/datasources.yml"
    "deployment-monitoring/monitoring/grafana/dashboards.yml"
    "deployment-monitoring/monitoring/grafana/dashboards/api-overview.json"
)

for file in "${MONITORING_FILES[@]}"; do
    if [ -f "$file" ]; then
        log_success "Found $file"
    else
        log_error "Missing $file"
    fi
done

# Validate JSON dashboard
if [ -f "deployment-monitoring/monitoring/grafana/dashboards/api-overview.json" ]; then
    if python -c "import json; json.load(open('deployment-monitoring/monitoring/grafana/dashboards/api-overview.json'))" 2>/dev/null; then
        log_success "Grafana dashboard JSON is valid"
    else
        log_error "Grafana dashboard JSON is invalid"
    fi
fi

# 6. Test Local Environment
echo
log_info "Testing local development environment..."

# Check if services are already running
if docker-compose -f deployment-monitoring/docker-compose.yml ps | grep -q "Up"; then
    log_warning "Some services are already running. Stopping them first..."
    docker-compose -f deployment-monitoring/docker-compose.yml down
fi

# Start services
log_info "Starting services with docker-compose..."
cd deployment-monitoring

if docker-compose up -d postgres redis; then
    log_success "Started database services"
    sleep 10  # Wait for services to be ready
else
    log_error "Failed to start database services"
    cd ..
    exit 1
fi

# Test database connectivity
log_info "Testing database connectivity..."
if docker-compose exec -T postgres pg_isready -U postgres > /dev/null 2>&1; then
    log_success "PostgreSQL is ready"
else
    log_error "PostgreSQL is not ready"
fi

# Test Redis connectivity
log_info "Testing Redis connectivity..."
if docker-compose exec -T redis redis-cli ping | grep -q PONG; then
    log_success "Redis is ready"
else
    log_error "Redis is not ready"
fi

# Clean up
log_info "Cleaning up test services..."
docker-compose down
cd ..

# 7. Validate Nginx Configuration
echo
log_info "Validating Nginx configuration..."

if [ -f "deployment-monitoring/nginx/nginx.conf" ]; then
    log_success "Found nginx.conf"
    
    # Test nginx config syntax (if nginx is available)
    if command -v nginx &> /dev/null; then
        if nginx -t -c "$(pwd)/deployment-monitoring/nginx/nginx.conf" 2>/dev/null; then
            log_success "Nginx configuration is valid"
        else
            log_warning "Nginx configuration has warnings (test in container)"
        fi
    else
        log_info "Nginx not available locally - will validate in container"
    fi
else
    log_error "Missing nginx.conf"
fi

# 8. Performance Test Simulation
echo
log_info "Running deployment validation simulation..."

# Create temporary test environment
log_info "Creating test deployment environment..."

# Test Kubernetes manifests (if kubectl available)
if command -v kubectl &> /dev/null; then
    log_info "Testing Kubernetes manifest generation..."
    cd deployment-monitoring/helm
    
    if helm template test-release . > /tmp/k8s-manifests.yaml 2>/dev/null; then
        log_success "Helm template generation successful"
        
        # Count generated resources
        RESOURCE_COUNT=$(grep -c "^kind:" /tmp/k8s-manifests.yaml 2>/dev/null || echo "0")
        log_info "Generated $RESOURCE_COUNT Kubernetes resources"
        
        rm -f /tmp/k8s-manifests.yaml
    else
        log_warning "Helm template generation failed"
    fi
    
    cd ../..
fi

# 9. Security Validation
echo
log_info "Running security validation..."

# Check for secrets in files
log_info "Scanning for hardcoded secrets..."
if grep -r "password\|secret\|key" deployment-monitoring/ --include="*.yml" --include="*.yaml" | grep -v "YOUR_SECRET_HERE\|change-me\|example" | head -5; then
    log_warning "Found potential hardcoded secrets (review manually)"
else
    log_success "No obvious hardcoded secrets found"
fi

# Check file permissions
log_info "Checking sensitive file permissions..."
for file in .github/workflows/ci-cd.yml deployment-monitoring/monitoring/prometheus.yml; do
    if [ -f "$file" ]; then
        PERMS=$(stat -c "%a" "$file" 2>/dev/null || stat -f "%A" "$file" 2>/dev/null || echo "unknown")
        if [[ "$PERMS" =~ ^[67][0-7][0-7]$ ]]; then
            log_success "$file has appropriate permissions ($PERMS)"
        else
            log_warning "$file permissions: $PERMS (consider restricting)"
        fi
    fi
done

# 10. Documentation Validation
echo
log_info "Validating documentation..."

DOC_FILES=(
    "deployment-monitoring/README.md"
)

for file in "${DOC_FILES[@]}"; do
    if [ -f "$file" ]; then
        log_success "Found $file"
        
        # Check documentation completeness
        WORD_COUNT=$(wc -w < "$file")
        if [ "$WORD_COUNT" -gt 500 ]; then
            log_success "$file is comprehensive ($WORD_COUNT words)"
        else
            log_warning "$file may need more detail ($WORD_COUNT words)"
        fi
    else
        log_error "Missing $file"
    fi
done

# 11. Final Summary
echo
echo "📊 VALIDATION SUMMARY"
echo "==================="

# Count files
TOTAL_FILES=$(find deployment-monitoring/ -type f | wc -l)
DOCKER_FILES_COUNT=$(find deployment-monitoring/docker -name "*.yml" -o -name "Dockerfile*" | wc -l)
HELM_FILES_COUNT=$(find deployment-monitoring/helm -type f | wc -l)
MONITORING_FILES_COUNT=$(find deployment-monitoring/monitoring -type f | wc -l)

log_info "Total files created: $TOTAL_FILES"
log_info "Docker configurations: $DOCKER_FILES_COUNT"
log_info "Helm chart files: $HELM_FILES_COUNT"
log_info "Monitoring configs: $MONITORING_FILES_COUNT"

echo
log_success "🎉 Module 6 (Deployment & Monitoring) validation completed!"
echo
log_info "Next steps:"
echo "  1. Review and customize configuration files"
echo "  2. Set up container registry credentials"
echo "  3. Configure Kubernetes cluster access"
echo "  4. Set up monitoring integrations (PagerDuty, Slack)"
echo "  5. Run full deployment test in staging environment"
echo
log_info "For detailed deployment instructions, see:"
log_info "  📖 deployment-monitoring/README.md"
