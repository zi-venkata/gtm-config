import uuid
from typing import Dict, Any, Optional, List

from sqlalchemy.orm import Session
from dao import models

from src.dao.schemas import ValidatedConfiguration


class BatchStorage:
    """Storage service for batch operations"""

    def __init__(self, db: Session):
        self.db = db

    def create_batch(self, domains: List[str], tenant_id: int) -> models.Batch:
        """Create a new batch"""
        batch_id = str(uuid.uuid4())

        batch = models.Batch(
            id=batch_id,
            total_jobs=len(domains),
            tenant_id=tenant_id
        )

        self.db.add(batch)
        self.db.flush()  # Get the ID without committing

        return batch

    def create_batch_job(self, batch_id: str, domain: str, tenant_id: int, configuration: Optional[ValidatedConfiguration] = None) -> models.BatchJob:
        """Create a batch job"""
        job_id = str(uuid.uuid4())

        batch_job = models.BatchJob(
            id=job_id,
            batch_id=batch_id,
            domain=domain,
            tenant_id=tenant_id,
            configuration=configuration
        )

        self.db.add(batch_job)
        self.db.flush()

        return batch_job

    def update_batch_job_status(self, job_id: str, status: str, error_message: Optional[str] = None):
        """Update batch job status"""
        from sqlalchemy import func

        batch_job = self.db.query(models.BatchJob).filter(models.BatchJob.id == job_id).first()
        if batch_job:
            batch_job.status = status
            batch_job.updated_at = func.now()

            if error_message:
                batch_job.error_message = error_message

            if status == "in_progress" and not batch_job.started_at:
                batch_job.started_at = func.now()
            elif status in ["completed", "failed", "cancelled"]:
                batch_job.completed_at = func.now()

            # Update batch statistics
            self._update_batch_statistics(batch_job.batch_id)

    def _update_batch_statistics(self, batch_id: str):
        """Update batch-level statistics based on job statuses"""
        from sqlalchemy import func

        batch = self.db.query(models.Batch).filter(models.Batch.id == batch_id).first()
        if not batch:
            return

        # Count jobs by status
        job_counts = self.db.query(
            models.BatchJob.status,
            func.count(models.BatchJob.id).label('count')
        ).filter(
            models.BatchJob.batch_id == batch_id
        ).group_by(models.BatchJob.status).all()

        # Reset counters
        batch.successful_jobs = 0
        batch.failed_jobs = 0
        batch.in_progress_jobs = 0
        batch.cancelled_jobs = 0

        # Update counters
        for status, count in job_counts:
            if status in ["completed", "success"]:
                batch.successful_jobs += count
            elif status in ["failed", "error"]:
                batch.failed_jobs += count
            elif status in ["queued", "in_progress", "crawling", "extracting"]:
                batch.in_progress_jobs += count
            elif status == "cancelled":
                batch.cancelled_jobs += count

        # Update batch status
        if batch.failed_jobs == batch.total_jobs:
            batch.status = models.BatchStatus.FAILED
        elif batch.successful_jobs == batch.total_jobs:
            batch.status = models.BatchStatus.COMPLETED
            batch.completed_at = func.now()
        elif batch.successful_jobs + batch.failed_jobs + batch.cancelled_jobs == batch.total_jobs:
            batch.status = models.BatchStatus.PARTIAL_SUCCESS
            batch.completed_at = func.now()
        elif batch.cancelled_jobs == batch.total_jobs:
            batch.status = models.BatchStatus.CANCELLED
            batch.completed_at = func.now()
        elif batch.in_progress_jobs > 0:
            batch.status = models.BatchStatus.IN_PROGRESS

        batch.updated_at = func.now()

    def get_batch(self, batch_id: str) -> Optional[models.Batch]:
        """Get batch by ID"""
        return self.db.query(models.Batch).filter(models.Batch.id == batch_id).first()

    def get_batch_with_jobs(self, batch_id: str) -> Optional[models.Batch]:
        """Get batch with all its jobs"""
        from sqlalchemy.orm import joinedload
        return self.db.query(models.Batch).options(
            joinedload(models.Batch.batch_jobs)
        ).filter(models.Batch.id == batch_id).first()

    def list_batches(self, limit: int = 50, offset: int = 0) -> List[models.Batch]:
        """List batches with pagination"""
        return self.db.query(models.Batch).order_by(
            models.Batch.created_at.desc()
        ).offset(offset).limit(limit).all()

    def get_batch_job(self, job_id: str) -> Optional[models.BatchJob]:
        """Get batch job by ID"""
        return self.db.query(models.BatchJob).filter(models.BatchJob.id == job_id).first()

    def increment_job_retry(self, job_id: str):
        """Increment retry count for a batch job"""
        batch_job = self.db.query(models.BatchJob).filter(models.BatchJob.id == job_id).first()
        if batch_job:
            batch_job.retry_count += 1