"""Watchdog thread for timeout detection"""
import logging
import threading
import time
from datetime import datetime, timedelta

from app.service.config import get_config
from app.database.connection import get_db
from app.service.kafka_service import get_kafka_service
from models.db_models import VtonJob

logger = logging.getLogger(__name__)


class Watchdog(threading.Thread):
    """Watchdog thread that scans for timeout jobs"""
    
    def __init__(self):
        threading.Thread.__init__(self, daemon=True, name="Watchdog")
        
        self.config = get_config()
        self.db = get_db()
        self.kafka_service = get_kafka_service()
        
        scheduler_config = self.config.get("scheduler", {})
        self.timeout_seconds = scheduler_config.get("job_timeout_seconds", 120)
        self.scan_interval = scheduler_config.get("watchdog_scan_interval_seconds", 30)
        self.running = False
        
        logger.info(f"Watchdog initialized with timeout={self.timeout_seconds}s, scan_interval={self.scan_interval}s")
    
    def run(self):
        """Main watchdog loop"""
        self.running = True
        logger.info("Watchdog started")
        
        while self.running:
            try:
                self._scan_timeouts()
                time.sleep(self.scan_interval)
            except Exception as e:
                logger.error(f"Error in watchdog loop: {e}", exc_info=True)
                time.sleep(self.scan_interval)
        
        logger.info("Watchdog stopped")
    
    def _scan_timeouts(self):
        """Scan for jobs that have timed out"""
        try:
            with self.db.get_session() as session:
                # Find RUNNING jobs older than timeout
                timeout_threshold = datetime.utcnow() - timedelta(seconds=self.timeout_seconds)
                
                timeout_jobs = session.query(VtonJob).filter(
                    VtonJob.status == "RUNNING",
                    VtonJob.started_at < timeout_threshold
                ).all()
                
                for job in timeout_jobs:
                    logger.warning(f"Job {job.job_id} timed out (started at {job.started_at})")
                    self._mark_timeout(job)
                    
        except Exception as e:
            logger.error(f"Error scanning for timeouts: {e}")
    
    def _mark_timeout(self, job: VtonJob):
        """Mark a job as timed out"""
        try:
            with self.db.get_session() as session:
                # Refresh job from DB
                job = session.query(VtonJob).filter(VtonJob.job_id == job.job_id).first()
                if job and job.status == "RUNNING":
                    job.status = "TIMEOUT"
                    job.error = "GPU_TIMEOUT"
                    job.finished_at = datetime.utcnow()
                    session.commit()
                    
                    logger.info(f"Job {job.job_id} marked as TIMEOUT")
                    
                    # Publish timeout event
                    job_data = job.to_dict()
                    self.kafka_service.produce_completion_event(job_data)
                    
        except Exception as e:
            logger.error(f"Error marking job {job.job_id} as timeout: {e}")
    
    def stop(self):
        """Stop the watchdog"""
        self.running = False




