# CPU Bridge - Directory Structure

## Recommended Project Structure

```
cpu-bridge/
├── app/
│   ├── __init__.py
│   ├── main.py                    # FastAPI application entrypoint
│   │
│   ├── routers/
│   │   ├── __init__.py
│   │   ├── tryon.py               # POST /bridge/tryon, GET /bridge/tryon/{job_id}
│   │   └── health.py              # GET /health, GET /metrics
│   │
│   ├── service/
│   │   ├── __init__.py
│   │   ├── config.py              # Configuration loader (YAML + env)
│   │   ├── auth.py                # X-Internal-Auth header validation
│   │   ├── queue_manager.py       # Flux/Qwen queue management
│   │   ├── scheduler.py           # Base scheduler class
│   │   ├── flux_scheduler.py      # Flux scheduler thread
│   │   ├── qwen_scheduler.py      # Qwen scheduler thread
│   │   ├── gpu_client.py          # GPU status check + job dispatch
│   │   ├── minio_client.py        # MinIO read-only client
│   │   ├── kafka_consumer.py      # Consumes vton.completed.raw
│   │   ├── kafka_producer.py      # Produces vton.completed.public
│   │   └── watchdog.py            # Timeout scanner thread
│   │
│   ├── database/
│   │   ├── __init__.py
│   │   ├── connection.py          # PostgreSQL connection pool
│   │   └── migrations/            # Alembic migrations
│   │
│   └── utils/
│       ├── __init__.py
│       ├── logging.py              # Structured JSON logging
│       └── metrics.py             # Prometheus metrics
│
├── models/
│   ├── __init__.py
│   ├── db_models.py                # SQLAlchemy models (VtonJob)
│   └── dto.py                      # Pydantic schemas (request/response)
│
├── configs/
│   ├── config.yaml                 # Base configuration
│   ├── config.dev.yaml             # Development overrides
│   ├── config.prod.yaml            # Production overrides
│   └── CONFIG_GUIDE.md             # Configuration documentation
│
├── tests/
│   ├── __init__.py
│   ├── test_routers/
│   ├── test_services/
│   ├── test_models/
│   └── fixtures/
│
├── scripts/
│   ├── generate_secrets.sh         # Generate auth secrets
│   ├── setup_db.sh                 # Database setup
│   └── migrate_db.sh               # Run migrations
│
├── .env.example                    # Environment variables template
├── .gitignore
├── Dockerfile
├── docker-compose.yml              # Local development setup
├── requirements.txt
├── README.md
├── ARCHITECTURE.md                 # Detailed architecture plan
├── IMPLEMENTATION_SUMMARY.md       # Quick reference
└── DIRECTORY_STRUCTURE.md          # This file
```

## Key Files Description

### Application Entry Point
- **app/main.py**: FastAPI app initialization, startup/shutdown events, background thread management

### Routers
- **app/routers/tryon.py**: Job creation and status endpoints
- **app/routers/health.py**: Health checks and metrics

### Services

#### Queue & Scheduling
- **app/service/queue_manager.py**: 
  - Thread-safe queue management
  - `flux_queue` and `qwen_queue` instances
  - Queue size tracking
  
- **app/service/scheduler.py**: 
  - Base scheduler class with common logic
  - Round-robin node selection
  
- **app/service/flux_scheduler.py**: 
  - Flux-specific scheduler thread
  - Polls flux_queue, dispatches to Flux GPUs
  
- **app/service/qwen_scheduler.py**: 
  - Qwen-specific scheduler thread
  - Polls qwen_queue, dispatches to Qwen GPUs

#### External Services
- **app/service/gpu_client.py**: 
  - `/gpu/status` checks
  - `/tryon` job dispatch (multipart)
  - Round-robin node selection helper
  
- **app/service/minio_client.py**: 
  - Read-only MinIO client
  - Image download methods
  
- **app/service/kafka_consumer.py**: 
  - Consumes `vton.completed.raw`
  - Updates job status in DB
  - Publishes to public topic
  
- **app/service/kafka_producer.py**: 
  - Produces `vton.completed.public`
  - Simplified event format

#### System Services
- **app/service/config.py**: 
  - Loads YAML configs
  - Overrides with environment variables
  - Configuration validation
  
- **app/service/auth.py**: 
  - Validates `X-Internal-Auth` header
  - Generates auth headers for GPU calls
  
- **app/service/watchdog.py**: 
  - Periodic timeout scanner
  - Marks stale RUNNING jobs as TIMEOUT

### Models
- **models/db_models.py**: 
  - SQLAlchemy `VtonJob` model
  - Database session management
  
- **models/dto.py**: 
  - Pydantic request schemas (CreateJobRequest)
  - Pydantic response schemas (JobResponse, JobStatus)

### Configuration
- **configs/config.yaml**: Base configuration with all settings
- **configs/config.dev.yaml**: Development overrides
- **configs/config.prod.yaml**: Production overrides
- **.env**: Environment variables (secrets, URLs) - NOT in git

### Database
- **app/database/connection.py**: 
  - SQLAlchemy engine and session factory
  - Connection pool configuration
  
- **app/database/migrations/**: 
  - Alembic migration files
  - Schema versioning

## Implementation Order

1. **Setup Phase**
   - Create directory structure
   - Set up configuration loader
   - Set up logging
   - Set up database connection

2. **Models Phase**
   - Define SQLAlchemy models
   - Define Pydantic schemas
   - Create database migrations

3. **Core Services Phase**
   - Implement queue manager
   - Implement GPU client
   - Implement MinIO client
   - Implement Kafka consumer/producer

4. **Scheduling Phase**
   - Implement base scheduler
   - Implement Flux scheduler thread
   - Implement Qwen scheduler thread
   - Implement watchdog

5. **API Phase**
   - Implement auth middleware
   - Implement tryon router
   - Implement health router
   - Wire up FastAPI app

6. **Integration Phase**
   - Test end-to-end flows
   - Add metrics
   - Add error handling
   - Add monitoring

7. **Deployment Phase**
   - Create Dockerfile
   - Create docker-compose for local dev
   - Create Kubernetes manifests
   - Set up CI/CD




