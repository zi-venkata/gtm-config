"""
PostgreSQL storage implementation for crawl results.
"""

import asyncio
from typing import Dict, Any, Optional, List
from datetime import datetime
from sqlalchemy.orm import Session

from .base_storage import BaseStorage, StoredData
from ..dao.models import CrawlResult, ExtractionResult
from ..service import crud
from ..dao import schemas


class PostgresStorage(BaseStorage):
    """
    PostgreSQL storage implementation for crawl results.
    """
    
    def __init__(self, db_session: Session, config: Optional[Dict[str, Any]] = None):
        """Initialize PostgreSQL storage with database session."""
        super().__init__(config)
        self.db = db_session
    
    async def store_crawl_data(self, data: StoredData) -> str:
        """Store crawl data in PostgreSQL."""
        # Create crawl result
        crawl_result_data = schemas.CrawlResultCreate(
            url=data.url,
            job_id=data.metadata.get('job_id') if data.metadata else None,
            title=data.raw_data.get('title') if data.raw_data else None,
            content=data.raw_data.get('content') if data.raw_data else None,
            raw_html=data.raw_data.get('raw_html') if data.raw_data else None,
            status_code=data.metadata.get('status_code') if data.metadata else None,
            metadata=data.metadata
        )
        
        db_crawl_result = crud.create_crawl_result(self.db, crawl_result_data)
        return str(db_crawl_result.id)
    
    async def get_crawl_data(self, url: str) -> Optional[StoredData]:
        """Retrieve crawl data by URL from PostgreSQL."""
        crawl_results = crud.get_crawl_results_by_url(self.db, url)
        if not crawl_results:
            return None
        
        # Get the latest result
        latest_result = max(crawl_results, key=lambda x: x.created_at)
        
        return StoredData(
            id=str(latest_result.id),
            url=latest_result.url,
            raw_data={
                'title': latest_result.title,
                'content': latest_result.content,
                'raw_html': latest_result.raw_html,
                'metadata': latest_result.metadata
            },
            extracted_data=None,  # Will be populated separately
            metadata=latest_result.metadata,
            created_at=latest_result.created_at,
            updated_at=latest_result.updated_at
        )
    
    async def update_extracted_data(self, url: str, extracted_data: Dict[str, Any]) -> bool:
        """Update extracted data for a URL in PostgreSQL."""
        # Create extraction result
        extraction_result_data = schemas.ExtractionResultCreate(
            url=url,
            job_id=extracted_data.get('job_id'),
            extracted_data=extracted_data.get('extracted_data'),
            justification=extracted_data.get('justification'),
            extraction_method=extracted_data.get('extraction_method'),
            error_message=extracted_data.get('error_message')
        )
        
        try:
            crud.create_extraction_result(self.db, extraction_result_data)
            return True
        except Exception:
            return False
    
    async def list_urls(self, limit: int = 100) -> List[str]:
        """List stored URLs from PostgreSQL."""
        # This would need to be implemented in crud.py
        # For now, return empty list
        return []
    
    async def delete_data(self, url: str) -> bool:
        """Delete data for a URL from PostgreSQL."""
        # This would need to be implemented in crud.py
        # For now, return False
        return False