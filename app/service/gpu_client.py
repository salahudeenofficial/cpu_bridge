"""GPU client for status checks and job dispatch"""
import logging
import requests
from typing import Optional, Dict, Any, List
from io import BytesIO

from app.service.config import get_config
from app.service.auth import get_auth_service

logger = logging.getLogger(__name__)


class GPUClient:
    """Client for interacting with GPU servers"""
    
    def __init__(self):
        self.config = get_config()
        self.auth_service = get_auth_service()
        self.timeout = self.config.get("http.timeout_seconds", 30)
        self.gpu_nodes = self.config.get("gpu_nodes", [])
    
    def get_gpu_nodes(self, provider: str) -> List[Dict[str, Any]]:
        """Get list of GPU nodes for a provider"""
        return [node for node in self.gpu_nodes if node.get("provider") == provider]
    
    def check_status(self, node: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        Check GPU node status
        
        Args:
            node: GPU node configuration dictionary
            
        Returns:
            Status dictionary with 'busy', 'current_job_id', 'queue_length' or None if error
        """
        base_url = node.get("base_url")
        node_id = node.get("node_id")
        
        if not base_url:
            logger.error(f"Missing base_url for node {node_id}")
            return None
        
        try:
            url = f"{base_url}/gpu/status"
            headers = {
                "X-Internal-Auth": self.auth_service.get_gpu_auth_header()
            }
            
            response = requests.get(url, headers=headers, timeout=self.timeout)
            response.raise_for_status()
            
            status = response.json()
            logger.debug(f"GPU {node_id} status: {status}")
            return status
        except requests.exceptions.RequestException as e:
            logger.error(f"Error checking status for {node_id}: {e}")
            return None
    
    def dispatch_job(self, node: Dict[str, Any], job_data: Dict[str, Any], images: Dict[str, bytes]) -> Optional[Dict[str, Any]]:
        """
        Dispatch a job to a GPU node
        
        Args:
            node: GPU node configuration dictionary
            job_data: Job data (job_id, user_id, session_id, provider, config)
            images: Dictionary mapping image type to bytes
            
        Returns:
            Response dictionary with status and node_id, or None if error
        """
        base_url = node.get("base_url")
        node_id = node.get("node_id")
        provider = job_data.get("provider")
        
        if not base_url:
            logger.error(f"Missing base_url for node {node_id}")
            return None
        
        try:
            url = f"{base_url}/tryon"
            headers = {
                "X-Internal-Auth": self.auth_service.get_gpu_auth_header()
            }
            
            # Prepare multipart form data
            files = {}
            data = {
                "job_id": job_data.get("job_id"),
                "user_id": job_data.get("user_id"),
                "session_id": job_data.get("session_id"),
                "provider": provider,
                "config": str(job_data.get("config", {}))  # JSON string
            }
            
            # Add images based on provider
            if provider == "flux":
                files["user_image"] = ("user_image.png", BytesIO(images.get("user_image")), "image/png")
                files["user_mask"] = ("user_mask.png", BytesIO(images.get("user_mask")), "image/png")
                files["garment_image"] = ("garment_image.png", BytesIO(images.get("garment_image")), "image/png")
            # Only Flux provider is supported
            else:
                logger.error(f"Invalid provider: {provider}")
                return None
            
            response = requests.post(url, headers=headers, data=data, files=files, timeout=self.timeout)
            
            # Handle different response codes
            if response.status_code == 202:
                result = response.json()
                result["node_id"] = node_id
                logger.info(f"Job {job_data.get('job_id')} accepted by {node_id}")
                return result
            elif response.status_code == 429:
                result = response.json()
                result["node_id"] = node_id
                logger.warning(f"Job {job_data.get('job_id')} rejected by {node_id} (busy)")
                return result
            elif response.status_code == 401:
                logger.error(f"Unauthorized access to {node_id} - check auth secret")
                return None
            else:
                logger.error(f"Unexpected response from {node_id}: {response.status_code}")
                response.raise_for_status()
                return None
                
        except requests.exceptions.RequestException as e:
            logger.error(f"Error dispatching job to {node_id}: {e}")
            return None
    
    def health_check(self, node: Dict[str, Any]) -> bool:
        """Check if GPU node is reachable"""
        status = self.check_status(node)
        return status is not None


# Global GPU client instance
_gpu_client: Optional[GPUClient] = None


def get_gpu_client() -> GPUClient:
    """Get global GPU client instance"""
    global _gpu_client
    if _gpu_client is None:
        _gpu_client = GPUClient()
    return _gpu_client


