from enum import Enum
from typing import Dict, List, Any, Optional

from pydantic import BaseModel, Field, model_validator, field_validator, root_validator
from sqlalchemy import TypeDecorator, JSON

from crawler.crawler_factory import CrawlerFactory

from utils.logger import get_logger

logger = get_logger(__name__)

class CrawlerType(str, Enum):
    CRAWL4AI = "crawl4ai"
    SELENIUM = "selenium"
    PLAYWRIGHT = "playwright"
    # Add other crawler types as needed


class ExtractionMethod(str, Enum):
    LLM = "llm"
    RULE = "rule"


class LLMProvider(str, Enum):
    OPENAI = "openai"
    ANTHROPIC = "anthropic"
    COHERE = "cohere"
    HUGGINGFACE = "huggingface"


class CrawlerConfig(BaseModel):
    """Crawler configuration with validation and defaults"""
    type: CrawlerType = Field(default=CrawlerType.CRAWL4AI, description="Type of crawler to use")
    settings: Dict[str, Any] = Field(default_factory=dict, description="Crawler-specific settings")

    @field_validator('type', mode='before', check_fields=True)
    def validate_crawler_type(cls, v):
        """Validate crawler type against available crawlers"""
        if v is None:
            return CrawlerType.CRAWL4AI

        if isinstance(v, str):
            # Check against available crawlers from factory
            try:
                available_crawlers = CrawlerFactory.get_available_crawlers()
                if v not in available_crawlers:
                    logger.warning(f"Invalid crawler type '{v}', using '{CrawlerType.CRAWL4AI.value}'")
                    return CrawlerType.CRAWL4AI
                return CrawlerType(v)
            except (NameError, AttributeError):
                # If CrawlerFactory is not available, validate against enum
                try:
                    return CrawlerType(v)
                except ValueError:
                    logger.warning(f"Invalid crawler type '{v}', using '{CrawlerType.CRAWL4AI.value}'")
                    return CrawlerType.CRAWL4AI
        return v

    @field_validator('settings')
    def validate_settings(cls, v):
        """Ensure settings is a dictionary"""
        if v is None:
            return {}
        if not isinstance(v, dict):
            logger.warning("Crawler settings must be a dictionary, using empty dict")
            return {}
        return v


class LLMConfig(BaseModel):
    """LLM configuration with validation and constraints"""
    provider: LLMProvider = Field(default=LLMProvider.OPENAI, description="LLM provider")
    model: str = Field(default="gpt-3.5-turbo", description="Model name")
    temperature: float = Field(default=0.3, description="Model temperature for response randomness", ge=0.0, le=1.0)
    max_tokens: Optional[int] = Field(None, description="Maximum tokens in response", gt=0)
    timeout: int = Field(default=30, description="Request timeout in seconds", gt=0)

    @field_validator('provider', mode = 'before', check_fields=True)
    def validate_provider(cls, v):
        """Validate LLM provider"""
        if v is None:
            return LLMProvider.OPENAI

        if isinstance(v, str):
            try:
                return LLMProvider(v.lower())
            except ValueError:
                valid_providers = [provider.value for provider in LLMProvider]
                logger.warning(
                    f"Invalid LLM provider '{v}', must be one of {valid_providers}. Using '{LLMProvider.OPENAI.value}'")
                return LLMProvider.OPENAI
        return v


    @field_validator('temperature',mode='before')
    def clamp_temperature(cls, v):
        """Ensure temperature is within valid range"""
        if v is None:
            return 0.3
        try:
            temp = float(v)
            clamped = max(0.0, min(1.0, temp))
            if clamped != temp:
                logger.warning(f"Temperature {temp} clamped to {clamped}")
            return clamped
        except (ValueError, TypeError):
            logger.warning(f"Invalid temperature value '{v}', using default 0.3")
            return 0.3

    @field_validator('model', mode='before')
    def validate_model(cls, v):
        """Validate model name"""
        if v is None or v == "":
            return "gpt-3.5-turbo"
        return str(v)


