# How CPU Bridge Works - Complete Guide

## 🎯 What is CPU Bridge?

CPU Bridge is an **orchestrator and scheduler** that manages Virtual Try-On (VTON) jobs between:
- **Backend Gateway** (receives job requests from users)
- **GPU Servers** (processes the actual try-on jobs)
- **MinIO** (stores input images)
- **PostgreSQL** (tracks job status)
- **Kafka** (handles completion events)

Think of it as a **smart dispatcher** that:
1. Receives job requests
2. Queues them by provider (Flux)
3. Finds available GPU servers
4. Sends jobs to GPUs
5. Tracks job status
6. Handles completion events

---

## 🏗️ Architecture Overview

```
┌─────────────────┐
│ Backend Gateway │  ← Users/API requests
└────────┬────────┘
         │
         │ POST /bridge/tryon
         │ GET /bridge/tryon/{job_id}
         ▼
┌─────────────────────────────────────────┐
│         CPU BRIDGE                      │
│                                         │
│  ┌──────────────────────────────────┐  │
│  │   FastAPI REST API              │  │
│  │   - Create jobs                 │  │
│  │   - Check job status            │  │
│  └───────────┬──────────────────────┘  │
│              │                          │
│  ┌───────────▼──────────────────────┐  │
│  │   PostgreSQL Database            │  │
│  │   - Stores all job information   │  │
│  │   - Tracks status & metadata     │  │
│  └──────────────────────────────────┘  │
│              │                          │
│  ┌───────────▼──────────────────────┐  │
│  │   Internal Queue (Flux)          │  │
│  │   - Thread-safe job queue        │  │
│  └───────────┬──────────────────────┘  │
│              │                          │
│  ┌───────────▼──────────────────────┐  │
│  │   Flux Scheduler Thread          │  │
│  │   - Polls queue every 2 seconds  │  │
│  │   - Round-robin GPU selection    │  │
│  └───────────┬──────────────────────┘  │
│              │                          │
│  ┌───────────▼──────────────────────┐  │
│  │   GPU Client                     │  │
│  │   - Checks GPU status            │  │
│  │   - Downloads images from MinIO  │  │
│  │   - Dispatches jobs to GPU       │  │
│  └───────────┬──────────────────────┘  │
│              │                          │
│  ┌───────────▼──────────────────────┐  │
│  │   MinIO Client (Read-only)       │  │
│  │   - Downloads input images       │  │
│  └──────────────────────────────────┘  │
│                                         │
│  ┌──────────────────────────────────┐  │
│  │   Kafka Consumer                 │  │
│  │   - Listens for completion events │  │
│  └──────────────────────────────────┘  │
│                                         │
│  ┌──────────────────────────────────┐  │
│  │   Watchdog Thread                │  │
│  │   - Detects timed-out jobs        │  │
│  └──────────────────────────────────┘  │
└─────────────────────────────────────────┘
         │
         │ POST /tryon (with images)
         ▼
┌─────────────────┐
│  Flux GPU Server│  ← Processes the job
└─────────────────┘
```

---

## 🔄 Complete Job Flow

### Step 1: Job Creation
```
User/Backend Gateway
    │
    │ POST /bridge/tryon
    │ Headers: X-Internal-Auth: 123
    │ Body: {
    │   "user_id": "user-123",
    │   "session_id": "session-456",
    │   "provider": "flux",
    │   "storage_keys": {
    │     "user_image": "fashionx-storage/.../user.png",
    │     "user_mask": "fashionx-storage/.../mask.png",
    │     "garment_image": "fashionx-storage/.../garment.png"
    │   },
    │   "config": {"seed": 42, "steps": 30}
    │ }
    ▼
CPU Bridge API
    │
    ├─→ Validates authentication
    ├─→ Generates job_id (UUID)
    ├─→ Saves to PostgreSQL:
    │     - job_id, user_id, session_id
    │     - provider, storage_keys, config
    │     - status = "QUEUED"
    │     - created_at = now()
    │
    ├─→ Enqueues to flux_queue
    │
    └─→ Returns: {job_id: "...", status: "QUEUED"}
```

### Step 2: Job Scheduling (Background Thread)
```
Flux Scheduler Thread (runs continuously)
    │
    ├─→ Polls flux_queue every 2 seconds
    │
    ├─→ If job found:
    │     │
    │     ├─→ Round-robin: Select next GPU node
    │     │   (e.g., flux-gpu-1 → flux-gpu-2 → flux-gpu-1...)
    │     │
    │     ├─→ Check GPU status:
    │     │     GET http://64.62.194.202:31058/gpu/status
    │     │     Headers: X-Internal-Auth: 123
    │     │
    │     ├─→ Response: {"busy": false, "queue_length": 0}
    │     │
    │     ├─→ If busy: Try next node (round-robin)
    │     │   If all busy: Re-queue job, wait for next cycle
    │     │
    │     └─→ If free: Continue to dispatch
    │
    └─→ (Loop continues)
```

