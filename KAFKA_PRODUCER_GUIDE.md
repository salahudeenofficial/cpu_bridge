# Kafka Producer Guide for CPU Bridge

## Topic Name

**Topic**: `vton.completed.raw`

This is the topic that CPU Bridge consumes from. Your producer (Asset Service or GPU Server) should publish completion events to this topic.

---

## Message Format

The CPU Bridge consumer expects **JSON messages** with the following structure:

### Required Fields

```json
{
  "job_id": "string (UUID)",
  "status": "SUCCESS" | "FAILED"
}
```

### Optional Fields

```json
{
  "job_id": "string (UUID)",
  "status": "SUCCESS" | "FAILED",
  "output_image_url": "string (URL/path to output image)",
  "error": "string (error message)",
  "node_id": "string (GPU node identifier)"
}
```

---

## Message Examples

### Success Message

```json
{
  "job_id": "550e8400-e29b-41d4-a716-446655440000",
  "status": "SUCCESS",
  "output_image_url": "s3://fashionx-storage/outputs/user-123/session-456/550e8400-e29b-41d4-a716-446655440000/result.png",
  "node_id": "flux-gpu-1"
}
```

### Failed Message

```json
{
  "job_id": "550e8400-e29b-41d4-a716-446655440000",
  "status": "FAILED",
  "error": "CUDA out of memory",
  "node_id": "flux-gpu-1"
}
```

### Minimal Success Message

```json
{
  "job_id": "550e8400-e29b-41d4-a716-446655440000",
  "status": "SUCCESS",
  "output_image_url": "s3://fashionx-storage/outputs/user-123/session-456/550e8400-e29b-41d4-a716-446655440000/result.png"
}
```

### Minimal Failed Message

```json
{
  "job_id": "550e8400-e29b-41d4-a716-446655440000",
  "status": "FAILED",
  "error": "Processing failed"
}
```

---

## Field Details

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `job_id` | string (UUID) | ✅ Yes | The job ID that was originally created via `POST /bridge/tryon` |
| `status` | string | ✅ Yes | Must be either `"SUCCESS"` or `"FAILED"` |
| `output_image_url` | string | ⚠️ Conditional | Required when `status` is `"SUCCESS"`. URL or path to the output image |
| `error` | string | ⚠️ Conditional | Recommended when `status` is `"FAILED"`. Error message describing the failure |
| `node_id` | string | ❌ Optional | GPU node identifier (e.g., `"flux-gpu-1"`). Helps with tracking |

---

## Message Encoding

- **Format**: JSON
- **Encoding**: UTF-8
- **Content-Type**: `application/json` (informational, Kafka doesn't enforce this)

---

## How CPU Bridge Processes Messages

1. **Consumes** message from `vton.completed.raw`
2. **Parses** JSON message
3. **Looks up** job in PostgreSQL by `job_id`
4. **Updates** job record:
   - Sets `status` to `SUCCESS` or `FAILED`
   - Sets `output_image_url` (if SUCCESS)
   - Sets `error` (if FAILED)
   - Sets `gpu_node_id` (if provided)
   - Sets `finished_at` timestamp
5. **Publishes** simplified event to `vton.completed.public` (for Backend Gateway)

---

## Producer Implementation Example

### Python Example

```python
from kafka import KafkaProducer
import json

# Initialize producer
producer = KafkaProducer(
    bootstrap_servers=['192.168.86.2:9092'],
    value_serializer=lambda v: json.dumps(v).encode('utf-8')
)

# Success message
success_message = {
    "job_id": "550e8400-e29b-41d4-a716-446655440000",
    "status": "SUCCESS",
    "output_image_url": "s3://fashionx-storage/outputs/user-123/session-456/result.png",
    "node_id": "flux-gpu-1"
}

producer.send('vton.completed.raw', success_message)
producer.flush()

# Failed message
failed_message = {
    "job_id": "550e8400-e29b-41d4-a716-446655440000",
    "status": "FAILED",
    "error": "CUDA out of memory",
    "node_id": "flux-gpu-1"
}

producer.send('vton.completed.raw', failed_message)
producer.flush()
```

### Node.js Example

```javascript
const { Kafka } = require('kafkajs');

const kafka = new Kafka({
  clientId: 'asset-service',
  brokers: ['192.168.86.2:9092']
});

const producer = kafka.producer();
await producer.connect();

// Success message
const successMessage = {
  job_id: '550e8400-e29b-41d4-a716-446655440000',
  status: 'SUCCESS',
  output_image_url: 's3://fashionx-storage/outputs/user-123/session-456/result.png',
  node_id: 'flux-gpu-1'
};

await producer.send({
  topic: 'vton.completed.raw',
  messages: [{
    value: JSON.stringify(successMessage)
  }]
});

// Failed message
const failedMessage = {
  job_id: '550e8400-e29b-41d4-a716-446655440000',
  status: 'FAILED',
  error: 'CUDA out of memory',
  node_id: 'flux-gpu-1'
};

await producer.send({
  topic: 'vton.completed.raw',
  messages: [{
    value: JSON.stringify(failedMessage)
  }]
});

await producer.disconnect();
```

---

## Important Notes

1. **Topic Must Exist**: Ensure the topic `vton.completed.raw` exists in Kafka before producing messages
   ```bash
   # Create topic if needed
   kafka-topics --create \
     --bootstrap-server 192.168.86.2:9092 \
     --topic vton.completed.raw \
     --partitions 1 \
     --replication-factor 1
   ```

2. **Job ID Must Match**: The `job_id` in the message must match a job that exists in the CPU Bridge database (created via `POST /bridge/tryon`)

3. **Status Values**: Only `"SUCCESS"` and `"FAILED"` are accepted. Any other value will be ignored or cause errors

4. **Timing**: Publish the message **after** the job is fully processed and the output image is saved

5. **Idempotency**: CPU Bridge handles duplicate messages gracefully (updates the same job record)

---

## Testing

You can test the producer using Kafka console producer:

```bash
# Start console producer
kafka-console-producer \
  --bootstrap-server 192.168.86.2:9092 \
  --topic vton.completed.raw

# Then paste a JSON message:
{"job_id":"550e8400-e29b-41d4-a716-446655440000","status":"SUCCESS","output_image_url":"s3://fashionx-storage/outputs/result.png","node_id":"flux-gpu-1"}
```

---

## Consumer Group

CPU Bridge uses consumer group: `cpu-bridge-consumer-group`

This allows multiple CPU Bridge instances to share the load (if you scale horizontally).

---

## Summary

- **Topic**: `vton.completed.raw`
- **Format**: JSON (UTF-8 encoded)
- **Required**: `job_id`, `status`
- **Optional**: `output_image_url`, `error`, `node_id`
- **Status Values**: `"SUCCESS"` or `"FAILED"`



