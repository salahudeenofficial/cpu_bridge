"""Load Balancer client for forwarding job requests with primary/secondary support"""
import logging
import requests
import time
from typing import Optional, Dict, Any, Tuple
from io import BytesIO

from app.service.config import get_config
from app.service.auth import get_auth_service

logger = logging.getLogger(__name__)


class LBClient:
    """Client for forwarding requests to external Load Balancer with primary/secondary support"""
    
    def __init__(self, provider: str):
        """
        Initialize LB client for a specific provider
        
        Args:
            provider: "flux" or "qwen"
        """
        self.provider = provider
        self.config = get_config()
        self.auth_service = get_auth_service()
        
        # Get provider-specific configuration
        providers_config = self.config.get("providers", {})
        provider_config = providers_config.get(provider, {})
        
        lb_config = provider_config.get("load_balancer", {})
        self.primary_url = lb_config.get("primary", "http://localhost:8080")
        self.secondary_url = lb_config.get("secondary", "http://localhost:8081")
        
        # Common LB settings
        common_lb_config = self.config.get("load_balancer", {})
        self.timeout = common_lb_config.get("timeout_seconds", 30)
        self.retry_attempts = common_lb_config.get("retry_attempts", 3)
        self.retry_delay = provider_config.get("retry_delay_seconds", 5)
        
        # Track which LB to use (start with primary)
        self.use_primary = True
    
    def forward_job(self, job_data: Dict[str, Any], images: Dict[str, bytes]) -> Tuple[Optional[Dict[str, Any]], int]:
        """
        Forward a job request to the Load Balancer (primary or secondary)
        
        Args:
            job_data: Job data (job_id, user_id, session_id, provider, config)
            images: Dictionary mapping image type to bytes
            
        Returns:
            Tuple of (response dictionary, status_code)
            - (response_dict, 202): Job accepted, remove from queue
            - (response_dict, 429): LB busy, keep in queue
            - (None, status_code): Error occurred
        """
        # Try primary first, then secondary if primary fails
        for attempt in range(2):  # Try primary, then secondary
            lb_url = self.primary_url if (attempt == 0 or self.use_primary) else self.secondary_url
            lb_name = "primary" if (attempt == 0 or self.use_primary) else "secondary"
            
            try:
                url = f"{lb_url}/tryon"
                headers = {
                    "X-Internal-Auth": self.auth_service.get_gpu_auth_header()
                }
                
                # Prepare multipart form data
                files = {}
                data = {
                    "job_id": job_data.get("job_id"),
                    "user_id": job_data.get("user_id"),
                    "session_id": job_data.get("session_id"),
                    "provider": job_data.get("provider"),
                    "config": str(job_data.get("config", {}))  # JSON string
                }
                
                # Add images based on provider
                if self.provider == "flux":
                    files["user_image"] = ("user_image.png", BytesIO(images.get("user_image")), "image/png")
                    files["user_mask"] = ("user_mask.png", BytesIO(images.get("user_mask")), "image/png")
                    files["garment_image"] = ("garment_image.png", BytesIO(images.get("garment_image")), "image/png")
                elif self.provider == "qwen":
                    files["masked_user_image"] = ("masked_user_image.png", BytesIO(images.get("masked_user_image")), "image/png")
                    files["garment_image"] = ("garment_image.png", BytesIO(images.get("garment_image")), "image/png")
                else:
                    logger.error(f"Invalid provider: {self.provider}")
                    return (None, 400)
                
                # Retry logic for network errors
                last_exception = None
                for retry in range(self.retry_attempts):
                    try:
                        response = requests.post(url, headers=headers, data=data, files=files, timeout=self.timeout)
                        
                        # Handle response codes
                        if response.status_code == 202:
                            # Job accepted - remove from queue
                            result = response.json() if response.content else {}
                            logger.info(f"Job {job_data.get('job_id')} accepted by {self.provider} LB ({lb_name})")
                            return (result, 202)
                        elif response.status_code == 429:
                            # LB busy - keep in queue
                            result = response.json() if response.content else {}
                            logger.warning(f"Job {job_data.get('job_id')} rejected by {self.provider} LB ({lb_name}) - busy")
                            return (result, 429)
                        elif response.status_code == 401:
                            logger.error(f"Unauthorized access to {self.provider} LB ({lb_name}) - check auth secret")
                            return (None, 401)
                        else:
                            logger.error(f"Unexpected response from {self.provider} LB ({lb_name}): {response.status_code}")
                            if retry < self.retry_attempts - 1:
                                continue
                            response.raise_for_status()
                            return (None, response.status_code)
                            
                    except requests.exceptions.RequestException as e:
                        last_exception = e
                        if retry < self.retry_attempts - 1:
                            logger.warning(f"Attempt {retry + 1} failed for {self.provider} LB ({lb_name}), retrying...")
                            continue
                        else:
                            logger.error(f"Error forwarding job to {self.provider} LB ({lb_name}) after {self.retry_attempts} attempts: {e}")
                
                # If we get here, all retries failed for this LB
                if attempt == 0:
                    # Try secondary LB
                    logger.warning(f"Primary LB failed, trying secondary for {self.provider}")
                    self.use_primary = False
                    continue
                else:
                    # Both LBs failed
                    return (None, 500)
                    
            except Exception as e:
                logger.error(f"Unexpected error forwarding job to {self.provider} LB: {e}")
                if attempt == 0:
                    # Try secondary
                    continue
                return (None, 500)
        
        return (None, 500)
    
    def health_check(self, lb_type: str = "primary") -> bool:
        """
        Check if Load Balancer is reachable
        
        Args:
            lb_type: "primary" or "secondary"
        """
        try:
            lb_url = self.primary_url if lb_type == "primary" else self.secondary_url
            # Try to reach LB (assuming it has a health endpoint or we can check connectivity)
            response = requests.get(f"{lb_url}/health", timeout=5)
            return response.status_code == 200
        except:
            # If no health endpoint, just check if base URL is configured
            lb_url = self.primary_url if lb_type == "primary" else self.secondary_url
            return bool(lb_url and lb_url != "http://localhost:8080")


# Global LB client instances
_lb_clients: Dict[str, LBClient] = {}


def get_lb_client(provider: str) -> LBClient:
    """Get LB client instance for a specific provider"""
    global _lb_clients
    if provider not in _lb_clients:
        _lb_clients[provider] = LBClient(provider)
    return _lb_clients[provider]
