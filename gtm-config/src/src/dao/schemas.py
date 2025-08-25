import uuid
from enum import Enum

from fastapi import Body
from pydantic import BaseModel, ConfigDict, field_validator, Field, model_validator
from typing import Optional, Any, Dict, List
from datetime import datetime
from crawler.crawler_factory import CrawlerFactory
from utils.configuration_types import ValidatedConfiguration


class UUIDBaseModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    @field_validator('id', mode='before', check_fields=False)
    @classmethod
    def convert_uuid_to_str(cls, v):
        if isinstance(v, uuid.UUID):
            return str(v)
        return v


# OnboardingRequest schemas
class OnboardingRequestBase(BaseModel):
    domain: str
    job_id: Optional[str] = None
    configuration: Optional[ValidatedConfiguration] = None
    tenant_id: int


class OnboardingRequestCreate(BaseModel):

    domain: str = Field(None, description="Domain in the format www.your-domain.com", examples=["www.zoominfo.com", "www.nasdaq.com"])

    configuration: Optional[ValidatedConfiguration] = Field(None, description="<Optional> Key (string) value pairs")
    tenant_id: int = Field(..., description="Tenant ID for multi-tenancy support")
    @field_validator('domain',mode='before')
    def validate_domain(cls, v):
        """Basic domain validation"""
        if not v or not isinstance(v, str):
            raise ValueError("Domain is required and must be a string")

        # Basic domain format validation (you can make this more strict)
        if not v.replace("www.", "").replace("http://", "").replace("https://", ""):
            raise ValueError("Invalid domain format")

        return v.lower().strip()


class OnboardingRequestUpdate(BaseModel):
    job_id: Optional[str] = None
    configuration: Optional[ValidatedConfiguration] = None
    tenant_id: Optional[int] = None


class OnboardingRequestResponse(UUIDBaseModel, OnboardingRequestBase):
    id: str
    created_at: datetime
    updated_at: Optional[datetime] = None


# OnboardingResponse schemas
class OnboardingResponseBase(BaseModel):
    job_id: str
    response: Optional[Dict[str, Any]] = None
    tenant_id: int


class OnboardingResponseCreate(OnboardingResponseBase):
    pass


class OnboardingResponseUpdate(BaseModel):
    response: Optional[Dict[str, Any]] = None
    tenant_id: Optional[int] = None


class OnboardingResponseResponse(UUIDBaseModel, OnboardingResponseBase):
    id: str


# Configuration schemas
class ConfigurationBase(BaseModel):
    configuration: ValidatedConfiguration
    version: str
    tenant_id: Optional[int] = None


class ConfigurationCreate(ConfigurationBase):
    pass


class ConfigurationUpdate(BaseModel):
    configuration: Optional[Dict[str, Any]] = None
    version: Optional[str] = None
    tenant_id: Optional[int] = None


class ConfigurationResponse(ConfigurationBase):
    model_config = ConfigDict(from_attributes=True)
    id: int


# CrawlResult schemas
class CrawlResultBase(BaseModel):
    job_id: str
    domain: str
    status_code: Optional[int] = None
    result: Optional[Dict[str, Any]] = None
    tenant_id: int


class CrawlResultCreate(CrawlResultBase):
    pass


class CrawlResultUpdate(BaseModel):
    status_code: Optional[int] = None
    result: Optional[Dict[str, Any]] = None
    tenant_id: Optional[int] = None


class CrawlResultResponse(UUIDBaseModel, CrawlResultBase):
    id: str
    created_at: datetime
    updated_at: Optional[datetime] = None


# ExtractionResult schemas
class ExtractionResultBase(BaseModel):
    job_id: str
    domain: str
    result: Optional[Dict[str, Any]] = None
    tenant_id: int


class ExtractionResultCreate(ExtractionResultBase):
    pass


class ExtractionResultUpdate(BaseModel):
    result: Optional[Dict[str, Any]] = None
    tenant_id: Optional[int] = None


class ExtractionResultResponse(UUIDBaseModel, ExtractionResultBase):
    id: str
    created_at: datetime
    updated_at: Optional[datetime] = None


