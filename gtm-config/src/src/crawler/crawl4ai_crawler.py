# """
# Crawl4AI implementation of the base crawler interface.
# """

import asyncio
import random
from datetime import datetime
from typing import Dict, Any, Optional, List

from bs4 import BeautifulSoup
from crawl4ai import AsyncWebCrawler
from utils.logger import get_logger
from utils.domain_utils import (
    robust_domain_processing,
    normalize_domain,
    get_alternative_domain,
    validate_domain_format,
    construct_proper_url,
    sanitize_domain_for_logging
)

logger = get_logger(__name__)

# Advanced configuration availability check
try:
    from crawl4ai import BrowserConfig, CrawlerRunConfig, CacheMode

    ADVANCED_CONFIG_AVAILABLE = True
except ImportError:
    ADVANCED_CONFIG_AVAILABLE = False
    CrawlerRunConfig = None
    CacheMode = None

from .base_crawler import BaseCrawler, CrawlResult


class Crawl4AICrawler(BaseCrawler):
    """
    Crawl4AI implementation of the base crawler interface.
    Includes LLM extraction capabilities.
    """

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """Initialize Crawl4AI crawler."""
        super().__init__(config)

        # Extract configuration
        self.enable_stealth = config.get('enable_stealth', True)
        self.headless = config.get('headless', True)
        self.llm_provider = config.get('llm_provider', 'openai')
        self.model_name = config.get('model_name', 'gpt-3.5-turbo')
        self.temperature = config.get('temperature', 0.3)
        self.enable_llm_extraction = config.get('enable_llm_extraction', True)

        # Initialize components
        self.crawler = self._initialize_crawler()

    def _initialize_crawler(self):
        """Initialize Crawl4AI crawler with anti-detection."""
        try:
            if not ADVANCED_CONFIG_AVAILABLE:
                return AsyncWebCrawler()

            # Browser configuration
            user_agents = [
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            ]

            browser_config = BrowserConfig(
                browser_type='chromium',
                headless=self.headless,
                viewport_width=1920,
                viewport_height=1080,
                verbose=False,
                user_agent=random.choice(user_agents),
                use_persistent_context=False,
                user_data_dir=None,
                extra_args=[
                    "--disable-blink-features=AutomationControlled",
                    "--no-sandbox",
                    "--disable-dev-shm-usage",
                    "--disable-web-security",
                ]
            )

            crawler_config = CrawlerRunConfig(
                word_count_threshold=30,
                cache_mode=CacheMode.ENABLED,
                screenshot=False,
                wait_for=None,
                verbose=False,
                page_timeout=45000,
                js_code=[
                    "Object.defineProperty(navigator, 'webdriver', {get: () => undefined});",
                    "Object.defineProperty(navigator, 'plugins', {get: () => [1, 2, 3, 4, 5]});",
                ]
            )

            self.crawler_config_obj = crawler_config
            return AsyncWebCrawler(config=browser_config)

        except Exception as e:
            logger.error(f"Failed to initialize crawler: {e}", exc_info=True)
            return AsyncWebCrawler()

    async def crawl_url(self, url: str, **kwargs) -> CrawlResult:
        """Crawl a single URL using Crawl4AI with robust domain handling and enhanced strategy."""
        start_time = datetime.now()
        max_retries = kwargs.get('max_retries', 3)
        use_llm_extraction = kwargs.get('use_llm_extraction', self.enable_llm_extraction)
        enhanced_crawling = kwargs.get('enhanced_crawling', True)

        # Sanitize domain for logging
        safe_domain = sanitize_domain_for_logging(url)
        logger.info(f"Starting crawl for domain: {safe_domain}")

        # Robust domain processing with fallback
        primary_url, fallback_urls = robust_domain_processing(url)
        
        result = CrawlResult(
            url=primary_url,
            success=False,
            crawl_timestamp=start_time
        )

        # Remove enhanced_crawling from kwargs to avoid conflict
        kwargs_without_enhanced = {k: v for k, v in kwargs.items() if k != 'enhanced_crawling'}
        
        # Try primary URL first
        crawl_result = await self._robust_crawl_with_fallback(
            primary_url, fallback_urls, enhanced_crawling, **kwargs_without_enhanced
        )

        if crawl_result and crawl_result.success:
            result.success = True
            result.title = crawl_result.title
            result.content = crawl_result.content
            result.raw_html = crawl_result.raw_html
            result.metadata = crawl_result.metadata
            result.status_code = crawl_result.status_code
            logger.info(f"Successfully crawled domain: {safe_domain}")
        else:
            result.error_message = crawl_result.error_message if crawl_result else "Crawl failed"
            logger.error(f"Failed to crawl domain: {safe_domain}")

        return result

    async def _robust_crawl_with_fallback(self, primary_url: str, fallback_urls: List[str], enhanced_crawling: bool, **kwargs) -> CrawlResult:
        """
        Robust crawling with fallback to alternative domain formats.
        
        Args:
            primary_url: Primary URL to try first
            fallback_urls: List of fallback URLs to try if primary fails
            enhanced_crawling: Whether to use enhanced crawling strategy
            **kwargs: Additional crawling parameters
            
        Returns:
            CrawlResult with success or failure information
        """
        safe_primary = sanitize_domain_for_logging(primary_url)
        logger.info(f"Attempting primary URL: {safe_primary}")
        
        # Try primary URL first
        try:
            if enhanced_crawling:
                result = await self._enhanced_crawl_domain(primary_url, **kwargs)
            else:
                result = await self._single_page_crawl(primary_url, kwargs.get('max_retries', 3))
            
            if result and result.success:
                logger.info(f"Primary URL succeeded: {safe_primary}")
                return result
            else:
                logger.warning(f"Primary URL failed: {safe_primary}, trying fallbacks")
                
        except Exception as e:
            logger.warning(f"Primary URL exception: {safe_primary}, error: {str(e)}")
        
        # Try fallback URLs
        for fallback_url in fallback_urls:
            safe_fallback = sanitize_domain_for_logging(fallback_url)
            logger.info(f"Trying fallback URL: {safe_fallback}")
            
            try:
                if enhanced_crawling:
                    result = await self._enhanced_crawl_domain(fallback_url, **kwargs)
                else:
                    result = await self._single_page_crawl(fallback_url, kwargs.get('max_retries', 2))
                
                if result and result.success:
                    logger.info(f"Fallback URL succeeded: {safe_fallback}")
                    return result
                else:
                    logger.warning(f"Fallback URL failed: {safe_fallback}")
                    
            except Exception as e:
                logger.warning(f"Fallback URL exception: {safe_fallback}, error: {str(e)}")
                continue
        
        # All attempts failed
        logger.error(f"All domain variants failed for: {safe_primary}")
        return CrawlResult(
            url=primary_url,
            success=False,
            error_message=f"All domain variants failed. Tried: {safe_primary} and {len(fallback_urls)} fallbacks"
        )

    async def _enhanced_crawl_domain(self, base_url: str, **kwargs) -> CrawlResult:
        """Enhanced crawling strategy that crawls multiple relevant pages with proper limits and error handling."""
        try:
            # Step 1: Crawl homepage to identify relevant pages
            homepage_result = await self._single_page_crawl(base_url, kwargs.get('max_retries', 3))
            if not homepage_result.success:
                logger.warning(f"Homepage crawl failed for {base_url}: {homepage_result.error_message}")
                return homepage_result

            # Step 2: Extract links to relevant pages
            relevant_pages = self._extract_relevant_links(homepage_result.raw_html, base_url)
            logger.info(f"Found {len(relevant_pages)} relevant pages for {base_url}")
            
            # Step 3: Crawl relevant pages with strict limits
            max_additional_pages = kwargs.get('max_additional_pages', 3)  # Reduced from 5 to 3
            additional_pages = relevant_pages[:max_additional_pages]
            
            all_content = [homepage_result.content]
            all_titles = [homepage_result.title]
            failed_pages = []
            
            # Crawl additional pages with individual error handling
            if additional_pages:
                logger.info(f"Crawling {len(additional_pages)} additional pages for {base_url}")
                for page_url in additional_pages:
                    try:
                        # Use single page crawl directly to avoid loops
                        page_result = await self._single_page_crawl(page_url, max_retries=2)  # Reduced retries
                        
                        if page_result.success and page_result.content:
                            all_content.append(page_result.content)
                            all_titles.append(page_result.title)
                            logger.info(f"Successfully crawled: {page_url}")
                        else:
                            failed_pages.append(page_url)
                            logger.warning(f"Failed to crawl {page_url}: {page_result.error_message}")
                            
                    except Exception as e:
                        failed_pages.append(page_url)
                        logger.warning(f"Exception while crawling {page_url}: {str(e)}")
                        continue

            # Step 4: Combine content intelligently
            combined_content = self._combine_content(all_content, all_titles)
            
            # Create enhanced result with failure information
            enhanced_result = CrawlResult(
                url=base_url,
                success=True,
                title=homepage_result.title,
                content=combined_content,
                raw_html=homepage_result.raw_html,  # Keep homepage HTML as primary
                metadata={
                    **homepage_result.metadata,
                    "pages_crawled": len(all_content),
                    "total_pages_attempted": len(additional_pages) + 1,
                    "failed_pages": failed_pages,
                    "enhanced_crawling": True,
                    "crawl_note": f"Successfully crawled {len(all_content)} pages. Failed to retrieve information from {len(failed_pages)} pages at this moment."
                },
                status_code=homepage_result.status_code
            )
            
            if failed_pages:
                logger.info(f"Enhanced crawling completed for {base_url}. Failed pages: {failed_pages}")
            
            return enhanced_result

        except Exception as e:
            logger.error(f"Enhanced crawling failed for {base_url}: {e}")
            return CrawlResult(
                url=base_url,
                success=False,
                error_message=f"Enhanced crawling failed: {str(e)}"
            )

    def _extract_relevant_links(self, html: str, base_url: str) -> List[str]:
        """Intelligently extract links to pages containing messaging and positioning data for different products."""
        try:
            soup = BeautifulSoup(html, 'html.parser')
            relevant_links = []
            seen_urls = set()  # Prevent duplicate URLs
            
            # Tier 1: High-priority pages for messaging and positioning
            tier1_keywords = [
                'product', 'products', 'solution', 'solutions', 'platform', 'software',
                'service', 'services', 'offering', 'offerings', 'technology', 'tech'
            ]
            
            # Tier 2: Pages with customer proof points and positioning
            tier2_keywords = [
                'customer', 'customers', 'testimonial', 'testimonials', 'case-study', 'case-studies',
                'success-story', 'success-stories', 'client', 'clients', 'roi', 'results',
                'benefits', 'value', 'advantage', 'advantages', 'differentiator', 'differentiators'
            ]
            
            # Tier 3: Company and market positioning
            tier3_keywords = [
                'about', 'company', 'mission', 'vision', 'story', 'leadership', 'team',
                'industry', 'market', 'competitive', 'competition', 'positioning',
                'messaging', 'brand', 'value-proposition', 'value-propositions'
            ]
            
            # Tier 4: Supporting content
            tier4_keywords = [
                'features', 'capabilities', 'pricing', 'demo', 'trial', 'contact',
                'support', 'help', 'resources', 'whitepaper', 'whitepapers', 'webinar'
            ]
            
            # Keywords to avoid (likely to cause loops or irrelevant content)
            avoid_keywords = [
                'login', 'signup', 'register', 'admin', 'dashboard', 'api', 'docs',
                'privacy', 'terms', 'cookie', 'sitemap', 'xml', 'rss', 'feed',
                'search', 'filter', 'sort', 'page', 'pagination', 'blog', 'news',
                'career', 'careers', 'job', 'jobs', 'press', 'media'
            ]
            
            # Find all links with enhanced scoring
            link_scores = []
            
            for link in soup.find_all('a', href=True):
                href = link.get('href', '').lower()
                link_text = link.get_text().lower().strip()
                
                # Skip if contains avoid keywords
                if any(keyword in href or keyword in link_text for keyword in avoid_keywords):
                    continue
                
                # Calculate tier-based score
                score = 0
                tier1_matches = sum(1 for keyword in tier1_keywords if keyword in href or keyword in link_text)
                tier2_matches = sum(1 for keyword in tier2_keywords if keyword in href or keyword in link_text)
                tier3_matches = sum(1 for keyword in tier3_keywords if keyword in href or keyword in link_text)
                tier4_matches = sum(1 for keyword in tier4_keywords if keyword in href or keyword in link_text)
                
                # Weighted scoring: Tier 1 gets highest priority
                score = (tier1_matches * 10) + (tier2_matches * 8) + (tier3_matches * 6) + (tier4_matches * 4)
                
                # Bonus for exact matches in URL path
                if any(keyword in href.split('/') for keyword in tier1_keywords):
                    score += 5
                
                # Bonus for descriptive link text
                if len(link_text) > 10 and any(keyword in link_text for keyword in tier1_keywords + tier2_keywords):
                    score += 3
                
                # Penalty for very short or generic link text
                if len(link_text) < 3 or link_text in ['click', 'here', 'more', 'read', 'learn']:
                    score -= 2
                
                if score > 0:
                    # Convert relative URLs to absolute
                    if href.startswith('/'):
                        full_url = f"{base_url.rstrip('/')}{href}"
                    elif href.startswith('http'):
                        full_url = href
                    else:
                        continue
                    
                    # Only include links from the same domain and not already seen
                    if (base_url in full_url and 
                        full_url not in seen_urls and 
                        full_url != base_url and  # Don't crawl the same page
                        not full_url.endswith(('.pdf', '.jpg', '.png', '.gif', '.css', '.js', '.zip', '.doc', '.docx'))):  # Skip files
                        
                        link_scores.append((full_url, score, link_text))
                        seen_urls.add(full_url)
            
            # Sort by score (highest first) and select top pages
            link_scores.sort(key=lambda x: x[1], reverse=True)
            
            # Select diverse pages: prioritize different tiers
            selected_links = []
            tier1_selected = 0
            tier2_selected = 0
            tier3_selected = 0
            
            for url, score, link_text in link_scores:
                if len(selected_links) >= 5:  # We want 5 additional pages (6 total)
                    break
                
                # Check which tier this URL belongs to
                url_lower = url.lower()
                link_text_lower = link_text.lower()
                
                is_tier1 = any(keyword in url_lower or keyword in link_text_lower for keyword in tier1_keywords)
                is_tier2 = any(keyword in url_lower or keyword in link_text_lower for keyword in tier2_keywords)
                is_tier3 = any(keyword in url_lower or keyword in link_text_lower for keyword in tier3_keywords)
                
                # Ensure diversity in page selection
                if is_tier1 and tier1_selected < 3:  # Max 3 product/solution pages
                    selected_links.append(url)
                    tier1_selected += 1
                    logger.info(f"Selected Tier 1 page: {url} (score: {score})")
                elif is_tier2 and tier2_selected < 2:  # Max 2 customer proof pages
                    selected_links.append(url)
                    tier2_selected += 1
                    logger.info(f"Selected Tier 2 page: {url} (score: {score})")
                elif is_tier3 and tier3_selected < 1:  # Max 1 company positioning page
                    selected_links.append(url)
                    tier3_selected += 1
                    logger.info(f"Selected Tier 3 page: {url} (score: {score})")
                elif len(selected_links) < 5:  # Fill remaining slots with high-scoring pages
                    selected_links.append(url)
                    logger.info(f"Selected additional page: {url} (score: {score})")
            
            logger.info(f"Intelligently selected {len(selected_links)} pages for messaging/positioning analysis")
            logger.info(f"Tier distribution: {tier1_selected} product pages, {tier2_selected} customer pages, {tier3_selected} company pages")
            
            return selected_links
            
        except Exception as e:
            logger.error(f"Failed to extract relevant links from {base_url}: {e}")
            return []

    def _combine_content(self, contents: List[str], titles: List[str]) -> str:
        """Intelligently combine content from multiple pages for messaging and positioning analysis."""
        try:
            combined = []
            
            # Add homepage content first with enhanced structure
            if contents:
                homepage_content = contents[0]
                combined.append(f"# COMPANY HOMEPAGE - OVERVIEW\n{homepage_content}")
            
            # Add additional pages with structured categorization
            for i, (content, title) in enumerate(zip(contents[1:], titles[1:]), 1):
                if content and len(content.strip()) > 100:  # Only add substantial content
                    # Categorize page type based on title and content
                    page_type = self._categorize_page_type(title, content)
                    combined.append(f"\n# {page_type.upper()} - {title}\n{content}")
            
            # Combine and limit total length (increased for enhanced crawling)
            full_content = "\n\n".join(combined)
            max_length = 30000  # Increased for better coverage of messaging/positioning data
            
            if len(full_content) > max_length:
                # Prioritize homepage content and truncate intelligently
                homepage_content = contents[0] if contents else ""
                remaining_length = max_length - len(homepage_content) - 2000  # Reserve more space for homepage
                
                additional_content = full_content[len(homepage_content):remaining_length]
                full_content = homepage_content + "\n\n" + additional_content + "\n\n[Content truncated for length]"
            
            return full_content
            
        except Exception as e:
            logger.error(f"Failed to combine content: {e}")
            return contents[0] if contents else ""
    
    def _categorize_page_type(self, title: str, content: str) -> str:
        """Categorize page type for better content organization."""
        title_lower = title.lower()
        content_lower = content.lower()
        
        # Product/Solution pages
        if any(keyword in title_lower or keyword in content_lower[:500] for keyword in 
               ['product', 'solution', 'platform', 'software', 'service', 'offering']):
            return "PRODUCT/SOLUTION"
        
        # Customer proof pages
        if any(keyword in title_lower or keyword in content_lower[:500] for keyword in 
               ['customer', 'testimonial', 'case study', 'success story', 'client', 'roi']):
            return "CUSTOMER PROOF"
        
        # Company positioning pages
        if any(keyword in title_lower or keyword in content_lower[:500] for keyword in 
               ['about', 'company', 'mission', 'vision', 'story', 'leadership', 'positioning']):
            return "COMPANY POSITIONING"
        
        # Features/Capabilities pages
        if any(keyword in title_lower or keyword in content_lower[:500] for keyword in 
               ['feature', 'capability', 'benefit', 'advantage', 'differentiator']):
            return "FEATURES/CAPABILITIES"
        
        # Default categorization
        return "ADDITIONAL CONTENT"

    async def _single_page_crawl(self, url: str, max_retries: int) -> CrawlResult:
        """Enhanced single-page crawling logic with robust error handling."""
        start_time = datetime.now()
        safe_url = sanitize_domain_for_logging(url)
        
        result = CrawlResult(
            url=url,
            success=False,
            crawl_timestamp=start_time
        )

        # Validate URL format
        if not validate_domain_format(url):
            result.error_message = f"Invalid domain format: {safe_url}"
            logger.error(f"Invalid domain format: {safe_url}")
            return result

        # Crawling with retry logic and enhanced error handling
        crawl_result = None
        last_error = None
        
        for attempt in range(max_retries):
            try:
                logger.info(f"Crawl attempt {attempt + 1}/{max_retries} for: {safe_url}")
                
                crawl_params = {
                    "url": url,
                    "screenshot": False,
                    "bypass_cache": True,
                    "wait_for": "body",
                    "wait_for_images": False,
                    "wait_for_network_idle": True,
                }

                crawl_result = await self.crawler.arun(**crawl_params)

                if crawl_result and crawl_result.success:
                    logger.info(f"Crawl succeeded on attempt {attempt + 1} for: {safe_url}")
                    break
                else:
                    last_error = f"Status code: {getattr(crawl_result, 'status_code', 'Unknown')}"
                    logger.warning(f"Crawl attempt {attempt + 1} failed for {safe_url}: {last_error}")

            except Exception as e:
                last_error = str(e)
                logger.warning(f"Crawl attempt {attempt + 1} exception for {safe_url}: {last_error}")
                
                if attempt == max_retries - 1:
                    result.error_message = f"All attempts failed: {last_error}"
                    logger.error(f"All crawl attempts failed for {safe_url}: {last_error}")
                    return result
                
                # Exponential backoff
                await asyncio.sleep(1 + (attempt * 2))

        if crawl_result and crawl_result.success:
            result.success = True

            # Extract content with error handling
            try:
                if crawl_result.html:
                    soup = BeautifulSoup(crawl_result.html, 'html.parser')
                    result.title = soup.find('title').get_text().strip() if soup.find('title') else ""
                    result.raw_html = crawl_result.html

                    # Clean up text
                    for script in soup(["script", "style"]):
                        script.decompose()
                    text = ' '.join(filter(None, (line.strip() for line in soup.get_text().splitlines())))
                    result.content = text[:10000] + "..." if len(text) > 10000 else text
                else:
                    logger.warning(f"No HTML content received for: {safe_url}")
                    result.error_message = "No HTML content received"
                    return result

            except Exception as e:
                logger.error(f"Error extracting content from {safe_url}: {str(e)}")
                result.error_message = f"Content extraction failed: {str(e)}"
                return result

            # Metadata with enhanced information
            result.metadata = {
                "status_code": crawl_result.status_code,
                "content_length": len(crawl_result.html) if crawl_result.html else 0,
                "processing_time": (datetime.now() - start_time).total_seconds(),
                "attempts": attempt + 1,
                "final_url": getattr(crawl_result, 'final_url', url),
            }
            result.status_code = crawl_result.status_code

        else:
            result.error_message = f"Crawl failed: {last_error or 'Unknown error'}"

        return result

    async def crawl_urls(self, urls: List[str], **kwargs) -> List[CrawlResult]:
        """Crawl multiple URLs concurrently."""
        max_concurrent = kwargs.get('max_concurrent', 3)
        semaphore = asyncio.Semaphore(max_concurrent)

        async def crawl_with_semaphore(url: str) -> CrawlResult:
            async with semaphore:
                return await self.crawl_url(url, **kwargs)

        tasks = [crawl_with_semaphore(url) for url in urls]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        processed_results = []
        for i, res in enumerate(results):
            if isinstance(res, Exception):
                processed_results.append(CrawlResult(
                    url=urls[i],
                    success=False,
                    error_message=str(res)
                ))
            else:
                processed_results.append(res)

        return processed_results

    def get_crawler_info(self) -> Dict[str, Any]:
        """Get information about this crawler implementation."""
        return {
            "name": "Crawl4AI Crawler",
            "version": "1.0.0",
            "provider": "Crawl4AI",
            "features": [
                "anti_detection",
                "concurrent_crawling",
                "retry_logic"
            ],
            "llm_provider": self.llm_provider,
            "advanced_config": ADVANCED_CONFIG_AVAILABLE
        }

    def get_supported_features(self) -> List[str]:
        """Get list of features supported by this crawler."""
        return ['basic_crawling', 'anti_detection', 'concurrent_crawling']
