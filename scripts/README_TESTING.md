# Testing Scripts

## Available Tests

### 1. `test_qwen_integration.py` - Qwen Server Integration Test

**Purpose**: Verify CPU Bridge can send jobs to your Qwen GPU server

**Usage**:
```bash
# Basic usage
python3 scripts/test_qwen_integration.py

# With custom configuration
export QWEN_SERVER_URL=http://your-server:8002
export BRIDGE_URL=http://localhost:8080
python3 scripts/test_qwen_integration.py
```

**What it does**:
1. Checks Qwen server is reachable
2. Uploads test images from `/home/fashionx/qwen_production/vtryon2/input/` to MinIO
3. Creates a job via CPU Bridge API
4. Monitors job until it reaches Qwen server (status = RUNNING)

**Requirements**:
- Qwen server running and accessible
- Test images in input directory:
  - `masked_person.png`
  - `cloth.png`
- CPU Bridge running
- MinIO accessible

### 2. `test-job.sh` - Basic Job Creation Test

**Purpose**: Quick test to create and monitor a job

**Usage**:
```bash
./scripts/test-job.sh
```

### 3. `test-setup.sh` - Infrastructure Setup

**Purpose**: Initialize all services for testing

**Usage**:
```bash
./scripts/test-setup.sh
```

## Test Configuration

### Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `BRIDGE_URL` | `http://localhost:8080` | CPU Bridge API URL |
| `QWEN_SERVER_URL` | `http://localhost:8002` | Qwen GPU server URL |
| `GATEWAY_TO_BRIDGE_SECRET` | `test-gateway-secret` | Auth secret for Bridge API |
| `MINIO_ENDPOINT` | `localhost:9000` | MinIO server endpoint |
| `MINIO_ACCESS_KEY` | `minioadmin` | MinIO access key |
| `MINIO_SECRET_KEY` | `minioadmin` | MinIO secret key |
| `MINIO_BUCKET` | `vton-inputs-private` | MinIO bucket name |

## Running Tests

### Prerequisites

```bash
# Install Python dependencies
pip install requests minio

# Ensure services are running
docker-compose -f docker-compose.test.yaml up -d
```

### Quick Test Flow

1. **Start Qwen server** (in separate terminal)
2. **Run integration test:**
   ```bash
   cd /home/fashionx/cpu_bridge
   python3 scripts/test_qwen_integration.py
   ```

## Expected Results

### Success Output

```
✓ Qwen server is reachable
✓ Images uploaded to MinIO
✓ Job created (status: QUEUED)
✓ Job dispatched to Qwen server (status: RUNNING)
✅ TEST PASSED
```

### Failure Cases

- **Server not reachable**: Check Qwen server is running
- **Images not found**: Check input directory has required files
- **Job stuck in QUEUED**: Check CPU Bridge logs, verify scheduler is running
- **401 Unauthorized**: Check auth secrets match

## Debugging

### View CPU Bridge Logs

```bash
docker-compose -f docker-compose.test.yaml logs -f cpu-bridge
```

### Check Job Status

```bash
curl -H "X-Internal-Auth: test-gateway-secret" \
  http://localhost:8080/bridge/tryon/{job_id}
```

### Check Qwen Server Status

```bash
curl -H "X-Internal-Auth: test-secret" \
  http://localhost:8002/gpu/status
```

### View Queue Metrics

```bash
curl http://localhost:8080/metrics | grep queue
```




