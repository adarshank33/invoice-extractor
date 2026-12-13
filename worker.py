"""Consumes invoice ids. Offset is committed after the DB write (at-least-once)."""
import json
import logging
import os
import time
from kafka import KafkaConsumer
from psycopg.types.json import Jsonb
from db import SCHEMA, query
from extractor import process


def handle(invoice_id: int):
    rows = query("SELECT raw_text FROM invoices WHERE id=%s AND status='PENDING'", (invoice_id,))
    if not rows:  # already processed, so redelivery is harmless
        return
    for attempt in range(3):
        try:
            status, data, issues = process(rows[0]["raw_text"])
            break
        except Exception:
            logging.exception("LLM call failed for invoice %s", invoice_id)
            time.sleep(2 ** attempt)
    else:
        status, data, issues = "FAILED", None, ["LLM unavailable"]
    query("UPDATE invoices SET status=%s, data=%s, issues=%s WHERE id=%s",
          (status, Jsonb(data), Jsonb(issues), invoice_id))


if __name__ == "__main__":
    required = ("LLM_API_KEY", "LLM_BASE_URL", "LLM_MODEL")
    missing = [name for name in required if not os.environ.get(name)]
    if missing:
        raise RuntimeError(f"Missing required environment variables: {', '.join(missing)}")
    if any(os.environ[name].startswith("replace_with_") for name in required):
        raise RuntimeError("Replace the example LLM settings in .env with your provider values")
    query(SCHEMA)
    consumer = KafkaConsumer("invoices", bootstrap_servers=os.environ["KAFKA_SERVER"], group_id="extractors",
                             enable_auto_commit=False, auto_offset_reset="earliest",
                             value_deserializer=lambda v: json.loads(v))
    for message in consumer:
        handle(message.value)
        consumer.commit()
