FROM python:3.12-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    ENV=production \
    PORT=8000

WORKDIR /app

# Install minimal runtime libraries for psycopg2 and healthchecks
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq5 \
    curl \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --upgrade pip && pip install -r requirements.txt

COPY alembic.ini .
COPY alembic ./alembic
COPY app ./app
COPY create_admin.py .
COPY seed.py .
COPY gunicorn.conf.py .
COPY docker-entrypoint.sh .

RUN sed -i 's/\r$//' docker-entrypoint.sh && chmod +x docker-entrypoint.sh \
    && useradd --create-home --shell /bin/sh voltstock \
    && mkdir -p /app/app/static/uploads /app/app/static/images \
    && chown -R voltstock:voltstock /app

USER voltstock

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=25s --retries=3 \
    CMD sh -c 'curl -fsS http://127.0.0.1:${PORT:-8000}/api/health || exit 1'

ENTRYPOINT ["./docker-entrypoint.sh"]
