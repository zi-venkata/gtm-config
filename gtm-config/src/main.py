#!/usr/bin/env python3
"""
Main application entry point for GTM Context - Web Crawling & LLM Analysis
Clean implementation with configurable crawler and extraction mechanisms
"""

import asyncio
import logging
import uuid
from typing import List, Optional, Dict, Any

from fastapi import FastAPI, Depends, HTTPException, Query, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

# Import your existing components
from crawler.crawler_factory import CrawlerFactory
from extractor.llm_extractor import LLMExtractor
from extractor.rule_extractor import RuleExtractor
from dao import models, schemas
from database import get_db, engine

# Import storage components with fallback
try:
    from storage.service import get_storage_service, StorageService

    STORAGE_AVAILABLE = True
except ImportError:
    STORAGE_AVAILABLE = False
    # Fallback to direct CRUD operations
    from service import crud

# Create database tables
models.Base.metadata.create_all(bind=engine)

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Initialize FastAPI app
app = FastAPI(
    title="GTM Context API",
    description="Web Crawling & LLM Analysis Service with Configurable Processing",
    version="2.0.0"
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure appropriately for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class CrawlingService:
    """Service class to handle crawling and extraction logic with configurable components"""

    def __init__(self, db_session: Session, job_config: Optional[Dict[str, Any]] = None):
        self.db = db_session
        self.job_config = job_config or {}

        # Initialize storage access
        if STORAGE_AVAILABLE:
            self.storage = StorageService(db_session)
            self.use_storage_layer = True
            logger.info("Using storage abstraction layer")
        else:
            self.storage = None
            self.use_storage_layer = False
            logger.info("Using direct database access")

        # Initialize components based on configuration
        self._setup_crawler()
        self._setup_extractors()

    def _setup_crawler(self):
        """Setup crawler based on job configuration"""
        crawler_config = self.job_config.get('crawler', {})
        crawler_type = crawler_config.get('type', 'crawl4ai')

        # Default crawler settings
        default_settings = {
            'enable_stealth': True,
            'headless': True,
            'enable_llm_extraction': True,
            'temperature': 0.3
        }

        # Merge with user-provided settings
        crawler_settings = {**default_settings, **crawler_config.get('settings', {})}

        try:
            self.crawler = CrawlerFactory.create_crawler(crawler_type, crawler_settings)
            logger.info(f"Initialized {crawler_type} crawler with settings: {crawler_settings}")
        except ValueError as e:
            logger.warning(f"Invalid crawler type '{crawler_type}', falling back to 'crawl4ai': {e}")
            self.crawler = CrawlerFactory.create_crawler('crawl4ai', default_settings)

    def _setup_extractors(self):
        """Setup extractors based on job configuration"""
        extraction_config = self.job_config.get('extraction', {})

        # Setup LLM extractor
        llm_config = extraction_config.get('llm', {})
        self.llm_extractor = LLMExtractor(
            llm_provider=llm_config.get('provider', 'openai'),
            model_name=llm_config.get('model', 'gpt-3.5-turbo'),
            temperature=llm_config.get('temperature', 0.3)
        )

        # Setup rule extractor
        rule_config = extraction_config.get('rule', {})
        self.rule_extractor = RuleExtractor(rule_config)

        # Store extraction preferences
        self.extraction_methods = extraction_config.get('methods', ['llm', 'rule'])
        self.extraction_fallback = extraction_config.get('fallback_enabled', True)

        logger.info(f"Configured extraction methods: {self.extraction_methods}, fallback: {self.extraction_fallback}")

    async def process_crawling_job(self, job_id: str, domain: str):
        """Main job processing method"""
        try:
            logger.info(f"Starting crawling job {job_id} for domain: {domain}")

            # Update status to crawling
            await self._update_job_status(job_id, "crawling", {
                "domain": domain,
                "stage": "crawling"
            })

            # Perform crawling
            crawl_result = await self.crawler.crawl_url(f"https://{domain}")

            # Store crawl result
            db_crawl_result = await self._store_crawl_result(job_id, domain, crawl_result)

            if crawl_result.success:
                logger.info(f"Crawling successful for job {job_id}")

                # Update status to extraction
                await self._update_job_status(job_id, "crawling_complete", {
                    "domain": domain,
                    "stage": "crawling_complete",
                    "crawl_result_id": str(db_crawl_result.id) if hasattr(db_crawl_result, 'id') else "unknown"
                })

                # Start extraction
                await self._process_extraction(job_id, domain, crawl_result)
            else:
                logger.error(f"Crawling failed for job {job_id}: {crawl_result.error_message}")
                await self._update_job_status(job_id, "failed", {
                    "domain": domain,
                    "stage": "crawling_failed",
                    "error": crawl_result.error_message
                })

            # Commit changes
            await self._commit_transaction()

        except Exception as e:
            logger.error(f"Crawling job {job_id} failed: {str(e)}")
            await self._update_job_status(job_id, "failed", {
                "domain": domain,
                "stage": "job_error",
                "error": str(e)
            })
            await self._rollback_transaction()

    async def _process_extraction(self, job_id: str, domain: str, crawl_result):
        """Process extraction with configured methods"""
        try:
            logger.info(f"Starting extraction for job {job_id} with methods: {self.extraction_methods}")

            await self._update_job_status(job_id, "extracting", {
                "domain": domain,
                "stage": "extraction",
                "extraction_methods": self.extraction_methods
            })

            # Prepare data for extraction
            raw_data = {
                "url": f"https://{domain}",
                "content": crawl_result.content,
                "title": crawl_result.title,
                "metadata": crawl_result.metadata
            }

            extraction_results = {}
            final_result = None
            final_method = "none"

            # Try each configured extraction method
            for method in self.extraction_methods:
                try:
                    if method == "llm":
                        result = await self.llm_extractor.extract(raw_data)
                        extraction_results["llm"] = self._format_extraction_result(result)

                        if result.success and not final_result:
                            final_result = result
                            final_method = "llm"

                    elif method == "rule":
                        result = await self.rule_extractor.extract(raw_data)
                        extraction_results["rule"] = self._format_extraction_result(result)

                        if result.success and not final_result:
                            final_result = result
                            final_method = "rule"

                    else:
                        logger.warning(f"Unknown extraction method: {method}")

                except Exception as method_error:
                    logger.warning(f"{method} extraction failed for job {job_id}: {method_error}")
                    extraction_results[method] = {
                        "success": False,
                        "data": None,
                        "justification": None,
                        "error": str(method_error)
                    }

            # Try fallback methods if needed
            if not final_result and self.extraction_fallback:
                final_result, final_method = await self._try_fallback_extraction(
                    raw_data, job_id, extraction_results
                )

            # Store extraction result
            if final_result:
                await self._store_extraction_result(job_id, domain, final_result, final_method, extraction_results)

                await self._update_job_status(job_id, "completed", {
                    "domain": domain,
                    "stage": "completed",
                    "extraction_method": final_method,
                    "all_extraction_results": extraction_results
                })

                logger.info(f"Job {job_id} completed successfully with {final_method} extraction")
            else:
                await self._update_job_status(job_id, "partial_success", {
                    "domain": domain,
                    "stage": "extraction_failed",
                    "configured_methods": self.extraction_methods,
                    "all_extraction_results": extraction_results,
                    "error": "All extraction methods failed"
                })

        except Exception as e:
            logger.error(f"Extraction failed for job {job_id}: {str(e)}")
            await self._update_job_status(job_id, "failed", {
                "domain": domain,
                "stage": "extraction_error",
                "error": str(e)
            })

    async def _try_fallback_extraction(self, raw_data, job_id, extraction_results):
        """Try fallback extraction methods"""
        fallback_methods = ["llm", "rule"]

        for method in fallback_methods:
            if method not in self.extraction_methods:
                try:
                    logger.info(f"Attempting fallback extraction with {method}")

                    if method == "llm":
                        result = await self.llm_extractor.extract(raw_data)
                    elif method == "rule":
                        result = await self.rule_extractor.extract(raw_data)

                    extraction_results[f"{method}_fallback"] = self._format_extraction_result(result)

                    if result.success:
                        return result, f"{method}_fallback"

                except Exception as fallback_error:
                    logger.warning(f"Fallback {method} extraction failed: {fallback_error}")
                    extraction_results[f"{method}_fallback"] = {
                        "success": False,
                        "error": str(fallback_error)
                    }

        return None, "none"

    def _format_extraction_result(self, result):
        """Format extraction result for storage"""
        return {
            "success": result.success,
            "data": result.extracted_data,
            "justification": result.justification,
            "error": result.error_message
        }

    async def _store_crawl_result(self, job_id: str, domain: str, crawl_result):
        """Store crawl result using available method"""
        crawl_data = {
            "success": crawl_result.success,
            "content": crawl_result.content,
            "title": crawl_result.title,
            "raw_html": crawl_result.raw_html,
            "metadata": crawl_result.metadata,
            "error_message": crawl_result.error_message
        }

        if self.use_storage_layer:
            crawl_create = schemas.CrawlResultCreate(
                job_id=job_id,
                domain=domain,
                status_code=crawl_result.status_code,
                result=crawl_data
            )
            return self.storage.crawl_results.create(crawl_create)
        else:
            db_crawl_result = models.CrawlResult(
                job_id=job_id,
                domain=domain,
                status_code=crawl_result.status_code,
                result=crawl_data
            )
            self.db.add(db_crawl_result)
            self.db.flush()  # To get the ID
            return db_crawl_result

    async def _store_extraction_result(self, job_id: str, domain: str, final_result, final_method: str,
                                       all_results: Dict):
        """Store extraction result using available method"""
        extraction_data = {
            "success": final_result.success,
            "extracted_data": final_result.extracted_data,
            "justification": final_result.justification,
            "extraction_method": final_method,
            "all_results": all_results,
            "configured_methods": self.extraction_methods,
            "fallback_used": "fallback" in final_method,
            "error_message": final_result.error_message
        }

        if self.use_storage_layer:
            extraction_create = schemas.ExtractionResultCreate(
                job_id=job_id,
                domain=domain,
                result=extraction_data
            )
            return self.storage.extraction_results.create(extraction_create)
        else:
            db_extraction_result = models.ExtractionResult(
                job_id=job_id,
                domain=domain,
                result=extraction_data
            )
            self.db.add(db_extraction_result)
            return db_extraction_result

    async def _update_job_status(self, job_id: str, status: str, details: Dict[str, Any]):
        """Update job status in database"""
        try:
            status_data = {
                "status": status,
                "last_updated": str(asyncio.get_event_loop().time()),
                **details
            }

            if self.use_storage_layer:
                # Use storage layer
                existing_response = self.storage.onboarding_responses.get_by_job_id(job_id)

                if existing_response:
                    current_response = existing_response.response or {}
                    updated_response = {**current_response, **status_data}
                    update_data = schemas.OnboardingResponseUpdate(response=updated_response)
                    self.storage.onboarding_responses.update(existing_response.id, update_data)
                else:
                    response_data = schemas.OnboardingResponseCreate(
                        job_id=job_id,
                        response=status_data
                    )
                    self.storage.onboarding_responses.create(response_data)
            else:
                # Direct database access
                existing_response = self.db.query(models.OnboardingResponse).filter(
                    models.OnboardingResponse.job_id == job_id
                ).first()

                if existing_response:
                    current_response = existing_response.response or {}
                    existing_response.response = {**current_response, **status_data}
                else:
                    new_response = models.OnboardingResponse(
                        job_id=job_id,
                        response=status_data
                    )
                    self.db.add(new_response)

        except Exception as e:
            logger.error(f"Failed to update job status for {job_id}: {e}")

    async def _commit_transaction(self):
        """Commit database transaction"""
        if self.use_storage_layer:
            self.storage.commit()
        else:
            self.db.commit()

    async def _rollback_transaction(self):
        """Rollback database transaction"""
        if self.use_storage_layer:
            self.storage.rollback()
        else:
            self.db.rollback()


def _validate_job_configuration(config: Dict[str, Any]) -> Dict[str, Any]:
    """Validate and set defaults for job configuration"""
    validated = {}

    # Validate crawler configuration
    crawler_config = config.get("crawler", {})
    crawler_type = crawler_config.get("type", "crawl4ai")

    # Check if crawler type is available
    available_crawlers = CrawlerFactory.get_available_crawlers()
    if crawler_type not in available_crawlers:
        logger.warning(f"Invalid crawler type '{crawler_type}', using 'crawl4ai'")
        crawler_type = "crawl4ai"

    validated["crawler"] = {
        "type": crawler_type,
        "settings": crawler_config.get("settings", {})
    }

    # Validate extraction configuration
    extraction_config = config.get("extraction", {})
    extraction_methods = extraction_config.get("methods", ["llm", "rule"])

    # Validate extraction methods
    valid_methods = ["llm", "rule"]
    validated_methods = [method for method in extraction_methods if method in valid_methods]

    if not validated_methods:
        logger.warning(f"No valid extraction methods found, using default: ['llm', 'rule']")
        validated_methods = ["llm", "rule"]

    # Validate LLM configuration
    llm_config = extraction_config.get("llm", {})
    llm_provider = llm_config.get("provider", "openai")
    llm_model = llm_config.get("model", "gpt-3.5-turbo")

    # Provider validation
    valid_providers = ["openai", "anthropic"]
    if llm_provider not in valid_providers:
        logger.warning(f"Invalid LLM provider '{llm_provider}', using 'openai'")
        llm_provider = "openai"

    # Model validation based on provider
    if llm_provider == "openai":
        valid_models = ["gpt-3.5-turbo", "gpt-4", "gpt-4-turbo"]
        if llm_model not in valid_models:
            llm_model = "gpt-3.5-turbo"
    elif llm_provider == "anthropic":
        valid_models = ["claude-3-sonnet", "claude-3-opus", "claude-3-haiku"]
        if llm_model not in valid_models:
            llm_model = "claude-3-sonnet"

    validated["extraction"] = {
        "methods": validated_methods,
        "fallback_enabled": extraction_config.get("fallback_enabled", True),
        "llm": {
            "provider": llm_provider,
            "model": llm_model,
            "temperature": max(0.0, min(1.0, llm_config.get("temperature", 0.3)))
        },
        "rule": extraction_config.get("rule", {})
    }

    return validated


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
        "message": "GTM Context API",
        "version": "2.0.0",
        "features": ["configurable_crawling", "configurable_extraction", "flexible_storage"],
        "storage_layer": "active" if STORAGE_AVAILABLE else "direct_access"
    }


