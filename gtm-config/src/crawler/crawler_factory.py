"""
Crawler factory for easy instantiation and swapping of different crawler implementations.
"""

from typing import Dict, Any, Optional, List
from .base_crawler import BaseCrawler
from .crawl4ai_crawler import Crawl4AICrawler
from .raw_crawler import RawCrawler

class CrawlerFactory:
    """
    Factory class for creating different crawler implementations.
    """
    
    _crawlers = {
        'crawl4ai': Crawl4AICrawler,
        'raw': RawCrawler,
        # Add more crawlers here as they're implemented
        # 'scrapy': ScrapyCrawler,
        # 'selenium': SeleniumCrawler,
        # 'external_api': ExternalAPICrawler,
    }
    
    @classmethod
    def create_crawler(cls, crawler_type: str, config: Optional[Dict[str, Any]] = None) -> BaseCrawler:
        """
        Create a crawler instance based on type.
        
        Args:
            crawler_type: Type of crawler ('crawl4ai', 'raw', etc.)
            config: Configuration dictionary for the crawler
            
        Returns:
            BaseCrawler instance
            
        Raises:
            ValueError: If crawler type is not supported
        """
        if crawler_type not in cls._crawlers:
            available = list(cls._crawlers.keys())
            raise ValueError(f"Unsupported crawler type: {crawler_type}. Available: {available}")
        
        crawler_class = cls._crawlers[crawler_type]
        return crawler_class(config or {})
    
    @classmethod
    def get_available_crawlers(cls) -> List[str]:
        """Get list of available crawler types."""
        return list(cls._crawlers.keys())
    
    @classmethod
    def register_crawler(cls, name: str, crawler_class: type):
        """Register a new crawler type."""
        if not issubclass(crawler_class, BaseCrawler):
            raise ValueError(f"Crawler class must inherit from BaseCrawler")
        cls._crawlers[name] = crawler_class
