# CPU Bridge - Architectural Plan

## 1. System Overview

The CPU Bridge is a microservice orchestrator that manages Virtual Try-On (VTON) jobs between:
- **Backend Gateway** (job creation requests)
- **GPU Servers** (Flux & Qwen providers)
- **Asset Service** (result storage)
- **Kafka** (event streaming)
- **MinIO** (input image storage)
- **PostgreSQL** (job state persistence)

## 2. Core Architecture

```
┌─────────────────┐
│ Backend Gateway │
└────────┬────────┘
         │ POST /bridge/tryon
         │ GET /bridge/tryon/{job_id}
         ▼
┌─────────────────────────────────────────────────────────┐
│                    CPU BRIDGE                           │
│                                                          │
│  ┌──────────────┐      ┌──────────────────────────┐   │
│  │  FastAPI     │      │   Internal Queues        │   │
│  │  REST API    │─────▶│  ┌────────┐ ┌────────┐  │   │
│  │              │      │  │ Flux   │ │ Qwen   │  │   │
│  └──────────────┘      │  │ Queue  │ │ Queue  │  │   │
│                        │  └───┬────┘ └───┬────┘  │   │
│                        └──────┼──────────┼───────┘   │
│                               │          │            │
│  ┌────────────────────────────┼──────────┼────────┐ │
│  │  Scheduler Threads         │          │        │ │
│  │  ┌────────────┐  ┌────────────┐      │        │ │
│  │  │ Flux       │  │ Qwen       │      │        │ │
│  │  │ Scheduler  │  │ Scheduler  │      │        │ │
│  │  │ (Round-    │  │ (Round-    │      │        │ │
│  │  │  Robin)    │  │  Robin)    │      │        │ │
│  │  └─────┬──────┘  └─────┬──────┘      │        │ │
│  └────────┼───────────────┼─────────────┘        │
│           │               │                       │
│  ┌────────▼───────────────▼──────────────┐       │
│  │      GPU Client Service               │       │
│  │  - Status checks (/gpu/status)        │       │
│  │  - Job dispatch (/tryon)              │       │
│  └────────┬───────────────┬──────────────┘       │
│           │               │                       │
│  ┌────────▼───────────────▼──────────────┐       │
│  │      MinIO Client (Read-only)         │       │
│  └───────────────────────────────────────┘       │
│                                                   │
│  ┌───────────────────────────────────────────┐  │
│  │  Kafka Consumer (vton.completed.raw)      │  │
│  └───────────────┬───────────────────────────┘  │
│                  │                               │
│  ┌───────────────▼───────────────────────────┐  │
│  │  Kafka Producer (vton.completed.public)   │  │
│  └───────────────────────────────────────────┘  │
│                                                   │
│  ┌───────────────────────────────────────────┐  │
│  │  Watchdog Thread (Timeout Scanner)        │  │
│  └───────────────────────────────────────────┘  │
│                                                   │
│  ┌───────────────────────────────────────────┐  │
│  │  PostgreSQL (Job State)                   │  │
│  └───────────────────────────────────────────┘  │
└───────────────────────────────────────────────────┘
         │                    │
         │                    │
    ┌────▼────┐          ┌────▼────┐
    │  Flux   │          │  Qwen   │
    │  GPUs   │          │  GPUs   │
    └─────────┘          └─────────┘
```

## 3. Component Breakdown

### 3.1 API Layer (FastAPI)
- **Routers:**
  - `POST /bridge/tryon` - Create job, route to provider queue
  - `GET /bridge/tryon/{job_id}` - Get job status
  - `GET /health` - Health check
  - `GET /metrics` - Prometheus metrics

### 3.2 Queue Management
- **Two Internal Queues:**
  - `flux_queue` - Thread-safe queue for Flux jobs
  - `qwen_queue` - Thread-safe queue for Qwen jobs
- **Queue Operations:**
  - Enqueue: When job created with provider="flux" or "qwen"
  - Dequeue: By respective scheduler thread
  - Size tracking for metrics

### 3.3 Scheduler Threads
- **Flux Scheduler Thread:**
  - Monitors `flux_queue`
  - Round-robin through Flux GPU nodes
  - Checks `/gpu/status` before dispatch
  - Dispatches to first available node
  - Updates job status: QUEUED → RUNNING

- **Qwen Scheduler Thread:**
  - Monitors `qwen_queue`
  - Round-robin through Qwen GPU nodes
  - Checks `/gpu/status` before dispatch
  - Dispatches to first available node
  - Updates job status: QUEUED → RUNNING

