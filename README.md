# Invoice Extractor
Upload -> Postgres -> Kafka -> worker -> LLM -> checks -> APPROVED or NEEDS_REVIEW.

    python -m venv .venv && source .venv/bin/activate
    pip install -r requirements.txt
    cp .env.example .env        # add your API key
    docker compose up -d        # wait a few seconds for Kafka
    python worker.py            # terminal 1
    uvicorn app:app             # terminal 2

    curl -F file=@sample_invoice.txt localhost:8000/invoices
    curl localhost:8000/invoices/1

Tests (no API key or services needed): `pytest -q`

Limits: no OCR (scanned files go to review), no authentication, duplicates are detected only for identical files.
