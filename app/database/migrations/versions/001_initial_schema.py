"""Initial schema

Revision ID: 001
Revises: 
Create Date: 2025-01-01 00:00:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = '001'
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'vton_jobs',
        sa.Column('job_id', postgresql.UUID(as_uuid=False), nullable=False),
        sa.Column('user_id', sa.String(length=255), nullable=False),
        sa.Column('session_id', sa.String(length=255), nullable=False),
        sa.Column('provider', sa.String(length=10), nullable=False),
        sa.Column('storage_keys', postgresql.JSON(astext_type=sa.Text()), nullable=False),
        sa.Column('config', postgresql.JSON(astext_type=sa.Text()), nullable=False),
        sa.Column('status', sa.String(length=20), nullable=False),
        sa.Column('gpu_node_id', sa.String(length=255), nullable=True),
        sa.Column('output_image_url', sa.Text(), nullable=True),
        sa.Column('error', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('started_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('finished_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.PrimaryKeyConstraint('job_id'),
        sa.CheckConstraint("provider IN ('flux', 'qwen')", name='check_provider'),
        sa.CheckConstraint("status IN ('QUEUED', 'RUNNING', 'SUCCESS', 'FAILED', 'TIMEOUT')", name='check_status')
    )
    
    op.create_index('idx_vton_jobs_status_created', 'vton_jobs', ['status', 'created_at'])
    op.create_index('idx_vton_jobs_user_id', 'vton_jobs', ['user_id'])
    op.create_index('idx_vton_jobs_provider_status', 'vton_jobs', ['provider', 'status'])


def downgrade() -> None:
    op.drop_index('idx_vton_jobs_provider_status', table_name='vton_jobs')
    op.drop_index('idx_vton_jobs_user_id', table_name='vton_jobs')
    op.drop_index('idx_vton_jobs_status_created', table_name='vton_jobs')
    op.drop_table('vton_jobs')




