import hashlib
import io
import json
import os
from typing import Literal
from fastapi import FastAPI, HTTPException, UploadFile
from kafka import KafkaProducer
from pypdf import PdfReader
from db import SCHEMA, query

app = FastAPI(title="Invoice Extractor")
query(SCHEMA)
producer = KafkaProducer(bootstrap_servers=os.environ["KAFKA_SERVER"],
                         value_serializer=lambda v: json.dumps(v).encode())


@app.post("/invoices", status_code=202)
def upload(file: UploadFile):
    content = file.file.read(5_000_001)
    if len(content) > 5_000_000:
        raise HTTPException(413, "File too large")
    try:
        if content.startswith(b"%PDF"):
            text = "\n".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(content)).pages)
        else:
            text = content.decode("utf-8")
    except Exception:
        raise HTTPException(400, "Send a PDF or UTF-8 text file")
    digest = hashlib.sha256(content).hexdigest()
    query("INSERT INTO invoices (content_hash, raw_text) VALUES (%s, %s) ON CONFLICT DO NOTHING",
          (digest, text.replace("\x00", "")))
    row = query("SELECT id, status FROM invoices WHERE content_hash=%s", (digest,))[0]
    if row["status"] == "PENDING":  # re-uploading also retries a lost message
        producer.send("invoices", row["id"]).get(timeout=10)
    return row


@app.get("/invoices/{invoice_id}")
def get_invoice(invoice_id: int):
    rows = query("SELECT id, status, data, issues FROM invoices WHERE id=%s", (invoice_id,))
    if not rows:
        raise HTTPException(404, "Not found")
    return rows[0]


@app.post("/invoices/{invoice_id}/review")
def review(invoice_id: int, decision: Literal["APPROVED", "REJECTED"]):
    # Demo: add authentication and role checks before real use
    rows = query("UPDATE invoices SET status=%s WHERE id=%s AND status='NEEDS_REVIEW' RETURNING id, status",
                 (decision, invoice_id))
    if not rows:
        raise HTTPException(409, "Invoice is not waiting for review")
    return rows[0]
