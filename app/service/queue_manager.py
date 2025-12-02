"""Queue manager for Flux and Qwen job queues"""
import queue
import threading
from typing import Optional, Dict, Any
import logging

logger = logging.getLogger(__name__)


class QueueManager:
    """Manages thread-safe queues for Flux and Qwen jobs"""
    
    def __init__(self, max_size: int = 10000):
        self.max_size = max_size
        self.flux_queue: queue.Queue = queue.Queue(maxsize=max_size)
        self.qwen_queue: queue.Queue = queue.Queue(maxsize=max_size)
        self._lock = threading.Lock()
        self._metrics = {
            "flux_queue_size": 0,
            "qwen_queue_size": 0,
            "flux_enqueued_total": 0,
            "qwen_enqueued_total": 0,
            "flux_dequeued_total": 0,
            "qwen_dequeued_total": 0
        }
    
    def enqueue(self, provider: str, job_data: Dict[str, Any]) -> bool:
        """
        Enqueue a job to the appropriate queue
        
        Args:
            provider: "flux" or "qwen"
            job_data: Job data dictionary
            
        Returns:
            True if enqueued successfully, False if queue is full
        """
        try:
            if provider == "flux":
                self.flux_queue.put_nowait(job_data)
                with self._lock:
                    self._metrics["flux_queue_size"] = self.flux_queue.qsize()
                    self._metrics["flux_enqueued_total"] += 1
                logger.info(f"Job {job_data.get('job_id')} enqueued to Flux queue")
                return True
            elif provider == "qwen":
                self.qwen_queue.put_nowait(job_data)
                with self._lock:
                    self._metrics["qwen_queue_size"] = self.qwen_queue.qsize()
                    self._metrics["qwen_enqueued_total"] += 1
                logger.info(f"Job {job_data.get('job_id')} enqueued to Qwen queue")
                return True
            else:
                logger.error(f"Invalid provider: {provider}")
                return False
        except queue.Full:
            logger.warning(f"Queue full for provider {provider}, job {job_data.get('job_id')} rejected")
            return False
    
    def dequeue(self, provider: str, timeout: float = 0.1) -> Optional[Dict[str, Any]]:
        """
        Dequeue a job from the appropriate queue
        
        Args:
            provider: "flux" or "qwen"
            timeout: Timeout in seconds (0 = non-blocking)
            
        Returns:
            Job data dictionary or None if queue is empty
        """
        try:
            if provider == "flux":
                job_data = self.flux_queue.get(timeout=timeout)
                with self._lock:
                    self._metrics["flux_queue_size"] = self.flux_queue.qsize()
                    self._metrics["flux_dequeued_total"] += 1
                return job_data
            elif provider == "qwen":
                job_data = self.qwen_queue.get(timeout=timeout)
                with self._lock:
                    self._metrics["qwen_queue_size"] = self.qwen_queue.qsize()
                    self._metrics["qwen_dequeued_total"] += 1
                return job_data
            else:
                logger.error(f"Invalid provider: {provider}")
                return None
        except queue.Empty:
            return None
    
    def get_queue_size(self, provider: str) -> int:
        """Get current queue size"""
        if provider == "flux":
            return self.flux_queue.qsize()
        elif provider == "qwen":
            return self.qwen_queue.qsize()
        return 0
    
    def get_metrics(self) -> Dict[str, int]:
        """Get queue metrics"""
        with self._lock:
            # Update current sizes
            self._metrics["flux_queue_size"] = self.flux_queue.qsize()
            self._metrics["qwen_queue_size"] = self.qwen_queue.qsize()
            return self._metrics.copy()


# Global queue manager instance
_queue_manager: Optional[QueueManager] = None


def get_queue_manager() -> QueueManager:
    """Get global queue manager instance"""
    global _queue_manager
    if _queue_manager is None:
        from app.service.config import get_config
        config = get_config()
        max_size = config.get("queues.max_size", 10000)
        _queue_manager = QueueManager(max_size=max_size)
    return _queue_manager




