"""Health check and metrics router"""
import logging
from fastapi import APIRouter
from datetime import datetime

from app.database.connection import get_db
from app.service.kafka_service import get_kafka_service
from app.service.minio_client import get_minio_client
from app.service.lb_client import get_lb_client
from app.service.queue_manager import get_queue_manager
from app.service.config import get_config
from models.dto import HealthResponse

logger = logging.getLogger(__name__)

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
async def health_check():
    """Health check endpoint"""
    db_connected = False
    kafka_connected = False
    minio_connected = False
    lb_reachable = False
    
    try:
        # Check database
        db = get_db()
        db_connected = db.health_check()
    except Exception as e:
        logger.error(f"Database health check failed: {e}")
    
    try:
        # Check Kafka
        kafka_service = get_kafka_service()
        kafka_connected = kafka_service.health_check()
    except Exception as e:
        logger.error(f"Kafka health check failed: {e}")
    
    try:
        # Check MinIO
        minio_client = get_minio_client()
        minio_connected = minio_client.health_check()
    except Exception as e:
        logger.error(f"MinIO health check failed: {e}")
    
    try:
        # Check Load Balancers for enabled providers
        providers_config = config.get("providers", {})
        lb_reachable = False
        for provider, provider_config in providers_config.items():
            if provider_config.get("enabled", False):
                try:
                    lb_client = get_lb_client(provider)
                    if lb_client.health_check("primary") or lb_client.health_check("secondary"):
                        lb_reachable = True
                        break
                except:
                    pass
    except Exception as e:
        logger.error(f"Load Balancer health check failed: {e}")
    
    status = "ok" if all([db_connected, kafka_connected, minio_connected]) else "degraded"
    
    return HealthResponse(
        status=status,
        db_connected=db_connected,
        kafka_connected=kafka_connected,
        minio_connected=minio_connected,
        lb_reachable=lb_reachable
    )


@router.get("/metrics")
async def metrics():
    """Prometheus metrics endpoint"""
    queue_manager = get_queue_manager()
    queue_metrics = queue_manager.get_metrics()
    
    metrics_text = f"""# CPU Bridge Metrics
vton_queue_size{{provider="flux"}} {queue_metrics.get("flux_queue_size", 0)}
vton_queue_size{{provider="qwen"}} {queue_metrics.get("qwen_queue_size", 0)}
vton_jobs_enqueued_total{{provider="flux"}} {queue_metrics.get("flux_enqueued_total", 0)}
vton_jobs_enqueued_total{{provider="qwen"}} {queue_metrics.get("qwen_enqueued_total", 0)}
vton_jobs_dequeued_total{{provider="flux"}} {queue_metrics.get("flux_dequeued_total", 0)}
vton_jobs_dequeued_total{{provider="qwen"}} {queue_metrics.get("qwen_dequeued_total", 0)}
"""
    
    return metrics_text




