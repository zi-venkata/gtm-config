import asyncio
import datetime
from typing import Optional, Dict, Any

from extractor.llm_extractor import LLMExtractor
from extractor.rule_extractor import RuleExtractor
from crawler.crawler_factory import CrawlerFactory
from dao import models, schemas
import logging
from sqlalchemy.orm import Session
from utils.domain_utils import (
    robust_domain_processing,
    normalize_domain,
    validate_domain_format,
    sanitize_domain_for_logging
)


logger = logging.getLogger(__name__)

# Import storage components with fallback
try:
    from storage.service import get_storage_service, StorageService
    STORAGE_AVAILABLE = True
except ImportError:
    STORAGE_AVAILABLE = False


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
        # Handle both dict and Pydantic model
        if hasattr(self.job_config, 'crawler'):
            crawler_config = self.job_config.crawler
        else:
            crawler_config = self.job_config.get('crawler', {}) if isinstance(self.job_config, dict) else {}
        
        # Get crawler type
        if hasattr(crawler_config, 'type'):
            crawler_type = crawler_config.type
        else:
            crawler_type = crawler_config.get('type', 'crawl4ai') if isinstance(crawler_config, dict) else 'crawl4ai'

        # Default crawler settings
        default_settings = {
            'enable_stealth': True,
            'headless': True,
            'enable_llm_extraction': True,
            'temperature': 0.3
        }

        # Get crawler settings
        if hasattr(crawler_config, 'settings'):
            user_settings = crawler_config.settings or {}
        else:
            user_settings = crawler_config.get('settings', {}) if isinstance(crawler_config, dict) else {}

        # Merge with user-provided settings
        crawler_settings = {**default_settings, **user_settings}

        try:
            self.crawler = CrawlerFactory.create_crawler(crawler_type, crawler_settings)
            logger.info(f"Initialized {crawler_type} crawler with settings: {crawler_settings}")
        except ValueError as e:
            logger.warning(f"Invalid crawler type '{crawler_type}', falling back to 'crawl4ai': {e}")
            self.crawler = CrawlerFactory.create_crawler('crawl4ai', default_settings)

    def _setup_extractors(self):
        """Setup extractors based on job configuration"""
        # Handle both dict and Pydantic model
        if hasattr(self.job_config, 'extraction'):
            extraction_config = self.job_config.extraction
        else:
            extraction_config = self.job_config.get('extraction', {}) if isinstance(self.job_config, dict) else {}

        # Setup LLM extractor
        if hasattr(extraction_config, 'llm'):
            llm_config = extraction_config.llm or {}
        else:
            llm_config = extraction_config.get('llm', {}) if isinstance(extraction_config, dict) else {}
        
        # Get LLM model and temperature
        if hasattr(llm_config, 'model'):
            model = llm_config.model
        else:
            model = llm_config.get('model', 'gpt-3.5-turbo') if isinstance(llm_config, dict) else 'gpt-3.5-turbo'
        
        if hasattr(llm_config, 'temperature'):
            temperature = llm_config.temperature
        else:
            temperature = llm_config.get('temperature', 0.3) if isinstance(llm_config, dict) else 0.3
        
        self.llm_extractor = LLMExtractor(
            model=model,
            temperature=temperature,
            db_session=self.db
        )

        # Setup rule extractor
        if hasattr(extraction_config, 'rule'):
            rule_config = extraction_config.rule or {}
        else:
            rule_config = extraction_config.get('rule', {}) if isinstance(extraction_config, dict) else {}
        
        self.rule_extractor = RuleExtractor(rule_config)

        # Store extraction preferences
        if hasattr(extraction_config, 'methods'):
            self.extraction_methods = extraction_config.methods or ['llm', 'rule']
        else:
            self.extraction_methods = extraction_config.get('methods', ['llm', 'rule']) if isinstance(extraction_config, dict) else ['llm', 'rule']
        
        if hasattr(extraction_config, 'fallback_enabled'):
            self.extraction_fallback = extraction_config.fallback_enabled
        else:
            self.extraction_fallback = extraction_config.get('fallback_enabled', True) if isinstance(extraction_config, dict) else True

        logger.info(f"Configured extraction methods: {self.extraction_methods}, fallback: {self.extraction_fallback}")

    async def process_crawling_job(self, job_id: str, domain: str):
        """Main job processing method"""
        try:
            logger.info(f"Starting crawling job {job_id} for domain: {domain}")
            
            # Get tenant_id from batch job
            tenant_id = await self._get_tenant_id_for_job(job_id)
            if tenant_id is None:
                logger.warning(f"Could not find tenant_id for job {job_id}, using default")
                raise ValueError("Unable to find tenant id")

            # Update status to crawling
            await self._update_job_status(job_id, "crawling", {
                "domain": domain,
                "stage": "crawling"
            }, tenant_id)

            # Validate and normalize domain
            safe_domain = sanitize_domain_for_logging(domain)
            logger.info(f"Processing domain: {safe_domain}")
            
            if not validate_domain_format(domain):
                logger.error(f"Invalid domain format: {safe_domain}")
                raise ValueError(f"Invalid domain format: {safe_domain}")
            
            # Normalize domain for consistent handling
            normalized_domain = normalize_domain(domain)
            logger.info(f"Normalized domain: {normalized_domain}")
            
            # Perform enhanced crawling with robust domain handling
            crawl_result = await self.crawler.crawl_url(
                normalized_domain,
                enhanced_crawling=True,  # Enable enhanced crawling
                max_additional_pages=5,  # Increased to 5 additional pages (6 total)
                max_retries=2            # Reduced retries for faster failure handling
            )

            # Store crawl result
            db_crawl_result = await self._store_crawl_result(job_id, domain, crawl_result, tenant_id)

            if crawl_result.success:
                logger.info(f"Crawling successful for job {job_id}")

                # Update status to extraction
                await self._update_job_status(job_id, "crawling_complete", {
                    "domain": domain,
                    "stage": "crawling_complete",
                    "crawl_result_id": str(db_crawl_result.id) if hasattr(db_crawl_result, 'id') else "unknown"
                }, tenant_id)

                # Start extraction
                await self._process_extraction(job_id, domain, crawl_result, tenant_id)
            else:
                logger.error(f"Crawling failed for job {job_id}: {crawl_result.error_message}")
                await self._update_job_status(job_id, "failed", {
                    "domain": domain,
                    "stage": "crawling_failed",
                    "error": crawl_result.error_message
                }, tenant_id)

            # Commit changes
            await self._commit_transaction()

        except Exception as e:
            logger.error(f"Crawling job {job_id} failed: {str(e)}")
            await self._update_job_status(job_id, "failed", {
                "domain": domain,
                "stage": "job_error",
                "error": str(e)
            }, tenant_id if 'tenant_id' in locals() else 1)
            await self._rollback_transaction()

    async def _process_extraction(self, job_id: str, domain: str, crawl_result, tenant_id: int):
        """Process extraction with configured methods"""
        try:
            logger.info(f"Starting extraction for job {job_id} with methods: {self.extraction_methods}")

            await self._update_job_status(job_id, "extracting", {
                "domain": domain,
                "stage": "extraction",
                "extraction_methods": self.extraction_methods
            }, tenant_id)

            # Prepare data for extraction - use only fields that exist in the crawl result
            raw_data = {
                "url": f"https://{domain}",
                "content": getattr(crawl_result, 'content', ''),
                "title": getattr(crawl_result, 'title', ''),
                "raw_html": getattr(crawl_result, 'raw_html', ''),
                "metadata": getattr(crawl_result, 'metadata', {})
            }

            extraction_results = {}
            final_result = None
            final_method = "none"

            # Try each configured extraction method
            for method in self.extraction_methods:
                try:
                    if method == "llm":
                        llm_result = self.llm_extractor.extract(
                            url=raw_data["url"],
                            content=raw_data["content"]
                        )
                        # Create a compatible result object
                        from dataclasses import dataclass
                        from datetime import datetime

                        @dataclass
                        class ExtractionResult:
                            success: bool
                            extracted_data: dict
                            justification: str
                            error_message: str
                            extraction_timestamp: datetime

                        result = ExtractionResult(
                            success="error" not in llm_result,
                            extracted_data=llm_result,
                            justification="LLM extraction completed" if "error" not in llm_result else "LLM extraction failed",
                            error_message=llm_result.get("error", ""),
                            extraction_timestamp=datetime.utcnow()
                        )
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
                await self._store_extraction_result(job_id, domain, final_result, final_method, extraction_results, tenant_id)

                await self._update_job_status(job_id, "completed", {
                    "domain": domain,
                    "stage": "completed",
                    "extraction_method": final_method,
                    "all_extraction_results": extraction_results
                }, tenant_id)

                logger.info(f"Job {job_id} completed successfully with {final_method} extraction")
            else:
                await self._update_job_status(job_id, "partial_success", {
                    "domain": domain,
                    "stage": "extraction_failed",
                    "configured_methods": self.extraction_methods,
                    "all_extraction_results": extraction_results,
                    "error": "All extraction methods failed"
                }, tenant_id)

        except Exception as e:
            logger.error(f"Extraction failed for job {job_id}: {str(e)}")
            await self._update_job_status(job_id, "failed", {
                "domain": domain,
                "stage": "extraction_error",
                "error": str(e)
            }, tenant_id)

    async def _try_fallback_extraction(self, raw_data, job_id, extraction_results):
        """Try fallback extraction methods"""
        fallback_methods = ["llm", "rule"]

        for method in fallback_methods:
            if method not in self.extraction_methods:
                try:
                    logger.info(f"Attempting fallback extraction with {method}")
                    result = None
                    if method == "llm":
                        llm_result = self.llm_extractor.extract(
                            url=raw_data["url"],
                            content=raw_data["content"]
                        )
                        # Create a compatible result object
                        from dataclasses import dataclass
                        from datetime import datetime

                        @dataclass
                        class ExtractionResult:
                            success: bool
                            extracted_data: dict
                            justification: str
                            error_message: str
                            extraction_timestamp: datetime

                        result = ExtractionResult(
                            success="error" not in llm_result,
                            extracted_data=llm_result,
                            justification="LLM extraction completed" if "error" not in llm_result else "LLM extraction failed",
                            error_message=llm_result.get("error", ""),
                            extraction_timestamp=datetime.utcnow()
                        )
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
        if result:
            return {
                "success": result.success,
                "data": result.extracted_data,
                "justification": getattr(result, 'justification', ''),
                "error": result.error_message
            }
        return None

    async def _get_tenant_id_for_job(self, job_id: str) -> Optional[int]:
        """Get tenant_id for a job from OnboardingRequest table"""
        try:
            if self.use_storage_layer:
                # Use storage layer
                onboarding_request = self.storage.onboarding_requests.get_by_job_id(job_id)
                return onboarding_request.tenant_id if onboarding_request else None
            else:
                # Direct database access
                onboarding_request = self.db.query(models.OnboardingRequest).filter(models.OnboardingRequest.job_id == job_id).first()
                return onboarding_request.tenant_id if onboarding_request else None
        except Exception as e:
            logger.error(f"Failed to get tenant_id for job {job_id}: {e}")
            return None

    async def _store_crawl_result(self, job_id: str, domain: str, crawl_result, tenant_id: int):
        """Store crawl result using available method"""
        # Store all crawl data in the result field as JSON
        crawl_data = {
            "success": crawl_result.success,
            "content": getattr(crawl_result, 'content', ''),
            "title": getattr(crawl_result, 'title', ''),
            "raw_html": getattr(crawl_result, 'raw_html', ''),
            "metadata": getattr(crawl_result, 'metadata', {}),
            "error_message": getattr(crawl_result, 'error_message', '')
        }

        if self.use_storage_layer:
            crawl_create = schemas.CrawlResultCreate(
                job_id=job_id,
                domain=domain,
                status_code=getattr(crawl_result, 'status_code', None),
                result=crawl_data,
                tenant_id=tenant_id
            )
            return self.storage.crawl_results.create(crawl_create)
        else:
            db_crawl_result = models.CrawlResult(
                job_id=job_id,
                domain=domain,
                status_code=getattr(crawl_result, 'status_code', None),
                result=crawl_data,
                tenant_id=tenant_id
            )
            self.db.add(db_crawl_result)
            self.db.flush()  # To get the ID
            return db_crawl_result

    async def _store_extraction_result(self, job_id: str, domain: str, final_result, final_method: str,
                                       all_results: Dict, tenant_id: int):
        """Store extraction result using available method"""
        # Store all extraction data in the result field as JSON
        logger.info("Storing extraction results")
        extraction_data = {
            "success": final_result.success,
            "extracted_data": final_result.extracted_data,
            "justification": getattr(final_result, 'justification', ''),
            "extraction_method": final_method,
            "all_results": all_results,
            "configured_methods": self.extraction_methods,
            "fallback_used": "fallback" in final_method,
            "error_message": getattr(final_result, 'error_message', '')
        }

        if self.use_storage_layer:
            extraction_create = schemas.ExtractionResultCreate(
                job_id=job_id,
                domain=domain,
                result=extraction_data,
                tenant_id=tenant_id
            )
            extraction_result = self.storage.extraction_results.create(extraction_create)
        else:
            db_extraction_result = models.ExtractionResult(
                job_id=job_id,
                domain=domain,
                result=extraction_data,
                tenant_id=tenant_id
            )
            self.db.add(db_extraction_result)
            extraction_result = db_extraction_result

        # Update messaging_positioning table with LLM results
        if final_result.success and final_method.startswith("llm"):
            await self._update_messaging_positioning_from_llm(final_result.extracted_data, tenant_id)
        
        return extraction_result

    async def _update_messaging_positioning_from_llm(self, extracted_data: Dict[str, Any], tenant_id: int):
        """
        Update messaging_positioning table with results from LLM extraction.
        
        For each product in products_solutions, creates/updates a record with:
        - product_id = product_name (nullable for tenant-only records)
        - positioning = combination of positioning_statement and messaging_theme
        - context = all product fields as key-value pairs
        
        Args:
            extracted_data: LLM extraction result dictionary
            tenant_id: Tenant ID for the record
        """
        try:
            products_solutions = extracted_data.get('Products/Solutions Analysis', [])
            
            if not products_solutions:
                logger.info(f"No products_solutions found in LLM extraction for tenant {tenant_id}")
                return
            
            logger.info(f"Processing {len(products_solutions)} products for messaging positioning updates (tenant {tenant_id})")
            
            for product in products_solutions:
                if not isinstance(product, dict):
                    continue
                    
                product_name = product.get('product_name')
                if not product_name:
                    logger.warning("Skipping product without product_name")
                    continue

                positioning = ""
                if product.get('positioning_statement'):
                    positioning = product.get('positioning_statement')
                
                # Create context with all product fields (excluding product_name to avoid redundancy)
                context = {k: v for k, v in product.items() if k != 'product_name' and v is not None}
                
                # Update or create messaging_positioning record
                await self._upsert_messaging_positioning(
                    tenant_id=tenant_id,
                    product_id=product_name,
                    positioning=positioning,
                    context=context,
                    version=None,
                    updated_by='llm_extractor',
                )
                
                logger.info(f"Updated messaging positioning for product '{product_name}' (tenant {tenant_id})")
                
        except Exception as e:
            logger.error(f"Failed to update messaging_positioning from LLM results for tenant {tenant_id}: {e}")
            # Don't re-raise - this shouldn't fail the entire job

    async def _upsert_messaging_positioning(self, tenant_id: int, product_id: str, positioning: str, context: Dict[str, Any], version: Optional[int], updated_by: str):
        """
        Insert or update a messaging_positioning record using the new schema.
        
        With the new schema:
        - id is the primary key (auto-increment)
        - (tenant_id, product_id) has a unique constraint
        - product_id can be nullable
        
        Args:
            tenant_id: Tenant ID
            product_id: Product ID (product_name from LLM, can be None)
            positioning: Positioning statement
            context: Context dictionary with product details
        """
        try:
            # Check if record exists for this tenant_id + product_id combination
            existing = self.db.query(models.MessagingPositioning).filter(
                models.MessagingPositioning.tenant_id == tenant_id,
                models.MessagingPositioning.product_id == product_id
            ).first()
            
            if existing:
                # Update existing record
                existing.positioning = positioning
                existing.context = context
                logger.info(f"Updated existing messaging positioning record (ID: {existing.record_id}) for tenant {tenant_id}, product {product_id}")
            else:
                # Create new record
                new_record = models.MessagingPositioning(
                    tenant_id=tenant_id,
                    product_id=product_id,
                    positioning=positioning,
                    context=context,
                    updated_by=updated_by,
                    version=version
                )
                self.db.add(new_record)
                self.db.flush()  # Get the ID
                logger.info(f"Created new messaging positioning record (ID: {new_record.record_id}) for tenant {tenant_id}, product {product_id}")
                    
        except Exception as e:
            logger.error(f"Failed to upsert messaging_positioning record for tenant {tenant_id}, product {product_id}: {e}")
            raise

    async def _update_job_status(self, job_id: str, status: str, details: Dict[str, Any], tenant_id: int):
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
                        response=status_data,
                        tenant_id=tenant_id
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
                        response=status_data,
                        tenant_id=tenant_id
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