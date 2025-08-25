"""
Simple rule-based extractor for basic information extraction.
"""

import re
from typing import Dict, Any, Optional, List
from datetime import datetime
from dataclasses import dataclass

@dataclass
class ExtractionResult:
    """Result of rule-based extraction"""
    url: str
    success: bool
    extracted_data: Optional[Dict[str, Any]] = None
    justification: Optional[str] = None
    error_message: Optional[str] = None
    extraction_timestamp: Optional[datetime] = None

class RuleExtractor:
    """
    Simple rule-based extractor for basic information extraction.
    """
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """Initialize the rule extractor."""
        self.config = config or {}
    
    async def extract(self, raw_data: Dict[str, Any]) -> ExtractionResult:
        """Extract basic information using rules."""
        start_time = datetime.now()
        result = ExtractionResult(
            url=raw_data.get('url', ''),
            success=False,
            extraction_timestamp=start_time
        )
        
        try:
            content = raw_data.get('content', '')
            title = raw_data.get('title', '')
            
            if not content:
                result.error_message = "No content available for extraction"
                return result
            
            # Basic rule-based extraction
            extracted_data = {
                'company_name': title or 'Unknown',
                'basic_info': {
                    'title': title,
                    'content_length': len(content),
                    'has_contact_info': bool(re.search(r'\b(contact|email|phone|address)\b', content.lower())),
                    'has_pricing': bool(re.search(r'\b(price|cost|pricing|fee)\b', content.lower())),
                },
                'extraction_method': 'rule_based',
                'extraction_justification': 'Basic rule-based extraction completed'
            }
            
            result.success = True
            result.extracted_data = extracted_data
            result.justification = "Rule-based extraction completed"
            
        except Exception as e:
            result.error_message = f"Rule extraction failed: {str(e)}"
        
        return result
    
    async def extract_batch(self, raw_data_list: List[Dict[str, Any]], **kwargs) -> List[ExtractionResult]:
        """Extract from multiple raw data entries."""
        results = []
        for raw_data in raw_data_list:
            result = await self.extract(raw_data)
            results.append(result)
        return results