### 3.4 GPU Client Service
- **Status Check:**
  - `GET {base_url}/gpu/status`
  - Returns: `{busy: bool, current_job_id: str?, queue_length: int}`
  
- **Job Dispatch:**
  - `POST {base_url}/tryon` (multipart/form-data)
  - Downloads images from MinIO
  - Sends job to GPU
  - Handles responses: 202 (Accepted), 429 (Busy), 401 (Unauthorized)

### 3.5 Kafka Integration
- **Consumer:**
  - Topic: `vton.completed.raw`
  - Updates job status in DB
  - Publishes to `vton.completed.public`
  
- **Producer:**
  - Topic: `vton.completed.public`
  - Simplified events for Backend Gateway

### 3.6 Watchdog Thread
- Scans RUNNING jobs
- Detects timeouts (>120s)
- Marks as TIMEOUT
- Publishes timeout events

### 3.7 MinIO Client
- Read-only access to `vton-inputs-private`
- Downloads: user_image, user_mask (Flux), garment_image
- For Qwen: downloads masked_user_image, garment_image

## 4. Data Flow

### 4.1 Job Creation Flow
```
Backend Gateway → POST /bridge/tryon
  ↓
Validate auth header
  ↓
Generate job_id (UUID)
  ↓
Insert into PostgreSQL (status=QUEUED)
  ↓
Route to provider queue:
  - provider="flux" → flux_queue.put(job)
  - provider="qwen" → qwen_queue.put(job)
  ↓
Return 201 {job_id, status: "QUEUED"}
```

### 4.2 Job Dispatch Flow (Flux Example)
```
Flux Scheduler Thread (loop):
  ↓
Check flux_queue (non-blocking)
  ↓
If queue not empty:
  ↓
Round-robin: Select next Flux GPU node
  ↓
GET /gpu/status → Check if busy
  ↓
If busy: Try next node (round-robin)
  ↓
If all busy: Wait and retry next cycle
  ↓
If free:
  ↓
Download images from MinIO
  ↓
POST /tryon (multipart) to GPU
  ↓
If 202 Accepted:
  - Update DB: status=RUNNING, gpu_node_id, started_at
  - Remove from queue
  ↓
If 429 Busy:
  - Try next node (round-robin)
```

### 4.3 Job Completion Flow
```
Asset Service → Kafka: vton.completed.raw
  ↓
Kafka Consumer receives message
  ↓
Lookup job_id in PostgreSQL
  ↓
Update job:
  - status = SUCCESS/FAILED
  - output_image_url (if success)
  - error (if failed)
  - finished_at = now()
  ↓
Publish to vton.completed.public
  ↓
Backend Gateway consumes event
```

## 5. Threading Model

### 5.1 Main Thread
- FastAPI application (Uvicorn)
- Handles HTTP requests

### 5.2 Flux Scheduler Thread
- Runs in background loop
- Polls `flux_queue` every 1-2 seconds
- Round-robin through Flux GPU nodes
- Thread-safe queue operations

### 5.3 Qwen Scheduler Thread
- Runs in background loop
- Polls `qwen_queue` every 1-2 seconds
- Round-robin through Qwen GPU nodes
- Thread-safe queue operations

### 5.4 Kafka Consumer Thread
- Runs in background (confluent-kafka)
- Consumes from `vton.completed.raw`
- Updates DB and publishes events

### 5.5 Watchdog Thread
- Runs periodic scan (every 30 seconds)
- Queries RUNNING jobs older than timeout
- Marks timeouts in DB

## 6. Round-Robin Algorithm

### 6.1 Node Selection
```python
# Pseudo-code
class RoundRobinScheduler:
    def __init__(self, provider):
        self.provider = provider  # "flux" or "qwen"
        self.nodes = filter_nodes_by_provider(provider)
        self.current_index = 0
    
    def get_next_node(self):
        """Get next node in round-robin"""
        node = self.nodes[self.current_index]
        self.current_index = (self.current_index + 1) % len(self.nodes)
        return node
    
    def find_available_node(self):
        """Find first available node starting from current_index"""
        start_index = self.current_index
        attempts = 0
        
        while attempts < len(self.nodes):
            node = self.get_next_node()
            status = check_gpu_status(node)
            
            if not status['busy']:
                return node
            
            attempts += 1
        
        return None  # All nodes busy
```

### 6.2 Implementation Notes
- Each scheduler maintains its own round-robin state
- Start from last used index
- If all nodes busy, job stays in queue
- Next cycle will retry from next node

## 7. Database Schema

