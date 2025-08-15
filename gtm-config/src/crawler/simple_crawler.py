"""
Debugged version of the SimpleCrawler with enhanced logging for extraction issues
"""

import os
import json
import asyncio
import random
from typing import Dict, Any, Optional
from datetime import datetime
from langchain_anthropic import ChatAnthropic
from crawl4ai import AsyncWebCrawler, LLMConfig
from crawl4ai.extraction_strategy import LLMExtractionStrategy
from crawl4ai.chunking_strategy import SlidingWindowChunking
from bs4 import BeautifulSoup

from crawler.crawl_util import get_default_schema, get_default_instruction

# Advanced configuration availability check
try:
    from crawl4ai import BrowserConfig, CrawlerRunConfig, CacheMode
    ADVANCED_CONFIG_AVAILABLE = True
except ImportError:
    ADVANCED_CONFIG_AVAILABLE = False
    CrawlerRunConfig = None
    CacheMode = None

# LangChain integration
try:
    from langchain_openai import ChatOpenAI
    from langchain_core.prompts import ChatPromptTemplate
    from langchain_core.output_parsers import JsonOutputParser

    # Updated imports for Pydantic v2 compatibility
    try:
        # Try Pydantic v2 first (recommended)
        from pydantic import BaseModel, Field
        from typing import List as TypeList
        PYDANTIC_V2 = True
    except ImportError:
        # Fallback to Pydantic v1 compatibility namespace
        from pydantic.v1 import BaseModel, Field
        from typing import List as TypeList
        PYDANTIC_V2 = False

    LANGCHAIN_AVAILABLE = True
    print(f"✅ LangChain available with Pydantic v{'2' if PYDANTIC_V2 else '1 compat'}")

    class CompanyAnalysis(BaseModel):
        business_type: str = Field(description="Primary business model")
        primary_industry: str = Field(description="Main industry vertical")
        target_markets: TypeList[str] = Field(description="Target customer segments", max_items=5)
        core_offerings: TypeList[str] = Field(description="Main products/services", max_items=5)

    class MessagingCategory(BaseModel):
        category_name: str = Field(description="Specific messaging theme")
        key_messaging: str = Field(description="Primary message", max_length=200)
        value_propositions: TypeList[str] = Field(description="Value propositions", max_items=3)
        target_audience: str = Field(description="Target audience", max_length=100)

    class PositioningInsights(BaseModel):
        market_position: str = Field(description="Market position")
        key_differentiators: TypeList[str] = Field(description="Differentiators", max_items=3)
        brand_voice: str = Field(description="Brand voice", max_length=50)

    class BusinessAnalysis(BaseModel):
        company_analysis: CompanyAnalysis = Field(description="Company analysis")
        messaging_categories: TypeList[MessagingCategory] = Field(description="Messaging categories", max_items=5)
        positioning_insights: PositioningInsights = Field(description="Positioning insights")

except ImportError as e:
    LANGCHAIN_AVAILABLE = False
    PYDANTIC_V2 = False
    print(f"❌ LangChain not available: {e}")

    # Placeholder classes for when LangChain is unavailable
    class CompanyAnalysis: pass
    class MessagingCategory: pass
    class PositioningInsights: pass
    class BusinessAnalysis: pass


