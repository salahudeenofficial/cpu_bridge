"""Pydantic DTOs for request/response validation"""
from typing import Optional, Dict, Any
from pydantic import BaseModel, Field, model_validator
from datetime import datetime
from enum import Enum


class JobStatus(str, Enum):
    """Job status enumeration"""
    QUEUED = "QUEUED"
    RUNNING = "RUNNING"
    SUCCESS = "SUCCESS"
    FAILED = "FAILED"
    TIMEOUT = "TIMEOUT"


class Provider(str, Enum):
    """Provider enumeration"""
    FLUX = "flux"
    QWEN = "qwen"


class StorageKeys(BaseModel):
    """Storage keys for input images"""
    user_image: Optional[str] = None  # Required for Flux
    user_mask: Optional[str] = None  # Required for Flux
    masked_user_image: Optional[str] = None  # Required for Qwen
    garment_image: str


class CreateJobRequest(BaseModel):
    """Request model for creating a VTON job"""
    user_id: str = Field(..., description="User ID")
    session_id: str = Field(..., description="Session ID")
    provider: Provider = Field(..., description="Provider: flux")
    storage_keys: StorageKeys = Field(..., description="MinIO storage keys for input images")
    config: Dict[str, Any] = Field(default_factory=dict, description="Model configuration (seed, steps, etc.)")
    
    class Config:
        json_schema_extra = {
            "example": {
                "user_id": "U1",
                "session_id": "S1",
                "provider": "flux",
                "storage_keys": {
                    "user_image": "vton-inputs-private/U1/S1/J123/user.png",
                    "user_mask": "vton-inputs-private/U1/S1/J123/mask.png",
                    "garment_image": "vton-inputs-private/U1/S1/J123/garment.png"
                },
                "config": {
                    "seed": 42,
                    "steps": 30,
                    "guidance_scale": 5.0
                }
            }
        }


class CreateJobResponse(BaseModel):
    """Response model for job creation"""
    job_id: str = Field(..., description="Generated job ID")
    status: JobStatus = Field(..., description="Job status")


class JobResponse(BaseModel):
    """Response model for job status"""
    job_id: str
    user_id: str
    session_id: str
    provider: Provider
    status: JobStatus
    output_image_url: Optional[str] = None
    error: Optional[str] = None
    gpu_node_id: Optional[str] = None
    created_at: datetime
    started_at: Optional[datetime] = None
    finished_at: Optional[datetime] = None
    
    class Config:
        json_schema_extra = {
            "example": {
                "job_id": "J123",
                "user_id": "U1",
                "session_id": "S1",
                "provider": "flux",
                "status": "SUCCESS",
                "output_image_url": "s3://private/vton-outputs/U1/S1/J123/result.png",
                "error": None,
                "gpu_node_id": "flux-gpu-1",
                "created_at": "2025-11-28T12:00:00Z",
                "started_at": "2025-11-28T12:00:02Z",
                "finished_at": "2025-11-28T12:00:04Z"
            }
        }


class HealthResponse(BaseModel):
    """Health check response"""
    status: str
    db_connected: bool
    kafka_connected: bool
    minio_connected: bool
    lb_reachable: bool
    timestamp: datetime = Field(default_factory=datetime.utcnow)

