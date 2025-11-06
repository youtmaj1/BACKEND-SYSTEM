#!/bin/bash

# Simple Docker build test for Module 6
echo "🔨 Testing Docker builds..."

# Test API Dockerfile build
echo "Building API container..."
if docker build -f deployment-monitoring/docker/Dockerfile.api -t scalable-backend-api:test .; then
    echo "✅ API container build successful"
    docker rmi scalable-backend-api:test
else
    echo "❌ API container build failed"
    exit 1
fi

# Test Worker Dockerfile build  
echo "Building Worker container..."
if docker build -f deployment-monitoring/docker/Dockerfile.worker -t scalable-backend-worker:test .; then
    echo "✅ Worker container build successful" 
    docker rmi scalable-backend-worker:test
else
    echo "❌ Worker container build failed"
    exit 1
fi

echo "🎉 All Docker builds successful!"
