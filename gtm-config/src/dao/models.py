import uuid
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy import Column, Integer, String, JSON, DateTime, func
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.sql.sqltypes import Text

Base = declarative_base()


class OnboardingRequest(Base):
    __tablename__ = "onboarding_requests"

    # Auto-generate UUID as primary key
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)

    domain = Column(String, nullable=False)
    job_id = Column(String, nullable=True)  # This gets set later
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    configuration = Column(JSON, nullable=True)

class OnboardingResponse(Base):
    __tablename__ = "response"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)  # Add this
    job_id = Column(String, primary_key=True, index = True)
    response = Column(JSON, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())  # Add this
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())  # Add this

class Configuration(Base):
    __tablename__ = "system_configuration"
    id = Column(Integer, primary_key=True, autoincrement=True)
    configuration = Column(JSON, nullable=False)
    version = Column(String(64), index=True)


# New models for crawl results
class CrawlResult(Base):
    __tablename__ = "crawl_results"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    job_id = Column(String, nullable=False, index=True)
    domain = Column(String, nullable=False)
    status_code = Column(Integer)
    result = Column(JSON, nullable=True, index=False)
    # content, raw_html, title, crawl_metadata
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, onupdate=func.now())


class ExtractionResult(Base):
    __tablename__ = "extraction_results"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    job_id = Column(String, nullable=False, index=True)
    domain = Column(String, nullable=False)
    result = Column(JSON, nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, onupdate=func.now())


