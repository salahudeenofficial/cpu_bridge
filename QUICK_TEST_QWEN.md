# Quick Test: CPU Bridge → Qwen Server

## Quick Start

1. **Start CPU Bridge services:**
   ```bash
   cd /home/fashionx/cpu_bridge
   docker-compose -f docker-compose.test.yaml up -d
   ```

2. **Start your Qwen GPU server** (in a separate terminal):
   ```bash
   cd /home/fashionx/qwen_production/vtryon2/gpu-server-qwen
   # Start your Qwen server (however you normally start it)
   ```

3. **Update CPU Bridge config** to point to your Qwen server:
   ```bash
   # Set the Qwen server URL
   export QWEN_GPU_1_URL=http://localhost:8002  # or your actual Qwen server URL
   export BRIDGE_TO_GPU_SECRET=your-secret  # Must match Qwen server's internal_auth_token
   ```

4. **Restart CPU Bridge** (if needed):
   ```bash
   docker-compose -f docker-compose.test.yaml restart cpu-bridge
   ```

5. **Run the test:**
   ```bash
   cd /home/fashionx/cpu_bridge
   export QWEN_SERVER_URL=http://localhost:8002  # Your Qwen server URL
   python3 scripts/test_qwen_integration.py
   ```

## What Happens

1. Test uploads images from `/home/fashionx/qwen_production/vtryon2/input/` to MinIO
2. Creates a job via CPU Bridge API
3. CPU Bridge scheduler dispatches job to your Qwen server
4. Test verifies job status changes to "RUNNING" with gpu_node_id set
5. ✅ Success = Job reached your Qwen server!

## Configuration

Make sure these match between CPU Bridge and Qwen server:

- **Auth Secret**: `BRIDGE_TO_GPU_SECRET` in CPU Bridge = `internal_auth_token` in Qwen server config
- **Server URL**: `QWEN_GPU_1_URL` in CPU Bridge = Your Qwen server's actual URL

## Expected Flow

```
Test Script
  ↓
Upload images to MinIO
  ↓
POST /bridge/tryon → CPU Bridge
  ↓
CPU Bridge creates job (QUEUED)
  ↓
Qwen Scheduler picks up job
  ↓
Downloads images from MinIO
  ↓
POST /tryon → Your Qwen Server
  ↓
Qwen Server accepts (202)
  ↓
CPU Bridge updates job (RUNNING)
  ↓
✅ Test verifies job reached server!
```

## Troubleshooting

**Job stuck in QUEUED:**
- Check CPU Bridge logs: `docker-compose -f docker-compose.test.yaml logs cpu-bridge | grep qwen`
- Verify Qwen server is reachable
- Check auth secret matches

**401 Unauthorized:**
- Verify `BRIDGE_TO_GPU_SECRET` matches Qwen server's `internal_auth_token`

**Images not found:**
- Ensure images exist in `/home/fashionx/qwen_production/vtryon2/input/`
- Files needed: `masked_person.png`, `cloth.png`




