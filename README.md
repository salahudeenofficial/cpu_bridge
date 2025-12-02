# CPU Bridge

Orchestrator and scheduler for Virtual Try-On (VTON) jobs between Backend Gateway, GPU servers (Flux & Qwen), and supporting services.

## Features

- **Dual Queue System**: Separate queues for Flux and Qwen jobs
- **Dual Scheduler Threads**: Independent schedulers with round-robin load balancing
- **Message Queue Abstraction**: Uses message_broker component for Kafka integration
- **Job Lifecycle Management**: QUEUED → RUNNING → SUCCESS/FAILED/TIMEOUT
- **Health Monitoring**: Health checks and Prometheus metrics
- **Timeout Detection**: Watchdog thread for detecting stuck jobs

## Architecture

See [ARCHITECTURAL_OVERVIEW.md](ARCHITECTURAL_OVERVIEW.md) for detailed architecture documentation.

## Installation

1. Install the message_broker component:
```bash
cd kafka_component
pip install .
cd ..
```

2. Install dependencies:
```bash
pip install -r requirements.txt
```

3. Set up environment variables (see `.env.example` or `configs/CONFIG_GUIDE.md`)

4. Initialize database:
```bash
# Create database tables
python -m alembic upgrade head
```

## Configuration

Configuration is loaded from:
1. `configs/config.yaml` (base configuration)
2. `configs/config.dev.yaml` or `configs/config.prod.yaml` (environment-specific)
3. Environment variables (highest priority)

See [configs/CONFIG_GUIDE.md](configs/CONFIG_GUIDE.md) for detailed configuration instructions.

## Running

```bash
# Development
uvicorn app.main:app --reload --host 0.0.0.0 --port 8080

# Production
uvicorn app.main:app --host 0.0.0.0 --port 8080 --workers 1
```

Note: Use `--workers 1` because the application uses background threads for schedulers.

## API Endpoints

- `POST /bridge/tryon` - Create a VTON job
- `GET /bridge/tryon/{job_id}` - Get job status
- `GET /health` - Health check
- `GET /metrics` - Prometheus metrics

## Testing

The application can be tested using docker-compose (to be provided) which includes:
- Kafka and Zookeeper
- PostgreSQL
- MinIO
- Mock GPU servers (optional)

## Project Structure

See [DIRECTORY_STRUCTURE.md](DIRECTORY_STRUCTURE.md) for detailed project structure.

## License

Proprietary




