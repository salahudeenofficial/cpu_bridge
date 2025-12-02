"""SQLAlchemy database models"""
from sqlalchemy import Column, String, DateTime, Text, JSON, Index, CheckConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.sql import func
import uuid

Base = declarative_base()


class VtonJob(Base):
    """VTON job model"""
    __tablename__ = "vton_jobs"
    
    job_id = Column(UUID(as_uuid=False), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String(255), nullable=False, index=True)
    session_id = Column(String(255), nullable=False)
    provider = Column(String(10), nullable=False)
    storage_keys = Column(JSON, nullable=False)
    config = Column(JSON, nullable=False)
    status = Column(String(20), nullable=False, index=True)
    gpu_node_id = Column(String(255), nullable=True)
    output_image_url = Column(Text, nullable=True)
    error = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    started_at = Column(DateTime(timezone=True), nullable=True)
    finished_at = Column(DateTime(timezone=True), nullable=True)
    updated_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now())
    
    __table_args__ = (
        CheckConstraint("provider IN ('flux', 'qwen')", name="check_provider"),
        CheckConstraint(
            "status IN ('QUEUED', 'RUNNING', 'SUCCESS', 'FAILED', 'TIMEOUT')",
            name="check_status"
        ),
        Index("idx_vton_jobs_status_created", "status", "created_at"),
        Index("idx_vton_jobs_provider_status", "provider", "status"),
    )
    
    def to_dict(self):
        """Convert model to dictionary"""
        return {
            "job_id": self.job_id,
            "user_id": self.user_id,
            "session_id": self.session_id,
            "provider": self.provider,
            "storage_keys": self.storage_keys,
            "config": self.config,
            "status": self.status,
            "gpu_node_id": self.gpu_node_id,
            "output_image_url": self.output_image_url,
            "error": self.error,
            "created_at": self.created_at,
            "started_at": self.started_at,
            "finished_at": self.finished_at,
            "updated_at": self.updated_at
        }




