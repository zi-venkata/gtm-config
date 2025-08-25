"""
LLM-based extractor for business insights.
"""

import os
import json
from sqlalchemy.orm import Session
from src.crawler.crawl_util import get_default_instruction
import logging
from typing import Dict, Any, Optional
from langchain_openai import ChatOpenAI

logger = logging.getLogger(__name__)


logger = logging.getLogger(__name__)

class LLMExtractor:
    """LLM-based content extractor using OpenAI's GPT models."""

    def __init__(self, api_key: Optional[str] = None, model: str = "gpt-3.5-turbo", temperature: float = 0.3, db_session: Session=None):
        """
        Initialize LLM extractor.

        Args:
            api_key: OpenAI API key (defaults to OPENAI_API_KEY env var)
            model: GPT model to use
            temperature: Model temperature for creativity control
        """
        self.api_key = api_key or os.getenv("OPENAI_API_KEY")
        if not self.api_key:
            raise ValueError("OpenAI API key is required. Set OPENAI_API_KEY environment variable or pass api_key parameter.")
        self.temperature = temperature
        self.template = None
        self.db_session = db_session
        self.model = model
        self.llm = ChatOpenAI(
            openai_api_key=self.api_key,
            model_name=self.model,
            temperature=self.temperature
        )
        logger.info(f"LLM Extractor initialized with model: {self.model}")


    def extract(self, url: str, content: str, **kwargs) -> Dict[str, Any]:
        """
        Extract business insights from content using LLM.
        
        Args:
            url: Source URL
            content: HTML content to analyze
            **kwargs: Additional extraction parameters

        Returns:
            Extracted insights as dictionary
        """
        try:
            # Use default template
            template = get_default_instruction(self.db_session)

            # Prepare messages
            messages = template.format_messages(url=url, content=content)

            # Get LLM response
            response = self.llm.invoke(messages)
            
            # Parse JSON response
            try:
                result = json.loads(response.content)
                logger.info(f"Successfully extracted insights from {url}")
                return result
            except json.JSONDecodeError as e:
                logger.error(f"Failed to parse LLM response as JSON: {e}")
                logger.error(f"Raw response: {response.content}")
                return {
                    "error": "Failed to parse LLM response",
                    "raw_response": response.content
                }

        except Exception as e:
            logger.error(f"LLM extraction failed for {url}: {e}")
            return {
                "error": f"LLM extraction failed: {str(e)}"
            }
