# Cloud Run production container for Fair Claim FastAPI backend
# Build from repository root:
#   docker build -f backend/Dockerfile -t fair-claim-backend .

FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8080

WORKDIR /app

COPY backend/requirements.txt /app/backend/requirements.txt
RUN pip install --no-cache-dir -r /app/backend/requirements.txt

COPY contracts/ /app/contracts/
COPY backend/ /app/backend/

# Run as non-root user for Cloud Run security hygiene
RUN adduser --disabled-password --gecos "" appuser && chown -R appuser:appuser /app
USER appuser

WORKDIR /app/backend

EXPOSE 8080

CMD ["sh", "-c", "uvicorn main:app --host 0.0.0.0 --port ${PORT:-8080}"]
