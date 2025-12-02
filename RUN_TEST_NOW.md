# 🚀 Run Qwen Integration Test - Quick Guide

## Step-by-Step

### 1. Ensure CPU Bridge is Running
```bash
cd /home/fashionx/cpu_bridge
docker-compose -f docker-compose.test.yaml ps
# Should show cpu-bridge_1 as "Up"
```

### 2. Start Your Qwen Server
In a separate terminal, start your Qwen GPU server:
```bash
cd /home/fashionx/qwen_production/vtryon2/gpu-server-qwen
# Run your normal startup command
```

### 3. Verify Qwen Server is Running
```bash
# Check if server responds
curl http://localhost:8002/health
# Or check the port you're using
```

### 4. Update CPU Bridge Config (if needed)

If your Qwen server is on a different URL or port, update the config:

**Option A: Environment Variable**
```bash
export QWEN_GPU_1_URL=http://localhost:8002  # Your actual URL
export BRIDGE_TO_GPU_SECRET=your-secret      # Must match Qwen server's internal_auth_token
docker-compose -f docker-compose.test.yaml restart cpu-bridge
```

**Option B: Edit config.yaml**
```yaml
gpu_nodes:
  - node_id: "qwen-gpu-1"
    base_url: "http://localhost:8002"  # Your Qwen server URL
    provider: "qwen"
```

### 5. Run the Test
```bash
cd /home/fashionx/cpu_bridge

# Set Qwen server URL (if different from default)
export QWEN_SERVER_URL=http://localhost:8002

# Run test
python3 scripts/test_qwen_integration.py
```

## What to Expect

### ✅ Success
```
✓ Qwen server is reachable
✓ Images uploaded to MinIO
✓ Job created (QUEUED)
✓ Job dispatched to Qwen server (RUNNING)
✅ TEST PASSED
```

### ❌ Common Issues

**"Qwen server is NOT reachable"**
- Start your Qwen server first
- Check the URL is correct

**"Job stuck in QUEUED"**
- Check CPU Bridge logs: `docker-compose -f docker-compose.test.yaml logs cpu-bridge | grep qwen`
- Verify Qwen scheduler is running

**"401 Unauthorized"**
- Check `BRIDGE_TO_GPU_SECRET` matches Qwen server's `internal_auth_token`

## Quick Commands

```bash
# View CPU Bridge logs
docker-compose -f docker-compose.test.yaml logs -f cpu-bridge

# Check job status
curl -H "X-Internal-Auth: test-gateway-secret" \
  http://localhost:8080/bridge/tryon/{job_id}

# Check Qwen server status
curl -H "X-Internal-Auth: test-secret" \
  http://localhost:8002/gpu/status
```

## Test Images Location

The test uses images from:
```
/home/fashionx/qwen_production/vtryon2/input/
├── masked_person.png  ← Required
└── cloth.png          ← Required
```

Make sure these files exist before running the test!




