import os
import psycopg
from dotenv import load_dotenv
from psycopg.rows import dict_row

load_dotenv()
SCHEMA = """CREATE TABLE IF NOT EXISTS invoices (
  id SERIAL PRIMARY KEY, content_hash TEXT UNIQUE NOT NULL, raw_text TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'PENDING', data JSONB, issues JSONB)"""


def query(sql: str, params=()):
    with psycopg.connect(os.environ["DATABASE_URL"], row_factory=dict_row, connect_timeout=5) as conn:
        cursor = conn.execute(sql, params)
        return cursor.fetchall() if cursor.description else []
