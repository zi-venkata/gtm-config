#!/usr/bin/env python3
"""
Main application entry point for GTM Config - Web Crawling & LLM Analysis
Clean implementation with configurable crawler and extraction mechanisms
"""

import asyncio
import logging
import uuid
from typing import List, Optional, Dict, Any

from fastapi import FastAPI, Depends, HTTPException, BackgroundTasks, Request
from fastapi.openapi.utils import get_openapi
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.orm import Session

# Import your existing components
from crawler.crawler_factory import CrawlerFactory
from dao import models, schemas
from database import get_db, engine
from service.crawling_service import CrawlingService
from storage.batch_storage import BatchStorage
from utils.configuration_types import validate_job_configuration
from utils.metrics import batch_metrics
from utils.simple_rate_limiter import simple_rate_limit
from contextlib import asynccontextmanager

# Import storage components with fallback
try:
    from storage.service import get_storage_service, StorageService
    STORAGE_AVAILABLE = True
except ImportError:
    STORAGE_AVAILABLE = False

# Configure logging
from utils.logger import setup_logger, get_logger

try:
    setup_logger(
        name="gtm_config",
        level=logging.INFO,
        log_file="logs/app.log"
    )
except Exception as e:
    setup_logger(
        name="gtm_config",
        level=logging.INFO,
        log_file=None
    )
    print(f"Warning: File logging disabled due to: {e}")

logger = get_logger(__name__)

