# syntax=docker/dockerfile:1
# ---------------------------------------------------------------------------
# API image: FastAPI + SQLAlchemy + Celery client. No agent, no browser.
# ---------------------------------------------------------------------------
FROM python:3.15-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PYTHONPATH=/app \
    UPLOAD_DIR=/data/uploads \
    ARTIFACT_DIR=/data/artifacts

WORKDIR /app

COPY requirements/api.txt requirements/api.txt
RUN pip install -r requirements/api.txt

COPY app ./app

# Same uid as the worker, so both can write the shared volumes.
RUN useradd --create-home --uid 1000 app \
 && mkdir -p /data/uploads /data/artifacts \
 && chown -R app:app /data
USER app

EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=3s --start-period=10s --retries=5 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=2)"

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers"]
