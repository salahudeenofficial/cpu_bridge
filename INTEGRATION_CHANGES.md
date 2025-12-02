# CPU Bridge Integration Changes

## Summary of Changes

### 1. MinIO Configuration Updated
- **Endpoint**: `192.168.86.2:9000`
- **Access Key**: `admin`
- **Secret Key**: `supersecret`
- **Bucket**: `fashionx-storage`
- **Secure**: Changed to `false` (HTTP instead of HTTPS)

### 2. Flux GPU Server Configuration
- **URL**: `http://64.62.194.202:31058`
- Only one Flux GPU server configured
- Removed all other Flux and Qwen GPU nodes

### 3. Qwen Provider Removed
- Removed Qwen provider from DTO models
- Removed Qwen scheduler from main application
- Removed Qwen-specific validation and logic
- Only Flux provider is now supported

### 4. Application Host
- Application listens on `0.0.0.0:8080` (all interfaces)
- Already configured in `config.yaml` and startup command

## Files Modified

1. `configs/config.yaml` - Updated MinIO and GPU node configuration
2. `models/dto.py` - Removed Qwen from Provider enum and StorageKeys
3. `app/routers/tryon.py` - Removed Qwen validation logic
4. `app/main.py` - Removed Qwen scheduler initialization
5. `app/service/config.py` - Removed Qwen requirement validation
6. `app/service/minio_client.py` - Removed Qwen image download logic
7. `app/service/gpu_client.py` - Removed Qwen file upload logic

## Startup Commands

### Quick Start (Recommended)
```bash
cd /home/fashionx/cpu_bridge
./start_cpu_bridge.sh
```

### Manual Start
```bash
cd /home/fashionx/cpu_bridge

# Set required environment variables
export MINIO_ENDPOINT=192.168.86.2:9000
export MINIO_ACCESS_KEY=admin
export MINIO_SECRET_KEY=supersecret
export MINIO_BUCKET=fashionx-storage
export FLUX_GPU_1_URL=http://64.62.194.202:31058

# Optional: Set authentication secrets
export GATEWAY_TO_BRIDGE_SECRET=your-secret-here
export BRIDGE_TO_GPU_SECRET=your-secret-here

# Optional: Set database (if using PostgreSQL)
export POSTGRES_HOST=localhost
export POSTGRES_PORT=5432
export POSTGRES_DB=vton_bridge
export POSTGRES_USER=postgres
export POSTGRES_PASSWORD=postgres

# Optional: Set Kafka (if using Kafka)
export KAFKA_BROKER_1=localhost:9092

# Install dependencies (first time)
pip install -r requirements.txt

# Run migrations (if using PostgreSQL)
alembic upgrade head

# Start the service
uvicorn app.main:app --host 0.0.0.0 --port 8080
```

## Testing

### 1. Check Health
```bash
curl http://localhost:8080/health
```

### 2. Create Test Job
```bash
curl -X POST http://localhost:8080/bridge/tryon \
  -H "X-Internal-Auth: your-secret-here" \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": "test-user",
    "session_id": "test-session",
    "provider": "flux",
    "storage_keys": {
      "user_image": "fashionx-storage/test-user/test-session/user.png",
      "user_mask": "fashionx-storage/test-user/test-session/mask.png",
      "garment_image": "fashionx-storage/test-user/test-session/garment.png"
    },
    "config": {
      "seed": 42,
      "steps": 30
    }
  }'
```

### 3. Check Job Status
```bash
curl http://localhost:8080/bridge/tryon/{job_id} \
  -H "X-Internal-Auth: your-secret-here"
```

## Configuration Verification

Before starting, verify:
- ✅ MinIO is accessible at `192.168.86.2:9000`
- ✅ MinIO bucket `fashionx-storage` exists
- ✅ Flux GPU server is accessible at `64.62.194.202:31058`
- ✅ Authentication secrets are configured (if required)
- ✅ PostgreSQL is running (if using database)
- ✅ Kafka is running (if using Kafka)

## Notes

- The application now only supports the **Flux** provider
- All Qwen-related code has been removed
- The service listens on `0.0.0.0:8080` to accept connections from any interface
- MinIO is configured to use HTTP (not HTTPS) for local network access



