# Testing Plan Summary

## What We've Created

### 1. **Testing Plan Document** (`TESTING_PLAN.md`)
   - Comprehensive testing strategy
   - Test scenarios (happy path, error handling, concurrency)
   - Infrastructure setup requirements
   - Success criteria

### 2. **Enhanced Docker Compose** (`docker-compose.test.yaml`)
   - ✅ All original services (Kafka, MinIO, PostgreSQL, etc.)
   - ✅ **NEW**: Mock Flux GPU server (port 8001)
   - ✅ **NEW**: Mock Qwen GPU server (port 8002)
   - ✅ **NEW**: Kafka topic initialization
   - ✅ **NEW**: MinIO bucket initialization
   - ✅ **NEW**: CPU Bridge service for testing
   - ✅ Fixed database name alignment
   - ✅ Fixed port configurations

### 3. **Mock GPU Servers** (`mocks/`)
   - FastAPI-based mock servers
   - Implements `/gpu/status` and `/tryon` endpoints
   - Supports busy/free state simulation
   - Test endpoints for controlling state

### 4. **Test Scripts** (`scripts/`)
   - `test-setup.sh` - Initialize all services
   - `test-job.sh` - Create and monitor test jobs
   - `init-db.sh` - Database initialization

## Testing Approach

### Phase 1: Infrastructure Testing
```bash
# Start all services
docker-compose -f docker-compose.test.yaml up -d

# Run setup script
./scripts/test-setup.sh
```

**What gets tested:**
- ✅ All services start and are healthy
- ✅ Kafka topics are created
- ✅ MinIO bucket is created
- ✅ Database migrations run
- ✅ CPU Bridge connects to all services

### Phase 2: API Testing
```bash
# Create a test job
./scripts/test-job.sh
```

**What gets tested:**
- ✅ Job creation via API
- ✅ Authentication
- ✅ Job queuing
- ✅ Scheduler dispatch
- ✅ GPU communication
- ✅ Status updates

### Phase 3: End-to-End Testing
```bash
# Manual or automated test scenarios
# See TESTING_PLAN.md for detailed scenarios
```

**Test Scenarios:**
1. **Happy Path**: Create job → Dispatch → Complete
2. **Round-Robin**: Multiple jobs distributed across nodes
3. **Busy Handling**: Jobs wait when all GPUs busy
4. **Error Handling**: MinIO failures, GPU errors
5. **Timeout**: Watchdog detects stuck jobs
6. **Concurrency**: Multiple simultaneous jobs

## Key Testing Features

### Mock GPU Servers
- **Realistic Behavior**: Implements actual GPU API
- **State Management**: Tracks busy/free state
- **Test Controls**: Endpoints to simulate scenarios
  - `/mock/set-busy` - Control busy state
  - `/mock/complete` - Simulate job completion

### Test Data Flow
```
1. Create job via API
   ↓
2. Job queued (Flux or Qwen)
   ↓
3. Scheduler picks up job
   ↓
4. Downloads images from MinIO
   ↓
5. Dispatches to mock GPU
   ↓
6. Mock GPU accepts (202) or rejects (429)
   ↓
7. Job marked RUNNING
   ↓
8. Simulate completion via Kafka
   ↓
9. Job marked SUCCESS
```

## Configuration for Testing

### Environment Variables
```bash
export GATEWAY_TO_BRIDGE_SECRET=test-gateway-secret
export BRIDGE_TO_GPU_SECRET=test-secret
```

### Service URLs (from docker-compose)
- CPU Bridge: `http://localhost:8080`
- Mock Flux GPU: `http://localhost:8001`
- Mock Qwen GPU: `http://localhost:8002`
- MinIO: `http://localhost:9000`
- Kafka: `localhost:9092`
- PostgreSQL: `localhost:5432`

## What's Missing (To Be Added)

### 1. Test Images
- Need sample images in MinIO bucket
- Script to upload test images

### 2. Kafka Event Simulator
- Script to publish completion events
- Simulate Asset Service behavior

### 3. Automated Test Suite
- pytest-based integration tests
- Test fixtures and helpers

### 4. Performance Tests
- Load testing scripts
- Benchmarking tools

## Quick Start Testing

```bash
# 1. Start services
docker-compose -f docker-compose.test.yaml up -d

# 2. Wait for services (30 seconds)
sleep 30

# 3. Run migrations
docker-compose -f docker-compose.test.yaml exec cpu-bridge alembic upgrade head

# 4. Check health
curl http://localhost:8080/health

# 5. Create test job
./scripts/test-job.sh

# 6. Monitor logs
docker-compose -f docker-compose.test.yaml logs -f cpu-bridge
```

## Next Steps

1. **Add Test Images**: Create script to upload sample images to MinIO
2. **Kafka Simulator**: Script to publish completion events
3. **Integration Tests**: Write pytest tests
4. **CI/CD Integration**: Add to CI pipeline
5. **Documentation**: Add test execution guide

## Testing Checklist

- [ ] All services start successfully
- [ ] Database migrations run
- [ ] Kafka topics created
- [ ] MinIO bucket created
- [ ] CPU Bridge health check passes
- [ ] Can create jobs via API
- [ ] Jobs are queued correctly
- [ ] Schedulers dispatch jobs
- [ ] Round-robin works
- [ ] GPU status checks work
- [ ] Job dispatch works
- [ ] Kafka consumption works
- [ ] Status updates work
- [ ] Timeout detection works
- [ ] Error handling works

## Questions to Discuss

1. **Test Data**: Do we need real images or can we use placeholders?
2. **Kafka Events**: Should we create a script to simulate Asset Service?
3. **Performance**: What are the performance requirements to test?
4. **Monitoring**: Should we set up Grafana dashboards for testing?
5. **CI/CD**: Should tests run automatically in CI?




