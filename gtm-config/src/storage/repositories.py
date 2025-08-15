from typing import List, Optional
from sqlalchemy.orm import Session
from sqlalchemy import and_, or_
from dao.models import (
    OnboardingRequest, OnboardingResponse, Configuration,
    CrawlResult, ExtractionResult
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

    def get_by_job_id(self, job_id: str) -> List[CrawlResult]:
        """Get all crawl results for a job"""
        return self.db.query(self.model).filter(self.model.job_id == job_id).all()

    def get_by_domain(self, domain: str) -> List[CrawlResult]:
        """Get all crawl results for a domain"""
        return self.db.query(self.model).filter(self.model.domain == domain).all()

    def get_by_status_code(self, status_code: int) -> List[CrawlResult]:
        """Get crawl results by HTTP status code"""
        return self.db.query(self.model).filter(self.model.status_code == status_code).all()

    def get_successful_crawls(self, job_id: str) -> List[CrawlResult]:
        """Get successful crawls (status 200-299) for a job"""
        return self.db.query(self.model).filter(
            and_(
                self.model.job_id == job_id,
                self.model.status_code >= 200,
                self.model.status_code < 300
            )
        ).all()

    def bulk_create(self, crawl_results: List[CrawlResultCreate]) -> List[CrawlResult]:
        """Bulk create crawl results"""
        db_objects = []
        for result in crawl_results:
            obj_data = result.model_dump()
            db_obj = self.model(**obj_data)
            db_objects.append(db_obj)

        self.db.add_all(db_objects)
        self.db.commit()
        for obj in db_objects:
            self.db.refresh(obj)
        return db_objects


class ExtractionResultRepository(
    SQLAlchemyRepository[ExtractionResult, ExtractionResultCreate, ExtractionResultUpdate]):
    """Repository for ExtractionResult operations"""

    def __init__(self, db: Session):
        super().__init__(ExtractionResult, db)

    def get_by_job_id(self, job_id: str) -> List[ExtractionResult]:
        """Get all extraction results for a job"""
        return self.db.query(self.model).filter(self.model.job_id == job_id).all()

    def get_by_domain(self, domain: str) -> List[ExtractionResult]:
        """Get all extraction results for a domain"""
        return self.db.query(self.model).filter(self.model.domain == domain).all()

    def bulk_create(self, extraction_results: List[ExtractionResultCreate]) -> List[ExtractionResult]:
        """Bulk create extraction results"""
        db_objects = []
        for result in extraction_results:
            obj_data = result.model_dump()
            db_obj = self.model(**obj_data)
            db_objects.append(db_obj)

        self.db.add_all(db_objects)
        self.db.commit()
        for obj in db_objects:
            self.db.refresh(obj)
        return db_objects