# CPU Bridge - Concise Architectural Overview

## System Purpose
Orchestrates Virtual Try-On jobs between Backend Gateway, GPU servers (Flux/Qwen), and supporting services (Kafka, MinIO, PostgreSQL).

## Core Design Principles

### 1. Dual Queue Architecture
- **Flux Queue**: In-memory thread-safe queue for Flux provider jobs
- **Qwen Queue**: In-memory thread-safe queue for Qwen provider jobs
- Jobs routed to appropriate queue based on `provider` field

### 2. Dual Scheduler Threads
- **Flux Scheduler Thread**: 
  - Monitors `flux_queue`
  - Round-robin through Flux GPU nodes
  - Dispatches jobs to available Flux GPUs
  
- **Qwen Scheduler Thread**:
  - Monitors `qwen_queue`
  - Round-robin through Qwen GPU nodes
  - Dispatches jobs to available Qwen GPUs

### 3. Round-Robin Algorithm
```
For each scheduler:
  1. Get next node in rotation (round-robin)
  2. Check /gpu/status → Is node busy?
  3. If busy → Try next node
  4. If all busy → Leave job in queue, retry next cycle
  5. If free → Dispatch job, update round-robin index
```

## Component Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                      CPU BRIDGE                              │
│                                                              │
│  ┌─────────────┐                                            │
│  │  FastAPI    │  POST /bridge/tryon                        │
│  │  REST API   │  → Route to provider queue                 │
│  └──────┬──────┘                                            │
│         │                                                    │
│  ┌──────▼──────────────────────────────────────┐           │
│  │  Queue Manager                              │           │
│  │  ┌──────────┐        ┌──────────┐          │           │
│  │  │  Flux    │        │  Qwen    │          │           │
│  │  │  Queue   │        │  Queue   │          │           │
│  │  └────┬─────┘        └────┬─────┘          │           │
│  └───────┼───────────────────┼────────────────┘           │
│          │                   │                              │
│  ┌───────▼──────────┐  ┌─────▼──────────┐                 │
│  │ Flux Scheduler   │  │ Qwen Scheduler  │                 │
│  │ Thread           │  │ Thread          │                 │
│  │ (Round-Robin)    │  │ (Round-Robin)   │                 │
│  └───────┬──────────┘  └─────┬──────────┘                 │
│          │                   │                              │
│  ┌───────▼───────────────────▼──────────┐                 │
│  │         GPU Client Service            │                 │
│  │  - Status checks (/gpu/status)        │                 │
│  │  - Job dispatch (/tryon)              │                 │
│  └───────┬───────────────────┬──────────┘                 │
│          │                   │                              │
│  ┌───────▼───────────────────▼──────────┐                 │
│  │      MinIO Client (Read-only)         │                 │
│  └───────────────────────────────────────┘                 │
│                                                              │
│  ┌──────────────────────────────────────┐                 │
│  │  Kafka Consumer (vton.completed.raw) │                 │
│  └───────────────┬──────────────────────┘                 │
│                  │                                          │
│  ┌───────────────▼──────────────────────┐                 │
│  │  Kafka Producer (vton.completed.pub)  │                 │
│  └───────────────────────────────────────┘                 │
│                                                              │
│  ┌──────────────────────────────────────┐                 │
│  │  Watchdog Thread (Timeout Scanner)    │                 │
│  └───────────────────────────────────────┘                 │
│                                                              │
│  ┌──────────────────────────────────────┐                 │
│  │  PostgreSQL (Job State)              │                 │
│  └───────────────────────────────────────┘                 │
└─────────────────────────────────────────────────────────────┘
         │                    │
    ┌────▼────┐          ┌─────▼─────┐
    │  Flux   │          │   Qwen    │
    │  GPUs   │          │   GPUs    │
    └─────────┘          └───────────┘
```

## Data Flow

### Job Creation
```
1. Backend Gateway → POST /bridge/tryon
2. Validate X-Internal-Auth header
3. Generate job_id (UUID)
4. Insert into PostgreSQL (status=QUEUED)
5. Route to provider queue:
   - provider="flux" → flux_queue.put(job)
   - provider="qwen" → qwen_queue.put(job)
6. Return 201 {job_id, status: "QUEUED"}
```

### Job Dispatch (Flux Example)
```
1. Flux Scheduler Thread polls flux_queue
2. Get job from queue
3. Round-robin: Select next Flux GPU node
4. GET {node}/gpu/status
5. If busy → Try next node (round-robin)
6. If all busy → Leave in queue, retry next cycle
7. If free:
   a. Download images from MinIO
   b. POST {node}/tryon (multipart)
   c. If 202 Accepted:
      - Update DB: status=RUNNING, gpu_node_id, started_at
      - Remove from queue
   d. If 429 Busy → Try next node
