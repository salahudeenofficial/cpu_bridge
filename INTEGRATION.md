# CPU Bridge Integration Guide

## Table of Contents
1. [Overview](#overview)
2. [Architecture](#architecture)
3. [API Endpoints](#api-endpoints)
4. [Authentication](#authentication)
5. [Request/Response Formats](#requestresponse-formats)
6. [Integration Steps](#integration-steps)
7. [Configuration](#configuration)
8. [Error Handling](#error-handling)
9. [Code Examples](#code-examples)
10. [Testing](#testing)
11. [Monitoring & Health Checks](#monitoring--health-checks)
12. [Troubleshooting](#troubleshooting)

---

## Overview

The **CPU Bridge** is a microservice that orchestrates Virtual Try-On (VTON) jobs between the Backend Gateway and GPU servers (Flux & Qwen). It handles job lifecycle management, scheduling, and coordination with external services including Kafka, MinIO, and PostgreSQL.

### Key Responsibilities
- **Job Orchestration**: Manages job lifecycle from creation to completion
- **Scheduling**: Round-robin scheduling of jobs to GPU nodes based on availability
- **Image Management**: Downloads input images from MinIO and forwards them to GPU servers
- **Event Processing**: Consumes completion events from Kafka and publishes simplified events
- **Status Tracking**: Maintains job status in PostgreSQL database

### Service Dependencies
- **PostgreSQL**: Job status persistence
- **Kafka**: Event consumption (`vton.completed.raw`) and production (`vton.completed.public`)
- **MinIO**: Read-only access to input images (`vton-inputs-private` bucket)
- **GPU Servers**: Flux and Qwen providers for VTON processing

---

## Architecture

```
┌─────────────────┐
│ Backend Gateway │
└────────┬────────┘
         │ POST /bridge/tryon
         │ GET /bridge/tryon/{job_id}
         ▼
┌─────────────────┐
│   CPU Bridge    │◄───┐
│                 │    │
│  ┌───────────┐  │    │ Kafka Events
│  │ Schedulers│  │    │ (vton.completed.raw)
│  │ (Flux/Qwen)│  │    │
│  └─────┬─────┘  │    │
│        │        │    │
│        ▼        │    │
│  ┌───────────┐  │    │
│  │   Queues  │  │    │
│  └───────────┘  │    │
└────────┬────────┘    │
         │             │
         │ POST /tryon │
         ▼             │
┌─────────────────┐   │
│  GPU Servers    │   │
│ (Flux & Qwen)   │───┘
└─────────────────┘
```

### Job Flow
1. **Backend Gateway** → Creates job via `POST /bridge/tryon`
2. **CPU Bridge** → Stores job in DB (status: `QUEUED`)
3. **CPU Bridge** → Enqueues job to provider-specific queue (Flux or Qwen)
4. **Scheduler** → Polls queue, checks GPU availability via `/gpu/status`
5. **Scheduler** → Downloads images from MinIO
6. **Scheduler** → Dispatches job to GPU via `POST /tryon`
7. **GPU Server** → Processes job and publishes to Kafka
8. **CPU Bridge** → Consumes Kafka event, updates job status
9. **CPU Bridge** → Publishes simplified event to `vton.completed.public`
10. **Backend Gateway** → Polls job status via `GET /bridge/tryon/{job_id}`

---

## API Endpoints

### Base URL
```
http://cpu-bridge.internal:8080
```

### 1. Create Job
**Endpoint**: `POST /bridge/tryon`

**Description**: Creates a new VTON job and queues it for processing.

**Headers**:
```
X-Internal-Auth: <GATEWAY_TO_BRIDGE_SECRET>
Content-Type: application/json
```

**Request Body**:
```json
{
  "user_id": "user-123",
  "session_id": "session-456",
  "provider": "flux",  // or "qwen"
  "storage_keys": {
    // For Flux provider:
    "user_image": "vton-inputs-private/user-123/session-456/user.png",
    "user_mask": "vton-inputs-private/user-123/session-456/mask.png",
    "garment_image": "vton-inputs-private/user-123/session-456/garment.png"
    
    // For Qwen provider:
    // "masked_user_image": "vton-inputs-private/user-123/session-456/masked_person.png",
    // "garment_image": "vton-inputs-private/user-123/session-456/cloth.png"
  },
  "config": {
    "seed": 42,
    "steps": 30,
    "guidance_scale": 5.0
  }
}
```

**Response** (201 Created):
```json
{
  "job_id": "550e8400-e29b-41d4-a716-446655440000",
  "status": "QUEUED"
}
```

**Error Responses**:
- `400 Bad Request`: Invalid request body or missing required fields
- `401 Unauthorized`: Missing or invalid `X-Internal-Auth` header
- `503 Service Unavailable`: Internal server error

---

### 2. Get Job Status
**Endpoint**: `GET /bridge/tryon/{job_id}`

**Description**: Retrieves the current status of a VTON job.

**Headers**:
```
X-Internal-Auth: <GATEWAY_TO_BRIDGE_SECRET>
```

**Response** (200 OK):
```json
{
  "job_id": "550e8400-e29b-41d4-a716-446655440000",
  "user_id": "user-123",
  "session_id": "session-456",
  "provider": "flux",
  "status": "RUNNING",  // QUEUED, RUNNING, SUCCESS, FAILED, TIMEOUT
  "output_image_url": null,  // Set when status is SUCCESS
  "error": null,  // Set when status is FAILED
  "gpu_node_id": "flux-gpu-1",
  "created_at": "2025-12-01T10:00:00Z",
  "started_at": "2025-12-01T10:00:02Z",
  "finished_at": null
}
```

**Error Responses**:
- `401 Unauthorized`: Missing or invalid `X-Internal-Auth` header
- `404 Not Found`: Job ID does not exist
- `503 Service Unavailable`: Internal server error

---

### 3. Health Check
**Endpoint**: `GET /health`

**Description**: Returns the health status of the CPU Bridge and its dependencies.

**Response** (200 OK):
```json
{
  "status": "ok",  // or "degraded"
  "db_connected": true,
  "kafka_connected": true,
  "minio_connected": true,
  "gpu_nodes_reachable": true,
  "timestamp": "2025-12-01T10:00:00Z"
}
```

---

### 4. Metrics
**Endpoint**: `GET /metrics`

**Description**: Returns Prometheus-formatted metrics.

**Response** (200 OK):
```
# CPU Bridge Metrics
vton_queue_size{provider="flux"} 5
vton_queue_size{provider="qwen"} 2
vton_jobs_enqueued_total{provider="flux"} 150
vton_jobs_enqueued_total{provider="qwen"} 75
vton_jobs_dequeued_total{provider="flux"} 145
vton_jobs_dequeued_total{provider="qwen"} 73
```

---

## Authentication

### Backend Gateway → CPU Bridge
All API requests must include the `X-Internal-Auth` header with the secret configured in `GATEWAY_TO_BRIDGE_SECRET`.

**Example**:
```bash
curl -H "X-Internal-Auth: your-secret-here" \
     -H "Content-Type: application/json" \
     -X POST http://cpu-bridge.internal:8080/bridge/tryon \
     -d '{"user_id": "user-123", ...}'
```

### CPU Bridge → GPU Servers
The CPU Bridge automatically includes `X-Internal-Auth` header when communicating with GPU servers using the secret configured in `BRIDGE_TO_GPU_SECRET`.

---

## Request/Response Formats

### Provider-Specific Requirements

#### Flux Provider
**Required Storage Keys**:
- `user_image`: Path to user image in MinIO
- `user_mask`: Path to user mask image in MinIO
- `garment_image`: Path to garment image in MinIO

**Example**:
```json
{
  "provider": "flux",
  "storage_keys": {
    "user_image": "vton-inputs-private/user-123/session-456/user.png",
    "user_mask": "vton-inputs-private/user-123/session-456/mask.png",
    "garment_image": "vton-inputs-private/user-123/session-456/garment.png"
  }
}
```

#### Qwen Provider
**Required Storage Keys**:
- `masked_user_image`: Path to pre-masked user image in MinIO
- `garment_image`: Path to garment image in MinIO

**Example**:
```json
{
  "provider": "qwen",
  "storage_keys": {
    "masked_user_image": "vton-inputs-private/user-123/session-456/masked_person.png",
    "garment_image": "vton-inputs-private/user-123/session-456/cloth.png"
  }
}
```

### Job Status Values
- `QUEUED`: Job created and waiting in queue
- `RUNNING`: Job dispatched to GPU and being processed
- `SUCCESS`: Job completed successfully
- `FAILED`: Job failed with error
- `TIMEOUT`: Job exceeded maximum processing time

---

## Integration Steps

### 1. Prerequisites
- Access to internal network where CPU Bridge is deployed
- Authentication secret (`GATEWAY_TO_BRIDGE_SECRET`)
- Images uploaded to MinIO `vton-inputs-private` bucket

### 2. Configuration
Set the following environment variables in your Backend Gateway:
```bash
CPU_BRIDGE_URL=http://cpu-bridge.internal:8080
GATEWAY_TO_BRIDGE_SECRET=your-secret-here
```

### 3. Upload Images to MinIO
Before creating a job, ensure all required images are uploaded to MinIO:

```python
from minio import Minio

minio_client = Minio(
    endpoint="minio.internal:9000",
    access_key="your-access-key",
    secret_key="your-secret-key",
    secure=False
)

# Upload user image
minio_client.fput_object(
    bucket_name="vton-inputs-private",
    object_name="user-123/session-456/user.png",
    file_path="/path/to/user.png"
)

# Upload mask (for Flux)
minio_client.fput_object(
    bucket_name="vton-inputs-private",
    object_name="user-123/session-456/mask.png",
    file_path="/path/to/mask.png"
)

# Upload garment
minio_client.fput_object(
    bucket_name="vton-inputs-private",
    object_name="user-123/session-456/garment.png",
    file_path="/path/to/garment.png"
)
```

### 4. Create Job
```python
import requests

response = requests.post(
    "http://cpu-bridge.internal:8080/bridge/tryon",
    headers={
        "X-Internal-Auth": "your-secret-here",
        "Content-Type": "application/json"
    },
    json={
        "user_id": "user-123",
        "session_id": "session-456",
        "provider": "flux",
        "storage_keys": {
            "user_image": "vton-inputs-private/user-123/session-456/user.png",
            "user_mask": "vton-inputs-private/user-123/session-456/mask.png",
            "garment_image": "vton-inputs-private/user-123/session-456/garment.png"
        },
        "config": {
            "seed": 42,
            "steps": 30
        }
    }
)

if response.status_code == 201:
    job_data = response.json()
    job_id = job_data["job_id"]
    print(f"Job created: {job_id}")
else:
    print(f"Error: {response.status_code} - {response.text}")
```

### 5. Poll Job Status
```python
import time

job_id = "550e8400-e29b-41d4-a716-446655440000"
max_wait_time = 300  # 5 minutes
poll_interval = 2  # seconds

start_time = time.time()
while time.time() - start_time < max_wait_time:
    response = requests.get(
        f"http://cpu-bridge.internal:8080/bridge/tryon/{job_id}",
        headers={"X-Internal-Auth": "your-secret-here"}
    )
    
    if response.status_code == 200:
        job = response.json()
        status = job["status"]
        print(f"Job status: {status}")
        
        if status in ["SUCCESS", "FAILED", "TIMEOUT"]:
            if status == "SUCCESS":
                print(f"Output URL: {job['output_image_url']}")
            elif status == "FAILED":
                print(f"Error: {job['error']}")
            break
    
    time.sleep(poll_interval)
```

---

## Configuration

### Environment Variables

#### Required
- `GATEWAY_TO_BRIDGE_SECRET`: Secret for Backend Gateway authentication
- `BRIDGE_TO_GPU_SECRET`: Secret for GPU server authentication
- `POSTGRES_HOST`: PostgreSQL host
- `POSTGRES_PORT`: PostgreSQL port (default: 5432)
- `POSTGRES_DB`: Database name
- `POSTGRES_USER`: Database user
- `POSTGRES_PASSWORD`: Database password
- `KAFKA_BROKER_1`: Kafka broker address (e.g., `kafka:9092`)
- `MINIO_ENDPOINT`: MinIO endpoint (e.g., `minio:9000`)
- `MINIO_ACCESS_KEY`: MinIO access key
- `MINIO_SECRET_KEY`: MinIO secret key
- `MINIO_BUCKET`: MinIO bucket name (default: `vton-inputs-private`)

#### Optional
- `FLUX_GPU_1_URL`: Flux GPU server URL (default: from config.yaml)
- `FLUX_GPU_2_URL`: Additional Flux GPU server URL
- `QWEN_GPU_1_URL`: Qwen GPU server URL (default: from config.yaml)
- `QWEN_GPU_2_URL`: Additional Qwen GPU server URL
- `APP_ENVIRONMENT`: Environment (development, staging, production)
- `LOG_LEVEL`: Logging level (DEBUG, INFO, WARNING, ERROR)

### Configuration File
The CPU Bridge uses YAML configuration files in `configs/`:
- `config.yaml`: Base configuration
- `config.dev.yaml`: Development overrides
- `config.prod.yaml`: Production overrides

Environment variables override YAML values.

---

## Error Handling

### HTTP Status Codes
- `200 OK`: Successful request
- `201 Created`: Job created successfully
- `400 Bad Request`: Invalid request format or missing required fields
- `401 Unauthorized`: Missing or invalid authentication
- `404 Not Found`: Job ID not found
- `503 Service Unavailable`: Internal server error or service unavailable

### Error Response Format
```json
{
  "detail": "Error message description"
}
```

### Common Errors

#### 400 Bad Request
**Cause**: Missing required storage keys for provider
```json
{
  "detail": "Flux provider requires user_image and user_mask"
}
```

**Solution**: Ensure all required images are provided based on the selected provider.

#### 401 Unauthorized
**Cause**: Missing or invalid `X-Internal-Auth` header
```json
{
  "detail": "Unauthorized"
}
```

**Solution**: Verify the `GATEWAY_TO_BRIDGE_SECRET` matches the configured secret.

#### 404 Not Found
**Cause**: Job ID does not exist
```json
{
  "detail": "Job not found"
}
```

**Solution**: Verify the job ID is correct and the job was created successfully.

#### 503 Service Unavailable
**Cause**: Internal error (database, queue, or service unavailable)
```json
{
  "detail": "Internal server error"
}
```

**Solution**: Check CPU Bridge logs and health status. Verify all dependencies are running.

---

## Code Examples

### Python Example (Complete Flow)

```python
import requests
import time
from minio import Minio

# Configuration
CPU_BRIDGE_URL = "http://cpu-bridge.internal:8080"
AUTH_SECRET = "your-secret-here"
MINIO_ENDPOINT = "minio.internal:9000"
MINIO_ACCESS_KEY = "your-access-key"
MINIO_SECRET_KEY = "your-secret-key"

# Initialize MinIO client
minio_client = Minio(
    endpoint=MINIO_ENDPOINT,
    access_key=MINIO_ACCESS_KEY,
    secret_key=MINIO_SECRET_KEY,
    secure=False
)

# 1. Upload images to MinIO
user_id = "user-123"
session_id = "session-456"
bucket = "vton-inputs-private"

minio_client.fput_object(
    bucket_name=bucket,
    object_name=f"{user_id}/{session_id}/user.png",
    file_path="/path/to/user.png"
)

minio_client.fput_object(
    bucket_name=bucket,
    object_name=f"{user_id}/{session_id}/mask.png",
    file_path="/path/to/mask.png"
)

minio_client.fput_object(
    bucket_name=bucket,
    object_name=f"{user_id}/{session_id}/garment.png",
    file_path="/path/to/garment.png"
)

# 2. Create job
response = requests.post(
    f"{CPU_BRIDGE_URL}/bridge/tryon",
    headers={
        "X-Internal-Auth": AUTH_SECRET,
        "Content-Type": "application/json"
    },
    json={
        "user_id": user_id,
        "session_id": session_id,
        "provider": "flux",
        "storage_keys": {
            "user_image": f"{bucket}/{user_id}/{session_id}/user.png",
            "user_mask": f"{bucket}/{user_id}/{session_id}/mask.png",
            "garment_image": f"{bucket}/{user_id}/{session_id}/garment.png"
        },
        "config": {
            "seed": 42,
            "steps": 30,
            "guidance_scale": 5.0
        }
    }
)

if response.status_code != 201:
    print(f"Error creating job: {response.status_code} - {response.text}")
    exit(1)

job_data = response.json()
job_id = job_data["job_id"]
print(f"Job created: {job_id}")

# 3. Poll for completion
max_wait = 300  # 5 minutes
poll_interval = 2  # seconds
start_time = time.time()

while time.time() - start_time < max_wait:
    response = requests.get(
        f"{CPU_BRIDGE_URL}/bridge/tryon/{job_id}",
        headers={"X-Internal-Auth": AUTH_SECRET}
    )
    
    if response.status_code != 200:
        print(f"Error checking status: {response.status_code}")
        time.sleep(poll_interval)
        continue
    
    job = response.json()
    status = job["status"]
    print(f"Status: {status}")
    
    if status == "SUCCESS":
        print(f"Output URL: {job['output_image_url']}")
        break
    elif status in ["FAILED", "TIMEOUT"]:
        print(f"Job failed: {job.get('error', 'Unknown error')}")
        break
    
    time.sleep(poll_interval)
else:
    print("Timeout waiting for job completion")
```

### Node.js Example

```javascript
const axios = require('axios');

const CPU_BRIDGE_URL = 'http://cpu-bridge.internal:8080';
const AUTH_SECRET = 'your-secret-here';

// Create job
async function createJob(userId, sessionId, provider, storageKeys, config) {
  try {
    const response = await axios.post(
      `${CPU_BRIDGE_URL}/bridge/tryon`,
      {
        user_id: userId,
        session_id: sessionId,
        provider: provider,
        storage_keys: storageKeys,
        config: config
      },
      {
        headers: {
          'X-Internal-Auth': AUTH_SECRET,
          'Content-Type': 'application/json'
        }
      }
    );
    
    return response.data;
  } catch (error) {
    console.error('Error creating job:', error.response?.data || error.message);
    throw error;
  }
}

// Get job status
async function getJobStatus(jobId) {
  try {
    const response = await axios.get(
      `${CPU_BRIDGE_URL}/bridge/tryon/${jobId}`,
      {
        headers: {
          'X-Internal-Auth': AUTH_SECRET
        }
      }
    );
    
    return response.data;
  } catch (error) {
    console.error('Error getting job status:', error.response?.data || error.message);
    throw error;
  }
}

// Poll for completion
async function waitForJobCompletion(jobId, maxWaitSeconds = 300) {
  const startTime = Date.now();
  const pollInterval = 2000; // 2 seconds
  
  while (Date.now() - startTime < maxWaitSeconds * 1000) {
    const job = await getJobStatus(jobId);
    console.log(`Job status: ${job.status}`);
    
    if (job.status === 'SUCCESS') {
      console.log(`Output URL: ${job.output_image_url}`);
      return job;
    } else if (['FAILED', 'TIMEOUT'].includes(job.status)) {
      throw new Error(`Job failed: ${job.error || 'Unknown error'}`);
    }
    
    await new Promise(resolve => setTimeout(resolve, pollInterval));
  }
  
  throw new Error('Timeout waiting for job completion');
}

// Usage
(async () => {
  try {
    const job = await createJob(
      'user-123',
      'session-456',
      'flux',
      {
        user_image: 'vton-inputs-private/user-123/session-456/user.png',
        user_mask: 'vton-inputs-private/user-123/session-456/mask.png',
        garment_image: 'vton-inputs-private/user-123/session-456/garment.png'
      },
      { seed: 42, steps: 30 }
    );
    
    console.log(`Job created: ${job.job_id}`);
    
    const completedJob = await waitForJobCompletion(job.job_id);
    console.log('Job completed successfully!');
  } catch (error) {
    console.error('Error:', error.message);
  }
})();
```

---

## Testing

### Health Check
```bash
curl http://cpu-bridge.internal:8080/health
```

### Create Test Job
```bash
curl -X POST http://cpu-bridge.internal:8080/bridge/tryon \
  -H "X-Internal-Auth: your-secret-here" \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": "test-user",
    "session_id": "test-session",
    "provider": "flux",
    "storage_keys": {
      "user_image": "vton-inputs-private/test-user/test-session/user.png",
      "user_mask": "vton-inputs-private/test-user/test-session/mask.png",
      "garment_image": "vton-inputs-private/test-user/test-session/garment.png"
    },
    "config": {
      "seed": 42,
      "steps": 30
    }
  }'
```

### Check Job Status
```bash
curl http://cpu-bridge.internal:8080/bridge/tryon/{job_id} \
  -H "X-Internal-Auth: your-secret-here"
```

### Integration Test Script
See `scripts/test_qwen_integration.py` for a complete integration test example.

---

## Monitoring & Health Checks

### Health Endpoint
Monitor the `/health` endpoint to ensure all dependencies are connected:
```bash
curl http://cpu-bridge.internal:8080/health | jq
```

Expected response when healthy:
```json
{
  "status": "ok",
  "db_connected": true,
  "kafka_connected": true,
  "minio_connected": true,
  "gpu_nodes_reachable": true
}
```

### Metrics Endpoint
Prometheus metrics are available at `/metrics`:
```bash
curl http://cpu-bridge.internal:8080/metrics
```

### Logging
All logs are JSON-structured. Key events to monitor:
- `job_created`: Job successfully created
- `job_dispatched_to_gpu`: Job sent to GPU server
- `job_result_consumed`: Job completion event received from Kafka
- `job_status_updated`: Job status changed
- `job_timeout`: Job exceeded maximum processing time

### Recommended Monitoring
1. **Queue Sizes**: Monitor `vton_queue_size` metrics for both providers
2. **Job Success Rate**: Track `vton_jobs_success_total` vs `vton_jobs_failed_total`
3. **Health Status**: Alert on degraded health status
4. **Job Latency**: Monitor time from QUEUED to SUCCESS
5. **GPU Availability**: Track `gpu_nodes_reachable` in health checks

---

## Troubleshooting

### Job Stuck in QUEUED
**Symptoms**: Job remains in QUEUED status for extended period

**Possible Causes**:
1. All GPU nodes are busy
2. GPU nodes unreachable
3. Scheduler not running

**Solutions**:
1. Check GPU node status: `curl -H "X-Internal-Auth: <secret>" http://gpu-server/gpu/status`
2. Check CPU Bridge logs for scheduler errors
3. Verify GPU nodes are configured correctly
4. Check health endpoint: `curl http://cpu-bridge.internal:8080/health`

### 401 Unauthorized Errors
**Symptoms**: All requests return 401

**Solutions**:
1. Verify `X-Internal-Auth` header is included
2. Verify secret matches `GATEWAY_TO_BRIDGE_SECRET` configuration
3. Check CPU Bridge logs for authentication errors

### Images Not Found
**Symptoms**: Job fails with MinIO-related errors

**Solutions**:
1. Verify images are uploaded to MinIO before creating job
2. Verify storage key paths match actual MinIO object paths
3. Check MinIO bucket name matches configuration
4. Verify MinIO credentials are correct

### Kafka Connection Issues
**Symptoms**: Jobs complete but status not updated

**Solutions**:
1. Check Kafka connectivity: `curl http://cpu-bridge.internal:8080/health`
2. Verify Kafka topics exist: `vton.completed.raw` and `vton.completed.public`
3. Check CPU Bridge logs for Kafka errors
4. Verify Kafka broker address is correct

### Database Connection Issues
**Symptoms**: Job creation fails or status checks return errors

**Solutions**:
1. Check database connectivity: `curl http://cpu-bridge.internal:8080/health`
2. Verify PostgreSQL is running and accessible
3. Check database credentials in configuration
4. Verify database migrations have been run

---

## Additional Resources

- **Architecture Documentation**: See `ARCHITECTURE.md`
- **Configuration Guide**: See `configs/CONFIG_GUIDE.md`
- **Testing Guide**: See `TESTING_PLAN.md`
- **Quick Start**: See `QUICKSTART.md`

---

## Support

For issues or questions:
1. Check logs: `docker-compose logs cpu-bridge`
2. Check health endpoint: `GET /health`
3. Review this integration guide
4. Contact the development team

---

**Last Updated**: December 2025  
**Version**: 1.0.0



