# Backend Gateway → CPU Bridge API Guide

## Base URL

```
http://0.0.0.0:8080
```

Or if accessing from another machine:
```
http://<cpu-bridge-ip>:8080
```

---

## Authentication

**All requests must include the `X-Internal-Auth` header:**

```
X-Internal-Auth: 123
```

**Current Secret**: `123` (configured in `configs/config.yaml`)

If the header is missing or incorrect, you'll get:
- **401 Unauthorized** response

---

## API Endpoints

### 1. Create Job

**Endpoint**: `POST /bridge/tryon`

**Description**: Creates a new VTON job and queues it for processing.

**Headers**:
```
X-Internal-Auth: 123
Content-Type: application/json
```

**Request Body**:
```json
{
  "user_id": "user-123",
  "session_id": "session-456",
  "provider": "flux",
  "storage_keys": {
    "user_image": "fashionx-storage/user-123/session-456/user.png",
    "user_mask": "fashionx-storage/user-123/session-456/mask.png",
    "garment_image": "fashionx-storage/user-123/session-456/garment.png"
  },
  "config": {
    "seed": 42,
    "steps": 30,
    "guidance_scale": 5.0
  }
}
```

**Field Requirements**:
- `user_id` (string, required): User identifier
- `session_id` (string, required): Session identifier
- `provider` (string, required): Must be `"flux"` (only Flux is supported)
- `storage_keys` (object, required):
  - `user_image` (string, required): MinIO path to user image
  - `user_mask` (string, required): MinIO path to user mask image
  - `garment_image` (string, required): MinIO path to garment image
- `config` (object, optional): Model configuration parameters

**Success Response** (201 Created):
```json
{
  "job_id": "550e8400-e29b-41d4-a716-446655440000",
  "status": "QUEUED"
}
```

**Error Responses**:
- `400 Bad Request`: Invalid request body or missing required fields
  ```json
  {
    "detail": "Flux provider requires user_image and user_mask"
  }
  ```
- `401 Unauthorized`: Missing or invalid `X-Internal-Auth` header
  ```json
  {
    "detail": "Unauthorized"
  }
  ```
- `503 Service Unavailable`: Internal server error
  ```json
  {
    "detail": "Internal server error"
  }
  ```

---

### 2. Get Job Status

**Endpoint**: `GET /bridge/tryon/{job_id}`

**Description**: Retrieves the current status of a VTON job.

**Headers**:
```
X-Internal-Auth: 123
```

**Path Parameters**:
- `job_id` (string, required): The job ID returned from job creation

**Success Response** (200 OK):
```json
{
  "job_id": "550e8400-e29b-41d4-a716-446655440000",
  "user_id": "user-123",
  "session_id": "session-456",
  "provider": "flux",
  "status": "RUNNING",
  "output_image_url": null,
  "error": null,
  "gpu_node_id": "flux-gpu-1",
  "created_at": "2025-12-02T00:30:00Z",
  "started_at": "2025-12-02T00:30:02Z",
  "finished_at": null
}
```

**Status Values**:
- `QUEUED`: Job created and waiting in queue
- `RUNNING`: Job dispatched to GPU and being processed
- `SUCCESS`: Job completed successfully
- `FAILED`: Job failed with error
- `TIMEOUT`: Job exceeded maximum processing time (120 seconds)

**Error Responses**:
- `401 Unauthorized`: Missing or invalid `X-Internal-Auth` header
- `404 Not Found`: Job ID does not exist
  ```json
  {
    "detail": "Job not found"
  }
  ```
- `503 Service Unavailable`: Internal server error

---

### 3. Health Check

**Endpoint**: `GET /health`

**Description**: Returns the health status of the CPU Bridge and its dependencies.

**No authentication required**

**Success Response** (200 OK):
```json
{
  "status": "ok",
  "db_connected": true,
  "kafka_connected": true,
  "minio_connected": true,
  "gpu_nodes_reachable": true,
  "timestamp": "2025-12-02T00:30:00Z"
}
```

---

## Code Examples

### Python (requests)

