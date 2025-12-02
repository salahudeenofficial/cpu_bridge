# CPU Bridge - Testing Plan

## Overview

This document outlines the comprehensive testing strategy for the CPU Bridge application using docker-compose for local development and testing.

## Current Docker Compose Services

✅ **Available:**
- Zookeeper (port 2181)
- Kafka (port 9092)
- MinIO (ports 9100, 9001)
- PostgreSQL (port 5440)
- Prometheus (port 9090)
- Grafana (port 3000)

❌ **Missing:**
- Mock GPU servers (Flux & Qwen)
- Kafka topic initialization
- MinIO bucket setup
- Database name alignment

## Testing Strategy

### 1. Infrastructure Setup Tests

#### 1.1 Database Setup
- [ ] Verify PostgreSQL connection
- [ ] Run Alembic migrations
- [ ] Verify table creation (`vton_jobs`)
- [ ] Test database health check

**Issues to Fix:**
- Docker-compose uses `qwenmask` DB, but config expects `vton_bridge`
- Need to align or update config

#### 1.2 Kafka Setup
- [ ] Verify Kafka connectivity
- [ ] Create required topics:
  - `vton.completed.raw` (consumer topic)
  - `vton.completed.public` (producer topic)
- [ ] Test message broker abstraction
- [ ] Verify consumer group creation

#### 1.3 MinIO Setup
- [ ] Verify MinIO connection
- [ ] Create bucket: `vton-inputs-private`
- [ ] Upload test images
- [ ] Verify read-only access

**Issues to Fix:**
- MinIO port is 9100 in docker-compose, but config might expect 9000
- Need bucket initialization script

### 2. Mock GPU Servers

#### 2.1 Requirements
We need mock GPU servers that implement:
- `GET /gpu/status` - Returns busy/free status
- `POST /tryon` - Accepts jobs, simulates processing

**Mock Server Behavior:**
- Track job state (idle, busy)
- Simulate processing time
- Return appropriate HTTP responses:
  - 202 Accepted (when free)
  - 429 Too Many Requests (when busy)
  - 401 Unauthorized (for auth testing)

#### 2.2 Implementation Options
1. **Simple FastAPI mock servers** (recommended for testing)
2. **WireMock** (if more complex scenarios needed)
3. **Mockoon** (API mocking tool)

### 3. Test Scenarios

#### 3.1 Happy Path Tests

**Test 1: Create Flux Job**
```
1. POST /bridge/tryon with provider="flux"
2. Verify job created in DB (status=QUEUED)
3. Verify job enqueued to flux_queue
4. Wait for scheduler to pick up
5. Verify job status = RUNNING
6. Verify job dispatched to Flux GPU
7. Simulate GPU completion via Kafka
8. Verify job status = SUCCESS
9. Verify event published to vton.completed.public
```

**Test 2: Create Qwen Job**
```
Same as Test 1, but with provider="qwen"
```

**Test 3: Round-Robin Load Balancing**
```
1. Create multiple Flux jobs
2. Verify jobs distributed across Flux GPU nodes
3. Verify round-robin rotation
```

#### 3.2 Error Handling Tests

**Test 4: GPU Busy Scenario**
```
1. Set all GPU nodes to busy
2. Create job
3. Verify job stays QUEUED
4. Free up a GPU node
5. Verify job dispatched on next scheduler cycle
```

**Test 5: MinIO Download Failure**
```
1. Create job with invalid storage_keys
2. Verify job marked as FAILED
3. Verify error message logged
```

**Test 6: GPU Timeout**
```
1. Create job and dispatch to GPU
2. Don't send completion event
3. Wait for watchdog timeout (120s)
4. Verify job marked as TIMEOUT
5. Verify timeout event published
```

**Test 7: Authentication Failure**
```
1. Send request with invalid X-Internal-Auth
2. Verify 401 response
3. Test GPU auth failure
```

**Test 8: Kafka Message Handling**
```
1. Send malformed message to vton.completed.raw
2. Verify error handling
3. Send valid message
4. Verify job status updated
```

#### 3.3 Concurrency Tests

**Test 9: Multiple Jobs Concurrent**
```
1. Create 10 Flux jobs simultaneously
2. Verify all jobs queued
3. Verify jobs processed in order
4. Verify no race conditions
```

**Test 10: Queue Full Scenario**
```
1. Fill queue to max capacity
2. Try to create new job
3. Verify handling (re-queue or reject)
```

### 4. Integration Test Flow

#### Complete End-to-End Test
```
1. Start all services (docker-compose up)
2. Initialize infrastructure (topics, buckets, DB)
3. Start CPU Bridge application
4. Create test job via API
5. Monitor logs for:
   - Job creation
   - Queue enqueue
   - Scheduler dispatch
   - GPU status check
   - Job dispatch
   - Kafka consumption
   - Status updates
6. Verify final state in database
7. Verify Kafka events
```

### 5. Performance Tests

**Test 11: Throughput**
```
- Measure jobs/second
- Measure queue processing rate
- Measure scheduler loop duration
```

**Test 12: Latency**
```
- Measure job creation to RUNNING time
- Measure RUNNING to SUCCESS time
- Measure end-to-end latency
```

### 6. Monitoring Tests

**Test 13: Health Checks**
```
- GET /health
- Verify all components reported
- Test degraded state (one service down)
```

**Test 14: Metrics**
```
- GET /metrics
- Verify Prometheus format
- Verify queue size metrics
- Verify job count metrics
```

## Test Implementation Plan

### Phase 1: Infrastructure Setup
1. Update docker-compose.yaml
   - Add mock GPU servers
   - Fix database name
   - Add initialization scripts
2. Create setup scripts
   - Kafka topic creation
   - MinIO bucket creation
   - Test data upload

### Phase 2: Mock GPU Servers
1. Create simple FastAPI mock servers
2. Implement /gpu/status endpoint
3. Implement /tryon endpoint
4. Add state management

### Phase 3: Test Scripts
1. Create integration test script
2. Create test data generator
3. Create test scenarios

### Phase 4: Automated Testing
1. Unit tests for components
2. Integration tests
3. End-to-end tests
4. Performance benchmarks

## Recommended Docker Compose Updates

### Additions Needed:
1. **Mock Flux GPU Server** (port 8001)
2. **Mock Qwen GPU Server** (port 8002)
3. **Kafka UI** (optional, for debugging)
4. **Init containers** for setup

### Configuration Updates:
1. Align database name
2. Update MinIO port in config
3. Add GPU server URLs to config

## Test Data Requirements

### MinIO Test Images:
- Sample user_image.png
- Sample user_mask.png (for Flux)
- Sample garment_image.png
- Sample masked_user_image.png (for Qwen)

### Database Test Data:
- Sample job records for testing queries
- Test user_id and session_id values

## Success Criteria

✅ All infrastructure services healthy
✅ CPU Bridge starts without errors
✅ Jobs can be created via API
✅ Jobs are dispatched to correct GPU nodes
✅ Round-robin works correctly
✅ Kafka events are consumed and produced
✅ Timeout detection works
✅ Health checks pass
✅ Metrics are exposed
✅ Error scenarios handled gracefully

## Next Steps

1. Review and update docker-compose.yaml
2. Create mock GPU servers
3. Create initialization scripts
4. Write integration tests
5. Document test execution process




