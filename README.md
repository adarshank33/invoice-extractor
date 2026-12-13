# Invoice Extractor

A small asynchronous invoice-processing service. It stores uploads in PostgreSQL, queues work through Kafka, extracts structured fields with an LLM, and sends results that fail deterministic checks to human review.

## Run with Docker Compose

Requirements: Docker Compose for the service; Python 3.10+ for running tests locally.

Copy `.env.example` to `.env`. Set `LLM_API_KEY`, `LLM_BASE_URL`, and a JSON-capable `LLM_MODEL` for your provider. Replace `API_KEY` and `POSTGRES_PASSWORD` with random values. Generate random values with `python -c "import secrets; print(secrets.token_urlsafe(32))"`. Keep `.env` private; it is excluded from Git and the Docker build.

    docker compose up --build -d
    docker compose ps

Load the local API key into the current shell:

    set -a
    . ./.env
    set +a

Upload the included text invoice and check its status:

    curl -H "X-API-Key: $API_KEY" -F file=@sample_invoice.txt http://localhost:8000/invoices
    curl -H "X-API-Key: $API_KEY" http://localhost:8000/invoices/1

The API listens only on localhost by default. Health endpoints are `/health/live` and `/health/ready`.

Run offline tests without an API key or services:

    python -m venv .venv
    source .venv/bin/activate
    pip install -r requirements.txt
    pytest -q

## How it works

The API authenticates requests with a shared API key, extracts text from a PDF or UTF-8 upload, stores it in PostgreSQL, and publishes the invoice ID to Kafka. A worker asks the LLM for schema-shaped fields, then validates amounts and selected fields in code. Invalid or inconsistent results go to `NEEDS_REVIEW`.

```mermaid
flowchart LR
    Client -->|API key + file| API[FastAPI]
    API --> DB[(PostgreSQL)]
    API --> Queue[Kafka]
    Queue --> Worker[Extraction worker]
    Worker --> LLM[Chat model]
    Worker --> Checks[Schema and business checks]
    Checks --> DB
    Checks --> Review[NEEDS_REVIEW or APPROVED]
```

## Current scope

PDF text extraction only; scanned files need OCR and are not processed. The shared API key is suitable for a local single-user demo, not multi-user authorization. Duplicate detection is based on identical uploaded file content, not invoice number. This Compose setup uses single-node services; production use also needs managed secrets, TLS, backups, monitoring, and database migrations.
