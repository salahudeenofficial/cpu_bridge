#!/bin/bash
# Test setup script for CPU Bridge

set -e

echo "=== CPU Bridge Test Setup ==="

# 1. Start services
echo "Starting docker-compose services..."
docker-compose -f docker-compose.test.yaml up -d

# 2. Wait for services to be healthy
echo "Waiting for services to be ready..."
sleep 10

# 3. Run database migrations
echo "Running database migrations..."
docker-compose -f docker-compose.test.yaml exec cpu-bridge alembic upgrade head

# 4. Create test images in MinIO (if needed)
echo "Setting up MinIO test data..."
# This would upload sample images - placeholder for now

# 5. Verify health
echo "Checking service health..."
docker-compose -f docker-compose.test.yaml exec cpu-bridge curl -f http://localhost:8080/health || echo "Health check failed"

echo "=== Setup Complete ==="
echo "Services are running:"
echo "  - CPU Bridge: http://localhost:8080"
echo "  - MinIO Console: http://localhost:9001 (minioadmin/minioadmin)"
echo "  - Prometheus: http://localhost:9090"
echo "  - Grafana: http://localhost:3000 (admin/admin)"
echo "  - Mock Flux GPU: http://localhost:8001"
echo "  - Mock Qwen GPU: http://localhost:8002"