class SimpleCrawler:
    """
    Debugged version of SimpleCrawler with enhanced logging for extraction issues.
    """

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """Initialize the crawler with optional configuration."""

        # Load configuration
        if config:
            self.headless = config.get('headless', True)
            self.llm_provider = config.get('llm_provider', 'openai')
            self.model_name = config.get('model_name', 'gpt-3.5-turbo')
            self.temperature = config.get('temperature', 0.3)
            self.browser_config = config.get('browser_config', {})
            self.crawler_config = config.get('crawler_config', {})
        else:
            self.headless = True
            self.llm_provider = 'openai'
            self.model_name = 'gpt-3.5-turbo'
            self.temperature = 0.3
            self.browser_config = {}
            self.crawler_config = {}

        print(f"🔧 Initializing crawler with LLM provider: {self.llm_provider}, model: {self.model_name}")

        # Check API keys
        self._check_api_keys()

        # Initialize components
        self.crawler = self._initialize_crawler()
        self.langchain_llm = None
        if LANGCHAIN_AVAILABLE:
            self._initialize_langchain()
        else:
            print("❌ LangChain not available - extraction will fail")

    def _check_api_keys(self):
        """Check if required API keys are available."""
        if self.llm_provider == 'openai':
            api_key = os.getenv('OPENAI_API_KEY')
            if not api_key:
                print("❌ WARNING: OPENAI_API_KEY not set!")
            else:
                print(f"✅ OpenAI API key found (length: {len(api_key)})")
        elif self.llm_provider == 'anthropic':
            api_key = os.getenv('ANTHROPIC_API_KEY')
            if not api_key:
                print("❌ WARNING: ANTHROPIC_API_KEY not set!")
            else:
                print(f"✅ Anthropic API key found (length: {len(api_key)})")

    @staticmethod
    def load_config_from_json_string(json_string: str) -> Dict[str, Any]:
        """Load configuration from a JSON string."""
        try:
            return json.loads(json_string)
        except json.JSONDecodeError as e:
            print(f"❌ Failed to parse JSON string: {e}")
            return {}

    @staticmethod
    def create_template_from_json_string(json_string: str) -> Dict[str, Any]:
        """Create a template configuration from a JSON string."""
        try:
            return json.loads(json_string)
        except json.JSONDecodeError as e:
            print(f"❌ Failed to parse template JSON string: {e}")
            return {}

    def _initialize_langchain(self):
        """Initialize LangChain with enhanced error handling."""
        try:
            print(f"🔗 Initializing LangChain with {self.llm_provider}...")

            if self.llm_provider == 'openai':
                api_key = os.getenv('OPENAI_API_KEY')
                if not api_key:
                    print("❌ OPENAI_API_KEY not found in environment")
                    return

                self.langchain_llm = ChatOpenAI(
                    model=self.model_name,
                    temperature=self.temperature,
                    api_key=api_key
                )
                print(f"✅ OpenAI LangChain initialized successfully")

            elif self.llm_provider == 'anthropic':
                api_key = os.getenv('ANTHROPIC_API_KEY')
                if not api_key:
                    print("❌ ANTHROPIC_API_KEY not found in environment")
                    return

                self.langchain_llm = ChatAnthropic(
                    model_name=self.model_name,
                    temperature=self.temperature,
                    api_key=api_key
                )
                print(f"✅ Anthropic LangChain initialized successfully")

            elif self.llm_provider == 'groq':
                try:
                    from langchain_groq import ChatGroq
                    api_key = os.getenv('GROQ_API_KEY')
                    if not api_key:
                        print("❌ GROQ_API_KEY not found in environment")
                        return

                    self.langchain_llm = ChatGroq(
                        model=self.model_name,
                        temperature=self.temperature,
                        api_key=api_key
                    )
                    print(f"✅ Groq LangChain initialized successfully")
                except ImportError:
                    print("❌ langchain_groq not available")
                    return
            else:
                print(f"❌ Unsupported LLM provider: {self.llm_provider}")
                return

        except Exception as e:
            print(f"❌ Failed to initialize LangChain: {e}")
            self.langchain_llm = None

    def _initialize_crawler(self):
        """Initialize Crawl4AI crawler with configurable settings."""
        try:
            if not ADVANCED_CONFIG_AVAILABLE:
                print("⚠️ Advanced configuration not available, using basic mode")
                self.advanced_mode = False
                return AsyncWebCrawler()

            print("🔧 Using advanced browser configuration")

            # Default user agents
            default_user_agents = [
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:109.0) Gecko/20100101 Firefox/121.0"
            ]

            user_agents = self.browser_config.get('user_agents', default_user_agents)
            selected_user_agent = self.browser_config.get('user_agent', random.choice(user_agents))

            # Default browser args
            default_args = [
                "--disable-blink-features=AutomationControlled",
                "--no-sandbox",
                "--disable-dev-shm-usage",
                "--disable-web-security",
                "--disable-features=VizDisplayCompositor",
                "--disable-background-timer-throttling",
                "--disable-renderer-backgrounding",
                "--disable-hang-monitor",
                "--disable-sync",
                "--no-first-run"
            ]

            extra_args = self.browser_config.get('extra_args', [])
            final_args = default_args + extra_args

            browser_config = BrowserConfig(
                browser_type=self.browser_config.get('browser_type', 'chromium'),
                headless=self.browser_config.get('headless', self.headless),
                viewport_width=self.browser_config.get('viewport_width', 1920),
                viewport_height=self.browser_config.get('viewport_height', 1080),
                verbose=self.browser_config.get('verbose', False),
                user_agent=selected_user_agent,
                use_persistent_context=self.browser_config.get('use_persistent_context', False),
                user_data_dir=self.browser_config.get('user_data_dir', None),
                extra_args=final_args
            )

            # JavaScript anti-detection code
            default_js_code = [
                # Basic anti-detection
                "Object.defineProperty(navigator, 'webdriver', {get: () => undefined});",
                "Object.defineProperty(navigator, 'plugins', {get: () => [1, 2, 3, 4, 5]});",
                "Object.defineProperty(navigator, 'languages', {get: () => ['en-US', 'en']});",
                "Object.defineProperty(navigator, 'platform', {get: () => 'MacIntel'});",
                "Object.defineProperty(navigator, 'hardwareConcurrency', {get: () => 8});",
                "Object.defineProperty(navigator, 'deviceMemory', {get: () => 8});",
                "Object.defineProperty(navigator, 'maxTouchPoints', {get: () => 0});",
                "Object.defineProperty(navigator, 'cookieEnabled', {get: () => true});",

                # Enhanced anti-detection script
                """
                (function() {
                    console.log('Enhanced anti-detection script loading...');

                    // Remove bot detection scripts
                    const scripts = document.querySelectorAll('script');
                    scripts.forEach(s => {
                        const content = s.textContent || s.innerHTML || '';
                        if (content.includes('bot') || content.includes('crawler') || 
                            content.includes('spider') || content.includes('scraper') ||
                            content.includes('automation') || content.includes('webdriver') ||
                            content.includes('Access denied') || content.includes('blocked')) {
                            s.remove();
                        }
                    });

                    // Remove access denied messages
                    const elements = document.querySelectorAll('*');
                    elements.forEach(el => {
                        const text = el.textContent || '';
                        if (text.includes('Access to this page has been denied') || 
                            text.includes('Please verify you are human') || 
                            text.includes('Access denied') || 
                            text.includes('Bot detected') ||
                            text.includes('blocked') ||
                            text.includes('Cloudflare')) {
                            el.style.display = 'none';
                            el.remove();
                        }
                    });

                    // Override common bot detection functions
                    window.chrome = { runtime: {} };
                    window.navigator.webdriver = undefined;

                    // Add realistic mouse movements
                    for (let i = 0; i < 3; i++) {
                        setTimeout(() => {
                            const event = new MouseEvent('mousemove', {
                                view: window,
                                bubbles: true,
                                cancelable: true,
                                clientX: Math.random() * window.innerWidth,
                                clientY: Math.random() * window.innerHeight
                            });
                            document.dispatchEvent(event);
                        }, i * 200);
                    }

                    // Simulate human scrolling
                    setTimeout(() => {
                        window.scrollTo(0, Math.random() * 100);
                    }, 500);

                    setTimeout(() => {
                        window.scrollTo(0, Math.random() * 200);
                    }, 1000);

                    // Override window size detection
                    if (window.outerHeight === 0) window.outerHeight = 1040;
                    if (window.outerWidth === 0) window.outerWidth = 1920;

                    // Override common detection methods
                    const originalAddEventListener = EventTarget.prototype.addEventListener;
                    EventTarget.prototype.addEventListener = function(type, listener, options) {
                        if (type === 'mouseenter' || type === 'mouseleave') {
                            // Simulate mouse events
                            setTimeout(() => {
                                if (typeof listener === 'function') {
                                    listener(new MouseEvent(type));
                                }
                            }, Math.random() * 1000);
                        }
                        return originalAddEventListener.call(this, type, listener, options);
                    };

                    console.log('Enhanced anti-detection script loaded successfully');
                })();
                """
            ]

            js_code = self.crawler_config.get('js_code', default_js_code)

            crawler_config = CrawlerRunConfig(
                word_count_threshold=self.crawler_config.get('word_count_threshold', 30),
                cache_mode=CacheMode.DISABLED if self.crawler_config.get('disable_cache', True) else CacheMode.ENABLED,
                screenshot=False,
                wait_for=self.crawler_config.get('wait_for', None),
                verbose=self.crawler_config.get('verbose', False),
                page_timeout=self.crawler_config.get('page_timeout', 45000),
                js_code=js_code
            )

            self.crawler_config_obj = crawler_config
            self.advanced_mode = True
            return AsyncWebCrawler(config=browser_config)

        except Exception as e:
            print(f"❌ Failed to initialize Crawl4AI crawler: {e}")
            raise

    async def crawl_url(self, url: str, template: Optional[Dict[str, Any]] = None,
                        max_retries: int = 3, use_llm_extraction: bool = True) -> Dict[str, Any]:
        """
        Crawl a single URL and return JSON response with enhanced debugging.
        """
        start_time = datetime.now()
        print(f"🌐 Starting crawl of: {url}")
        print(f"🔧 LLM extraction enabled: {use_llm_extraction}")
        print(f"🔧 Template provided: {bool(template)}")
        print(f"🔧 LangChain available: {bool(self.langchain_llm)}")

        result = {
            "url": url,
            "success": False,
            "title": None,
            "content": None,
            "extracted_data": None,
            "metadata": None,
            "error_message": None,
            "crawl_timestamp": start_time.isoformat()
        }

        # Setup extraction strategy
        extraction_strategy = None
        if use_llm_extraction:
            print("🔧 Setting up LLM extraction strategy...")

            try:
                # Use provided template or default
                if template:
                    schema = template.get('schema', get_default_schema())
                    instruction = template.get('instruction', get_default_instruction())
                    chunking_config = template.get('chunking_strategy', {})
                    print(f"📋 Using custom template with schema keys: {list(schema.get('properties', {}).keys())}")
                else:
                    schema = get_default_schema()
                    instruction = get_default_instruction()
                    chunking_config = {}
                    print("📋 Using default schema and instruction")

                # Check API token
                api_token = None
                if self.llm_provider == 'openai':
                    api_token = os.getenv('OPENAI_API_KEY')
                elif self.llm_provider == 'anthropic':
                    api_token = os.getenv('ANTHROPIC_API_KEY')
                elif self.llm_provider == 'groq':
                    api_token = os.getenv('GROQ_API_KEY')

                if not api_token:
                    print(f"❌ No API token found for {self.llm_provider}")
                    use_llm_extraction = False
                else:
                    print(f"✅ API token found for {self.llm_provider}")

                if use_llm_extraction:
                    chunking_strategy = SlidingWindowChunking(**chunking_config) if chunking_config else SlidingWindowChunking()

                    extraction_strategy = LLMExtractionStrategy(
                        llm_config=LLMConfig(
                            provider=self.llm_provider,
                            api_token=api_token
                        ),
                        schema=schema,
                        instruction=instruction,
                        chunking_strategy=chunking_strategy
                    )
                    print("✅ LLM extraction strategy created successfully")

            except Exception as e:
                print(f"❌ Failed to setup extraction strategy: {e}")
                extraction_strategy = None

        # Crawling with retry logic
        crawl_result = None
        for attempt in range(max_retries):
            try:
                mode = "advanced" if self.advanced_mode else "basic"
                print(f"🔄 Crawling attempt {attempt + 1}/{max_retries} ({mode} mode)")

                if attempt > 0:
                    delay = 2 + (attempt * 1) + random.randint(1, 2)
                    print(f"⏳ Waiting {delay}s before retry...")
                    await asyncio.sleep(delay)

                crawl_params = {
                    "url": url,
                    "screenshot": False,
                    "bypass_cache": True,
                    "wait_for": "body",
                    "wait_for_images": False,
                    "wait_for_network_idle": True,
                }

                if self.advanced_mode:
                    crawl_params["config"] = self.crawler_config_obj

                if extraction_strategy:
                    crawl_params["extraction_strategy"] = extraction_strategy
                    print("🔧 Extraction strategy added to crawl params")

                print(f"🚀 Starting crawl with params: {list(crawl_params.keys())}")
                crawl_result = await self.crawler.arun(**crawl_params)
                print(f"📊 Crawl completed. Success: {crawl_result.success}")

                if crawl_result.success:
                    print(f"📄 HTML length: {len(crawl_result.html) if crawl_result.html else 0}")
                    print(f"🔍 Extracted content available: {bool(crawl_result.extracted_content)}")
                    if crawl_result.extracted_content:
                        print(f"📝 Extracted content length: {len(crawl_result.extracted_content)}")
                        print(f"📝 Extracted content preview: {crawl_result.extracted_content[:200]}...")

                break  # Success, exit retry loop

            except Exception as e:
                print(f"❌ Attempt {attempt + 1} failed: {e}")
                if attempt == max_retries - 1:
                    result["error_message"] = f"All attempts failed: {str(e)}"
                    return result
                await asyncio.sleep(1 + attempt)

        if crawl_result and crawl_result.success:
            result["success"] = True
            print("✅ Crawl successful, processing content...")

            # Extract content
            if crawl_result.html:
                soup = BeautifulSoup(crawl_result.html, 'html.parser')
                result["title"] = soup.find('title').get_text().strip() if soup.find('title') else ""
                print(f"📄 Page title: {result['title']}")

                # Clean up text
                for script in soup(["script", "style"]):
                    script.decompose()
                text = ' '.join(filter(None, (line.strip() for line in soup.get_text().splitlines())))
                result["content"] = text[:10000] + "..." if len(text) > 10000 else text
                print(f"📝 Content length: {len(result['content'])}")

            # Process LLM-extracted data
            extraction_success = False

            if use_llm_extraction and crawl_result.extracted_content:
                print("🔍 Processing Crawl4AI extracted content...")
                try:
                    extracted_data = json.loads(crawl_result.extracted_content)
                    result["extracted_data"] = extracted_data
                    extraction_success = True
                    print("✅ Successfully parsed Crawl4AI extracted data")
                except json.JSONDecodeError as e:
                    print(f"❌ Failed to parse Crawl4AI JSON: {e}")
                    result["extracted_data"] = {"raw": crawl_result.extracted_content}

            elif use_llm_extraction and crawl_result.html and self.langchain_llm:
                print("🔍 Falling back to LangChain extraction...")
                try:
                    extracted_data = await self._extract_with_langchain(crawl_result.html, url, template)
                    if extracted_data and "error" not in extracted_data:
                        result["extracted_data"] = extracted_data
                        extraction_success = True
                        print("✅ LangChain extraction successful")
                    else:
                        print(f"❌ LangChain extraction failed: {extracted_data}")
                        result["extracted_data"] = extracted_data
                except Exception as e:
                    print(f"❌ LangChain extraction exception: {e}")
                    result["extracted_data"] = {"error": str(e)}

            elif use_llm_extraction:
                if not self.langchain_llm:
                    print("❌ No LangChain LLM available for fallback")
                if not crawl_result.html:
                    print("❌ No HTML content available for extraction")
                if not crawl_result.extracted_content:
                    print("❌ No extracted content from Crawl4AI")

            # Processing time and metadata
            processing_time = (datetime.now() - start_time).total_seconds()

            result["metadata"] = {
                "status_code": crawl_result.status_code,
                "content_length": len(crawl_result.html) if crawl_result.html else 0,
                "extracted": bool(result["extracted_data"]),
                "extraction_method": "crawl4ai" if (crawl_result.extracted_content and extraction_success) else ("langchain" if extraction_success else "none"),
                "llm_provider": self.llm_provider,
                "model_name": self.model_name,
                "template_used": bool(template),
                "processing_time_seconds": processing_time,
                "advanced_mode": self.advanced_mode,
                "langchain_available": bool(self.langchain_llm)
            }

            print(f"✅ Processing complete. Extraction successful: {extraction_success}")

        else:
            error_msg = f"Crawl failed: {getattr(crawl_result, 'status_code', 'Unknown error')}"
            result["error_message"] = error_msg
            print(f"❌ {error_msg}")

        return result

    async def _extract_with_langchain(self, html_content: str, url: str,
                                      template: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Extract business insights using LangChain with enhanced debugging."""
        print("🔗 Starting LangChain extraction...")

        if not self.langchain_llm:
            error_msg = "LangChain LLM not initialized"
            print(f"❌ {error_msg}")
            return {"error": error_msg}

        try:
            # Parse HTML and extract text
            soup = BeautifulSoup(html_content, 'html.parser')
            for script in soup(["script", "style"]):
                script.decompose()

            text = soup.get_text()
            original_length = len(text)
            text = text[:8000] + "..." if len(text) > 8000 else text
            print(f"📝 Text extracted. Original: {original_length}, Used: {len(text)}")

            # Prepare instruction template
            if template and 'langchain_instruction' in template:
                instruction_template = template['langchain_instruction']
                print("📋 Using custom LangChain instruction")
            else:
                instruction_template = """
                Analyze this website content and extract business insights.

                Website: {url}
                Content: {content}

                Focus on extracting actual business insights, not generic categories.
                Analyze the company's specific business, products, target markets, and messaging.

                {format_instructions}
                """
                print("📋 Using default LangChain instruction")

            # Create the analysis prompt
            prompt = ChatPromptTemplate.from_template(instruction_template)
            print("✅ Prompt template created")

            # Create output parser
            parser = JsonOutputParser(pydantic_object=BusinessAnalysis)
            print("✅ JSON output parser created")

            # Create the chain
            chain = prompt | self.langchain_llm | parser
            print("✅ LangChain chain created")

            # Prepare variables for the prompt
            prompt_vars = {
                "url": url,
                "content": text[:4000] + "..." if len(text) > 4000 else text,
                "format_instructions": parser.get_format_instructions()
            }

            # Add any additional template variables
            if template and 'template_vars' in template:
                prompt_vars.update(template['template_vars'])
                print(f"📋 Added template variables: {list(template['template_vars'].keys())}")

            print("🚀 Invoking LangChain...")

            # Run the extraction
            result = await chain.ainvoke(prompt_vars)
            print(f"✅ LangChain extraction completed successfully")
            print(f"📊 Result keys: {list(result.keys()) if isinstance(result, dict) else 'Not a dict'}")

            return result

        except Exception as e:
            error_msg = f"LangChain extraction error: {e}"
            print(f"❌ {error_msg}")
            return {"error": error_msg}


# Convenience functions for easy usage
async def crawl_single_url(url: str, config_json: Optional[str] = None,
                           template_json: Optional[str] = None) -> Dict[str, Any]:
    """
    Convenience function to crawl a single URL with optional JSON configuration.
    """
    print(f"🌐 Starting single URL crawl: {url}")

    # Load config from JSON string if provided
    config = None
    if config_json:
        config = SimpleCrawler.load_config_from_json_string(config_json)
        print(f"🔧 Loaded config with keys: {list(config.keys())}")

    # Load template from JSON string if provided
    template = None
    if template_json:
        template = SimpleCrawler.create_template_from_json_string(template_json)
        print(f"📋 Loaded template with keys: {list(template.keys())}")

    # Create crawler instance
    crawler = SimpleCrawler(config=config)

    try:
        result = await crawler.crawl_url(url, template=template, use_llm_extraction=True)
        print(f"🏁 Crawl completed. Success: {result['success']}, Extracted: {bool(result['extracted_data'])}")
        return result
    finally:
        # Clean up crawler resources if needed
        pass