```

### Job Completion
```
1. Asset Service → Kafka: vton.completed.raw
2. Kafka Consumer receives message
3. Lookup job_id in PostgreSQL
4. Update job:
   - status = SUCCESS/FAILED
   - output_image_url (if success)
   - error (if failed)
   - finished_at = now()
5. Publish to vton.completed.public
6. Backend Gateway consumes event
```

## Configuration Structure

### Configuration Files
1. **config.yaml** - Base configuration (all settings)
2. **config.dev.yaml** - Development overrides
3. **config.prod.yaml** - Production overrides
4. **.env** - Environment variables (secrets, URLs)

### Key Configuration Sections
- **auth**: Gateway→Bridge and Bridge→GPU secrets
- **gpu_nodes**: Flux and Qwen GPU node URLs
- **kafka**: Brokers, topics, consumer groups, security
- **minio**: Endpoint, credentials, bucket
- **postgresql**: Connection string, pool settings, SSL
- **scheduler**: Poll intervals, timeouts, round-robin settings

## Threading Model

| Thread | Purpose | Frequency |
|--------|---------|-----------|
| Main Thread | FastAPI HTTP server | Continuous |
| Flux Scheduler | Poll flux_queue, dispatch to Flux GPUs | Every 2 seconds |
| Qwen Scheduler | Poll qwen_queue, dispatch to Qwen GPUs | Every 2 seconds |
| Kafka Consumer | Consume vton.completed.raw | Continuous |
| Watchdog | Scan for timeout jobs | Every 30 seconds |

## Database Schema

### vton_jobs Table
```sql
- job_id (UUID, PK)
- user_id, session_id
- provider (flux/qwen)
- storage_keys (JSONB)
- config (JSONB)
- status (QUEUED/RUNNING/SUCCESS/FAILED/TIMEOUT)
- gpu_node_id, output_image_url, error
- created_at, started_at, finished_at, updated_at

Indexes:
- (status, created_at) - for scheduler queries
- (user_id) - for user history
- (provider, status) - for provider-specific queries
```

## API Endpoints

| Endpoint | Method | Purpose |
|----------|--------|---------|
| `/bridge/tryon` | POST | Create job, route to provider queue |
| `/bridge/tryon/{job_id}` | GET | Get job status |
| `/health` | GET | Health check (DB, Kafka, MinIO, GPU) |
| `/metrics` | GET | Prometheus metrics |

## Security

- **Authentication**: `X-Internal-Auth` header validation
- **Secrets**: Separate secrets for Gateway→Bridge and Bridge→GPU
- **Network**: Internal VPC only (no public exposure)
- **Access Control**: MinIO read-only, PostgreSQL job state only
- **TLS/SSL**: Enabled for all external connections in production

## Monitoring

### Metrics (Prometheus)
- Queue sizes (flux_queue, qwen_queue)
- Job counts by status and provider
- Scheduler loop durations
- GPU status check durations
- Kafka consumer lag

### Logging
- Structured JSON logs
- Event types: job_created, job_dispatched, job_completed, job_timeout
- Include: job_id, user_id, provider, gpu_node_id, timestamps

## Scalability

- **Multi-Replica**: `SELECT ... FOR UPDATE SKIP LOCKED` for schedulers
- **Kafka Consumer Groups**: Load balancing across replicas
- **Connection Pooling**: DB and HTTP clients
- **Async Operations**: Non-blocking I/O where possible

## Key Implementation Details

### Round-Robin State Management
- Each scheduler maintains its own `current_index`
- Starts from last used node
- Wraps around when reaching end of node list
- Skips busy nodes, continues to next

### Queue Management
- Thread-safe queues (queue.Queue or asyncio.Queue)
- Non-blocking dequeue operations
- Queue size tracking for metrics
- Optional: Redis queues for multi-replica deployments

### Error Handling
- GPU 429 (Busy) → Try next node
- GPU 401 (Unauthorized) → Log critical, alert
- GPU timeout → Retry with next node
- MinIO failure → Mark job FAILED
- Kafka errors → Retry with exponential backoff

## Next Steps

1. Set up project structure
2. Implement configuration loader
3. Implement database models and migrations
4. Implement queue manager
5. Implement scheduler threads with round-robin
6. Implement GPU client
7. Implement MinIO client
8. Implement Kafka consumer/producer
9. Implement FastAPI routers
10. Implement watchdog
11. Add logging and metrics
12. Add tests
13. Create Dockerfile and deployment configs




