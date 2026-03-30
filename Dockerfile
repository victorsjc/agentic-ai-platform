FROM python:3.12-slim
WORKDIR /app

# Install system dependencies for Presidio (spacy models) and build tools
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# Install uv for fast dependency management
RUN pip install uv --no-cache-dir

# Copy dependency file first (cache layer)
COPY pyproject.toml .

# Install production dependencies only
RUN uv sync --no-dev --no-cache

# Download spacy model for Presidio PII detection (Portuguese)
RUN uv run python -m spacy download pt_core_news_lg --quiet || \
    uv run python -m spacy download en_core_web_lg --quiet

# Copy application source
COPY app/ ./app/

# Runtime environment
ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1
ENV ENVIRONMENT=production

EXPOSE 8000

HEALTHCHECK --interval=10s --timeout=5s --retries=5 \
    CMD curl -f http://localhost:8000/health || exit 1

CMD ["uv", "run", "uvicorn", "app.api.main:app", \
     "--host", "0.0.0.0", "--port", "8000", \
     "--workers", "1", "--loop", "uvloop", "--http", "h11"]
