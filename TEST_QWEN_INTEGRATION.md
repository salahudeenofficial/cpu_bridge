# Qwen GPU Server Integration Test

## Overview

This test verifies that the CPU Bridge can successfully send jobs to your Qwen GPU server using real images from your input directory.

## Prerequisites

1. **Qwen GPU Server Running**
   - Server should be accessible at the configured URL (default: `http://localhost:8002`)
   - Server should have the same `BRIDGE_TO_GPU_SECRET` as configured in CPU Bridge

2. **Test Images Available**
   - Images should be in `/home/fashionx/qwen_production/vtryon2/input/`
   - Required files:
     - `masked_person.png` - Masked user image
     - `cloth.png` - Garment image

3. **CPU Bridge Running**
   - Bridge should be accessible (default: `http://localhost:8080`)
   - All services (Kafka, MinIO, PostgreSQL) should be running

## Test Flow

```
1. Check Qwen server is reachable
   ↓
2. Upload test images to MinIO
   - masked_person.png → vton-inputs-private/{user_id}/{session_id}/masked_person.png
   - cloth.png → vton-inputs-private/{user_id}/{session_id}/cloth.png
   ↓
3. Create job via CPU Bridge API
   - POST /bridge/tryon
   - Provider: "qwen"
   - Storage keys pointing to uploaded images
   ↓
4. Monitor job status
   - Poll GET /bridge/tryon/{job_id}
   - Wait for status = "RUNNING" with gpu_node_id set
   - This confirms job reached Qwen server
```

## Running the Test

### Option 1: Using the Python script directly

```bash
cd /home/fashionx/cpu_bridge

# Set environment variables
export BRIDGE_URL=http://localhost:8080
export QWEN_SERVER_URL=http://localhost:8002
export GATEWAY_TO_BRIDGE_SECRET=test-gateway-secret

# Run test
python3 scripts/test_qwen_integration.py
```

### Option 2: Using the shell wrapper

```bash
cd /home/fashionx/cpu_bridge
./scripts/test_qwen_integration.sh
```

### Option 3: With custom configuration

```bash
export BRIDGE_URL=http://localhost:8080
export QWEN_SERVER_URL=http://your-qwen-server:8002
export GATEWAY_TO_BRIDGE_SECRET=your-secret
export MINIO_ENDPOINT=localhost:9000

python3 scripts/test_qwen_integration.py
```

## Expected Output

### Success Case

```
============================================================
CPU Bridge → Qwen GPU Server Integration Test
============================================================

=== Checking Qwen Server Status ===
✓ Qwen server is reachable at http://localhost:8002

=== Uploading Test Images to MinIO ===
Uploading masked_person.png...
✓ Uploaded: vton-inputs-private/test-user-qwen/test-session-qwen/masked_person.png
Uploading cloth.png...
✓ Uploaded: vton-inputs-private/test-user-qwen/test-session-qwen/cloth.png

=== Creating Job via CPU Bridge ===
✓ Job created successfully
  Job ID: abc123-def456-...
  Status: QUEUED

=== Monitoring Job abc123-def456-... ===
Waiting for job to be dispatched to Qwen server...

[2s] Status: QUEUED
[4s] Status: RUNNING → GPU: qwen-gpu-1

✓ SUCCESS: Job reached Qwen server!
  GPU Node: qwen-gpu-1
  Status: RUNNING

============================================================
✅ TEST PASSED: Job successfully reached Qwen server!
============================================================
```

## What the Test Verifies

1. ✅ **Image Upload**: Test images are uploaded to MinIO
2. ✅ **Job Creation**: Job is created via CPU Bridge API
3. ✅ **Queue System**: Job is enqueued to Qwen queue
4. ✅ **Scheduler Dispatch**: Qwen scheduler picks up the job
5. ✅ **GPU Communication**: Job is sent to Qwen server
6. ✅ **Status Update**: Job status changes to RUNNING with gpu_node_id

## Troubleshooting

### Qwen Server Not Reachable

```
✗ Qwen server is NOT reachable at http://localhost:8002
```

**Solution:**
- Ensure Qwen server is running
- Check the URL is correct
- Verify network connectivity
- Check firewall settings

### Images Not Found

```
ERROR: masked_person.png not found in /home/fashionx/qwen_production/vtryon2/input
```

**Solution:**
- Ensure images exist in the input directory
- Check file names match exactly:
  - `masked_person.png`
  - `cloth.png`

### Job Stuck in QUEUED

If job stays in QUEUED status:

1. **Check CPU Bridge logs:**
   ```bash
   docker-compose -f docker-compose.test.yaml logs cpu-bridge | grep -i qwen
   ```

2. **Check Qwen scheduler:**
   - Verify Qwen scheduler thread is running
   - Check for errors in logs

3. **Check GPU status:**
   ```bash
   curl -H "X-Internal-Auth: test-secret" http://localhost:8002/gpu/status
   ```

### Job Fails to Dispatch

If job doesn't reach RUNNING:

1. **Check authentication:**
   - Verify `BRIDGE_TO_GPU_SECRET` matches in both services
   - Check CPU Bridge logs for 401 errors

2. **Check network:**
   - Verify CPU Bridge can reach Qwen server
   - Check DNS resolution

3. **Check MinIO:**
   - Verify images are accessible
   - Check MinIO logs for download errors

## Next Steps

Once this test passes:

1. **Verify Job Processing**: Check Qwen server logs to see job being processed
2. **Test Multiple Jobs**: Create multiple jobs to test queue handling
3. **Test Error Cases**: Test with invalid images, busy GPU, etc.
4. **Performance Testing**: Measure job dispatch latency

## Notes

- This test does NOT verify inference completion (Asset Service callback)
- The test only verifies that jobs reach the Qwen server
- Job may complete or fail on the GPU server - that's expected for this test
- The test times out after 120 seconds if job doesn't reach RUNNING status




