"""Authentication service for internal API auth"""
import logging
from typing import Optional

from app.service.config import get_config

logger = logging.getLogger(__name__)


class AuthService:
    """Handles internal authentication"""
    
    def __init__(self):
        self.config = get_config()
        self.gateway_to_bridge_secret = self.config.get("auth.gateway_to_bridge_secret") or "default-gateway-secret"
        self.bridge_to_gpu_secret = self.config.get("auth.bridge_to_gpu_secret") or "default-gpu-secret"
        
        if not self.gateway_to_bridge_secret or self.gateway_to_bridge_secret == "":
            raise ValueError("GATEWAY_TO_BRIDGE_SECRET not configured")
        if not self.bridge_to_gpu_secret or self.bridge_to_gpu_secret == "":
            raise ValueError("BRIDGE_TO_GPU_SECRET not configured")
    
    def validate_gateway_auth(self, auth_header: Optional[str]) -> bool:
        """
        Validate X-Internal-Auth header from Backend Gateway
        
        Args:
            auth_header: Value of X-Internal-Auth header
            
        Returns:
            True if valid, False otherwise
        """
        if not auth_header:
            logger.warning("Missing X-Internal-Auth header")
            return False
        
        if auth_header != self.gateway_to_bridge_secret:
            logger.warning("Invalid X-Internal-Auth header")
            return False
        
        return True
    
    def get_gpu_auth_header(self) -> str:
        """
        Get X-Internal-Auth header value for GPU requests
        
        Returns:
            Auth header value
        """
        return self.bridge_to_gpu_secret


# Global auth service instance
_auth_service: Optional[AuthService] = None


def get_auth_service() -> AuthService:
    """Get global auth service instance"""
    global _auth_service
    if _auth_service is None:
        _auth_service = AuthService()
    return _auth_service


