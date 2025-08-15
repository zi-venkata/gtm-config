# GTM Context - Web Crawling & LLM Analysis Platform

A powerful web crawling and business intelligence platform that combines advanced web scraping with AI-powered content analysis for competitive intelligence and market research.

## 🚀 Features

- 🕷️ **Web Crawler**: Advanced web crawler using Crawl4AI for customer page data (no API key required)
- 🤖 **LLM Extraction**: OpenAI-powered intelligent content extraction and categorization
- 🥷 **Anti-Detection**: Advanced stealth features to bypass bot detection
- ⚡ **Optimized Performance**: Faster crawling with intelligent caching and concurrency
- 📁 **Multiple Output Formats**: JSON, text files, and console reports
- 🏷️ **Page Classification**: Automatically categorizes pages by type (about, product, pricing, etc.)
- ⚙️ **Configuration Management**: Environment-based configuration
- 🛡️ **Error Handling**: Comprehensive error handling and logging

## 🛠️ Setup

### Prerequisites

- Python 3.11+
- OpenAI API key (for LLM extraction)

### Installation

1. **Clone the repository:**
```bash
git clone <repository-url>
cd gtm-context
```

2. **Create virtual environment:**
```bash
python3 -m venv venv_py311
source venv_py311/bin/activate  # On Windows: venv_py311\Scripts\activate
```

3. **Install dependencies:**
```bash
pip install -r requirements.txt
```

4. **Set up environment variables:**
```bash
cp env.example .env
```

Edit the `.env` file with your configuration:
```bash
MONGODB_CONNECTION_STRING=mongodb://username:password@host:port/database?authSource=admin&ssl=true
OPENAI_API_KEY=your-openai-api-key-here
```

## 🚀 Usage

### Basic Usage

```bash
# Run all modes (crawler + LLM extraction)
python -m src.main --mode all

# Run only crawler
python -m src.main --mode crawler

# Run only LLM extraction
python -m src.main --mode llm-extraction
```

### Advanced Usage

```bash
# Use specific URLs
python -m src.main --mode llm-extraction --urls "https://www.salesforce.com" "https://www.hubspot.com"

# Use URLs from file
python -m src.main --mode llm-extraction --file sample_urls.txt
```

### Programmatic Usage

```python
import asyncio
from src.crawler.simple_crawler import Crawl4AICrawler

async def crawl_pages():
    # Initialize crawler with LLM extraction
    crawler = Crawl4AICrawler(
        enable_stealth=True,
        headless=True,
        llm_provider='openai'  # Use OpenAI for intelligent extraction
    )
    
    # Crawl a single URL
    result = await crawler.crawl_url(
        "https://example.com", 
        take_screenshot=True,
        use_llm_extraction=True
    )
    
    # Access LLM data
    if result.extracted_data:
        # Business analysis
        company = result.extracted_data.get('company_analysis', {})
        print(f"Business: {company.get('business_type')} in {company.get('primary_industry')}")
        print(f"Target Markets: {', '.join(company.get('target_markets', []))}")
        
        # Messaging categories
        categories = result.extracted_data.get('messaging_categories', [])
        print(f"Messaging Categories ({len(categories)}):")
        for category in categories:
            print(f"- {category['category_name']}: {category['key_messaging'][:100]}...")
        
        # Positioning insights
        positioning = result.extracted_data.get('positioning_insights', {})
        print(f"Market Position: {positioning.get('market_position')}")
        print(f"Brand Voice: {positioning.get('brand_voice')}")
    
    # Crawl multiple URLs
    urls = ["https://example1.com", "https://example2.com"]
    results = await crawler.crawl_urls(
        urls, 
        take_screenshots=True, 
        max_concurrent=4,
        use_llm_extraction=True
    )
    
    # Save results (includes LLM data)
    crawler.save_results(results)
    
    # Generate enhanced report
    report = crawler.generate_report(results)
    print(report)

# Run the crawler
asyncio.run(crawl_pages())
```

### LLM Extraction Features

The improved crawler includes intelligent business-specific content analysis:

- **Dynamic Business Analysis**: Analyzes company type, industry, target markets, and core offerings
- **Business-Specific Categories**: Identifies actual messaging categories used by the company (not generic themes)
- **Positioning Insights**: Extracts market position, brand voice, and competitive advantages
- **Value Propositions**: Finds specific pain points, solutions, and value propositions
- **Target Audience**: Identifies real target customers and use cases
- **Competitive Analysis**: Extracts actual differentiators and trust signals

## 📁 Project Structure

```
gtm-context/
├── src/
│   ├── crawler/
│   │   ├── __init__.py
│   │   └── simple_crawler.py      # Main crawler with LLM extraction
│   ├── utils/
│   │   ├── __init__.py
│   │   ├── config.py              # Configuration management
│   │   ├── logger.py              # Logging utilities
│   │   └── mongo_utils.py         # MongoDB utilities
│   └── main.py                    # Main application entry point
├── docs/                          # Documentation
├── tests/                         # Test files
├── requirements.txt               # Python dependencies
├── README.md                      # This file
└── env.example                    # Environment variables template
```

## 🔧 Configuration

### Environment Variables

- `OPENAI_API_KEY`: Your OpenAI API key for LLM extraction
- `MONGODB_CONNECTION_STRING`: MongoDB connection string (optional)

### Crawler Configuration

The crawler supports various configuration options:

```python
crawler = Crawl4AICrawler(
    enable_stealth=True,      # Enable anti-detection features
    headless=True,           # Run browser in headless mode
    llm_provider='openai'    # LLM provider for extraction
)
```

## 📊 Output

### LLM Analysis Results

The system generates comprehensive business analysis including:

- **Company Analysis**: Business type, industry, target markets, core offerings
- **Messaging Categories**: Company-specific messaging themes and categories
- **Positioning Insights**: Market position, brand voice, competitive advantages
- **Value Propositions**: Pain points addressed and solutions offered
- **Target Audience**: Specific customer segments and use cases

### File Outputs

- `llm_analysis_results_YYYYMMDD_HHMMSS.json`: Complete LLM analysis results
- `crawl_results/`: Crawl results and screenshots
- Console reports with detailed analysis

## 🛠️ Troubleshooting

### Common Issues

1. **OpenAI API Key Not Set**
   ```bash
   export OPENAI_API_KEY="your-api-key-here"
   ```

2. **Import Errors**
   ```bash
   pip install -r requirements.txt
   ```

3. **Browser Issues**
   - Ensure you have Chrome/Chromium installed
   - Try running with `headless=False` for debugging

### Performance Optimization

- Use `max_concurrent` parameter to control concurrency
- Enable caching with `cache_mode=CacheMode.ENABLED`
- Use `take_screenshots=False` for faster crawling

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests
5. Submit a pull request

## 📄 License

This project is licensed under the MIT License - see the LICENSE file for details.

## 🆘 Support

For support and questions:
- Check the documentation in the `docs/` folder
- Review the troubleshooting section
- Open an issue on GitHub
