"""Flux scheduler thread"""
import logging
import threading
import time
from datetime import datetime
from typing import Optional, Dict, Any

from app.service.scheduler import BaseScheduler
from app.service.queue_manager import get_queue_manager
from app.service.lb_client import get_lb_client
from app.service.minio_client import get_minio_client
from app.service.config import get_config
from app.database.connection import get_db
from models.db_models import VtonJob

logger = logging.getLogger(__name__)


class FluxScheduler(BaseScheduler, threading.Thread):
    """Scheduler thread for Flux jobs"""
    
    def __init__(self):
        config = get_config()
        
        BaseScheduler.__init__(self, "flux", [])  # No GPU nodes in LB architecture
        threading.Thread.__init__(self, daemon=True, name="FluxScheduler")
        
        self.queue_manager = get_queue_manager()
        self.lb_client = get_lb_client("flux")
        self.minio_client = get_minio_client()
        self.db = get_db()
        
        # Get provider-specific config
        providers_config = config.get("providers", {})
        flux_config = providers_config.get("flux", {})
        self.retry_delay = flux_config.get("retry_delay_seconds", 5)
        
        scheduler_config = config.get("scheduler", {})
        self.poll_interval = scheduler_config.get("poll_interval_seconds", 2)
        self.running = False
        
        logger.info("Flux scheduler initialized (using Load Balancer)")
    
    def run(self):
        """Main scheduler loop"""
        self.running = True
        logger.info("Flux scheduler started")
        
        while self.running:
            try:
                # Get job from queue (non-blocking)
                job_data = self.queue_manager.dequeue("flux", timeout=0.1)
                
                if job_data:
                    self._process_job(job_data)
                else:
                    # No jobs, sleep before next poll
                    time.sleep(self.poll_interval)
                    
            except Exception as e:
                logger.error(f"Error in Flux scheduler loop: {e}", exc_info=True)
                time.sleep(self.poll_interval)
        
        logger.info("Flux scheduler stopped")
    
    def _process_job(self, job_data: Dict[str, Any]):
        """Process a single job"""
        job_id = job_data.get("job_id")
        logger.info(f"Processing Flux job {job_id}")
        
        try:
            # Download images from MinIO
            storage_keys = job_data.get("storage_keys", {})
            images = self.minio_client.download_images(storage_keys, "flux")
            
            # Check if all images downloaded
            if not all(images.values()):
                logger.error(f"Failed to download images for job {job_id}")
                self._mark_job_failed(job_id, "Failed to download images from MinIO")
                return
            
            # Forward job to Load Balancer
            response, status_code = self.lb_client.forward_job(job_data, images)
            
            if status_code == 202:
                # Job accepted by LB - remove from queue, mark as RUNNING
                self._mark_job_running(job_id, "flux-lb")
                logger.info(f"Job {job_id} accepted by Flux LB, marked as RUNNING")
            elif status_code == 429:
                # LB busy - keep in queue, wait before retry
                logger.warning(f"Job {job_id} rejected by Flux LB (busy), will retry after {self.retry_delay}s")
                time.sleep(self.retry_delay)
                # Job stays in queue, will be retried on next poll
            else:
                # Error occurred
                error_msg = f"Failed to forward job to Flux LB (status: {status_code})"
                logger.error(f"{error_msg} for job {job_id}")
                self._mark_job_failed(job_id, error_msg)
                
        except Exception as e:
            logger.error(f"Error processing Flux job {job_id}: {e}", exc_info=True)
            self._mark_job_failed(job_id, str(e))
    
    def _mark_job_running(self, job_id: str, lb_id: str):
        """Mark job as running in database"""
        try:
            with self.db.get_session() as session:
                job = session.query(VtonJob).filter(VtonJob.job_id == job_id).first()
                if job:
                    job.status = "RUNNING"
                    job.gpu_node_id = lb_id  # Store LB identifier
                    job.started_at = datetime.utcnow()
                    session.commit()
                    logger.info(f"Job {job_id} marked as RUNNING on {lb_id}")
        except Exception as e:
            logger.error(f"Error marking job {job_id} as running: {e}")
    
    def _mark_job_failed(self, job_id: str, error: str):
        """Mark job as failed in database"""
        try:
            with self.db.get_session() as session:
                job = session.query(VtonJob).filter(VtonJob.job_id == job_id).first()
                if job:
                    job.status = "FAILED"
                    job.error = error
                    job.finished_at = datetime.utcnow()
                    session.commit()
                    logger.info(f"Job {job_id} marked as FAILED: {error}")
        except Exception as e:
            logger.error(f"Error marking job {job_id} as failed: {e}")
    
    def stop(self):
        """Stop the scheduler"""
        self.running = False

