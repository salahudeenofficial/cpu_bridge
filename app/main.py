"""Main FastAPI application"""
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI

from app.service.config import get_config
from app.utils.logging import setup_logging
from app.database.connection import get_db
from app.service.kafka_service import get_kafka_service
from app.service.flux_scheduler import FluxScheduler
# from app.service.watchdog import Watchdog  # Disabled for now
from app.routers import tryon, health

logger = logging.getLogger(__name__)

# Global references to background threads
flux_scheduler: FluxScheduler = None
# watchdog: Watchdog = None  # Disabled for now


def handle_kafka_message(message_data: dict):
    """Handle messages from Kafka consumer"""
    from datetime import datetime
    from models.db_models import VtonJob
    
    job_id = message_data.get("job_id")
    status = message_data.get("status")
    
    logger.info(
        "Job result consumed",
        extra={
            "event": "job_result_consumed",
            "job_id": job_id,
            "status": status
        }
    )
    
    try:
        db = get_db()
        with db.get_session() as session:
            job = session.query(VtonJob).filter(VtonJob.job_id == job_id).first()
            
            if not job:
                logger.warning(f"Job {job_id} not found in database")
                return
            
            # Update job status
            job.status = status
            job.finished_at = datetime.utcnow()
            
            if status == "SUCCESS":
                job.output_image_url = message_data.get("output_image_url")
                job.error = None
            elif status == "FAILED":
                job.error = message_data.get("error", "Unknown error")
            
            if message_data.get("node_id"):
                job.gpu_node_id = message_data.get("node_id")
            
            session.commit()
            
            logger.info(
                "Job status updated",
                extra={
                    "event": "job_status_updated",
                    "job_id": job_id,
                    "status": status
                }
            )
            
            # Publish simplified event to public topic
            kafka_service = get_kafka_service()
            job_data = job.to_dict()
            kafka_service.produce_completion_event(job_data)
            
    except Exception as e:
        logger.error(f"Error handling Kafka message: {e}", exc_info=True)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager"""
    global flux_scheduler  # , watchdog  # Disabled for now
    
    # Startup
    logger.info("Starting CPU Bridge application")
    
    # Initialize configuration and logging
    config = get_config()
    setup_logging(config.config)
    
    # Initialize database
    db = get_db()
    logger.info("Database initialized")
    
    # Initialize Kafka service and start consumer
    kafka_service = get_kafka_service()
    kafka_service.start_consumer(handle_kafka_message)
    logger.info("Kafka consumer started")
    
    # Start scheduler thread
    flux_scheduler = FluxScheduler()
    flux_scheduler.start()
    logger.info("Flux scheduler started")
    
    # Start watchdog (disabled for now)
    # watchdog = Watchdog()
    # watchdog.start()
    # logger.info("Watchdog started")
    
    logger.info("CPU Bridge application started successfully")
    
    yield
    
    # Shutdown
    logger.info("Shutting down CPU Bridge application")
    
    # if watchdog:
    #     watchdog.stop()
    #     watchdog.join(timeout=5.0)
    #     logger.info("Watchdog stopped")
    
    if flux_scheduler:
        flux_scheduler.stop()
        flux_scheduler.join(timeout=5.0)
        logger.info("Flux scheduler stopped")
    
    if kafka_service:
        kafka_service.stop_consumer()
        logger.info("Kafka consumer stopped")
    
    logger.info("CPU Bridge application shut down")


# Create FastAPI app
app = FastAPI(
    title="CPU Bridge",
    description="Orchestrator for Virtual Try-On jobs",
    version="1.0.0",
    lifespan=lifespan
)

# Include routers
app.include_router(tryon.router)
app.include_router(health.router)


@app.get("/")
async def root():
    """Root endpoint"""
    return {
        "service": "CPU Bridge",
        "version": "1.0.0",
        "status": "running"
    }