class RuleConfig(BaseModel):
    """Rule-based extraction configuration"""
    selectors: Dict[str, str] = Field(default_factory=dict, description="CSS selectors for data extraction")
    patterns: Dict[str, str] = Field(default_factory=dict, description="Regex patterns for text extraction")
    transformations: Dict[str, Any] = Field(default_factory=dict, description="Data transformation rules")

    @field_validator('selectors', 'patterns', 'transformations', mode='before')
    def ensure_dict(cls, v):
        """Ensure rule configurations are dictionaries"""
        if v is None:
            return {}
        if not isinstance(v, dict):
            logger.warning("Rule configuration must be a dictionary, using empty dict")
            return {}
        return v


class ExtractionConfig(BaseModel):
    """Extraction configuration with multiple methods and validation"""
    methods: List[ExtractionMethod] = Field(
        default=[ExtractionMethod.LLM, ExtractionMethod.RULE],
        description="List of extraction methods to use",
        min_items=1
    )
    fallback_enabled: bool = Field(default=True, description="Enable fallback between extraction methods")
    llm: LLMConfig = Field(default_factory=LLMConfig, description="LLM configuration")
    rule: RuleConfig = Field(default_factory=RuleConfig, description="Rule-based extraction configuration")

    @field_validator('methods', mode='before', check_fields=True)
    def validate_methods(cls, v):
        """Validate extraction methods list"""
        if v is None or v == []:
            logger.warning("No extraction methods provided, using default: ['llm', 'rule']")
            return [ExtractionMethod.LLM, ExtractionMethod.RULE]

        if not isinstance(v, list):
            v = [v]

        validated_methods = []
        valid_method_values = [method.value for method in ExtractionMethod]

        for method in v:
            if isinstance(method, str):
                try:
                    validated_methods.append(ExtractionMethod(method.lower()))
                except ValueError:
                    logger.warning(f"Invalid extraction method '{method}', must be one of {valid_method_values}")
            elif isinstance(method, ExtractionMethod):
                validated_methods.append(method)
            else:
                logger.warning(f"Invalid extraction method type '{type(method)}', skipping")

        if not validated_methods:
            logger.warning("No valid extraction methods found, using default: ['llm', 'rule']")
            return [ExtractionMethod.LLM, ExtractionMethod.RULE]

        return validated_methods


