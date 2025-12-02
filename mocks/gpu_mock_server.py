"""Mock GPU server for testing"""
import os
import time
import logging
from fastapi import FastAPI, Header, HTTPException, File, Form, UploadFile
from fastapi.responses import JSONResponse
from typing import Optional, Dict
from datetime import datetime
import uuid

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="Mock GPU Server")

# Server configuration
PORT = int(os.getenv("PORT", "8001"))
PROVIDER = os.getenv("PROVIDER", "flux")
NODE_ID = os.getenv("NODE_ID", "flux-gpu-1")
AUTH_SECRET = os.getenv("AUTH_SECRET", "test-secret")

# State management
current_job: Optional[Dict] = None
job_queue: list = []
is_busy = False
processing_jobs: Dict[str, Dict] = {}


def verify_auth(x_internal_auth: Optional[str] = Header(None, alias="X-Internal-Auth")):
    """Verify authentication"""
    if x_internal_auth != AUTH_SECRET:
        raise HTTPException(status_code=401, detail="Unauthorized")
    return True


@app.get("/health")
async def health():
    """Health check endpoint"""
    return {"status": "ok", "node_id": NODE_ID, "provider": PROVIDER}


@app.get("/gpu/status")
async def get_status(x_internal_auth: Optional[str] = Header(None, alias="X-Internal-Auth")):
    """Get GPU node status"""
    # Verify auth if provided, but don't require it for status check
    if x_internal_auth and x_internal_auth != AUTH_SECRET:
        raise HTTPException(status_code=401, detail="Unauthorized")
    
    return {
        "node_id": NODE_ID,
        "busy": is_busy,
        "current_job_id": current_job.get("job_id") if current_job else None,
        "queue_length": len(job_queue)
    }


@app.post("/tryon")
async def tryon(
    job_id: str = Form(...),
    user_id: str = Form(...),
    session_id: str = Form(...),
    provider: str = Form(...),
    config: str = Form(...),
    user_image: Optional[UploadFile] = File(None),
    user_mask: Optional[UploadFile] = File(None),
    garment_image: Optional[UploadFile] = File(None),
    masked_user_image: Optional[UploadFile] = File(None),
    _: bool = Header(verify_auth)
):
    """Accept a try-on job"""
    global current_job, is_busy
    
    # Check if busy
    if is_busy:
        return JSONResponse(
            status_code=429,
            content={
                "job_id": job_id,
                "status": "REJECTED_BUSY",
                "node_id": NODE_ID
            },
            headers={"X-Node-Id": NODE_ID, "Retry-After": "1"}
        )
    
    # Validate provider
    if provider != PROVIDER:
        raise HTTPException(
            status_code=400,
            detail=f"Provider mismatch: expected {PROVIDER}, got {provider}"
        )
    
    # Validate required images
    if PROVIDER == "flux":
        if not user_image or not user_mask or not garment_image:
            raise HTTPException(status_code=400, detail="Missing required images for Flux")
    elif PROVIDER == "qwen":
        if not masked_user_image or not garment_image:
            raise HTTPException(status_code=400, detail="Missing required images for Qwen")
    
    # Accept job
    is_busy = True
    current_job = {
        "job_id": job_id,
        "user_id": user_id,
        "session_id": session_id,
        "provider": provider,
        "started_at": datetime.utcnow().isoformat()
    }
    
    # Simulate processing (in real scenario, this would be async)
    # For testing, we'll mark as busy and let external script complete it
    logger.info(f"Job {job_id} accepted on {NODE_ID}")
    
    return JSONResponse(
        status_code=202,
        content={
            "job_id": job_id,
            "status": "ACCEPTED",
            "node_id": NODE_ID
        },
        headers={"X-Node-Id": NODE_ID}
    )


@app.post("/mock/complete")
async def mock_complete_job(job_id: str, status: str = "SUCCESS", error: Optional[str] = None):
    """Mock endpoint to complete a job (for testing)"""
    global current_job, is_busy
    
    if current_job and current_job.get("job_id") == job_id:
        is_busy = False
        current_job = None
        logger.info(f"Job {job_id} completed with status {status}")
        return {"status": "ok", "job_id": job_id}
    else:
        return JSONResponse(
            status_code=404,
            content={"error": "Job not found"}
        )


@app.post("/mock/set-busy")
async def mock_set_busy(busy: bool):
    """Mock endpoint to set busy state (for testing)"""
    global is_busy
    is_busy = busy
    return {"status": "ok", "busy": is_busy}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=PORT)

