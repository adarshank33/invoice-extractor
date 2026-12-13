import hashlib
import io
import json
import os
from typing import Literal
from fastapi import Depends, FastAPI, Header, HTTPException, UploadFile
from kafka import KafkaProducer
from kafka.errors import KafkaError
from pypdf import PdfReader
from pypdf.errors import PdfReadError
import psycopg
from db import SCHEMA, query
from security import valid_api_key

app = FastAPI(title="Invoice Extractor")
query(SCHEMA)
API_KEY = os.environ.get("API_KEY", "")
if len(API_KEY) < 32 or API_KEY.startswith("replace_with_"):
    raise RuntimeError("API_KEY must be set to a random value of at least 32 characters")
producer = KafkaProducer(bootstrap_servers=os.environ["KAFKA_SERVER"],
                         request_timeout_ms=10000,
                         max_block_ms=5000,
                         value_serializer=lambda v: json.dumps(v).encode())


def require_api_key(x_api_key: str = Header(default="")):
    if not valid_api_key(x_api_key, API_KEY):
        raise HTTPException(401, "Invalid API key")


@app.get("/health/live")
def liveness():
    return {"status": "ok"}


@app.get("/health/ready")
def readiness():
    try:
        query("SELECT 1")
    except psycopg.Error as error:
        raise HTTPException(503, "Database is unavailable") from error
    try:
        if not producer.partitions_for("invoices"):
            raise HTTPException(503, "Kafka is unavailable")
    except KafkaError as error:
        raise HTTPException(503, "Kafka is unavailable") from error
    return {"status": "ready"}


@app.post("/invoices", status_code=202, dependencies=[Depends(require_api_key)])
def upload(file: UploadFile):
    content = file.file.read(5_000_001)
    if len(content) > 5_000_000:
        raise HTTPException(413, "File too large")
    try:
        if content.startswith(b"%PDF"):
            text = "\n".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(content)).pages)
        else:
            text = content.decode("utf-8")
    except (PdfReadError, UnicodeDecodeError, ValueError) as error:
        raise HTTPException(400, "Send a valid text PDF or UTF-8 text file") from error
    digest = hashlib.sha256(content).hexdigest()
    query("INSERT INTO invoices (content_hash, raw_text) VALUES (%s, %s) ON CONFLICT DO NOTHING",
          (digest, text.replace("\x00", "")))
    row = query("SELECT id, status FROM invoices WHERE content_hash=%s", (digest,))[0]
    if row["status"] == "PENDING":
        try:
            producer.send("invoices", row["id"]).get(timeout=10)
        except (KafkaError, TimeoutError) as error:
            raise HTTPException(503, "Processing queue unavailable; retry the same upload") from error
    return row


@app.get("/invoices/{invoice_id}", dependencies=[Depends(require_api_key)])
def get_invoice(invoice_id: int):
    rows = query("SELECT id, status, data, issues FROM invoices WHERE id=%s", (invoice_id,))
    if not rows:
        raise HTTPException(404, "Not found")
    return rows[0]


@app.post("/invoices/{invoice_id}/review", dependencies=[Depends(require_api_key)])
def review(invoice_id: int, decision: Literal["APPROVED", "REJECTED"]):
    rows = query("UPDATE invoices SET status=%s WHERE id=%s AND status='NEEDS_REVIEW' RETURNING id, status",
                 (decision, invoice_id))
    if not rows:
        raise HTTPException(409, "Invoice is not waiting for review")
    return rows[0]
