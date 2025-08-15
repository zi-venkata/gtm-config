from sqlalchemy.orm import Session
from contextlib import contextmanager
from .repositories import (
    OnboardingRequestRepository, OnboardingResponseRepository,
    ConfigurationRepository, CrawlResultRepository, ExtractionResultRepository
)


class Work:
    """Unit of Work pattern implementation"""

    def __init__(self, db: Session):
        self.db = db
        self._onboarding_requests = None
        self._onboarding_responses = None
        self._configurations = None
        self._crawl_results = None
        self._extraction_results = None

    @property
    def onboarding_requests(self) -> OnboardingRequestRepository:
        if self._onboarding_requests is None:
            self._onboarding_requests = OnboardingRequestRepository(self.db)
        return self._onboarding_requests

    @property
    def onboarding_responses(self) -> OnboardingResponseRepository:
        if self._onboarding_responses is None:
            self._onboarding_responses = OnboardingResponseRepository(self.db)
        return self._onboarding_responses

    @property
    def configurations(self) -> ConfigurationRepository:
        if self._configurations is None:
            self._configurations = ConfigurationRepository(self.db)
        return self._configurations

    @property
    def crawl_results(self) -> CrawlResultRepository:
        if self._crawl_results is None:
            self._crawl_results = CrawlResultRepository(self.db)
        return self._crawl_results

    @property
    def extraction_results(self) -> ExtractionResultRepository:
        if self._extraction_results is None:
            self._extraction_results = ExtractionResultRepository(self.db)
        return self._extraction_results

    def commit(self):
        """Commit transaction"""
        self.db.commit()

    def rollback(self):
        """Rollback transaction"""
        self.db.rollback()