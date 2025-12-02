# CPU Bridge - Quick Start Guide

## Prerequisites

- Python 3.8+
- PostgreSQL
- Kafka (or use docker-compose)
- MinIO (or use docker-compose)
- GPU servers (Flux and Qwen)

## Setup Steps

### 1. Install Message Broker Component

```bash
cd kafka_component
pip install -e .
cd ..
```

### 2. Install Dependencies

```bash
pip install -r requirements.txt
```

### 3. Configure Environment

Create a `.env` file or set environment variables:

```bash
# Required secrets
export GATEWAY_TO_BRIDGE_SECRET=$(openssl rand -hex 32)
export BRIDGE_TO_GPU_SECRET=$(openssl rand -hex 32)

# GPU Nodes
export FLUX_GPU_1_URL=https://flux-gpu-1.internal:8000
export QWEN_GPU_1_URL=https://qwen-gpu-1.internal:8000

# Kafka
export KAFKA_BROKER_1=localhost:9092

# MinIO
export MINIO_ENDPOINT=localhost:9000
export MINIO_ACCESS_KEY=minioadmin
export MINIO_SECRET_KEY=minioadmin
export MINIO_BUCKET=vton-inputs-private

# PostgreSQL
export POSTGRES_HOST=localhost
export POSTGRES_PORT=5432
export POSTGRES_DB=vton_bridge
export POSTGRES_USER=postgres
export POSTGRES_PASSWORD=postgres
```

### 4. Initialize Database

```bash
# Create database
createdb vton_bridge

# Run migrations
alembic upgrade head
```

### 5. Run Application

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8080
```

## Testing the API

### Create a Job

```bash
curl -X POST http://localhost:8080/bridge/tryon \
  -H "Content-Type: application/json" \
  -H "X-Internal-Auth: YOUR_GATEWAY_TO_BRIDGE_SECRET" \
  -d '{
    "user_id": "U1",
    "session_id": "S1",
    "provider": "flux",
    "storage_keys": {
      "user_image": "vton-inputs-private/U1/S1/J123/user.png",
      "user_mask": "vton-inputs-private/U1/S1/J123/mask.png",
      "garment_image": "vton-inputs-private/U1/S1/J123/garment.png"
    },
    "config": {
      "seed": 42,
      "steps": 30,
      "guidance_scale": 5.0
    }
  }'
```

### Check Job Status

```bash
curl -X GET http://localhost:8080/bridge/tryon/{job_id} \
  -H "X-Internal-Auth: YOUR_GATEWAY_TO_BRIDGE_SECRET"
```

### Health Check

```bash
curl http://localhost:8080/health
```

## Architecture Overview

- **Dual Queues**: Separate queues for Flux and Qwen jobs
- **Dual Schedulers**: Independent scheduler threads with round-robin
- **Message Broker Abstraction**: Uses message_broker component for Kafka
- **Background Threads**: Schedulers and watchdog run as daemon threads

## Next Steps

1. Set up docker-compose for local testing (Kafka, PostgreSQL, MinIO)
2. Configure GPU servers
3. Set up monitoring and alerting
4. Deploy to production

## Troubleshooting

### Import Error: message_broker not found
```bash
cd kafka_component && pip install -e . && cd ..
```

### Database Connection Error
Check PostgreSQL is running and credentials are correct.

### Kafka Connection Error
Check Kafka brokers are accessible and topics exist:
- `vton.completed.raw`
- `vton.completed.public`

### MinIO Connection Error
Check MinIO is running and bucket exists:
- `vton-inputs-private`




