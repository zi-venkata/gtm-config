from sqlalchemy.orm import Session
from .work import Work


class StorageService:
    """Main storage service that provides access to all repositories"""

    def __init__(self, db: Session):
        self.uow = Work(db)

    @property
    def onboarding_requests(self):
        return self.uow.onboarding_requests

    @property
    def onboarding_responses(self):
        return self.uow.onboarding_responses

    @property
    def configurations(self):
        return self.uow.configurations

    @property
    def crawl_results(self):
        return self.uow.crawl_results

    @property
    def extraction_results(self):
        return self.uow.extraction_results

    def commit(self):
        """Commit all pending changes"""
        self.uow.commit()

    def rollback(self):
        """Rollback all pending changes"""
        self.uow.rollback()