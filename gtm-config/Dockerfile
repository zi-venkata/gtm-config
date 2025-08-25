# Use Python 3.11 slim as base
FROM python:3.11-slim

# Set working directory
WORKDIR /app

# Install system dependencies including Playwright and PostgreSQL client
# Grouped for better layer caching
RUN apt-get update && apt-get install -y \
    curl \
    wget \
    gnupg \
    xvfb \
    libnss3 \
    libatk-bridge2.0-0 \
    fonts-unifont \
    libdrm2 \
    libxkbcommon0 \
    libxcomposite1 \
    libxdamage1 \
    libxrandr2 \
    libgbm1 \
    libpango-1.0-0 \
    libcairo2 \
    libasound2 \
    libpq-dev \
    gcc \
    libcups2 \
    libxfixes3 \
    && rm -rf /var/lib/apt/lists/* \
    && apt-get clean

# Create virtual environment
RUN python -m venv /opt/venv && \
    chmod -R 777 /opt/venv

# Use virtual environment
ENV PATH="/opt/venv/bin:$PATH"

# Copy requirements first for better caching
COPY requirements.txt .

# Install Python dependencies with better caching
RUN pip install --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# Install Playwright browsers as root
RUN set -e; \
    echo "Installing Playwright browsers..."; \
    playwright install chromium --with-deps || \
    (echo "Method 1 failed, trying method 2..."; \
     playwright install-deps chromium && \
     playwright install chromium) || \
    (echo "Method 2 failed, trying method 3..."; \
     playwright install chromium --force) || \
    (echo "Method 3 failed, trying method 4..."; \
     PLAYWRIGHT_BROWSERS_PATH=/tmp/playwright playwright install chromium && \
     mkdir -p /home/appuser/.cache/ms-playwright && \
     cp -r /tmp/playwright/* /home/appuser/.cache/ms-playwright/) || \
    (echo "All methods failed, continuing without Playwright browsers..."; \
     mkdir -p /home/appuser/.cache/ms-playwright)

# Copy application code (optimized for layer caching)
# Copy only necessary files to avoid invalidating cache
COPY src/ ./src/
COPY requirements.txt .
COPY README.md .

# Create non-root user
RUN useradd -m -u 1000 appuser && \
    chown -R appuser:appuser /app && \
    chown -R appuser:appuser /opt/venv && \
    # Give appuser access to Playwright cache
    mkdir -p /home/appuser/.cache/ms-playwright && \
    cp -r /root/.cache/ms-playwright/* /home/appuser/.cache/ms-playwright/ 2>/dev/null || true && \
    chown -R appuser:appuser /home/appuser/.cache

# Switch to non-root user
USER appuser

# Set environment variables
ENV PYTHONPATH=/app
ENV PYTHONUNBUFFERED=1
ENV PLAYWRIGHT_BROWSERS_PATH=/home/appuser/.cache/ms-playwright

# Create browser data directory for crawler
RUN mkdir -p /home/appuser/browser_data

# Create logs directory with proper permissions
RUN mkdir -p /app/logs && \
    chown -R appuser:appuser /app/logs

# Health check
HEALTHCHECK --interval=30s --timeout=30s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:8080/health/simple || exit 1

# Expose port
EXPOSE 8080

# Default command
CMD ["python", "src/main.py"]
