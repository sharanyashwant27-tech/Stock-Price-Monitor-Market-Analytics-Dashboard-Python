# Stock Price Monitor & Market Analytics Dashboard
# Multi-service image: FastAPI (8907) + Streamlit (8906)
# Docs: /app/README.md (copied into the image)

FROM python:3.12-slim

ARG APP_VERSION=1.0.3

LABEL org.opencontainers.image.title="Stock Price Monitor & Market Analytics Dashboard" \
      org.opencontainers.image.description="FastAPI + Streamlit stock monitoring stack with README" \
      org.opencontainers.image.source="https://github.com/sharanyashwant27-tech/Stock-Price-Monitor-Market-Analytics-Dashboard-Python" \
      org.opencontainers.image.documentation="https://github.com/sharanyashwant27-tech/Stock-Price-Monitor-Market-Analytics-Dashboard-Python/blob/main/README.md" \
      org.opencontainers.image.licenses="MIT" \
      org.opencontainers.image.version="${APP_VERSION}"

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    APP_VERSION=${APP_VERSION} \
    PYTHONPATH=/app \
    API_HOST=0.0.0.0 \
    API_PORT=8907 \
    DASHBOARD_PORT=8906 \
    API_BASE_URL=http://127.0.0.1:8907/api/v1 \
    API_HEALTH_URL=http://127.0.0.1:8907/health \
    STREAMLIT_SERVER_HEADLESS=true \
    STREAMLIT_BROWSER_GATHER_USAGE_STATS=false \
    STREAMLIT_SERVER_ENABLE_CORS=false \
    STREAMLIT_SERVER_ENABLE_XSRF_PROTECTION=false \
    STREAMLIT_SERVER_ENABLE_WEBSOCKET_COMPRESSION=false

# System deps for scientific Python wheels / healthchecks
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    curl \
    ca-certificates \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --upgrade pip \
    && pip install -r requirements.txt

# Application source + project README (kept in image for in-container docs)
COPY . .
COPY README.md /app/README.md

# Runtime dirs + executable entrypoint (strip Windows CRLF if present)
RUN mkdir -p data logs exports/email_outbox reports \
    && sed -i 's/\r$//' scripts/start.sh \
    && chmod +x scripts/start.sh \
    && if [ ! -f .env ]; then cp .env.example .env; fi \
    && test -f /app/README.md \
    && echo "Image docs: /app/README.md (v${APP_VERSION})"

EXPOSE 8907 8906

HEALTHCHECK --interval=30s --timeout=8s --start-period=45s --retries=3 \
  CMD curl -sf "http://127.0.0.1:${API_PORT:-8907}/health" || exit 1

CMD ["bash", "scripts/start.sh"]
