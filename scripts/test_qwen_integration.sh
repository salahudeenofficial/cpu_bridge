#!/bin/bash
# Wrapper script for Qwen integration test

set -e

echo "CPU Bridge → Qwen GPU Server Integration Test"
echo "=============================================="

# Set environment variables
export BRIDGE_URL="${BRIDGE_URL:-http://localhost:8080}"
export GATEWAY_TO_BRIDGE_SECRET="${GATEWAY_TO_BRIDGE_SECRET:-test-gateway-secret}"
export QWEN_SERVER_URL="${QWEN_SERVER_URL:-http://localhost:8002}"

# MinIO settings
export MINIO_ENDPOINT="${MINIO_ENDPOINT:-localhost:9000}"
export MINIO_ACCESS_KEY="${MINIO_ACCESS_KEY:-minioadmin}"
export MINIO_SECRET_KEY="${MINIO_SECRET_KEY:-minioadmin}"
export MINIO_BUCKET="${MINIO_BUCKET:-vton-inputs-private}"
export MINIO_SECURE="${MINIO_SECURE:-false}"

echo ""
echo "Configuration:"
echo "  Bridge URL: $BRIDGE_URL"
echo "  Qwen Server URL: $QWEN_SERVER_URL"
echo "  MinIO Endpoint: $MINIO_ENDPOINT"
echo ""

# Check if Python is available
if ! command -v python3 &> /dev/null; then
    echo "ERROR: python3 not found"
    exit 1
fi

# Check if required packages are installed
python3 -c "import requests, minio" 2>/dev/null || {
    echo "ERROR: Required packages not installed"
    echo "Please install: pip install requests minio"
    exit 1
}

# Run the test
cd "$(dirname "$0")/.."
python3 scripts/test_qwen_integration.py




