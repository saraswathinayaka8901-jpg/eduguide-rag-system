import os
import re
import sqlite3
import uuid
from datetime import datetime
from PyPDF2 import PdfReader

ROOT = os.path.dirname(__file__)
DATA_DIR = os.path.join(ROOT, "data")
DB_PATH = os.path.join(DATA_DIR, "documents.db")

os.makedirs(DATA_DIR, exist_ok=True)

CHUNK_SIZE = 1000
CHUNK_OVERLAP = 200
MAX_CHUNK_FETCH = 5000


def get_conn():
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_conn()
    cursor = conn.cursor()
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS documents (
            id TEXT PRIMARY KEY,
            name TEXT,
            filename TEXT,
            source TEXT,
            page_count INTEGER,
            uploaded_at TEXT
        )
        """
    )
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS chunks (
            id TEXT PRIMARY KEY,
            doc_id TEXT,
            doc_name TEXT,
            page_number INTEGER,
            chunk_index INTEGER,
            text TEXT,
            created_at TEXT,
            FOREIGN KEY(doc_id) REFERENCES documents(id)
        )
        """
    )
    conn.commit()
    return conn


conn = init_db()


def normalize_text(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip())


def chunk_text(text: str, max_size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP):
    text = normalize_text(text)
    if len(text) <= max_size:
        return [text]

    chunks = []
    start = 0
    while start < len(text):
        end = min(start + max_size, len(text))
        chunk = text[start:end]
        chunks.append(chunk)
        if end == len(text):
            break
        start = end - overlap
    return chunks


def insert_chunk(doc_id, doc_name, page_number, chunk_index, text):
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO chunks (id, doc_id, doc_name, page_number, chunk_index, text, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (uuid.uuid4().hex, doc_id, doc_name, page_number, chunk_index, text, datetime.utcnow().isoformat()),
    )
    conn.commit()


def add_document(name: str, source: str, page_count: int, filename: str):
    cursor = conn.cursor()
    doc_id = uuid.uuid4().hex
    cursor.execute(
        "INSERT INTO documents (id, name, filename, source, page_count, uploaded_at) VALUES (?, ?, ?, ?, ?, ?)",
        (doc_id, name, filename, source, page_count, datetime.utcnow().isoformat()),
    )
    conn.commit()
    return doc_id


def ingest_pdf(file_path: str, display_name: str = None):
    source = os.path.basename(file_path)
    reader = PdfReader(file_path)
    page_count = len(reader.pages)
    doc_id = add_document(display_name or source, source, page_count, source)
    total_chunks = 0
    for page_number, page in enumerate(reader.pages, start=1):
        page_text = page.extract_text() or ""
        if not page_text.strip():
            continue
        chunks = chunk_text(page_text)
        for chunk_index, chunk in enumerate(chunks, start=1):
            insert_chunk(doc_id, display_name or source, page_number, chunk_index, chunk)
            total_chunks += 1
    return {
        "doc_id": doc_id,
        "name": display_name or source,
        "page_count": page_count,
        "chunks": total_chunks,
    }


def ingest_text(content: str, display_name: str):
    doc_id = add_document(display_name, display_name, 1, display_name)
    chunks = chunk_text(content)
    for chunk_index, chunk in enumerate(chunks, start=1):
        insert_chunk(doc_id, display_name, 1, chunk_index, chunk)
    return {
        "doc_id": doc_id,
        "name": display_name,
        "page_count": 1,
        "chunks": len(chunks),
    }


def delete_document(doc_id: str):
    cursor = conn.cursor()
    cursor.execute("DELETE FROM chunks WHERE doc_id = ?", (doc_id,))
    cursor.execute("DELETE FROM documents WHERE id = ?", (doc_id,))
    conn.commit()


def delete_page(doc_id: str, page_number: int):
    cursor = conn.cursor()
    cursor.execute("DELETE FROM chunks WHERE doc_id = ? AND page_number = ?", (doc_id, page_number))
    conn.commit()


def list_documents():
    cursor = conn.cursor()
    cursor.execute("SELECT id, name, filename, source, page_count, uploaded_at FROM documents ORDER BY uploaded_at DESC")
    return [dict(row) for row in cursor.fetchall()]


def list_chunks(doc_id: str = None, limit: int = MAX_CHUNK_FETCH):
    if limit is None or limit <= 0:
        limit = MAX_CHUNK_FETCH
    limit = min(limit, MAX_CHUNK_FETCH)
    cursor = conn.cursor()
    if doc_id:
        cursor.execute("SELECT id, doc_id, doc_name, page_number, chunk_index, text FROM chunks WHERE doc_id = ? ORDER BY page_number, chunk_index LIMIT ?", (doc_id, limit))
    else:
        cursor.execute("SELECT id, doc_id, doc_name, page_number, chunk_index, text FROM chunks ORDER BY page_number, chunk_index LIMIT ?", (limit,))
    return [dict(row) for row in cursor.fetchall()]


def get_all_chunks():
    cursor = conn.cursor()
    cursor.execute("SELECT id, doc_id, doc_name, page_number, chunk_index, text FROM chunks")
    return [dict(row) for row in cursor.fetchall()]