# Batch schemas
class BatchOnboardingRequest(BaseModel):
    domains: List[str] = Field(..., min_items=1, max_items=50)
    configuration: Optional[Dict[str, Any]] = Body(None,
                                                   description="Raw job configuration - will be validated against schema",
                                                   openapi_extra={
                                                       "example": ValidatedConfiguration.Config.schema_extra["example"]
                                                                 }
                                                   )
    tenant_id: int = Field(..., description="Tenant ID for multi-tenancy support")
    @field_validator('domains')
    def validate_domains(cls, v):
        if not v:
            raise ValueError("At least one domain must be provided")
        
        validated_domains = []
        for domain in v:
            if not domain or len(domain.strip()) == 0:
                raise ValueError("Empty domain not allowed")
            
            domain = domain.strip()
            
            # Check domain length (RFC 1035 limit)
            if len(domain) > 253:
                raise ValueError(f"Domain '{domain}' is too long (max 253 characters)")
            
            # Basic domain format validation
            if not domain or '.' not in domain:
                raise ValueError(f"Invalid domain format: '{domain}'")
            
            # Check for common invalid characters
            invalid_chars = ['<', '>', '"', "'", '&', '|', ';', '(', ')', '{', '}']
            if any(char in domain for char in invalid_chars):
                raise ValueError(f"Domain '{domain}' contains invalid characters")
            
            validated_domains.append(domain)
        
        # Check for duplicates
        if len(validated_domains) != len(set(validated_domains)):
            raise ValueError("Duplicate domains are not allowed")
        
        return validated_domains


class BatchJobStatus(BaseModel):
    id: str
    domain: str
    status: str
    configuration: Optional[ValidatedConfiguration]
    error_message: Optional[str]
    retry_count: int
    tenant_id: int
    created_at: datetime
    updated_at: datetime
    started_at: Optional[datetime]
    completed_at: Optional[datetime]

    model_config = ConfigDict(from_attributes=True)


class BatchOnboardingResponse(BaseModel):
    id: str
    total_jobs: int
    successful_jobs: int
    failed_jobs: int
    in_progress_jobs: int
    cancelled_jobs: int
    status: str
    tenant_id: int
    created_at: datetime
    updated_at: datetime
    completed_at: Optional[datetime]
    batch_jobs: List[BatchJobStatus] = []

    model_config = ConfigDict(from_attributes=True)


class BatchStatusResponse(BaseModel):
    id: str
    total_jobs: int
    successful_jobs: int
    failed_jobs: int
    in_progress_jobs: int
    cancelled_jobs: int
    status: str
    tenant_id: int
    created_at: datetime
    updated_at: datetime
    batch_jobs: List[BatchJobStatus]


# LLMTemplate schemas
class LLMTemplateBase(BaseModel):
    template: str
    version: Optional[int] = None


class LLMTemplateCreate(LLMTemplateBase):
    pass


class LLMTemplateUpdate(BaseModel):
    template: Optional[str] = None
    version: Optional[int] = None


class LLMTemplateResponse(LLMTemplateBase):
    model_config = ConfigDict(from_attributes=True)
    id: int


class LLMTemplateFind(BaseModel):
    id: int = Field(default=1, description="Template ID to find, defaults to 1")


class LLMTemplateDelete(BaseModel):
    id: int = Field(description="Template ID to delete")


# MessagingPositioning schemas
class MessagingPositioningBase(BaseModel):
    tenant_id: int
    product_id: Optional[str] = None
    positioning: Optional[str] = None
    context: Optional[Dict[str, Any]] = {}
    updated_at: Optional[datetime] = None
    created_at: datetime
    version: Optional[int]

    @staticmethod
    async def _upsert_messaging_positioning(
        tenant_id: int,
        product_id: str,
        positioning: str,
        context: Dict[str, Any],
        created_at: datetime,
        updated_at: datetime,
        version: Optional[int],
        updated_by: str
    ) -> None:
        # Implement upsert logic here
        pass


class MessagingPositioningCreate(MessagingPositioningBase):
    pass


class MessagingPositioningUpdate(BaseModel):
    positioning: Optional[str] = None
    context: Optional[Dict[str, Any]] = None


class MessagingPositioningResponse(MessagingPositioningBase):
    model_config = ConfigDict(from_attributes=True)
    record_id: int



# Tenant schemas
class TenantBase(BaseModel):
    tenant_id: int



class TenantCreate(TenantBase):
    pass


class TenantUpdate(BaseModel):
    pass


class TenantResponse(TenantBase):
    model_config = ConfigDict(from_attributes=True)
    
    # Optional relationship data
    extraction_results: Optional[List["ExtractionResultResponse"]] = None
    crawl_results: Optional[List["CrawlResultResponse"]] = None
    configurations: Optional[List["ConfigurationResponse"]] = None
    batch_jobs: Optional[List["BatchJobStatus"]] = None
    onboarding_requests: Optional[List["OnboardingRequestResponse"]] = None
    onboarding_responses: Optional[List["OnboardingResponseResponse"]] = None
    batches: Optional[List["BatchOnboardingResponse"]] = None
    messaging_positioning: Optional[List["MessagingPositioningResponse"]] = None