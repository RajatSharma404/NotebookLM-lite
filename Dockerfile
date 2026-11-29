# ==============================================================================
# Stage 1: Build the Vite React Frontend
# ==============================================================================
FROM node:22-alpine AS frontend-builder
WORKDIR /app/frontend

# Leverage Docker layer caching for dependencies
COPY frontend/package*.json ./
RUN npm ci

# Copy frontend source code and compile production SPA
COPY frontend/ ./
RUN npm run build

# ==============================================================================
# Stage 2: Build Python Dependencies (compilers stay out of runtime stage)
# ==============================================================================
FROM python:3.12-slim AS python-builder
WORKDIR /build

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

RUN pip install --no-cache-dir --default-timeout=120 --retries 5 --index-url https://download.pytorch.org/whl/cpu torch

COPY requirements.txt .
RUN pip install --no-cache-dir --default-timeout=120 --retries 5 -r requirements.txt

# ==============================================================================
# Stage 3: Production Python Backend Runtime
# Hardened according to docker-expert & clean-code guidelines
# ==============================================================================
FROM python:3.12-slim AS runtime

# System runtime dependencies only (no compilers retained in runtime image)
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Optimize Python execution in container
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PATH="/opt/venv/bin:$PATH" \
    PORT=8000 \
    APP_ENV=production \
    PYTHONPATH=/app

WORKDIR /app

# Copy pre-built Python virtualenv from Stage 2
COPY --from=python-builder /opt/venv /opt/venv

# Create non-root user and group for security hardening
RUN groupadd -g 10001 appgroup && \
    useradd -u 10001 -g appgroup -s /bin/bash -m appuser

# Create persistent storage directories with correct ownership
RUN mkdir -p /app/storage/uploads /app/storage/audio /app/storage/vector_store /app/storage/models && \
    chown -R appuser:appgroup /app/storage

# Copy backend application code
COPY api /app/api
COPY core /app/core
COPY alembic /app/alembic
COPY alembic.ini /app/alembic.ini

# Copy pre-built frontend SPA from Stage 1
COPY --from=frontend-builder --chown=appuser:appgroup /app/frontend/dist /app/frontend/dist

# Switch to non-root user
USER appuser

EXPOSE 8000

# Health check to ensure API responsiveness
HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD curl -f http://localhost:8000/api/health || exit 1

# Start FastAPI application
CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000"]