### 7.1 vton_jobs Table
```sql
CREATE TABLE vton_jobs (
    job_id UUID PRIMARY KEY,
    user_id VARCHAR(255) NOT NULL,
    session_id VARCHAR(255) NOT NULL,
    provider VARCHAR(10) NOT NULL CHECK (provider IN ('flux', 'qwen')),
    storage_keys JSONB NOT NULL,
    config JSONB NOT NULL,
    status VARCHAR(20) NOT NULL CHECK (status IN ('QUEUED', 'RUNNING', 'SUCCESS', 'FAILED', 'TIMEOUT')),
    gpu_node_id VARCHAR(255),
    output_image_url TEXT,
    error TEXT,
    created_at TIMESTAMP NOT NULL DEFAULT NOW(),
    started_at TIMESTAMP,
    finished_at TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT NOW()
);

-- Indexes
CREATE INDEX idx_vton_jobs_status_created ON vton_jobs(status, created_at);
CREATE INDEX idx_vton_jobs_user_id ON vton_jobs(user_id);
CREATE INDEX idx_vton_jobs_provider_status ON vton_jobs(provider, status);
```

### 7.2 Scheduler Query (with locking for multi-replica)
```sql
-- For Flux scheduler
SELECT * FROM vton_jobs
WHERE provider = 'flux'
  AND status = 'QUEUED'
ORDER BY created_at ASC
LIMIT 1
FOR UPDATE SKIP LOCKED;

-- For Qwen scheduler
SELECT * FROM vton_jobs
WHERE provider = 'qwen'
  AND status = 'QUEUED'
ORDER BY created_at ASC
LIMIT 1
FOR UPDATE SKIP LOCKED;
```

## 8. Configuration Structure

### 8.1 Config File Hierarchy
1. **config.yaml** - Base configuration
2. **Environment variables** - Override secrets
3. **Default values** - Fallback

### 8.2 Configuration Sections
- **Auth Secrets**
- **GPU Nodes** (Flux & Qwen)
- **Kafka** (brokers, topics, consumer groups)
- **MinIO** (endpoint, bucket, credentials)
- **PostgreSQL** (connection string)
- **Scheduler** (poll intervals, timeouts)
- **Logging** (level, format)
- **Metrics** (Prometheus port)

## 9. Error Handling

### 9.1 Job Creation Errors
- 400: Invalid JSON payload
- 401: Missing/invalid auth header
- 503: DB connection failure

### 9.2 GPU Dispatch Errors
- 429: All nodes busy → Retry next cycle
- 401: Auth failure → Log critical, alert
- 500: GPU error → Mark job FAILED, publish event
- Network timeout → Retry with next node

### 9.3 Kafka Errors
- Consumer lag → Monitor and alert
- Producer failure → Retry with exponential backoff
- Message deserialization error → Log and skip

### 9.4 MinIO Errors
- Download failure → Mark job FAILED
- File not found → Mark job FAILED with error

## 10. Scalability Considerations

### 10.1 Multi-Replica Support
- Use `SELECT ... FOR UPDATE SKIP LOCKED` in schedulers
- Kafka consumer groups for load balancing
- Shared PostgreSQL for job state

### 10.2 Queue Management
- In-memory queues (fast, single instance)
- Alternative: Redis queues (for multi-replica)
- Current design: DB-backed with in-memory queues for speed

### 10.3 Performance Optimizations
- Connection pooling (DB, MinIO)
- Async HTTP client for GPU calls
- Batch Kafka producer
- Indexed DB queries

## 11. Monitoring & Observability

### 11.1 Metrics (Prometheus)
- `vton_jobs_queued{provider="flux|qwen"}`
- `vton_jobs_running{provider="flux|qwen"}`
- `vton_jobs_success_total{provider="flux|qwen"}`
- `vton_jobs_failed_total{provider="flux|qwen"}`
- `vton_jobs_timeout_total{provider="flux|qwen"}`
- `vton_queue_size{provider="flux|qwen"}`
- `vton_scheduler_loop_duration_ms{provider="flux|qwen"}`
- `vton_gpu_status_check_duration_ms{node_id}`
- `vton_kafka_consumer_lag`

### 11.2 Logging
- Structured JSON logs
- Event types: job_created, job_dispatched, job_completed, job_timeout
- Include: job_id, user_id, provider, gpu_node_id, timestamps

## 12. Security

### 12.1 Authentication
- `X-Internal-Auth` header validation
- Separate secrets for Gateway→Bridge and Bridge→GPU
- Secrets from environment variables

### 12.2 Network
- Internal VPC only
- No public internet exposure
- TLS for GPU communication

### 12.3 Data Access
- MinIO: Read-only credentials
- PostgreSQL: Read-write for job state only
- No access to output images (handled by Asset Service)




