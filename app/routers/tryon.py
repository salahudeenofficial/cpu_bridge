"""Try-on job router"""
import logging
import uuid
import json
from datetime import datetime
from fastapi import APIRouter, HTTPException, Header, Depends
from typing import Optional

from app.service.auth import get_auth_service
from app.service.queue_manager import get_queue_manager
from app.service.config import get_config
from app.database.connection import get_db
from models.dto import CreateJobRequest, CreateJobResponse, JobResponse, JobStatus, Provider
from models.db_models import VtonJob

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/bridge/tryon", tags=["tryon"])


def verify_auth(x_internal_auth: Optional[str] = Header(None, alias="X-Internal-Auth")):
    """Dependency to verify internal auth"""
    auth_service = get_auth_service()
    if not auth_service.validate_gateway_auth(x_internal_auth):
        raise HTTPException(status_code=401, detail="Unauthorized")
    return True


@router.post("", response_model=CreateJobResponse, status_code=201)
async def create_job(
    request: CreateJobRequest,
    _: bool = Depends(verify_auth)
):
    """Create a new VTON job and enqueue it"""
    try:
        # Check if provider is enabled
        config = get_config()
        providers_config = config.get("providers", {})
        provider_config = providers_config.get(request.provider.value, {})
        
        if not provider_config.get("enabled", False):
            raise HTTPException(
                status_code=400,
                detail=f"Provider '{request.provider.value}' is disabled"
            )
        
        # Generate job ID
        job_id = str(uuid.uuid4())
        
        # Get database connection
        db = get_db()
        
        # Validate storage keys based on provider
        storage_keys_dict = request.storage_keys.dict()
        provider = request.provider.value
        
        if provider == "flux":
            if not storage_keys_dict.get("user_image") or not storage_keys_dict.get("user_mask"):
                raise HTTPException(
                    status_code=400,
                    detail="Flux provider requires user_image and user_mask"
                )
        elif provider == "qwen":
            if not storage_keys_dict.get("masked_user_image"):
                raise HTTPException(
                    status_code=400,
                    detail="Qwen provider requires masked_user_image"
                )
        else:
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported provider: {provider}"
            )
        
        # Create job record
        job = VtonJob(
            job_id=job_id,
            user_id=request.user_id,
            session_id=request.session_id,
            provider=provider,
            storage_keys=storage_keys_dict,
            config=request.config,
            status=JobStatus.QUEUED.value,
            created_at=datetime.utcnow()
        )
        
        with db.get_session() as session:
            session.add(job)
            session.commit()
        
        logger.info(
            "Job created",
            extra={
                "event": "job_created",
                "job_id": job_id,
                "user_id": request.user_id,
                "provider": provider,
                "status": JobStatus.QUEUED.value
            }
        )
        
        # Enqueue job to appropriate queue
        queue_manager = get_queue_manager()
        job_data = {
            "job_id": job_id,
            "user_id": request.user_id,
            "session_id": request.session_id,
            "provider": provider,
            "storage_keys": storage_keys_dict,
            "config": request.config
        }
        
        if not queue_manager.enqueue(provider, job_data):
            # Queue full - this shouldn't happen often, but handle it
            logger.warning(
                f"Queue full for provider {provider}, job {job_id}",
                extra={"event": "queue_full", "job_id": job_id, "provider": provider}
            )
            # Job is still in DB as QUEUED, will be picked up later
        
        return CreateJobResponse(job_id=job_id, status=JobStatus.QUEUED)
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error creating job: {e}", exc_info=True, extra={"event": "job_creation_error"})
        raise HTTPException(status_code=503, detail="Internal server error")


@router.get("/{job_id}", response_model=JobResponse)
async def get_job_status(
    job_id: str,
    _: bool = Depends(verify_auth)
):
    """Get job status"""
    try:
        db = get_db()
        
        with db.get_session() as session:
            job = session.query(VtonJob).filter(VtonJob.job_id == job_id).first()
            
            if not job:
                raise HTTPException(status_code=404, detail="Job not found")
            
            return JobResponse(
                job_id=job.job_id,
                user_id=job.user_id,
                session_id=job.session_id,
                provider=job.provider,
                status=job.status,
                output_image_url=job.output_image_url,
                error=job.error,
                gpu_node_id=job.gpu_node_id,
                created_at=job.created_at,
                started_at=job.started_at,
                finished_at=job.finished_at
            )
            
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting job status: {e}", exc_info=True)
        raise HTTPException(status_code=503, detail="Internal server error")

