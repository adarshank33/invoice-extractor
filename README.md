# Invoice Extractor

A small asynchronous invoice-processing demo. It stores uploads in PostgreSQL, queues work through Kafka, extracts structured fields with an LLM, and sends results that fail deterministic checks to review.

## Run locally

Requirements: Python 3.10+ and Docker.

    python -m venv .venv && source .venv/bin/activate
    pip install -r requirements.txt
    docker compose up -d

For live extraction, copy `.env.example` to `.env` and set `LLM_API_KEY` for your OpenAI-compatible provider. Start the worker and API in separate terminals:

    python worker.py
    uvicorn app:app

Upload the included text invoice and check its processing status:

    curl -F file=@sample_invoice.txt localhost:8000/invoices
    curl localhost:8000/invoices/1

Run the offline tests without an API key or running services:

    pytest -q

## How it works

The API extracts text from a PDF or UTF-8 upload, stores it in PostgreSQL, and publishes the invoice ID to Kafka. A worker asks the LLM for schema-shaped fields, then validates amounts and selected fields in code. Invalid or inconsistent results go to `NEEDS_REVIEW`.

## Current scope

PDF text extraction only; scanned documents need OCR and are not processed. The demo has no authentication. Duplicate detection is based on identical uploaded file content, not invoice number.
