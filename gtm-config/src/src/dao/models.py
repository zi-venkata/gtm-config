import enum
import uuid

from sqlalchemy import Column, Integer, String, JSON, DateTime, func, ForeignKey, BigInteger, Index
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship
from sqlalchemy.sql.sqltypes import Text, Enum
from utils.configuration_types import ValidatedConfigurationJSON

Base = declarative_base()


class OnboardingRequest(Base):
    __tablename__ = "onboarding_requests"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    domain = Column(String, nullable=False)
    job_id = Column(String, nullable=True)
    batch_id = Column(String, ForeignKey("batches.id"), nullable=True)
    batch_job_id = Column(String, ForeignKey("batch_jobs.id"), nullable=True)
    tenant_id = Column(BigInteger, ForeignKey("tenants.tenant_id"), nullable=False, index=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    configuration = Column(ValidatedConfigurationJSON, nullable=True)

    batch = relationship("Batch")
    batch_job = relationship("BatchJob")
    tenants = relationship("Tenants", foreign_keys=[tenant_id], back_populates="onboarding_requests")


class OnboardingResponse(Base):
    __tablename__ = "onboarding_responses"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    job_id = Column(String, nullable=False, index=True, unique=True)
    response = Column(JSON, nullable=True)
    batch_id = Column(String, ForeignKey("batches.id"), nullable=True)
    batch_job_id = Column(String, ForeignKey("batch_jobs.id"), nullable=True)
    tenant_id = Column(BigInteger, ForeignKey("tenants.tenant_id"), nullable=False, index=True)

    batch = relationship("Batch")
    batch_job = relationship("BatchJob")
    tenants = relationship("Tenants", foreign_keys=[tenant_id], back_populates="onboarding_responses")


class BatchStatus(enum.Enum):
    CREATED = "created"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"
    PARTIAL_SUCCESS = "partial_success"
    CANCELLED = "cancelled"


class Batch(Base):
    __tablename__ = "batches"

    id = Column(String, primary_key=True)
    total_jobs = Column(Integer, nullable=False, default=0)
    successful_jobs = Column(Integer, nullable=False, default=0)
    failed_jobs = Column(Integer, nullable=False, default=0)
    in_progress_jobs = Column(Integer, nullable=False, default=0)
    cancelled_jobs = Column(Integer, nullable=False, default=0)
    status = Column(Enum(BatchStatus), nullable=False, default=BatchStatus.CREATED)
    tenant_id = Column(BigInteger, ForeignKey("tenants.tenant_id"), nullable=False, index=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    completed_at = Column(DateTime(timezone=True), nullable=True)

    batch_jobs = relationship("BatchJob", back_populates="batch", cascade="all, delete-orphan")
    tenants = relationship("Tenants", foreign_keys=[tenant_id], back_populates="batches")


class BatchJob(Base):
    __tablename__ = "batch_jobs"

    id = Column(String, primary_key=True)
    batch_id = Column(String, ForeignKey("batches.id"), nullable=False)
    domain = Column(String, nullable=False)
    status = Column(String, nullable=False, default="queued")
    configuration = Column(ValidatedConfigurationJSON, nullable=True)
    error_message = Column(Text, nullable=True)
    retry_count = Column(Integer, nullable=False, default=0)
    tenant_id = Column(BigInteger, ForeignKey("tenants.tenant_id"), nullable=False, index=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    started_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    batch = relationship("Batch", back_populates="batch_jobs")
    tenants = relationship("Tenants", foreign_keys=[tenant_id], back_populates="batch_jobs")


class Configuration(Base):
    __tablename__ = "system_configuration"

    id = Column(Integer, primary_key=True, autoincrement=True)
    configuration = Column(ValidatedConfigurationJSON, nullable=False)
    version = Column(String(64), index=True)
    tenant_id = Column(BigInteger, ForeignKey("tenants.tenant_id"), nullable=True, index=True)

    tenants = relationship("Tenants", foreign_keys=[tenant_id], back_populates="configurations")


class CrawlResult(Base):
    __tablename__ = "crawl_results"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    job_id = Column(String, nullable=False, index=True)
    domain = Column(String, nullable=False)
    status_code = Column(Integer)
    result = Column(JSON, nullable=True)
    tenant_id = Column(BigInteger, ForeignKey("tenants.tenant_id"), nullable=False, index=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, onupdate=func.now())

    tenants = relationship("Tenants", foreign_keys=[tenant_id], back_populates="crawl_results")


class ExtractionResult(Base):
    __tablename__ = "extraction_results"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    job_id = Column(String, nullable=False, index=True)
    domain = Column(String, nullable=False)
    result = Column(JSON, nullable=True)
    tenant_id = Column(BigInteger, ForeignKey("tenants.tenant_id"), nullable=False, index=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, onupdate=func.now())

    tenants = relationship("Tenants", foreign_keys=[tenant_id], back_populates="extraction_results")


class LLMTemplate(Base):
    __tablename__ = "llm_template"

    id = Column(Integer, primary_key=True)
    template = Column(String, nullable=False)
    version = Column(Integer, primary_key=True)


class Tenants(Base):
    __tablename__ = "tenants"

    tenant_id = Column(BigInteger, primary_key=True, nullable=False, unique=True)


    extraction_results = relationship("ExtractionResult", foreign_keys="ExtractionResult.tenant_id",
                                      back_populates="tenants")
    crawl_results = relationship("CrawlResult", foreign_keys="CrawlResult.tenant_id",
                                 back_populates="tenants")
    configurations = relationship("Configuration", foreign_keys="Configuration.tenant_id",
                                  back_populates="tenants")
    batch_jobs = relationship("BatchJob", foreign_keys="BatchJob.tenant_id", back_populates="tenants")
    onboarding_requests = relationship("OnboardingRequest", foreign_keys="OnboardingRequest.tenant_id",
                                       back_populates="tenants")
    onboarding_responses = relationship("OnboardingResponse", foreign_keys="OnboardingResponse.tenant_id",
                                        back_populates="tenants")
    batches = relationship("Batch", foreign_keys="Batch.tenant_id", back_populates="tenants")
    messaging_positioning = relationship("MessagingPositioning", foreign_keys="MessagingPositioning.tenant_id", back_populates="tenants")


class MessagingPositioning(Base):
    __tablename__ = "messaging_positioning"

    record_id = Column(Integer, primary_key=True, autoincrement=True)
    tenant_id = Column(BigInteger, ForeignKey("tenants.tenant_id"), nullable=False, index=True)
    product_id = Column(String, index=True, nullable=False)
    positioning = Column(String, index=False, nullable=True)
    context = Column(JSON, nullable=True)
    updated_by = Column(String, index=True, nullable=False, server_default="system")
    version = Column(Integer, index=False, autoincrement=True)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    # Unique constraint on (tenant_id, product_id) combination
    # This allows multiple products per tenant, and one record with NULL product_id per tenant
    __table_args__ = (
        Index('idx_tenant_product_unique', 'tenant_id', 'product_id', unique=True),
    )

    tenants = relationship("Tenants", foreign_keys=[tenant_id], back_populates="messaging_positioning")
