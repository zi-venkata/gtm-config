# """
# Crawl4AI implementation of the base crawler interface.
# """

import asyncio
import random
from datetime import datetime
from typing import Dict, Any, Optional, List

from bs4 import BeautifulSoup
from crawl4ai import AsyncWebCrawler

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
            print(f"❌ Failed to initialize crawler: {e}")
            return AsyncWebCrawler()

    async def crawl_url(self, url: str, **kwargs) -> CrawlResult:
        """Crawl a single URL using Crawl4AI."""
        start_time = datetime.now()
        max_retries = kwargs.get('max_retries', 3)
        use_llm_extraction = kwargs.get('use_llm_extraction', self.enable_llm_extraction)

        result = CrawlResult(
            url=url,
            success=False,
            crawl_timestamp=start_time
        )

        # Crawling with retry logic
        crawl_result = None
        for attempt in range(max_retries):
            try:
                crawl_params = {
                    "url": url,
                    "screenshot": False,
                    "bypass_cache": True,
                    "wait_for": "body",
                    "wait_for_images": False,
                    "wait_for_network_idle": True,
                }

                crawl_result = await self.crawler.arun(**crawl_params)

                if crawl_result.success:
                    break

            except Exception as e:
                if attempt == max_retries - 1:
                    result.error_message = f"All attempts failed: {str(e)}"
                    return result
                await asyncio.sleep(1 + attempt)

        if crawl_result and crawl_result.success:
            result.success = True

            # Extract content
            if crawl_result.html:
                soup = BeautifulSoup(crawl_result.html, 'html.parser')
                result.title = soup.find('title').get_text().strip() if soup.find('title') else ""
                result.raw_html = crawl_result.html

                # Clean up text
                for script in soup(["script", "style"]):
                    script.decompose()
                text = ' '.join(filter(None, (line.strip() for line in soup.get_text().splitlines())))
                result.content = text[:10000] + "..." if len(text) > 10000 else text

            # Metadata
            result.metadata = {
                "status_code": crawl_result.status_code,
                "content_length": len(crawl_result.html) if crawl_result.html else 0,
                "processing_time": (datetime.now() - start_time).total_seconds(),
            }
            result.status_code = crawl_result.status_code

        else:
            result.error_message = f"Crawl failed: {getattr(crawl_result, 'status_code', 'Unknown error')}"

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
