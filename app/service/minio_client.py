"""MinIO client for reading input images"""
import io
import logging
from typing import Optional, Dict
from minio import Minio
from minio.error import S3Error
import requests

from app.service.config import get_config

logger = logging.getLogger(__name__)


class MinIOClient:
    """Read-only MinIO client for downloading input images"""
    
    def __init__(self):
        self.config = get_config()
        minio_config = self.config.get("minio", {})
        
        endpoint = minio_config.get("endpoint", "localhost:9000")
        access_key = minio_config.get("access_key", "minioadmin")
        secret_key = minio_config.get("secret_key", "minioadmin")
        secure = minio_config.get("secure", True)
        region = minio_config.get("region", "us-east-1")
        
        self.bucket = minio_config.get("bucket", "vton-inputs-private")
        self.timeout = minio_config.get("timeout_seconds", 30)
        
        self.client = Minio(
            endpoint,
            access_key=access_key,
            secret_key=secret_key,
            secure=secure,
            region=region
        )
        
        logger.info(f"MinIO client initialized for bucket: {self.bucket}")
    
    def download_object(self, object_name: str) -> Optional[bytes]:
        """
        Download an object from MinIO
        
        Args:
            object_name: Object key/path in MinIO (may include bucket name prefix)
            
        Returns:
            Object bytes or None if error
        """
        # Strip bucket name prefix if present (e.g., "fashionx-storage/path/to/file" -> "path/to/file")
        if object_name.startswith(f"{self.bucket}/"):
            object_name = object_name[len(f"{self.bucket}/"):]
            logger.debug(f"Stripped bucket prefix, using object_name: {object_name}")
        
        try:
            response = self.client.get_object(self.bucket, object_name)
            data = response.read()
            response.close()
            response.release_conn()
            logger.debug(f"Downloaded {object_name} ({len(data)} bytes)")
            return data
        except S3Error as e:
            logger.error(f"MinIO error downloading {object_name}: {e}")
            return None
        except Exception as e:
            logger.error(f"Unexpected error downloading {object_name}: {e}")
            return None
    
    def download_images(self, storage_keys: Dict[str, str], provider: str) -> Dict[str, Optional[bytes]]:
        """
        Download all required images for a job
        
        Args:
            storage_keys: Dictionary with image keys
            provider: "flux" or "qwen"
            
        Returns:
            Dictionary mapping image type to bytes (or None if error)
        """
        images = {}
        
        if provider == "flux":
            # Flux requires: user_image, user_mask, garment_image
            images["user_image"] = self.download_object(storage_keys.get("user_image"))
            images["user_mask"] = self.download_object(storage_keys.get("user_mask"))
            images["garment_image"] = self.download_object(storage_keys.get("garment_image"))
        elif provider == "qwen":
            # Qwen requires: masked_user_image, garment_image
            images["masked_user_image"] = self.download_object(storage_keys.get("masked_user_image"))
            images["garment_image"] = self.download_object(storage_keys.get("garment_image"))
        else:
            logger.error(f"Invalid provider: {provider}. Supported: 'flux', 'qwen'")
            return {}
        
        # Check if all required images were downloaded
        failed = [k for k, v in images.items() if v is None]
        if failed:
            logger.error(f"Failed to download images: {failed}")
        
        return images
    
    def health_check(self) -> bool:
        """Check MinIO connectivity"""
        try:
            # Try to list bucket (read-only operation)
            self.client.list_objects(self.bucket, max_keys=1)
            return True
        except Exception as e:
            logger.error(f"MinIO health check failed: {e}")
            return False


# Global MinIO client instance
_minio_client: Optional[MinIOClient] = None


def get_minio_client() -> MinIOClient:
    """Get global MinIO client instance"""
    global _minio_client
    if _minio_client is None:
        _minio_client = MinIOClient()
    return _minio_client


