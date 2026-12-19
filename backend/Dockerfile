FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    # Trust X-Forwarded-* headers from Cloud Run's / Caddy's proxy.
    FORWARDED_ALLOW_IPS="*"

WORKDIR /app

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY src/ src/
COPY data/ data/

EXPOSE 8000

# Cloud Run sets $PORT (8080); Docker Compose and plain `docker run` fall back to 8000.
# One worker: sync endpoints run in a thread pool and LLM calls mostly wait on the network.
CMD ["sh", "-c", "exec uvicorn src.main:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers"]
