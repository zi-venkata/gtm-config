from typing import List, Optional
from sqlalchemy.orm import Session
from sqlalchemy import and_
from dao.models import (
    OnboardingRequest, OnboardingResponse, Configuration,
    CrawlResult, ExtractionResult, Batch, BatchJob
)
from dao.schemas import (
    OnboardingRequestCreate, OnboardingRequestUpdate,
    OnboardingResponseCreate, OnboardingResponseUpdate,
    ConfigurationCreate, ConfigurationUpdate,
    CrawlResultCreate, CrawlResultUpdate,
    ExtractionResultCreate, ExtractionResultUpdate
)
from .base import SQLAlchemyRepository


class OnboardingRequestRepository(
    SQLAlchemyRepository[OnboardingRequest, OnboardingRequestCreate, OnboardingRequestUpdate]):
    """Repository for OnboardingRequest operations"""

    def __init__(self, db: Session):
        super().__init__(OnboardingRequest, db)

    def get_by_domain(self, domain: str) -> List[OnboardingRequest]:
        """Get all onboarding requests for a specific domain"""
        return self.db.query(self.model).filter(self.model.domain == domain).all()

    def get_by_job_id(self, job_id: str) -> Optional[OnboardingRequest]:
        """Get onboarding request by job_id"""
        return self.db.query(self.model).filter(self.model.job_id == job_id).first()

    def update_job_id(self, id: str, job_id: str) -> Optional[OnboardingRequest]:
        """Update job_id for an onboarding request"""
        db_obj = self.get(id)
        if db_obj:
            db_obj.job_id = job_id
            self.db.commit()
            self.db.refresh(db_obj)
        return db_obj


class OnboardingResponseRepository(
    SQLAlchemyRepository[OnboardingResponse, OnboardingResponseCreate, OnboardingResponseUpdate]):
    """Repository for OnboardingResponse operations"""

    def __init__(self, db: Session):
        super().__init__(OnboardingResponse, db)

    def get_by_job_id(self, job_id: str) -> Optional[OnboardingResponse]:
        """Get response by job_id"""
        return self.db.query(self.model).filter(self.model.job_id == job_id).first()


class ConfigurationRepository(SQLAlchemyRepository[Configuration, ConfigurationCreate, ConfigurationUpdate]):
    """Repository for Configuration operations"""

    def __init__(self, db: Session):
        super().__init__(Configuration, db)

    def get_by_version(self, version: str) -> Optional[Configuration]:
        """Get configuration by version"""
        return self.db.query(self.model).filter(self.model.version == version).first()

    def get_latest(self) -> Optional[Configuration]:
        """Get the latest configuration"""
        return self.db.query(self.model).order_by(self.model.id.desc()).first()


class CrawlResultRepository(SQLAlchemyRepository[CrawlResult, CrawlResultCreate, CrawlResultUpdate]):
    """Repository for CrawlResult operations"""

    def __init__(self, db: Session):
        super().__init__(CrawlResult, db)

    def get_by_job_id(self, job_id: str) -> Optional[CrawlResult]:
        """Get crawl result for a job"""
        return self.db.query(self.model).filter(self.model.job_id == job_id).first()

    def get_by_domain(self, domain: str) -> List[CrawlResult]:
        """Get all crawl results for a domain"""
        return self.db.query(self.model).filter(self.model.domain == domain).all()

    def get_by_status_code(self, status_code: int) -> List[CrawlResult]:
        """Get crawl results by HTTP status code"""
        return self.db.query(self.model).filter(self.model.status_code == status_code).all()

    def get_successful_crawls(self) -> List[CrawlResult]:
        """Get successful crawls (status 200-299)"""
        return self.db.query(self.model).filter(
            and_(
                self.model.status_code >= 200,
                self.model.status_code < 300
            )
        ).all()


class ExtractionResultRepository(
    SQLAlchemyRepository[ExtractionResult, ExtractionResultCreate, ExtractionResultUpdate]):
    """Repository for ExtractionResult operations"""

    def __init__(self, db: Session):
        super().__init__(ExtractionResult, db)

    def get_by_job_id(self, job_id: str) -> Optional[ExtractionResult]:
        """Get extraction result for a job"""
        return self.db.query(self.model).filter(self.model.job_id == job_id).first()

    def get_by_domain(self, domain: str) -> List[ExtractionResult]:
        """Get all extraction results for a domain"""
        return self.db.query(self.model).filter(self.model.domain == domain).all()


class BatchRepository(SQLAlchemyRepository[Batch, None, None]):
    """Repository for Batch operations"""

    def __init__(self, db: Session):
        super().__init__(Batch, db)

    def get_with_jobs(self, batch_id: str) -> Optional[Batch]:
        """Get batch with all its jobs"""
        from sqlalchemy.orm import joinedload
        return self.db.query(self.model).options(
            joinedload(self.model.batch_jobs)
        ).filter(self.model.id == batch_id).first()

    def list_recent(self, limit: int = 50) -> List[Batch]:
        """List batches ordered by creation date"""
        return self.db.query(self.model).order_by(
            self.model.created_at.desc()
        ).limit(limit).all()


class BatchJobRepository(SQLAlchemyRepository[BatchJob, None, None]):
    """Repository for BatchJob operations"""

    def __init__(self, db: Session):
        super().__init__(BatchJob, db)

    def get_by_batch_id(self, batch_id: str) -> List[BatchJob]:
        """Get all jobs for a batch"""
        return self.db.query(self.model).filter(self.model.batch_id == batch_id).all()

    def get_by_status(self, status: str) -> List[BatchJob]:
        """Get jobs by status"""
        return self.db.query(self.model).filter(self.model.status == status).all()

    def update_status(self, job_id: str, status: str, error_message: Optional[str] = None) -> Optional[BatchJob]:
        """Update job status and error message"""
        from sqlalchemy import func

        db_obj = self.db.query(self.model).filter(self.model.id == job_id).first()
        if db_obj:
            db_obj.status = status
            db_obj.updated_at = func.now()

            if error_message:
                db_obj.error_message = error_message

            if status == "in_progress" and not db_obj.started_at:
                db_obj.started_at = func.now()
            elif status in ["completed", "failed", "cancelled"]:
                db_obj.completed_at = func.now()

            self.db.commit()
            self.db.refresh(db_obj)
        return db_obj