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
# Stage 2: Production Python Backend Runtime
# Hardened according to docker-expert & clean-code guidelines
# ==============================================================================
FROM python:3.12-slim AS runtime

# System runtime dependencies & security
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# Optimize Python execution in container
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PORT=8000 \
    APP_ENV=production \
    PYTHONPATH=/app

WORKDIR /app

# Install Python requirements with layer caching
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Create non-root user and group for security hardening
RUN groupadd -g 10001 appgroup && \
    useradd -u 10001 -g appgroup -s /bin/bash -m appuser

# Create persistent storage directories with correct ownership
RUN mkdir -p /app/storage/uploads /app/storage/vector_store && \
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
