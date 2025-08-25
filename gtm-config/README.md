# GTM Config - Web Crawling & LLM Analysis Platform

A powerful web crawling and business intelligence platform that combines advanced web scraping with AI-powered content analysis for competitive intelligence and market research. Built with FastAPI, PostgreSQL, and multiple LLM providers.

##  Features

- **Multi-Crawler Support**: Configurable crawlers (Crawl4AI, Raw HTTP) with factory pattern
-  **Multi-LLM Extraction**: Support for OpenAI, Anthropic, and Groq with intelligent content analysis
-  **Anti-Detection**: Advanced stealth features to bypass bot detection
-  **RESTful API**: FastAPI-based API with comprehensive endpoints
-  **PostgreSQL Storage**: Robust data persistence with SQLAlchemy ORM
-  **Modular Architecture**: Clean separation with storage abstraction layer
-  **Configuration Management**: Environment-based configuration with validation
-  **Error Handling**: Comprehensive error handling and logging
-  **Docker Support**: Complete containerization with docker-compose

##  Setup

### Development Prerequisites

- Python 3.11+
- Docker and Docker Compose
- OpenAI API key (for LLM extraction) | Anthropic API key | Groq API key

### Quick Start with Docker

1. **Clone the repository:**
```bash
git clone <repository-url>
cd gtm-config
```

2. **Set up environment variables:**
```bash
cp env.example .env
```

Edit the `.env` file with your API keys:
```bash
OPENAI_API_KEY=your-openai-api-key-here
ANTHROPIC_API_KEY=your-anthropic-api-key-here
GROQ_API_KEY=your-groq-api-key-here
```

3. **Start the services:**
```bash
docker-compose up -d
```
or 

```bash
start_local.sh
```

4. **Verify the API is running:**
```bash
curl http://localhost:8080/health
```

### Local Development Setup

1. **Create virtual environment:**
```bash
python3 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

2. **Install dependencies:**
```bash
pip install -r requirements.txt
```

3. **Start PostgreSQL database:**
```bash
docker-compose up postgres -d
```

4. **Run the application:**
```bash
python -m src.main
```

## API Usage

### Health Check
```bash
curl http://localhost:8080/health
```

### Start Onboarding Process
```bash
curl -X POST http://localhost:8080/onboard/ \
  -H "Content-Type: application/json" \
  -d '{
    "domain": "example.com",
    "configuration": {
      "crawler": {
        "type": "crawl4ai",
        "settings": {
          "enable_stealth": true,
          "headless": true,
          "temperature": 0.3
        }
      },
      "extraction": {
        "methods": ["llm", "rule"],
        "fallback_enabled": true,
        "llm": {
          "provider": "openai",
          "model": "gpt-3.5-turbo",
          "temperature": 0.3
        }
      }
    }
  }'
```

### Check Job Status
```bash
curl http://localhost:8080/jobs/{job_id}/status
```

### Get Crawl Results
```bash
curl http://localhost:8080/jobs/{job_id}/crawl-results
```

### Get Extraction Results
```bash
curl http://localhost:8080/jobs/{job_id}/extraction-results
```

## Configuration

### Environment Variables

- `DATABASE_URL`: PostgreSQL connection string
- `OPENAI_API_KEY`: OpenAI API key for LLM extraction
- `ANTHROPIC_API_KEY`: Anthropic API key (optional)
- `GROQ_API_KEY`: Groq API key (optional)
- `ENVIRONMENT`: Application environment (development/production)
- `LOG_LEVEL`: Logging level (INFO/DEBUG/ERROR)

### Crawler Configuration

The platform supports multiple crawler types with configurable settings:

#### Crawl4AI Crawler
```json
{
  "crawler": {
    "type": "crawl4ai",
    "settings": {
      "enable_stealth": true,
      "headless": true,
      "temperature": 0.3,
      "wait_for_network_idle": true,
      "viewport_width": 1920,
      "viewport_height": 1080
    }
  }
}
```

#### Raw HTTP Crawler
```json
{
  "crawler": {
    "type": "raw",
    "settings": {
      "user_agent": "Custom User Agent",
      "timeout": 30,
      "max_retries": 3
    }
  }
}
```

### Extraction Configuration

#### LLM Extraction
```json
{
  "extraction": {
    "methods": ["llm", "rule"],
    "fallback_enabled": true,
    "llm": {
      "provider": "openai",
      "model": "gpt-3.5-turbo",
      "temperature": 0.3
    }
  }
}
```

## Database Schema

### Core Tables

- **onboarding_requests**: Domain onboarding requests
- **response**: Onboarding responses and job tracking
- **system_configuration**: System-wide configurations
- **crawl_results**: Raw crawl data and metadata
- **extraction_results**: Processed extraction results

### Data Models

The platform uses SQLAlchemy models with UUID primary keys and JSON fields for flexible data storage:

```python
class OnboardingRequest(Base):
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    domain = Column(String, nullable=False)
    job_id = Column(String, nullable=True)
    configuration = Column(JSON, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
```

## 📄 API Endpoints

### Core Endpoints

- `GET /health` - Health check with database connectivity
- `POST /onboard/` - Start domain onboarding process
- `GET /jobs/{job_id}/status` - Get job status
- `GET /jobs/{job_id}/crawl-results` - Get crawl results
- `GET /jobs/{job_id}/extraction-results` - Get extraction results

### System Endpoints

- `GET /system/crawlers` - Available crawler types and configurations
- `GET /system/extractors` - Available extraction methods
- `POST /system/validate-config` - Validate job configuration

## Development

### Running Tests
```bash
pytest tests/
```

### Code Formatting
```bash
black src/
flake8 src/
```

### Database Migrations
```bash
alembic upgrade head
```

### Adding New Crawlers

1. Create a new crawler class inheriting from `BaseCrawler`
2. Register it in `CrawlerFactory`
3. Add configuration schema validation

```python
class MyCustomCrawler(BaseCrawler):
    def __init__(self, config: Dict[str, Any]):
        super().__init__(config)
    
    async def crawl_url(self, url: str) -> Dict[str, Any]:
        # Implementation here
        pass

# Register in factory
CrawlerFactory.register_crawler('my_custom', MyCustomCrawler)
```

## Docker Deployment

### Production Deployment
```bash
# Build and start services
docker-compose -f docker-compose.yml up -d

# View logs
docker-compose logs -f app

# Scale application
docker-compose up -d --scale app=3
```

### Environment-Specific Configurations
```bash
# Development
docker-compose -f docker-compose.yml -f docker-compose.dev.yml up

# Production
docker-compose -f docker-compose.yml -f docker-compose.prod.yml up
```

## 🛠️ Troubleshooting

### Common Issues

1. **Database Connection Failed**
   ```bash
   # Check if PostgreSQL is running
   docker-compose ps postgres
   
   # Check database logs
   docker-compose logs postgres
   ```

2. **API Not Responding**
   ```bash
   # Check application logs
   docker-compose logs app
   
   # Verify health endpoint
   curl http://localhost:8080/health
   ```

3. **LLM Extraction Failing**
   ```bash
   # Verify API keys are set
   echo $OPENAI_API_KEY
   
   # Check extraction logs
   docker-compose logs app | grep "extraction"
   ```



