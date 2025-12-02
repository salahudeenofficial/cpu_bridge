# CPU Bridge - Implementation Summary

## Quick Reference

### Architecture Highlights

1. **Dual Queue System**
   - Separate in-memory queues for Flux and Qwen jobs
   - Thread-safe queue operations
   - Queue size tracking for metrics

2. **Dual Scheduler Threads**
   - `FluxSchedulerThread`: Manages Flux queue → Flux GPU nodes
   - `QwenSchedulerThread`: Manages Qwen queue → Qwen GPU nodes
   - Each scheduler uses round-robin algorithm
   - Independent polling intervals

3. **Round-Robin Algorithm**
   - Each scheduler maintains its own round-robin state
   - Starts from last used node index
   - Skips busy nodes, tries next in rotation
   - If all nodes busy, job remains in queue for next cycle

4. **Job Lifecycle**
   ```
   QUEUED → (scheduler dispatch) → RUNNING → (Kafka event) → SUCCESS/FAILED
                                                              ↓
                                                         (timeout) → TIMEOUT
   ```

### Key Components

| Component | Responsibility |
|-----------|---------------|
| **FastAPI Router** | Receives POST /bridge/tryon, routes to provider queue |
| **Flux Queue** | Thread-safe queue for Flux jobs |
| **Qwen Queue** | Thread-safe queue for Qwen jobs |
| **Flux Scheduler** | Background thread, round-robin through Flux GPUs |
| **Qwen Scheduler** | Background thread, round-robin through Qwen GPUs |
| **GPU Client** | Status checks (/gpu/status) and job dispatch (/tryon) |
| **MinIO Client** | Read-only image downloads |
| **Kafka Consumer** | Consumes vton.completed.raw, updates DB |
| **Kafka Producer** | Publishes vton.completed.public |
| **Watchdog** | Scans for timeout jobs |

### Configuration Files

1. **config.yaml** - Base configuration with all settings
2. **config.dev.yaml** - Development overrides
3. **config.prod.yaml** - Production overrides
4. **.env** - Environment variables (secrets, URLs)

### Data Flow Summary

#### Job Creation
```
Backend Gateway → POST /bridge/tryon
  → Validate auth
  → Create DB record (QUEUED)
  → Route to provider queue (flux_queue or qwen_queue)
  → Return job_id
```

#### Job Dispatch (Flux Example)
```
Flux Scheduler Thread:
  → Check flux_queue
  → Round-robin: Select next Flux GPU node
  → GET /gpu/status → Check if busy
  → If free: Download images from MinIO
  → POST /tryon to GPU
  → Update DB: status=RUNNING
```

#### Job Completion
```
Asset Service → Kafka: vton.completed.raw
  → Kafka Consumer receives
  → Update DB: status=SUCCESS/FAILED
  → Publish to vton.completed.public
  → Backend Gateway consumes event
```

### Threading Model

- **Main Thread**: FastAPI application
- **Flux Scheduler Thread**: Background loop, polls flux_queue
- **Qwen Scheduler Thread**: Background loop, polls qwen_queue
- **Kafka Consumer Thread**: Background, consumes events
- **Watchdog Thread**: Periodic timeout scanner

### Database Schema

**vton_jobs table:**
- Primary key: `job_id` (UUID)
- Status: QUEUED, RUNNING, SUCCESS, FAILED, TIMEOUT
- Provider: flux or qwen
- Indexes: (status, created_at), (user_id), (provider, status)

### API Endpoints

- `POST /bridge/tryon` - Create job
- `GET /bridge/tryon/{job_id}` - Get job status
- `GET /health` - Health check
- `GET /metrics` - Prometheus metrics

### Security

- `X-Internal-Auth` header validation
- Separate secrets for Gateway→Bridge and Bridge→GPU
- Internal VPC only (no public exposure)
- MinIO read-only access
- TLS/SSL for all external connections

### Monitoring

- Prometheus metrics for queue sizes, job counts, durations
- Structured JSON logging
- Health checks for DB, Kafka, MinIO, GPU nodes

### Scalability

- Multi-replica support via `SELECT ... FOR UPDATE SKIP LOCKED`
- Kafka consumer groups for load balancing
- Connection pooling for DB and HTTP clients
- Async operations where possible

## Next Steps

1. Implement database models (SQLAlchemy)
2. Implement queue management (thread-safe queues)
3. Implement scheduler threads with round-robin
4. Implement GPU client (status checks + dispatch)
5. Implement MinIO client (read-only downloads)
6. Implement Kafka consumer/producer
7. Implement watchdog timeout scanner
8. Implement FastAPI routers
9. Add configuration loader
10. Add logging and metrics
11. Add health checks
12. Write tests
13. Create Dockerfile
14. Create deployment manifests