```python
import requests

BASE_URL = "http://0.0.0.0:8080"
AUTH_HEADER = "123"

# Create a job
def create_job(user_id, session_id, storage_keys, config=None):
    url = f"{BASE_URL}/bridge/tryon"
    headers = {
        "X-Internal-Auth": AUTH_HEADER,
        "Content-Type": "application/json"
    }
    data = {
        "user_id": user_id,
        "session_id": session_id,
        "provider": "flux",
        "storage_keys": storage_keys,
        "config": config or {}
    }
    
    response = requests.post(url, json=data, headers=headers)
    response.raise_for_status()
    return response.json()

# Get job status
def get_job_status(job_id):
    url = f"{BASE_URL}/bridge/tryon/{job_id}"
    headers = {
        "X-Internal-Auth": AUTH_HEADER
    }
    
    response = requests.get(url, headers=headers)
    response.raise_for_status()
    return response.json()

# Example usage
job = create_job(
    user_id="user-123",
    session_id="session-456",
    storage_keys={
        "user_image": "fashionx-storage/user-123/session-456/user.png",
        "user_mask": "fashionx-storage/user-123/session-456/mask.png",
        "garment_image": "fashionx-storage/user-123/session-456/garment.png"
    },
    config={
        "seed": 42,
        "steps": 30
    }
)

print(f"Job created: {job['job_id']}")

# Poll for completion
import time
while True:
    status = get_job_status(job['job_id'])
    print(f"Status: {status['status']}")
    
    if status['status'] in ['SUCCESS', 'FAILED', 'TIMEOUT']:
        if status['status'] == 'SUCCESS':
            print(f"Output: {status['output_image_url']}")
        break
    
    time.sleep(2)
```

### Node.js (axios)

```javascript
const axios = require('axios');

const BASE_URL = 'http://0.0.0.0:8080';
const AUTH_HEADER = '123';

// Create a job
async function createJob(userId, sessionId, storageKeys, config = {}) {
  const response = await axios.post(
    `${BASE_URL}/bridge/tryon`,
    {
      user_id: userId,
      session_id: sessionId,
      provider: 'flux',
      storage_keys: storageKeys,
      config: config
    },
    {
      headers: {
        'X-Internal-Auth': AUTH_HEADER,
        'Content-Type': 'application/json'
      }
    }
  );
  
  return response.data;
}

// Get job status
async function getJobStatus(jobId) {
  const response = await axios.get(
    `${BASE_URL}/bridge/tryon/${jobId}`,
    {
      headers: {
        'X-Internal-Auth': AUTH_HEADER
      }
    }
  );
  
  return response.data;
}

// Example usage
(async () => {
  const job = await createJob(
    'user-123',
    'session-456',
    {
      user_image: 'fashionx-storage/user-123/session-456/user.png',
      user_mask: 'fashionx-storage/user-123/session-456/mask.png',
      garment_image: 'fashionx-storage/user-123/session-456/garment.png'
    },
    { seed: 42, steps: 30 }
  );
  
  console.log(`Job created: ${job.job_id}`);
  
  // Poll for completion
  while (true) {
    const status = await getJobStatus(job.job_id);
    console.log(`Status: ${status.status}`);
    
    if (['SUCCESS', 'FAILED', 'TIMEOUT'].includes(status.status)) {
      if (status.status === 'SUCCESS') {
        console.log(`Output: ${status.output_image_url}`);
      }
      break;
    }
    
    await new Promise(resolve => setTimeout(resolve, 2000));
  }
})();
```

### cURL Examples

**Create Job**:
```bash
curl -X POST http://0.0.0.0:8080/bridge/tryon \
  -H "X-Internal-Auth: 123" \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": "user-123",
    "session_id": "session-456",
    "provider": "flux",
    "storage_keys": {
      "user_image": "fashionx-storage/user-123/session-456/user.png",
      "user_mask": "fashionx-storage/user-123/session-456/mask.png",
      "garment_image": "fashionx-storage/user-123/session-456/garment.png"
    },
    "config": {
      "seed": 42,
      "steps": 30
    }
  }'
```

**Get Job Status**:
```bash
curl http://0.0.0.0:8080/bridge/tryon/550e8400-e29b-41d4-a716-446655440000 \
  -H "X-Internal-Auth: 123"
```

**Health Check**:
```bash
curl http://0.0.0.0:8080/health
```

---

## Storage Keys Format

The `storage_keys` field contains MinIO object paths. These should be **relative paths within the bucket**.

**Format**: `{bucket}/{path/to/image}`

**Example**:
```json
{
  "storage_keys": {
    "user_image": "fashionx-storage/user-123/session-456/user.png",
    "user_mask": "fashionx-storage/user-123/session-456/mask.png",
    "garment_image": "fashionx-storage/user-123/session-456/garment.png"
  }
}
```

