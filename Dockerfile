# syntax=docker/dockerfile:1
FROM python:3.12-slim AS base

# System deps kept minimal; reportlab wheels are self-contained.
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /srv

# Install dependencies first for better layer caching.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code (templates, fonts and backgrounds are baked in).
COPY app ./app

# Run as a non-root user.
RUN useradd --create-home --uid 10001 appuser \
    && mkdir -p /srv/generated \
    && chown -R appuser:appuser /srv
USER appuser

# Cloud Run injects $PORT (defaults to 8080).
ENV PORT=8080
EXPOSE 8080

# Uvicorn workers kept at 1; Cloud Run scales by container instances.
CMD exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT} --workers 1