### Step 3: Job Dispatch
```
Scheduler (when GPU is free)
    │
    ├─→ Download images from MinIO:
    │     - GET fashionx-storage/.../user.png
    │     - GET fashionx-storage/.../mask.png
    │     - GET fashionx-storage/.../garment.png
    │
    ├─→ Prepare multipart form data:
    │     - job_id, user_id, session_id
    │     - provider, config
    │     - user_image (file)
    │     - user_mask (file)
    │     - garment_image (file)
    │
    ├─→ POST to GPU:
    │     POST http://64.62.194.202:31058/tryon
    │     Headers: X-Internal-Auth: 123
    │     Body: multipart/form-data
    │
    ├─→ GPU Response:
    │     - 202 Accepted → Job accepted
    │     - 429 Busy → Try next node
    │     - 401 Unauthorized → Error
    │
    └─→ If accepted:
          - Update PostgreSQL:
            * status = "RUNNING"
            * gpu_node_id = "flux-gpu-1"
            * started_at = now()
          - Remove from queue
```

### Step 4: Job Processing (on GPU)
```
GPU Server
    │
    ├─→ Receives job
    ├─→ Processes images (AI model inference)
    ├─→ Generates output image
    ├─→ Saves to storage (via Asset Service)
    └─→ Publishes to Kafka:
          Topic: vton.completed.raw
          Message: {
            "job_id": "...",
            "status": "SUCCESS",
            "output_image_url": "...",
            "node_id": "flux-gpu-1"
          }
```

### Step 5: Job Completion (Kafka Consumer)
```
Kafka Consumer (background thread)
    │
    ├─→ Consumes from: vton.completed.raw
    │
    ├─→ Updates PostgreSQL:
    │     - status = "SUCCESS" or "FAILED"
    │     - output_image_url (if success)
    │     - error (if failed)
    │     - finished_at = now()
    │
    └─→ Publishes to: vton.completed.public
          (simplified event for Backend Gateway)
```

### Step 6: Status Query
```
Backend Gateway / User
    │
    │ GET /bridge/tryon/{job_id}
    │ Headers: X-Internal-Auth: 123
    ▼
CPU Bridge
    │
    ├─→ Queries PostgreSQL by job_id
    │
    └─→ Returns:
          {
            "job_id": "...",
            "status": "SUCCESS",
            "output_image_url": "...",
            "gpu_node_id": "flux-gpu-1",
            "created_at": "...",
            "started_at": "...",
            "finished_at": "..."
          }
```

---

## 🔑 Key Components Explained

### 1. **Queue Manager**
- **Purpose**: Thread-safe in-memory queues for jobs
- **Queues**: 
  - `flux_queue` - For Flux provider jobs
- **Operations**:
  - `enqueue(provider, job_data)` - Add job to queue
  - `dequeue(provider, timeout)` - Remove job from queue
- **Why in-memory?**: Fast access, low latency for scheduling

### 2. **Scheduler Thread**
- **Purpose**: Continuously monitors queue and dispatches jobs
- **How it works**:
  1. Polls queue every 2 seconds (non-blocking)
  2. If job found, finds available GPU node
  3. Downloads images from MinIO
  4. Dispatches to GPU
  5. Updates database
- **Round-Robin Algorithm**:
  ```
  Start with node index 0
  For each job:
    1. Check current node (e.g., flux-gpu-1)
    2. If busy, check next node (flux-gpu-2)
    3. If all busy, re-queue and wait
    4. If free, use it and increment index
    5. Next job starts from incremented index
  ```

### 3. **GPU Client**
- **Status Check**: `GET /gpu/status`
  - Returns: `{busy: bool, current_job_id: str?, queue_length: int}`
  - Used before dispatching to ensure GPU is free
  
- **Job Dispatch**: `POST /tryon`
  - Sends multipart form data with images
  - Handles responses: 202 (Accepted), 429 (Busy), 401 (Unauthorized)

### 4. **MinIO Client**
- **Purpose**: Read-only access to input images
- **Bucket**: `fashionx-storage`
- **Operations**: Downloads images before sending to GPU
- **Why read-only?**: CPU Bridge doesn't store output images (Asset Service does)

### 5. **Kafka Integration**
- **Consumer**: Listens to `vton.completed.raw`
  - Receives completion events from Asset Service
  - Updates job status in database
