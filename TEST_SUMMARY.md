# Test Summary - CPU Bridge → Qwen Server Integration

## What Was Created

### 1. Integration Test Script
**File**: `scripts/test_qwen_integration.py`

A comprehensive Python script that:
- ✅ Checks Qwen server connectivity
- ✅ Uploads test images from your input directory to MinIO
- ✅ Creates a job via CPU Bridge API
- ✅ Monitors job status until it reaches Qwen server
- ✅ Verifies job was successfully dispatched

### 2. Test Documentation
- `TEST_QWEN_INTEGRATION.md` - Detailed test documentation
- `QUICK_TEST_QWEN.md` - Quick start guide
- `scripts/README_TESTING.md` - Testing scripts overview

### 3. Shell Wrapper
**File**: `scripts/test_qwen_integration.sh`

Convenient shell script wrapper for the Python test

## Test Flow

```
┌─────────────────┐
│  Test Script    │
└────────┬────────┘
         │
         ├─→ Check Qwen Server (reachable?)
         │
         ├─→ Upload Images to MinIO
         │   - masked_person.png
         │   - cloth.png
         │
         ├─→ POST /bridge/tryon
         │   └─→ CPU Bridge
         │       ├─→ Creates job (QUEUED)
         │       └─→ Enqueues to qwen_queue
         │
         ├─→ Qwen Scheduler picks up job
         │   ├─→ Downloads images from MinIO
         │   ├─→ Checks GPU status
         │   └─→ POST /tryon → Qwen Server
         │
         └─→ Monitor Job Status
             └─→ Wait for status = RUNNING
                 └─→ ✅ SUCCESS!
```

## Quick Start

### 1. Start CPU Bridge Services
```bash
cd /home/fashionx/cpu_bridge
docker-compose -f docker-compose.test.yaml up -d
```

### 2. Start Your Qwen Server
```bash
cd /home/fashionx/qwen_production/vtryon2/gpu-server-qwen
# Start your Qwen server (your normal startup command)
```

### 3. Configure CPU Bridge
Update CPU Bridge config to point to your Qwen server:

```bash
# Option 1: Environment variables
export QWEN_GPU_1_URL=http://localhost:8002
export BRIDGE_TO_GPU_SECRET=your-secret

# Option 2: Update configs/config.yaml
# Set QWEN_GPU_1_URL to your server URL
```

### 4. Run Test
```bash
cd /home/fashionx/cpu_bridge
export QWEN_SERVER_URL=http://localhost:8002
python3 scripts/test_qwen_integration.py
```

## What the Test Verifies

✅ **Image Upload**: Test images uploaded to MinIO  
✅ **Job Creation**: Job created via API  
✅ **Queue System**: Job enqueued to Qwen queue  
✅ **Scheduler**: Qwen scheduler picks up job  
✅ **Image Download**: Images downloaded from MinIO  
✅ **GPU Communication**: Job sent to Qwen server  
✅ **Status Update**: Job status = RUNNING with gpu_node_id  

## Success Criteria

The test passes when:
- Job status changes from QUEUED → RUNNING
- Job has a `gpu_node_id` set
- This confirms the job reached your Qwen server

## Configuration Requirements

### CPU Bridge Configuration

In `configs/config.yaml` or environment variables:
```yaml
gpu_nodes:
  - node_id: "qwen-gpu-1"
    base_url: "http://localhost:8002"  # Your Qwen server URL
    provider: "qwen"

auth:
  bridge_to_gpu_secret: "your-secret"  # Must match Qwen server
```

### Qwen Server Configuration

In your Qwen server config:
```yaml
server:
  node_id: "qwen-gpu-1"  # Should match CPU Bridge config

security:
  internal_auth_token: "your-secret"  # Must match BRIDGE_TO_GPU_SECRET
```

## Test Images

The test uses images from:
```
/home/fashionx/qwen_production/vtryon2/input/
├── masked_person.png  (required)
└── cloth.png          (required)
```

These are uploaded to MinIO at:
```
vton-inputs-private/test-user-qwen/test-session-qwen/masked_person.png
vton-inputs-private/test-user-qwen/test-session-qwen/cloth.png
```

## Expected Output

```
============================================================
CPU Bridge → Qwen GPU Server Integration Test
============================================================

=== Checking Qwen Server Status ===
✓ Qwen server is reachable at http://localhost:8002
  Node ID: qwen-gpu-1

=== Uploading Test Images to MinIO ===
Uploading masked_person.png...
✓ Uploaded: vton-inputs-private/test-user-qwen/.../masked_person.png
Uploading cloth.png...
✓ Uploaded: vton-inputs-private/test-user-qwen/.../cloth.png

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

## Troubleshooting

### Job Stuck in QUEUED

**Check CPU Bridge logs:**
```bash
docker-compose -f docker-compose.test.yaml logs cpu-bridge | grep -i qwen
```

**Check Qwen scheduler:**
- Verify scheduler thread is running
- Check for errors in logs

### 401 Unauthorized

**Verify secrets match:**
- CPU Bridge: `BRIDGE_TO_GPU_SECRET`
- Qwen Server: `internal_auth_token` in config

### Images Not Found

**Check input directory:**
```bash
ls -la /home/fashionx/qwen_production/vtryon2/input/
```

Required files:
- `masked_person.png`
- `cloth.png`

### Qwen Server Not Reachable

**Check server is running:**
```bash
curl http://localhost:8002/health
```

**Check URL in CPU Bridge config:**
- Verify `QWEN_GPU_1_URL` is correct
- Check network connectivity

## Next Steps After Test Passes

1. **Verify Job Processing**: Check Qwen server logs to see job being processed
2. **Test Multiple Jobs**: Create multiple jobs to test queue handling
3. **Test Error Cases**: Test with invalid images, busy GPU, etc.
4. **Performance Testing**: Measure job dispatch latency

## Notes

- This test does NOT verify inference completion
- The test only verifies jobs reach the Qwen server
- Job may complete or fail on GPU server - that's expected
- Test times out after 120 seconds if job doesn't reach RUNNING




