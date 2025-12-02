"""Qwen scheduler thread"""
import logging
import threading
import time
from datetime import datetime
from typing import Optional, Dict, Any

from app.service.scheduler import BaseScheduler
from app.service.queue_manager import get_queue_manager
from app.service.gpu_client import get_gpu_client
from app.service.minio_client import get_minio_client
from app.service.config import get_config
from app.database.connection import get_db
from models.db_models import VtonJob

logger = logging.getLogger(__name__)


class QwenScheduler(BaseScheduler, threading.Thread):
    """Scheduler thread for Qwen jobs"""
    
    def __init__(self):
        config = get_config()
        gpu_client = get_gpu_client()
        qwen_nodes = gpu_client.get_gpu_nodes("qwen")
        
        BaseScheduler.__init__(self, "qwen", qwen_nodes)
        threading.Thread.__init__(self, daemon=True, name="QwenScheduler")
        
        self.queue_manager = get_queue_manager()
        self.gpu_client = gpu_client
        self.minio_client = get_minio_client()
        self.db = get_db()
        
        scheduler_config = config.get("scheduler", {})
        qwen_config = scheduler_config.get("qwen", {})
        self.poll_interval = qwen_config.get("poll_interval_seconds", scheduler_config.get("poll_interval_seconds", 2))
        self.running = False
        
        logger.info(f"Qwen scheduler initialized with {len(qwen_nodes)} nodes")
    
    def run(self):
        """Main scheduler loop"""
        self.running = True
        logger.info("Qwen scheduler started")
        
        while self.running:
            try:
                # Get job from queue (non-blocking)
                job_data = self.queue_manager.dequeue("qwen", timeout=0.1)
                
                if job_data:
                    self._process_job(job_data)
                else:
                    # No jobs, sleep before next poll
                    time.sleep(self.poll_interval)
                    
            except Exception as e:
                logger.error(f"Error in Qwen scheduler loop: {e}", exc_info=True)
                time.sleep(self.poll_interval)
        
        logger.info("Qwen scheduler stopped")
    
    def _process_job(self, job_data: Dict[str, Any]):
        """Process a single job"""
        job_id = job_data.get("job_id")
        logger.info(f"Processing Qwen job {job_id}")
        
        try:
            # Find available GPU node (round-robin)
            node = self.find_available_node(self.gpu_client)
            
            if not node:
                # All nodes busy, put job back in queue
                logger.debug(f"All Qwen nodes busy, re-queuing job {job_id}")
                self.queue_manager.enqueue("qwen", job_data)
                return
            
            # Download images from MinIO
            storage_keys = job_data.get("storage_keys", {})
            images = self.minio_client.download_images(storage_keys, "qwen")
            
            # Check if all images downloaded
            if not all(images.values()):
                logger.error(f"Failed to download images for job {job_id}")
                self._mark_job_failed(job_id, "Failed to download images from MinIO")
                return
            
            # Dispatch job to GPU
            response = self.gpu_client.dispatch_job(node, job_data, images)
            
            if not response:
                logger.error(f"Failed to dispatch job {job_id} to {node.get('node_id')}")
                self._mark_job_failed(job_id, "Failed to dispatch to GPU")
                return
            
            if response.get("status") == "ACCEPTED":
                # Job accepted, update DB
                self._mark_job_running(job_id, node.get("node_id"))
                logger.info(f"Job {job_id} dispatched to {node.get('node_id')}")
            elif response.get("status") == "REJECTED_BUSY":
                # Node became busy, try next node or re-queue
                logger.warning(f"Job {job_id} rejected by {node.get('node_id')} (busy), re-queuing")
                self.queue_manager.enqueue("qwen", job_data)
            else:
                logger.error(f"Unexpected response for job {job_id}: {response}")
                self._mark_job_failed(job_id, f"Unexpected GPU response: {response.get('status')}")
                
        except Exception as e:
            logger.error(f"Error processing Qwen job {job_id}: {e}", exc_info=True)
            self._mark_job_failed(job_id, str(e))
    
    def _mark_job_running(self, job_id: str, gpu_node_id: str):
        """Mark job as running in database"""
        try:
            with self.db.get_session() as session:
                job = session.query(VtonJob).filter(VtonJob.job_id == job_id).first()
                if job:
                    job.status = "RUNNING"
                    job.gpu_node_id = gpu_node_id
                    job.started_at = datetime.utcnow()
                    session.commit()
                    logger.info(f"Job {job_id} marked as RUNNING on {gpu_node_id}")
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