class ValidatedConfiguration(BaseModel):
    """Complete job configuration with validation and defaults"""
    crawler: CrawlerConfig = Field(default_factory=CrawlerConfig, description="Crawler configuration")
    extraction: ExtractionConfig = Field(default_factory=ExtractionConfig, description="Extraction configuration")

    @classmethod
    def from_dict(cls, config: Optional[Dict[str, Any]]) -> 'ValidatedConfiguration':
        """
        Create ValidatedConfiguration from a dictionary with comprehensive validation

        Args:
            config: Raw configuration dictionary from user input, or None

        Returns:
            ValidatedConfiguration instance with all values validated and defaults applied

        Example:
            >>> # With valid config
            >>> config_dict = {
            ...     "crawler": {"type": "invalid_type", "settings": {"timeout": 60}},
            ...     "extraction": {
            ...         "methods": ["llm", "invalid_method"],
            ...         "llm": {"provider": "openai", "temperature": 1.5}
            ...     }
            ... }
            >>> validated = ValidatedConfiguration.from_dict(config_dict)
            >>> validated.crawler.type  # "crawl4ai" (corrected)
            >>> validated.extraction.llm.temperature  # 1.0 (clamped)

            >>> # With None config - uses all defaults
            >>> validated = ValidatedConfiguration.from_dict(None)
            >>> validated.crawler.type  # "crawl4ai" (default)
            >>> validated.extraction.methods  # ["llm", "rule"] (defaults)
        """
        if config is None:
            logger.info("No configuration provided, using all defaults")
            config = {}
        elif not isinstance(config, dict):
            logger.warning(f"Configuration must be a dictionary or None, got {type(config)}, using defaults")
            config = {}

        return cls(**config)

    @model_validator(mode='before')
    def validate_configuration_consistency(cls, values):
        """Validate consistency across configuration sections"""
        extraction_config = values.get('extraction')

        if extraction_config and hasattr(extraction_config, 'methods'):
            # If LLM method is enabled but no LLM config, use defaults
            if ExtractionMethod.LLM in extraction_config.methods:
                if not hasattr(extraction_config, 'llm') or extraction_config.llm is None:
                    logger.info("LLM method enabled but no LLM config provided, using defaults")
                    extraction_config.llm = LLMConfig()

            # If rule method is enabled but no rule config, use defaults
            if ExtractionMethod.RULE in extraction_config.methods:
                if not hasattr(extraction_config, 'rule') or extraction_config.rule is None:
                    logger.info("Rule method enabled but no rule config provided, using defaults")
                    extraction_config.rule = RuleConfig()

        return values

    def to_dict(self) -> Dict[str, Any]:
        """Convert configuration back to dictionary format"""
        return self.dict()

    def get_active_extraction_methods(self) -> List[str]:
        """Get list of active extraction method names"""
        return [method.value for method in self.extraction.methods]

    def is_llm_enabled(self) -> bool:
        """Check if LLM extraction is enabled"""
        return ExtractionMethod.LLM in self.extraction.methods

    def is_rule_enabled(self) -> bool:
        """Check if rule-based extraction is enabled"""
        return ExtractionMethod.RULE in self.extraction.methods

    def get_crawler_settings(self) -> Dict[str, Any]:
        """Get crawler-specific settings"""
        return self.crawler.settings

    def update_llm_config(self, **kwargs) -> None:
        """Update LLM configuration parameters"""
        for key, value in kwargs.items():
            if hasattr(self.extraction.llm, key):
                setattr(self.extraction.llm, key, value)
            else:
                logger.warning(f"Unknown LLM config parameter: {key}")

    class Config:
        use_enum_values = True  # Use string values instead of enum objects in serialization
        validate_assignment = True  # Validate when attributes are assigned
        extra = "forbid"  # Don't allow extra fields

        schema_extra = {
            "example": {
                "crawler": {
                    "type": "crawl4ai",
                    "settings": {
                        "timeout": 30,
                        "user_agent": "MyBot/1.0",
                        "wait_for_selector": ".content",
                        "headless": True
                    }
                },
                "extraction": {
                    "methods": ["llm", "rule"],
                    "fallback_enabled": True,
                    "llm": {
                        "provider": "openai",
                        "model": "gpt-3.5-turbo",
                        "temperature": 0.3,
                        "max_tokens": 1000,
                        "timeout": 30
                    },
                    "rule": {
                        "selectors": {
                            "title": "h1.title",
                            "content": ".article-content",
                            "author": ".author-name"
                        },
                        "patterns": {
                            "date": r"\d{4}-\d{2}-\d{2}",
                            "email": r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}"
                        },
                        "transformations": {
                            "content": {"strip_html": True, "max_length": 5000}
                        }
                    }
                }
            }
        }


# Replacement for your existing function
def _validate_job_configuration(config: Dict[str, Any]) -> ValidatedConfiguration:
    """
    Validate and set defaults for job configuration using Pydantic models

    Args:
        config: Raw configuration dictionary

    Returns:
        ValidatedConfiguration instance with all validation applied
    """
    return ValidatedConfiguration.from_dict(config)


# Replacement for your existing function
def validate_job_configuration(config: Dict[str, Any]) -> ValidatedConfiguration:
    """
    Validate and set defaults for job configuration using Pydantic models

    Args:
        config: Raw configuration dictionary

    Returns:
        ValidatedConfiguration instance with all validation applied
    """
    return ValidatedConfiguration.from_dict(config)


class ValidatedConfigurationJSON(TypeDecorator):
    """Custom SQLAlchemy type for ValidatedConfiguration"""
    impl = JSON
    cache_ok = True

    def process_bind_param(self, value, dialect):
        """Convert ValidatedConfiguration to JSON for storage"""
        if value is None:
            return None
        if isinstance(value, ValidatedConfiguration):
            return value.model_dump()
        elif isinstance(value, dict):
            # Validate the dict first
            validated = ValidatedConfiguration.from_dict(value)
            return validated.model_dump()
        else:
            raise ValueError(f"Expected ValidatedConfiguration, dict, or None, got {type(value)}")

    def process_result_value(self, value, dialect):
        """Convert JSON back to ValidatedConfiguration when loading"""
        if value is None:
            return None
        if isinstance(value, dict):
            return ValidatedConfiguration.from_dict(value)
        return value