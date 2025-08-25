"""
Abstract base crawler interface for easy swapping between different crawling services.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime
from typing import List, Dict, Any, Optional


@dataclass
class CrawlResult:
    """Standardized crawl result that all crawlers must return."""
    url: str
    success: bool
    title: Optional[str] = None
    content: Optional[str] = None
    raw_html: Optional[str] = None
    screenshot_path: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None
    error_message: Optional[str] = None
    crawl_timestamp: Optional[datetime] = None
    status_code: Optional[int] = None


class BaseCrawler(ABC):
    """
    Abstract base crawler that defines the interface all crawlers must implement.
    """

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """Initialize crawler with configuration."""
        self.config = config or {}

    @abstractmethod
    async def crawl_url(self, url: str, **kwargs) -> CrawlResult:
        """Crawl a single URL and return standardized result."""
        pass

    @abstractmethod
    async def crawl_urls(self, urls: List[str], **kwargs) -> List[CrawlResult]:
        """Crawl multiple URLs and return standardized results."""
        pass

    @abstractmethod
    def get_crawler_info(self) -> Dict[str, Any]:
        """Get information about the crawler implementation."""
        pass

    @staticmethod
    def validate_url(url: str) -> bool:
        """Validate if URL is supported by this crawler."""
        return url.startswith(('http://', 'https://'))

    @staticmethod
    def get_supported_features() -> List[str]:
        """Get list of features supported by this crawler."""
        return ['basic_crawling']