- **Producer**: Publishes to `vton.completed.public`
  - Simplified events for Backend Gateway
  - Used for notifications

### 6. **Watchdog Thread**
- **Purpose**: Detects timed-out jobs
- **How it works**:
  1. Scans database every 30 seconds
  2. Finds jobs with status="RUNNING" older than 120 seconds
  3. Marks them as "TIMEOUT"
  4. Publishes timeout event to Kafka

### 7. **PostgreSQL Database**
- **Purpose**: Persistent job state
- **Table**: `vton_jobs`
- **Stores**:
  - Job metadata (user_id, session_id, provider)
  - Storage keys (MinIO paths)
  - Configuration (seed, steps, etc.)
  - Status (QUEUED → RUNNING → SUCCESS/FAILED/TIMEOUT)
  - Timestamps (created, started, finished)
  - Output URL and errors
- **Why needed?**: 
  - Survives service restarts
  - Enables status queries
  - Historical data

---

## 🎯 Round-Robin Scheduling Explained

### Example with 3 GPU Nodes:
```
Initial state: current_index = 0

Job 1 arrives:
  → Check node[0] (flux-gpu-1) → Free → Use it
  → current_index = 1

Job 2 arrives:
  → Check node[1] (flux-gpu-2) → Free → Use it
  → current_index = 2

Job 3 arrives:
  → Check node[2] (flux-gpu-3) → Free → Use it
  → current_index = 0 (wraps around)

Job 4 arrives:
  → Check node[0] (flux-gpu-1) → Busy
  → Check node[1] (flux-gpu-2) → Free → Use it
  → current_index = 2
```

**Benefits**:
- Load balancing across all GPU nodes
- Fair distribution of work
- Efficient use of resources

---

## 🔐 Authentication Flow

### Backend Gateway → CPU Bridge
```
Request includes: X-Internal-Auth: 123
CPU Bridge validates against: GATEWAY_TO_BRIDGE_SECRET
```

### CPU Bridge → GPU Server
```
Request includes: X-Internal-Auth: 123
GPU Server validates against: BRIDGE_TO_GPU_SECRET
```

---

## 📊 Job Status Lifecycle

```
QUEUED
  ↓ (Scheduler picks up job)
RUNNING
  ↓ (GPU completes processing)
SUCCESS / FAILED
  ↓ (Watchdog detects timeout)
TIMEOUT
```

**Status Meanings**:
- **QUEUED**: Job created, waiting in queue
- **RUNNING**: Job dispatched to GPU, being processed
- **SUCCESS**: Job completed successfully
- **FAILED**: Job failed with error
- **TIMEOUT**: Job exceeded maximum time (120s)

---

## 🚀 Current Configuration

Based on your setup:

- **MinIO**: `192.168.86.2:9000` (bucket: `fashionx-storage`)
- **PostgreSQL**: `192.168.86.2:5432/fashionx`
- **Flux GPU**: `http://64.62.194.202:31058`
- **Auth Secrets**: `123` (for both gateway and GPU)
- **Port**: `8080` (listens on `0.0.0.0`)

---

## 💡 Key Design Decisions

1. **Separate Queues per Provider**: Allows independent scaling and scheduling
2. **Round-Robin**: Fair distribution, prevents single node overload
3. **Status Checks Before Dispatch**: Ensures GPU is actually free
4. **Database Persistence**: Jobs survive restarts, enables status queries
5. **Kafka for Events**: Decoupled completion handling, scalable
6. **Watchdog for Timeouts**: Handles stuck jobs automatically

---

## 🔧 What Happens If...

### GPU Server is Down?
- Status check fails → Scheduler tries next node
- If all nodes down → Jobs stay in queue, retry on next cycle

### MinIO is Unavailable?
- Image download fails → Job marked as FAILED
- Error logged, job status updated

### PostgreSQL is Down?
- Job creation fails → Returns 503 error
- Existing jobs continue processing (in-memory queue)

### Kafka is Down?
- Completion events not consumed → Jobs stay RUNNING
- Watchdog will eventually mark as TIMEOUT
- Service continues to work for new jobs

---

## 📝 Summary

CPU Bridge is a **smart job orchestrator** that:
1. ✅ Receives job requests via REST API
2. ✅ Queues jobs by provider
3. ✅ Schedules jobs using round-robin algorithm
4. ✅ Checks GPU availability before dispatch
5. ✅ Downloads images from MinIO
6. ✅ Sends jobs to GPU servers
7. ✅ Tracks status in PostgreSQL
8. ✅ Handles completion via Kafka
9. ✅ Detects timeouts automatically

It's designed to be **reliable**, **scalable**, and **fault-tolerant**.