# Rate limiter is now handled by simple implementation


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager"""
    # Startup
    try:
        # Test database connection
        from database import SessionLocal, health_check
        db = SessionLocal()

        try:
            health_check()
        except Exception as db_error:
            logger.error(f"Database connection failed: {db_error}")

    except Exception as e:
        logger.error(f"Startup initialization failed: {e}", exc_info=True)
        logger.warning("Application starting with degraded functionality")

    yield

    logger.info("Application shutting down")


# Initialize FastAPI app
app = FastAPI(
    title="GTM Config API",
    description="""

    ## GTM Config API - 

    A comprehensive API for GTM Config.

    ### Features
    *** Offerings Configuration: Expose and manage tenant-specific product and service offerings, addressing the need to populate and refresh a unified GTM knowledge base.
    *** Messaging Pillars Configuration: Enable definition and update of tenant messaging pillars, tackling the issue of scattered positioning data in slide decks and tribal memory.
    *** Buyer Personas / Buying Groups Configuration: Facilitate the configuration of buyer personas and buying groups per tenant, solving the challenge of incomplete customer context for effective Plays and Agents
    *** Competitor Sets Configuration: Allow tenants to define and manage competitor sets, addressing the strategic need to stay ahead in a competitive landscape.
    *** Complementary Tech Configuration: Support the setup of complementary technologies per tenant, responding to the demand for a holistic GTM ecosystem with integrated solutions.

    ### Rate Limiting
    The API implements rate limiting to ensure fair usage and prevent abuse:
    *** Single Onboarding**: 30 requests per minute
    *** Batch Onboarding**: 10 requests per minute
    *** Metrics Endpoints**: 60 requests per minute
    *** Metrics Reset**: 10 requests per minute

    ### Authentication
    **Token Authentication Required**: All protected endpoints require a valid token in the `token` header.
    Authentication is handled by AWS Application Load Balancer (ALB).
    Example: `token: your-valid-token`
    
    **Public Endpoints**: Health check endpoints (`/ping`, `/health`, `/health/simple`, `/health/db`) do not require authentication.

    ### Error Handling
    The API returns standard HTTP status codes and detailed error messages:
    * `200`: Success
    * `201`: Created (job started)
    * `400`: Bad Request (invalid input)
    * `401`: Unauthorized (invalid or missing token)
    * `404`: Not Found (job/domain not found)
    * `429`: Too Many Requests (rate limit exceeded)
    * `500`: Internal Server Error

    ### Getting Started
    1. Check service health: `GET /health/simple`
    2. Start single onboarding: `POST /onboard`
    3. Start batch onboarding: `POST /onboard/batch`
    4. Monitor metrics: `GET /metrics/batch`
    """,
    version="2.0.0",
    contact={
        "name": "GTM Config API Support",
        "email": "coin-support@gtmconfig.com",
    },
    servers=[
        {"url": "https://gtm-config-api-dev.clickagyinternal.io", "description": "Development server"},
    ],
    tags=[
        {"name": "health", "description": "Health check and system status endpoints"},
        {"name": "onboarding", "description": "Job creation and management endpoints"},
        {"name": "jobs", "description": "Job status and results retrieval endpoints"},
        {"name": "system", "description": "System configuration and validation endpoints"},
        {"name": "metrics", "description": "Metrics and monitoring endpoints"},
        {"name": "messaging-positioning", "description": "Customer and product information"},
    ],
    lifespan=lifespan,
    # Add security scheme for Swagger UI
    openapi_extra={
        "components": {
            "securitySchemes": {
                "TokenAuth": {
                    "type": "apiKey",
                    "in": "header",
                    "name": "token",
                    "description": "Authentication token required for API access"
                }
            }
        }
    }
)

# Rate limiting is handled by simple decorators

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Add security scheme to OpenAPI
app.openapi_schema = None

def custom_openapi():
    if app.openapi_schema:
        return app.openapi_schema
    
    openapi_schema = get_openapi(
        title=app.title,
        version=app.version,
        description=app.description,
        routes=app.routes,
    )
    
    # Add security scheme
    openapi_schema["components"]["securitySchemes"] = {
        "TokenAuth": {
            "type": "apiKey",
            "in": "header",
            "name": "token",
            "description": "Authentication token required for API access"
        }
    }
    
    app.openapi_schema = openapi_schema
    return app.openapi_schema

app.openapi = custom_openapi


async def ensure_tenant_exists(tenant_id: int, db: Session):
    """Ensure tenant exists in messaging_positioning table, create if not"""
    try:
        # Check if tenant exists (look for a record with NULL product_id for this tenant)
        existing_tenant = db.query(models.Tenants).filter(
            models.Tenants.tenant_id == tenant_id
        ).first()
        
        if not existing_tenant:
            # Create new tenant entry with NULL product_id
            new_tenant = models.Tenants(
                tenant_id=tenant_id
            )
            db.add(new_tenant)
            db.flush()  # Get the record without committing
            logger.info(f"Created new tenant entry for tenant_id: {tenant_id}")
            
    except Exception as e:
        logger.error(f"Failed to ensure tenant {tenant_id} exists: {e}")
        raise


async def run_background_batch_job(job_id: str, domain: str, configuration: Optional[Dict[str, Any]] = None):
    """Run crawling and extraction job in background with batch tracking and retry logic"""
    import asyncio
    import time
    from utils.db_session import get_db_session_sync, close_db_session
    from utils.metrics import batch_metrics

    max_retries = 3
    base_retry_delay = 5  # seconds

    start_time = time.time()
    for attempt in range(max_retries):
        db = None
        try:
            db = get_db_session_sync()
            batch_storage = BatchStorage(db)

            # Update job status to in_progress
            batch_storage.update_batch_job_status(job_id, "in_progress")
            db.commit()

            # Run the actual crawling service
            service = CrawlingService(db, configuration)
            await service.process_crawling_job(job_id, domain)

            # Update job status to completed
            batch_storage.update_batch_job_status(job_id, "completed")
            db.commit()

            # Record metrics
            duration = time.time() - start_time
            batch_metrics.increment_jobs_completed(1)
            batch_metrics.record_job_duration(duration)

            logger.info(f"Background batch job {job_id} completed successfully")
            break  # Success, exit retry loop

        except Exception as e:
            logger.error(f"Background batch job {job_id} failed (attempt {attempt + 1}/{max_retries}): {e}",
                         exc_info=True)

            if db:
                try:
                    # Increment retry count
                    batch_storage.increment_job_retry(job_id)

                    if attempt < max_retries - 1:
                        # Not the final attempt - mark as failed temporarily and retry
                        batch_storage.update_batch_job_status(job_id, "failed",
                                                              f"Attempt {attempt + 1} failed: {str(e)}")
                        db.commit()

                        # Record retry metrics
                        batch_metrics.increment_jobs_retried(1)
                        batch_metrics.record_error(type(e).__name__)

                        # Calculate exponential backoff delay
                        retry_delay = base_retry_delay * (2 ** attempt)
                        logger.info(f"Retrying job {job_id} in {retry_delay} seconds...")
                        await asyncio.sleep(retry_delay)
                    else:
                        # Final attempt - mark as permanently failed
                        batch_storage.update_batch_job_status(job_id, "failed",
                                                              f"Permanently failed after {max_retries} attempts: {str(e)}")
                        db.commit()

                        # Record failure metrics
                        batch_metrics.increment_jobs_failed(1)
                        batch_metrics.record_error(type(e).__name__)

                        logger.error(f"Job {job_id} permanently failed after {max_retries} attempts")
                except Exception as commit_error:
                    logger.error(f"Failed to update job status for {job_id}: {commit_error}")

        finally:
            if db:
                close_db_session(db)


async def run_background_job(job_id: str, domain: str, configuration: Optional[Dict[str, Any]] = None):
    """Run crawling and extraction job in background"""
    from database import SessionLocal

    db = SessionLocal()
    try:
        service = CrawlingService(db, configuration)
        await service.process_crawling_job(job_id, domain)
    finally:
        db.close()


# Root and health endpoints
@app.get("/")
async def root():
    return {
        "message": "GTM Config API",
        "version": "2.0.0",
        "features": ["configurable_crawling", "configurable_extraction", "flexible_storage"],
        "storage_layer": "active" if STORAGE_AVAILABLE else "direct_access"
    }


@app.get("/ping", tags=["health"])
async def ping():
    """Simple ping endpoint for basic connectivity testing."""
    return {"status": "pong", "timestamp": str(asyncio.get_event_loop().time())}


@app.get("/health", tags=["health"])
async def health_check(db: Session = Depends(get_db)):
    """Comprehensive health check including database and storage layer."""
    try:
        # Test basic database connectivity
        db.execute(text("SELECT 1"))
        db_status = "connected"

        # Simple storage layer test
        storage_status = "not_available"
        if STORAGE_AVAILABLE:
            try:
                storage = StorageService(db)
                storage_status = "active"
            except Exception as storage_error:
                logger.warning(f"Storage layer test failed: {storage_error}")
                storage_status = "error"

        return {
            "status": "healthy",
            "database": db_status,
            "storage_layer": storage_status,
            "available_crawlers": CrawlerFactory.get_available_crawlers(),
            "timestamp": str(asyncio.get_event_loop().time())
        }

    except Exception as e:
        logger.error(f"Health check failed: {e}", exc_info=True)
        return {
            "status": "degraded",
            "database": "error",
            "storage_layer": "error",
            "error": str(e),
            "timestamp": str(asyncio.get_event_loop().time())
        }


@app.get("/health/simple", tags=["health"])
async def simple_health_check():
    """
    Simple health check without database dependencies.

    This endpoint provides basic service health information without requiring
    database connectivity. Useful for load balancer health checks.

    Returns:
        dict: Basic health status with service information
    """
    try:
        return {
            "status": "healthy",
            "service": "gtm_config_api",
            "version": "2.0.0",
            "available_crawlers": CrawlerFactory.get_available_crawlers(),
            "timestamp": str(asyncio.get_event_loop().time())
        }
    except Exception as e:
        logger.error(f"Simple health check failed: {e}", exc_info=True)
        return {
            "status": "degraded",
            "error": str(e),
            "timestamp": str(asyncio.get_event_loop().time())
        }


@app.get("/health/db", tags=["health"])
async def database_health_check(db: Session = Depends(get_db)):
    """
    Database-only health check.

    This endpoint specifically tests database connectivity and returns
    detailed database health information.

    Args:
        db (Session): Database session dependency

    Returns:
        dict: Database health status with connection details
    """
    try:
        # Simple database connectivity test

        db.execute(text("SELECT 1"))

        return {
            "status": "healthy",
            "database": "connected",
            "timestamp": str(asyncio.get_event_loop().time())
        }
    except Exception as e:
        logger.error(f"Database health check failed: {e}", exc_info=True)
        return {
            "status": "degraded",
            "database": "error",
            "error": str(e),
            "timestamp": str(asyncio.get_event_loop().time())
        }


# Onboarding endpoints
@simple_rate_limit(30, 60)  # 30 requests per minute
@app.post("/onboard", response_model=schemas.OnboardingRequestResponse, status_code=201, tags=["onboarding"])
async def start_onboarding(
        request: schemas.OnboardingRequestCreate,
        background_tasks: BackgroundTasks,
        db: Session = Depends(get_db)
):
    """
    Start onboarding process for a single domain.
    
    This endpoint initiates a comprehensive analysis of a domain including:
    - Web crawling and content extraction
    - LLM-based analysis (if configured)
    - Rule-based data extraction
    - Background processing with job tracking
    
    **Rate Limited**: 30 requests per minute
    
    **Configuration Options**:
    - Crawler type: `crawl4ai` (default) or `raw`
    - Extraction methods: `llm`, `rule`, or both
    - LLM providers: `openai`, `anthropic`
    - Custom settings for crawlers and extractors
    
    Args:
        request (OnboardingRequestCreate): Domain and configuration details
        background_tasks (BackgroundTasks): FastAPI background tasks
        db (Session): Database session dependency
        
    Returns:
        OnboardingRequestResponse: Job details with tracking information
        
    Raises:
        HTTPException: If domain is invalid or processing fails
    """

    try:
        logger.info(f"Received onboarding request for domain: {request.domain}, tenant_id: {request.tenant_id}")

        # Ensure tenant exists in messaging_positioning table
        await ensure_tenant_exists(request.tenant_id, db)

        # Validate configuration
        in_config = {}
        if request.configuration:
            in_config = validate_job_configuration(request.configuration)

        # Generate job ID
        job_id = str(uuid.uuid4())

        if STORAGE_AVAILABLE:
            storage = StorageService(db)

            request_data = schemas.OnboardingRequestCreate(
                domain=request.domain,
                configuration=in_config,
                tenant_id=request.tenant_id
            )

            db_request = storage.onboarding_requests.create(request_data)
            storage.onboarding_requests.update_job_id(str(db_request.id), job_id)

            initial_response = schemas.OnboardingResponseCreate(
                job_id=job_id,
                tenant_id=request.tenant_id,
                response={
                    "status": "queued",
                    "domain": request.domain,
                    "stage": "queued",
                    "created": str(asyncio.get_event_loop().time())
                }
            )
            storage.onboarding_responses.create(initial_response)
            storage.commit()

            updated_request = storage.onboarding_requests.get(str(db_request.id))

        else:
            db_request = models.OnboardingRequest(
                domain=request.domain,
                job_id=job_id,
                configuration=in_config,
                tenant_id=request.tenant_id
            )
            db.add(db_request)

            initial_response_model = models.OnboardingResponse(
                job_id=job_id,
                tenant_id=request.tenant_id,
                response={
                    "status": "queued",
                    "domain": request.domain,
                    "stage": "queued",
                    "created": str(asyncio.get_event_loop().time())
                }
            )
            db.add(initial_response_model)

            db.commit()
            db.refresh(db_request)
            updated_request = db_request

        # Start background job
        background_tasks.add_task(
            run_background_job,
            job_id,
            request.domain,
            in_config
        )

        logger.info(f"Started onboarding for domain: {request.domain}, job_id: {job_id}")
        return updated_request

    except Exception as e:
        db.rollback()
        logger.error(f"Failed to start onboarding: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to start onboarding: {str(e)}")


@app.get("/onboard/{job_id}/status", response_model=schemas.OnboardingResponseResponse)
async def get_onboarding_status(job_id: str, db: Session = Depends(get_db)):
    """Get onboarding status by job_id"""
    if STORAGE_AVAILABLE:
        storage = StorageService(db)
        response = storage.onboarding_responses.get_by_job_id(job_id)
    else:
        response = db.query(models.OnboardingResponse).filter(
            models.OnboardingResponse.job_id == job_id
        ).first()

    if not response:
        raise HTTPException(status_code=404, detail="Job not found")
    return response


# Results endpoints
@app.get("/jobs/{job_id}/crawl-results", response_model=List[schemas.CrawlResultResponse])
async def get_job_crawl_results(job_id: str, db: Session = Depends(get_db)):
    """Get crawl result for a job"""
    if STORAGE_AVAILABLE:
        storage = StorageService(db)
        result = storage.crawl_results.get_by_job_id(job_id)
        return [result] if result else []
    else:
        result = db.query(models.CrawlResult).filter(
            models.CrawlResult.job_id == job_id
        ).first()
        return [result] if result else []


@app.get("/jobs/{job_id}/extraction-results", response_model=List[schemas.ExtractionResultResponse])
async def get_job_extraction_results(job_id: str, db: Session = Depends(get_db)):
    """Get extraction result for a job"""
    if STORAGE_AVAILABLE:
        storage = StorageService(db)
        result = storage.extraction_results.get_by_job_id(job_id)
        return [result] if result else []
    else:
        result = db.query(models.ExtractionResult).filter(
            models.ExtractionResult.job_id == job_id
        ).first()
        return [result] if result else []


# System endpoints
@app.get("/system/crawlers", tags=["system"])
async def get_available_crawlers():
    """Get list of available crawlers."""
    return {
        "available_crawlers": CrawlerFactory.get_available_crawlers(),
        "default_crawler": "crawl4ai"
    }


@app.get("/system/extractors")
async def get_available_extractors():
    """Get available extraction methods and configurations"""
    return {
        "available_methods": ["llm", "rule"],
        "default_methods": ["llm", "rule"],
        "llm_providers": {
            "openai": {
                "models": ["gpt-3.5-turbo", "gpt-4", "gpt-4-turbo"],
                "default_model": "gpt-3.5-turbo"
            },
            "anthropic": {
                "models": ["claude-3-sonnet", "claude-3-opus", "claude-3-haiku"],
                "default_model": "claude-3-sonnet"
            }
        }
    }


@app.post("/system/validate-config")
async def validate_configuration(config: Dict[str, Any]):
    """Validate a job configuration without starting a job"""
    try:
        validated_config = schemas.validate_job_configuration(config)
        return {
            "valid": True,
            "validated_config": validated_config,
            "changes_made": validated_config != config
        }
    except Exception as e:
        return {
            "valid": False,
            "error": str(e),
            "suggested_config": schemas.validate_job_configuration({})
        }


# Batch endpoints
@simple_rate_limit(10, 60)  # 10 requests per minute
@app.post("/onboard/batch", response_model=schemas.BatchOnboardingResponse, status_code=201, tags=["onboarding"])
async def start_batch_onboarding(
        request: schemas.BatchOnboardingRequest,
        background_tasks: BackgroundTasks,
        db: Session = Depends(get_db)
):
    """
    Start batch onboarding process for multiple domains.
    
    This endpoint allows you to process multiple domains in a single request, providing
    efficient batch processing capabilities with individual job tracking.
    
    **Rate Limited**: 10 requests per minute
    
    **Limits**:
    - Maximum 50 domains per batch
    - Maximum 1MB request size
    - Each domain is processed as an individual job with retry logic
    
    **Features**:
    - Individual job tracking within the batch
    - Retry logic with exponential backoff
    - Comprehensive metrics collection
    - Background processing for all domains
    
    Args:
        request (BatchOnboardingRequest): Batch request with domains and configuration
        background_tasks (BackgroundTasks): FastAPI background tasks
        db (Session): Database session dependency
        
    Returns:
        BatchOnboardingResponse: Batch details with individual job information
        
    Raises:
        HTTPException: If request exceeds limits or processing fails
    """
    try:
        # Validate request size limits
        if len(request.domains) > 50:
            raise HTTPException(status_code=400, detail="Maximum 50 domains per batch allowed")

        # Check total request size (rough estimation)
        request_size = len(str(request.domains)) + len(str(request.configuration or {}))
        if request_size > 1024 * 1024:  # 1MB limit
            raise HTTPException(status_code=400, detail="Request too large (max 1MB)")

        logger.info(f"Starting batch onboarding for {len(request.domains)} domains, tenant_id: {request.tenant_id}")

        # Ensure tenant exists in messaging_positioning table
        await ensure_tenant_exists(request.tenant_id, db)

        # Record metrics
        batch_metrics.increment_jobs_created(len(request.domains))
        batch_metrics.increment_active_jobs(len(request.domains))

        batch_storage = BatchStorage(db)

        # Validate configuration
        validated_config = validate_job_configuration(request.configuration or {})

        # Create batch record
        batch = batch_storage.create_batch(
            domains=request.domains,
            tenant_id=request.tenant_id
        )

        # Create individual jobs
        for domain in request.domains:
            try:
                # Create batch job record
                batch_job = batch_storage.create_batch_job(
                    batch.id,
                    domain,
                    request.tenant_id,
                    validated_config
                )

                # Create traditional onboarding request linked to batch
                if STORAGE_AVAILABLE:
                    storage = StorageService(db)
                    individual_request = schemas.OnboardingRequestCreate(
                        domain=domain,
                        configuration=validated_config,
                        tenant_id=request.tenant_id
                    )
                    db_request = storage.onboarding_requests.create(individual_request)
                    storage.onboarding_requests.update_job_id(str(db_request.id), batch_job.id)

                    # Link to batch
                    db_request.batch_id = batch.id
                    db_request.batch_job_id = batch_job.id

                else:
                    db_request = models.OnboardingRequest(
                        domain=domain,
                        job_id=batch_job.id,
                        configuration=validated_config,
                        batch_id=batch.id,
                        batch_job_id=batch_job.id,
                        tenant_id=request.tenant_id
                    )
                    db.add(db_request)

                # Start background processing
                background_tasks.add_task(
                    run_background_batch_job,
                    batch_job.id,
                    domain,
                    validated_config
                )

                logger.info(f"Created batch job {batch_job.id} for domain {domain} in batch {batch.id}")

            except Exception as domain_error:
                logger.error(f"Failed to create job for domain {domain}: {domain_error}")

                # Create a failed batch job record
                try:
                    failed_job = batch_storage.create_batch_job(
                        batch.id,
                        domain,
                        request.tenant_id,
                        {}
                    )
                    batch_storage.update_batch_job_status(
                        failed_job.id,
                        "failed",
                        str(domain_error)
                    )
                except Exception as job_creation_error:
                    logger.error(f"Failed to create failed job record: {job_creation_error}")

        db.commit()

        # Return batch with jobs
        updated_batch = batch_storage.get_batch_with_jobs(batch.id)
        logger.info(f"Batch {batch.id} created successfully")

        return updated_batch

    except Exception as e:
        db.rollback()
        logger.error(f"Batch onboarding failed: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Batch onboarding failed: {str(e)}")


@app.get("/onboard/batch/{batch_id}/status", response_model=schemas.BatchStatusResponse, tags=["onboarding"])
async def get_batch_status(batch_id: str, db: Session = Depends(get_db)):
    """
    Get status of all jobs in a batch.
    
    This endpoint provides detailed status information for all jobs within a batch,
    including individual job progress, completion status, and any error messages.
    
    Args:
        batch_id (str): Unique identifier for the batch
        db (Session): Database session dependency
        
    Returns:
        BatchStatusResponse: Complete batch status with all job details
        
    Raises:
        HTTPException: If batch is not found or status retrieval fails
    """
    try:
        batch_storage = BatchStorage(db)
        batch = batch_storage.get_batch_with_jobs(batch_id)

        if not batch:
            raise HTTPException(status_code=404, detail="Batch not found")

        return batch

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get batch status: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to get batch status: {str(e)}")


@simple_rate_limit(60, 60)  # 60 requests per minute
@app.get("/metrics/batch", tags=["metrics"])
async def get_batch_metrics(request: Request):
    """
    Get batch processing metrics.
    
    This endpoint provides real-time metrics about batch processing operations including:
    - Number of jobs created, completed, failed, and retried
    - Active jobs count
    - Average job duration
    - Success rate percentage
    - Error counts by type
    - Last metrics reset timestamp
    
    **Rate Limited**: 60 requests per minute
    
    Returns:
        dict: Comprehensive batch processing metrics
    """
    try:
        return batch_metrics.get_metrics()
    except Exception as e:
        logger.error(f"Failed to get batch metrics: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to get batch metrics: {str(e)}")


@simple_rate_limit(10, 60)  # 10 requests per minute
@app.post("/metrics/batch/reset", tags=["metrics"])
async def reset_batch_metrics(request: Request):
    """
    Reset batch processing metrics.
    
    This endpoint resets all batch processing metrics to their initial values.
    Use this to start fresh metrics collection.
    
    **Rate Limited**: 10 requests per minute
    
    Returns:
        dict: Confirmation message
    """
    try:
        batch_metrics.reset_metrics()
        return {"message": "Batch metrics reset successfully"}
    except Exception as e:
        logger.error(f"Failed to reset batch metrics: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to reset batch metrics: {str(e)}")


# MessagingPositioning endpoints
@app.post("/{tenant_id}/config_facets/messaging-positioning", response_model=schemas.MessagingPositioningResponse,
          status_code=201, tags=["messaging-positioning"])
async def create_messaging_positioning(
        tenant_id: int,
        positioning_data: schemas.MessagingPositioningCreate,
        db: Session = Depends(get_db)
):
    """Create a new messaging positioning entry."""
    try:
        # Ensure tenant_id matches the URL parameter
        if positioning_data.tenant_id != tenant_id:
            raise HTTPException(
                status_code=400,
                detail="tenant_id in URL must match tenant_id in request body"
            )

        # Check if entry already exists
        existing = db.query(models.MessagingPositioning).filter(
            models.MessagingPositioning.tenant_id == tenant_id,
            models.MessagingPositioning.product_id == positioning_data.product_id
        ).first()

        if existing:
            raise HTTPException(
                status_code=400,
                detail=f"Messaging positioning already exists for tenant_id {positioning_data.tenant_id} and product_id {positioning_data.product_id}"
            )

        db_positioning = models.MessagingPositioning(**positioning_data.model_dump())
        db.add(db_positioning)
        db.commit()
        db.refresh(db_positioning)

        logger.info(
            f"Created messaging positioning for tenant_id: {positioning_data.tenant_id}, product_id: {positioning_data.product_id}")
        return db_positioning

    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        logger.error(f"Failed to create messaging positioning: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to create messaging positioning: {str(e)}")


@app.get("/{tenant_id}/config_facets/messaging-positioning/", response_model=List[schemas.MessagingPositioningResponse],
         tags=["messaging-positioning"])
async def get_messaging_positioning_by_tenant(
        tenant_id: int,
        db: Session = Depends(get_db)
):
    """Get all messaging positioning entries for a specific tenant."""
    try:
        positionings = db.query(models.MessagingPositioning).filter(
            models.MessagingPositioning.tenant_id == tenant_id
        ).all()

        return positionings

    except Exception as e:
        logger.error(f"Failed to get messaging positionings for tenant: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to get messaging positionings for tenant: {str(e)}")


@app.get("/{tenant_id}/config_facets/messaging-positioning/{product_id}",
         response_model=schemas.MessagingPositioningResponse, tags=["messaging-positioning"])
async def get_messaging_positioning(
        tenant_id: int,
        product_id: str,
        db: Session = Depends(get_db)
):
    """Get a specific messaging positioning entry by tenant_id and product_id."""
    try:
        positioning = db.query(models.MessagingPositioning).filter(
            models.MessagingPositioning.tenant_id == tenant_id,
            models.MessagingPositioning.product_id == product_id
        ).first()

        if not positioning:
            raise HTTPException(
                status_code=404,
                detail=f"Messaging positioning not found for tenant_id {tenant_id} and product_id {product_id}"
            )

        return positioning

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get messaging positioning: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to get messaging positioning: {str(e)}")


@app.put("/{tenant_id}/config_facets/messaging-positioning/{product_id}",
         response_model=schemas.MessagingPositioningResponse, tags=["messaging-positioning"])
async def update_messaging_positioning(
        tenant_id: int,
        product_id: str,
        positioning_update: schemas.MessagingPositioningUpdate,
        db: Session = Depends(get_db)
):
    """Update an existing messaging positioning entry."""
    try:
        positioning = db.query(models.MessagingPositioning).filter(
            models.MessagingPositioning.tenant_id == tenant_id,
            models.MessagingPositioning.product_id == product_id
        ).first()

        if not positioning:
            raise HTTPException(
                status_code=404,
                detail=f"Messaging positioning not found for tenant_id {tenant_id} and product_id {product_id}"
            )

        if positioning_update.positioning is not None:
            positioning.positioning = positioning_update.positioning
        if positioning_update.context is not None:
            positioning.context = positioning_update.context

        db.commit()
        db.refresh(positioning)

        logger.info(f"Updated messaging positioning for tenant_id: {tenant_id}, product_id: {product_id}")
        return positioning

    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        logger.error(f"Failed to update messaging positioning: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to update messaging positioning: {str(e)}")


@app.delete("/{tenant_id}/config_facets/messaging-positioning/{product_id}", tags=["messaging-positioning"])
async def delete_messaging_positioning(
        tenant_id: int,
        product_id: str,
        db: Session = Depends(get_db)
):
    """Delete a messaging positioning entry."""
    try:
        positioning = db.query(models.MessagingPositioning).filter(
            models.MessagingPositioning.tenant_id == tenant_id,
            models.MessagingPositioning.product_id == product_id
        ).first()

        if not positioning:
            raise HTTPException(
                status_code=404,
                detail=f"Messaging positioning not found for tenant_id {tenant_id} and product_id {product_id}"
            )

        db.delete(positioning)
        db.commit()

        logger.info(f"Deleted messaging positioning for tenant_id: {tenant_id}, product_id: {product_id}")
        return {"message": f"Messaging positioning deleted for tenant_id {tenant_id} and product_id {product_id}"}

    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        logger.error(f"Failed to delete messaging positioning: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to delete messaging positioning: {str(e)}")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8080,
        reload=True
    )
