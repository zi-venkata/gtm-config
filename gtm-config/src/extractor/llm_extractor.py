"""
LLM-based extractor for business insights.
"""

import os
import json
import asyncio
from typing import Dict, Any, Optional, List
from datetime import datetime
from dataclasses import dataclass

# LangChain imports
try:
    from langchain_openai import ChatOpenAI
    from langchain_anthropic import ChatAnthropic
    from langchain_core.prompts import ChatPromptTemplate
    from langchain_core.output_parsers import JsonOutputParser
    from pydantic import BaseModel, Field
    from typing import List as TypeList
    LANGCHAIN_AVAILABLE = True
except ImportError:
    LANGCHAIN_AVAILABLE = False

@dataclass
class ExtractionResult:
    """Result of message extraction"""
    url: str
    success: bool
    extracted_data: Optional[Dict[str, Any]] = None
    justification: Optional[str] = None
    error_message: Optional[str] = None
    extraction_timestamp: Optional[datetime] = None

class LLMExtractor:
    """
    LLM-based extractor for business insights and messaging analysis.
    """
    
    def __init__(self, llm_provider: str = 'openai', model_name: str = 'gpt-3.5-turbo', temperature: float = 0.3):
        """Initialize the LLM extractor."""
        self.llm_provider = llm_provider
        self.model_name = model_name
        self.temperature = temperature
        self.langchain_llm = None
        
        if LANGCHAIN_AVAILABLE:
            self._initialize_langchain()
        else:
            print("❌ LangChain not available - extraction will fail")
    
    def _initialize_langchain(self):
        """Initialize LangChain with the specified LLM provider."""
        try:
            if self.llm_provider == 'openai':
                api_key = os.getenv('OPENAI_API_KEY')
                if api_key:
                    self.langchain_llm = ChatOpenAI(
                        model=self.model_name,
                        temperature=self.temperature,
                        api_key=api_key
                    )
            elif self.llm_provider == 'anthropic':
                api_key = os.getenv('ANTHROPIC_API_KEY')
                if api_key:
                    self.langchain_llm = ChatAnthropic(
                        model_name=self.model_name,
                        temperature=self.temperature,
                        api_key=api_key
                    )
        except Exception as e:
            print(f"❌ Failed to initialize LangChain: {e}")
            self.langchain_llm = None
    
    async def extract(self, raw_data: Dict[str, Any]) -> ExtractionResult:
        """Extract business insights from raw crawl data."""
        start_time = datetime.now()
        result = ExtractionResult(
            url=raw_data.get('url', ''),
            success=False,
            extraction_timestamp=start_time
        )
        
        if not self.langchain_llm:
            result.error_message = "LangChain LLM not initialized"
            return result
        
        try:
            # Get content from raw data
            content = raw_data.get('content', '')
            title = raw_data.get('title', '')
            url = raw_data.get('url', '')
            
            if not content:
                result.error_message = "No content available for extraction"
                return result
            
            # Prepare text for analysis
            text = f"Title: {title}\n\nContent: {content}"
            text = text[:8000] + "..." if len(text) > 8000 else text
            
            # Create extraction prompt
            prompt = ChatPromptTemplate.from_template("""
            Analyze this website content and extract business insights for competitive intelligence.
            
            URL: {url}
            Content: {content}
            
            Extract the following information in JSON format:
            
            1. Company Analysis:
               - business_type: Primary business model
               - primary_industry: Main industry vertical
               - target_markets: List of target customer segments (max 5)
               - core_offerings: Main products/services (max 5)
            
            2. Messaging Categories (max 5):
               - category_name: Specific messaging theme
               - key_messaging: Primary message (max 200 chars)
               - value_propositions: Value propositions (max 3)
               - target_audience: Target audience (max 100 chars)
            
            3. Positioning Insights:
               - market_position: Market position
               - key_differentiators: Key differentiators (max 3)
               - brand_voice: Brand voice (max 50 chars)
            
            4. Extraction Justification: Brief explanation of analysis (max 500 chars)
            
            Focus on business-specific insights, not generic categories. Base analysis on the company's actual business model and offerings.
            
            Return valid JSON only.
            """)
            
            # Create output parser
            output_parser = JsonOutputParser()
            
            # Create chain
            chain = prompt | self.langchain_llm | output_parser
            
            # Extract insights
            extracted_data = await chain.ainvoke({
                "url": url,
                "content": text
            })
            
            result.success = True
            result.extracted_data = extracted_data
            result.justification = extracted_data.get('extraction_justification', 'Analysis completed successfully')
            
        except Exception as e:
            result.error_message = f"Extraction failed: {str(e)}"
        
        return result
    
    async def extract_batch(self, raw_data_list: List[Dict[str, Any]], max_concurrent: int = 3) -> List[ExtractionResult]:
        """Extract messages from multiple raw data entries concurrently."""
        semaphore = asyncio.Semaphore(max_concurrent)
        
        async def extract_with_semaphore(raw_data: Dict[str, Any]) -> ExtractionResult:
            async with semaphore:
                return await self.extract(raw_data)
        
        tasks = [extract_with_semaphore(raw_data) for raw_data in raw_data_list]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        processed_results = []
        for i, res in enumerate(results):
            if isinstance(res, Exception):
                processed_results.append(ExtractionResult(
                    url=raw_data_list[i].get('url', ''),
                    success=False,
                    error_message=str(res)
                ))
            else:
                processed_results.append(res)
        
        return processed_results
