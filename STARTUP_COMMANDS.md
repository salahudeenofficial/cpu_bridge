# CPU Bridge Startup Commands

## Quick Start

### Option 1: Using the startup script (Recommended)
```bash
cd /home/fashionx/cpu_bridge
./start_cpu_bridge.sh
```

### Option 2: Manual startup with environment variables
```bash
cd /home/fashionx/cpu_bridge

# Set environment variables
export MINIO_ENDPOINT=192.168.86.2:9000
export MINIO_ACCESS_KEY=admin
export MINIO_SECRET_KEY=supersecret
export MINIO_BUCKET=fashionx-storage
export FLUX_GPU_1_URL=http://64.62.194.202:31058

# Optional: Set authentication secrets
export GATEWAY_TO_BRIDGE_SECRET=your-secret-here
export BRIDGE_TO_GPU_SECRET=your-secret-here

# Optional: Set database connection (if using PostgreSQL)
export POSTGRES_HOST=localhost
export POSTGRES_PORT=5432
export POSTGRES_DB=vton_bridge
export POSTGRES_USER=postgres
export POSTGRES_PASSWORD=postgres

# Optional: Set Kafka broker (if using Kafka)
export KAFKA_BROKER_1=localhost:9092

# Activate virtual environment (if using one)
source venv/bin/activate  # or: python3 -m venv venv && source venv/bin/activate

# Install dependencies (first time only)
pip install -r requirements.txt

# Run database migrations (if using PostgreSQL)
alembic upgrade head

# Start the application
uvicorn app.main:app --host 0.0.0.0 --port 8080
```

### Option 3: Using Docker (if you have docker-compose)
```bash
cd /home/fashionx/cpu_bridge

# Set environment variables in docker-compose or .env file
export MINIO_ENDPOINT=192.168.86.2:9000
export MINIO_ACCESS_KEY=admin
export MINIO_SECRET_KEY=supersecret
export MINIO_BUCKET=fashionx-storage
export FLUX_GPU_1_URL=http://64.62.194.202:31058

# Start with docker-compose
docker-compose up -d cpu-bridge
```

## Configuration Summary

The CPU Bridge is configured with:
- **MinIO**: `192.168.86.2:9000` (bucket: `fashionx-storage`)
- **Flux GPU Server**: `http://64.62.194.202:31058`
- **Host**: `0.0.0.0` (listens on all interfaces)
- **Port**: `8080`

## Verify Service is Running

Once started, verify the service:

```bash
# Check health endpoint
curl http://localhost:8080/health

# Check root endpoint
curl http://localhost:8080/

# Check metrics
curl http://localhost:8080/metrics
```

## Test Job Creation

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

## Troubleshooting

### Service won't start
- Check if port 8080 is already in use: `lsof -i :8080`
- Verify all environment variables are set correctly
- Check logs for errors

### Can't connect to MinIO
- Verify MinIO is running at `192.168.86.2:9000`
- Check network connectivity: `ping 192.168.86.2`
- Verify credentials are correct

### Can't connect to Flux GPU
- Verify Flux GPU server is running at `64.62.194.202:31058`
- Check network connectivity: `curl http://64.62.194.202:31058/health`
- Verify authentication token matches

### Database connection errors
- Ensure PostgreSQL is running
- Verify database credentials
- Check if database exists: `psql -h localhost -U postgres -l`