@app.get("/health")
async def health_check(db: Session = Depends(get_db)):
    """Health check with database connectivity test"""
    try:
        if STORAGE_AVAILABLE:
            storage = StorageService(db)
            storage.configurations.get_multi(limit=1)
            storage_status = "active"
        else:
            db.execute("SELECT 1")
            storage_status = "direct_access"

        return {
            "status": "healthy",
            "database": "connected",
            "storage_layer": storage_status,
            "available_crawlers": CrawlerFactory.get_available_crawlers()
        }
    except Exception as e:
        raise HTTPException(
            status_code=503,
            detail=f"Health check failed: {str(e)}"
        )


# Onboarding endpoints
@app.post("/onboard/", response_model=schemas.OnboardingRequestResponse, status_code=201)
async def start_onboarding(
        request: schemas.OnboardingRequestCreate,
        background_tasks: BackgroundTasks,
        db: Session = Depends(get_db)
):
    """
    Start onboarding process for a domain with configurable crawler and extraction

    Configuration format:
    {
        "crawler": {
            "type": "crawl4ai|raw",
            "settings": {
                "enable_stealth": true,
                "headless": true,
                "temperature": 0.3
            }
        },
        "extraction": {
            "methods": ["llm", "rule"],
            "fallback_enabled": true,
            "llm": {
                "provider": "openai|anthropic",
                "model": "gpt-3.5-turbo|gpt-4|claude-3-sonnet",
                "temperature": 0.3
            },
            "rule": {
                "custom_patterns": {...}
            }
        }
    }
    """
    try:
        # Validate configuration
        config = request.configuration or {}
        validated_config = _validate_job_configuration(config)

        # Generate job ID
        job_id = str(uuid.uuid4())

        if STORAGE_AVAILABLE:
            # Use storage layer
            storage = StorageService(db)

            request_data = schemas.OnboardingRequestCreate(
                domain=request.domain,
                configuration=validated_config
            )

            db_request = storage.onboarding_requests.create(request_data)
            storage.onboarding_requests.update_job_id(str(db_request.id), job_id)

            initial_response = schemas.OnboardingResponseCreate(
                job_id=job_id,
                response={
                    "status": "queued",
                    "domain": request.domain,
                    "stage": "queued",
                    "created": str(asyncio.get_event_loop().time()),
                    "configuration": {
                        "crawler_type": validated_config.get("crawler", {}).get("type", "crawl4ai"),
                        "extraction_methods": validated_config.get("extraction", {}).get("methods", ["llm", "rule"]),
                        "fallback_enabled": validated_config.get("extraction", {}).get("fallback_enabled", True)
                    }
                }
            )
            storage.onboarding_responses.create(initial_response)
            storage.commit()

            updated_request = storage.onboarding_requests.get(str(db_request.id))

        else:
            # Direct database access
            db_request = models.OnboardingRequest(
                domain=request.domain,
                job_id=job_id,
                configuration=validated_config
            )
            db.add(db_request)

            initial_response_model = models.OnboardingResponse(
                job_id=job_id,
                response={
                    "status": "queued",
                    "domain": request.domain,
                    "stage": "queued",
                    "created": str(asyncio.get_event_loop().time()),
                    "configuration": {
                        "crawler_type": validated_config.get("crawler", {}).get("type", "crawl4ai"),
                        "extraction_methods": validated_config.get("extraction", {}).get("methods", ["llm", "rule"]),
                        "fallback_enabled": validated_config.get("extraction", {}).get("fallback_enabled", True)
                    }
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
            validated_config
        )

        logger.info(f"Started onboarding for domain: {request.domain}, job_id: {job_id}")

        return updated_request

    except Exception as e:
        db.rollback()
        logger.error(f"Failed to start onboarding: {e}")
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


@app.get("/onboard/{job_id}/request", response_model=schemas.OnboardingRequestResponse)
async def get_onboarding_request(job_id: str, db: Session = Depends(get_db)):
    """Get original onboarding request by job_id"""
    if STORAGE_AVAILABLE:
        storage = StorageService(db)
        request = storage.onboarding_requests.get_by_job_id(job_id)
    else:
        request = db.query(models.OnboardingRequest).filter(
            models.OnboardingRequest.job_id == job_id
        ).first()

    if not request:
        raise HTTPException(status_code=404, detail="Request not found")
    return request


# Results endpoints
@app.get("/jobs/{job_id}/crawl-results", response_model=List[schemas.CrawlResultResponse])
async def get_job_crawl_results(job_id: str, db: Session = Depends(get_db)):
    """Get all crawl results for a job"""
    if STORAGE_AVAILABLE:
        storage = StorageService(db)
        return storage.crawl_results.get_by_job_id(job_id)
    else:
        return db.query(models.CrawlResult).filter(
            models.CrawlResult.job_id == job_id
        ).all()


@app.get("/jobs/{job_id}/extraction-results", response_model=List[schemas.ExtractionResultResponse])
async def get_job_extraction_results(job_id: str, db: Session = Depends(get_db)):
    """Get all extraction results for a job"""
    if STORAGE_AVAILABLE:
        storage = StorageService(db)
        return storage.extraction_results.get_by_job_id(job_id)
    else:
        return db.query(models.ExtractionResult).filter(
            models.ExtractionResult.job_id == job_id
        ).all()


# System endpoints
@app.get("/system/crawlers")
async def get_available_crawlers():
    """Get available crawler types and configurations"""
    return {
        "available_crawlers": CrawlerFactory.get_available_crawlers(),
        "default_crawler": "crawl4ai",
        "crawler_settings": {
            "crawl4ai": {
                "enable_stealth": "boolean - Enable anti-detection features",
                "headless": "boolean - Run browser in headless mode",
                "temperature": "float (0.0-1.0) - LLM temperature",
                "wait_for_network_idle": "boolean - Wait for network idle",
                "viewport_width": "int - Browser viewport width",
                "viewport_height": "int - Browser viewport height"
            },
            "raw": {
                "user_agent": "string - Custom user agent",
                "timeout": "int - Request timeout in seconds",
                "max_retries": "int - Maximum retry attempts"
            }
        }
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
        },
        "settings": {
            "temperature": "float (0.0-1.0) - Controls randomness in LLM responses",
            "fallback_enabled": "boolean - Enable fallback to other methods if primary fails",
            "methods": "array - Ordered list of extraction methods to try"
        }
    }


@app.post("/system/validate-config")
async def validate_configuration(config: Dict[str, Any]):
    """Validate a job configuration without starting a job"""
    try:
        validated_config = _validate_job_configuration(config)
        return {
            "valid": True,
            "validated_config": validated_config,
            "changes_made": validated_config != config
        }
    except Exception as e:
        return {
            "valid": False,
            "error": str(e),
            "suggested_config": _validate_job_configuration({})
        }


# Exception handlers
@app.exception_handler(ValueError)
async def value_error_handler(request, exc):
    return HTTPException(status_code=400, detail=str(exc))


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=True
    )