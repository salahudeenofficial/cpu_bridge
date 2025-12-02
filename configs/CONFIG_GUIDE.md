# Configuration Guide

## Overview

The CPU Bridge uses a hierarchical configuration system:
1. **Base config**: `config.yaml` (default values)
2. **Environment-specific**: `config.dev.yaml`, `config.prod.yaml` (overrides)
3. **Environment variables**: Highest priority (override everything)

## Environment Variables

Create a `.env` file in the project root with the following variables:

### Authentication Secrets
```bash
# Generate with: openssl rand -hex 32
GATEWAY_TO_BRIDGE_SECRET=<generated_secret>
BRIDGE_TO_GPU_SECRET=<generated_secret>
```

### GPU Node URLs
```bash
# Flux GPU Nodes
FLUX_GPU_1_URL=https://flux-gpu-1.internal:8000
FLUX_GPU_2_URL=https://flux-gpu-2.internal:8000
FLUX_GPU_3_URL=https://flux-gpu-3.internal:8000

# Qwen GPU Nodes
QWEN_GPU_1_URL=https://qwen-gpu-1.internal:8000
QWEN_GPU_2_URL=https://qwen-gpu-2.internal:8000
```

### Kafka Configuration
```bash
KAFKA_BROKER_1=kafka-1.internal:9092
KAFKA_BROKER_2=kafka-2.internal:9092
KAFKA_BROKER_3=kafka-3.internal:9092

# If using SASL/SSL
KAFKA_SASL_USERNAME=<username>
KAFKA_SASL_PASSWORD=<password>
KAFKA_SSL_CAFILE=/path/to/ca.crt
KAFKA_SSL_CERTFILE=/path/to/client.crt
KAFKA_SSL_KEYFILE=/path/to/client.key
```

### MinIO Configuration
```bash
MINIO_ENDPOINT=minio.internal:9000
MINIO_ACCESS_KEY=<access_key>
MINIO_SECRET_KEY=<secret_key>
MINIO_BUCKET=vton-inputs-private
MINIO_REGION=us-east-1
```

### PostgreSQL Configuration
```bash
POSTGRES_HOST=postgres.internal
POSTGRES_PORT=5432
POSTGRES_DB=vton_bridge
POSTGRES_USER=vton_bridge_user
POSTGRES_PASSWORD=<password>

# Or use full connection string
POSTGRES_CONNECTION_STRING=postgresql://user:password@host:port/database?sslmode=require

# If using SSL
POSTGRES_SSL_ROOTCERT=/path/to/ca.crt
POSTGRES_SSL_CERT=/path/to/client.crt
POSTGRES_SSL_KEY=/path/to/client.key
```

## Configuration Loading Order

1. Load `config.yaml` (base configuration)
2. Load environment-specific config (`config.dev.yaml` or `config.prod.yaml`)
3. Override with environment variables
4. Validate all required values are present

## Required Configuration Sections

### Minimum Required for Operation:
- `auth.gateway_to_bridge_secret`
- `auth.bridge_to_gpu_secret`
- At least one GPU node per provider (flux, qwen)
- `kafka.brokers` (at least one)
- `kafka.topics.completed_raw`
- `kafka.topics.completed_public`
- `minio.endpoint`, `minio.access_key`, `minio.secret_key`, `minio.bucket`
- `postgresql.host`, `postgresql.database`, `postgresql.user`, `postgresql.password`

## Security Best Practices

1. **Never commit secrets to version control**
   - Use `.env` file (add to `.gitignore`)
   - Use secret management systems (Vault, AWS Secrets Manager, etc.)

2. **Use strong secrets**
   - Generate with: `openssl rand -hex 32`
   - Minimum 32 characters

3. **Use TLS/SSL in production**
   - Enable Kafka SSL
   - Enable PostgreSQL SSL
   - Use HTTPS for MinIO

4. **Rotate secrets regularly**
   - Update secrets periodically
   - Coordinate with Backend Gateway and GPU servers

## Configuration Validation

The application validates configuration on startup:
- Required fields present
- Valid URLs for GPU nodes
- Valid Kafka broker addresses
- Database connectivity
- MinIO connectivity

If validation fails, the application will not start.