**Important**: 
- Images must already be uploaded to MinIO before creating the job
- CPU Bridge will download these images and forward them to the GPU server
- The bucket name (`fashionx-storage`) is configured in CPU Bridge config

---

## Job Status Lifecycle

```
QUEUED
  ↓ (Scheduler picks up job)
RUNNING
  ↓ (GPU completes or fails)
SUCCESS / FAILED
  ↓ (Watchdog detects timeout)
TIMEOUT
```

**Typical Flow**:
1. Job created → `QUEUED` (immediate)
2. Scheduler dispatches → `RUNNING` (usually within 2-5 seconds)
3. GPU completes → `SUCCESS` or `FAILED` (depends on processing time)
4. If stuck → `TIMEOUT` (after 120 seconds)

---

## Error Handling

### Common Errors

**400 Bad Request**:
- Missing required fields in `storage_keys`
- Invalid provider (must be `"flux"`)
- Malformed JSON

**401 Unauthorized**:
- Missing `X-Internal-Auth` header
- Incorrect auth secret

**404 Not Found**:
- Job ID doesn't exist
- Job was never created or was deleted

**503 Service Unavailable**:
- Database connection failed
- Internal server error
- Queue full (rare)

---

## Best Practices

1. **Upload Images First**: Ensure all images are in MinIO before creating the job
2. **Poll Status**: Use `GET /bridge/tryon/{job_id}` to check status periodically (every 2-5 seconds)
3. **Handle All Statuses**: Check for `SUCCESS`, `FAILED`, and `TIMEOUT`
4. **Error Handling**: Always check response status codes
5. **Timeout**: Set a reasonable timeout for polling (e.g., 5 minutes)
6. **Retry Logic**: For 503 errors, implement retry with exponential backoff

---

## Complete Integration Example

```python
import requests
import time

class CPUBridgeClient:
    def __init__(self, base_url="http://0.0.0.0:8080", auth_secret="123"):
        self.base_url = base_url
        self.headers = {
            "X-Internal-Auth": auth_secret,
            "Content-Type": "application/json"
        }
    
    def create_job(self, user_id, session_id, storage_keys, config=None):
        """Create a new VTON job"""
        url = f"{self.base_url}/bridge/tryon"
        data = {
            "user_id": user_id,
            "session_id": session_id,
            "provider": "flux",
            "storage_keys": storage_keys,
            "config": config or {}
        }
        
        response = requests.post(url, json=data, headers=self.headers)
        response.raise_for_status()
        return response.json()
    
    def get_job_status(self, job_id):
        """Get job status"""
        url = f"{self.base_url}/bridge/tryon/{job_id}"
        response = requests.get(url, headers=self.headers)
        response.raise_for_status()
        return response.json()
    
    def wait_for_completion(self, job_id, timeout=300, poll_interval=2):
        """Wait for job to complete"""
        start_time = time.time()
        
        while time.time() - start_time < timeout:
            status = self.get_job_status(job_id)
            
            if status['status'] == 'SUCCESS':
                return {
                    'status': 'success',
                    'output_image_url': status['output_image_url']
                }
            elif status['status'] in ['FAILED', 'TIMEOUT']:
                return {
                    'status': 'failed',
                    'error': status.get('error', 'Unknown error')
                }
            
            time.sleep(poll_interval)
        
        raise TimeoutError(f"Job {job_id} did not complete within {timeout} seconds")

# Usage
client = CPUBridgeClient()

# Create job
job = client.create_job(
    user_id="user-123",
    session_id="session-456",
    storage_keys={
        "user_image": "fashionx-storage/user-123/session-456/user.png",
        "user_mask": "fashionx-storage/user-123/session-456/mask.png",
        "garment_image": "fashionx-storage/user-123/session-456/garment.png"
    },
    config={"seed": 42, "steps": 30}
)

print(f"Job created: {job['job_id']}")

# Wait for completion
result = client.wait_for_completion(job['job_id'])
print(f"Result: {result}")
```

---

## Summary

- **Base URL**: `http://0.0.0.0:8080`
- **Authentication**: `X-Internal-Auth: 123` header required
- **Create Job**: `POST /bridge/tryon` with JSON body
- **Get Status**: `GET /bridge/tryon/{job_id}`
- **Provider**: Only `"flux"` is supported
- **Storage Keys**: MinIO paths (bucket: `fashionx-storage`)



