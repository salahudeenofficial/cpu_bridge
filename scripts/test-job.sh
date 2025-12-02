#!/bin/bash
# Test script to create and monitor a VTON job

set -e

GATEWAY_SECRET="${GATEWAY_TO_BRIDGE_SECRET:-test-gateway-secret}"
BRIDGE_URL="http://localhost:8080"

echo "=== Creating Test Job ==="

# Create a Flux job
RESPONSE=$(curl -s -X POST "${BRIDGE_URL}/bridge/tryon" \
  -H "Content-Type: application/json" \
  -H "X-Internal-Auth: ${GATEWAY_SECRET}" \
  -d '{
    "user_id": "test-user-1",
    "session_id": "test-session-1",
    "provider": "flux",
    "storage_keys": {
      "user_image": "vton-inputs-private/test/user.png",
      "user_mask": "vton-inputs-private/test/mask.png",
      "garment_image": "vton-inputs-private/test/garment.png"
    },
    "config": {
      "seed": 42,
      "steps": 30,
      "guidance_scale": 5.0
    }
  }')

echo "Response: $RESPONSE"

JOB_ID=$(echo $RESPONSE | jq -r '.job_id')

if [ "$JOB_ID" == "null" ] || [ -z "$JOB_ID" ]; then
    echo "Failed to create job"
    exit 1
fi

echo "Job created: $JOB_ID"

# Monitor job status
echo "Monitoring job status..."
for i in {1..30}; do
    STATUS=$(curl -s -X GET "${BRIDGE_URL}/bridge/tryon/${JOB_ID}" \
      -H "X-Internal-Auth: ${GATEWAY_SECRET}" | jq -r '.status')
    
    echo "[$i] Job status: $STATUS"
    
    if [ "$STATUS" == "SUCCESS" ] || [ "$STATUS" == "FAILED" ] || [ "$STATUS" == "TIMEOUT" ]; then
        echo "Job completed with status: $STATUS"
        break
    fi
    
    sleep 2
done

# Get final job details
echo "Final job details:"
curl -s -X GET "${BRIDGE_URL}/bridge/tryon/${JOB_ID}" \
  -H "X-Internal-Auth: ${GATEWAY_SECRET}" | jq '.'




