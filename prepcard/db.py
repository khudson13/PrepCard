import sqlite3
from contextlib import contextmanager
from pathlib import Path
import json
import numpy as np

DB_PATH = str(Path(__file__).resolve().parent.parent / "rag_demo.sqlite")


@contextmanager
def connect():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA foreign_keys=ON;")
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db() -> None:
    with connect() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS leads (
                lead_id INTEGER PRIMARY KEY,
                name TEXT,
                company TEXT,
                title TEXT,
                email TEXT,
                phone TEXT,
                source TEXT,
                status TEXT,
                last_contact TEXT,
                notes TEXT,
                objections TEXT
            );
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS lead_chunks (
                chunk_id INTEGER PRIMARY KEY AUTOINCREMENT,
                lead_id INTEGER NOT NULL,
                field_name TEXT NOT NULL,
                content TEXT NOT NULL,
                embedding BLOB NOT NULL,
                norm REAL NOT NULL,
                FOREIGN KEY (lead_id) REFERENCES leads(lead_id) ON DELETE CASCADE
            );
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS logs (
                log_id INTEGER PRIMARY KEY AUTOINCREMENT,
                ts DATETIME DEFAULT CURRENT_TIMESTAMP,
                lead_id INTEGER,
                user_intent TEXT,
                retrieved_json TEXT,
                output_json TEXT
            );
            """
        )


def reset_db() -> None:
    # Hard reset tables, but keep file stable
    with connect() as conn:
        conn.execute("DROP TABLE IF EXISTS lead_chunks;")
        conn.execute("DROP TABLE IF EXISTS logs;")
        conn.execute("DROP TABLE IF EXISTS leads;")
    init_db()


def upsert_leads(rows) -> None:
    with connect() as conn:
        conn.executemany(
            """
            INSERT INTO leads (
                lead_id, name, company, title, email, phone, source, status, last_contact, notes, objections
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(lead_id) DO UPDATE SET
                name=excluded.name,
                company=excluded.company,
                title=excluded.title,
                email=excluded.email,
                phone=excluded.phone,
                source=excluded.source,
                status=excluded.status,
                last_contact=excluded.last_contact,
                notes=excluded.notes,
                objections=excluded.objections;
            """,
            rows,
        )


def clear_chunks() -> None:
    with connect() as conn:
        conn.execute("DELETE FROM lead_chunks;")


def insert_chunks(chunks) -> None:
    with connect() as conn:
        conn.executemany(
            """
            INSERT INTO lead_chunks (lead_id, field_name, content, embedding, norm)
            VALUES (?, ?, ?, ?, ?);
            """,
            chunks,
        )


def list_leads():
    with connect() as conn:
        return conn.execute(
            "SELECT lead_id, name, company, title, status FROM leads ORDER BY lead_id ASC;"
        ).fetchall()


def get_lead(lead_id: int):
    with connect() as conn:
        return conn.execute(
            """
            SELECT lead_id, name, company, title, email, phone, source, status, last_contact, notes, objections
            FROM leads WHERE lead_id = ?;
            """,
            (lead_id,),
        ).fetchone()


def get_chunks_for_scoring():
    with connect() as conn:
        return conn.execute(
            "SELECT chunk_id, lead_id, field_name, content, embedding, norm FROM lead_chunks;"
        ).fetchall()


def log_interaction(lead_id: int, user_intent: str, retrieved: dict, output: dict) -> None:
    with connect() as conn:
        conn.execute(
            """
            INSERT INTO logs (lead_id, user_intent, retrieved_json, output_json)
            VALUES (?, ?, ?, ?);
            """,
            (lead_id, user_intent, json.dumps(retrieved), json.dumps(output)),
        )


def vec_to_blob(vec: np.ndarray) -> bytes:
    return np.asarray(vec, dtype=np.float32).tobytes()


def blob_to_vec(blob: bytes) -> np.ndarray:
    return np.frombuffer(blob, dtype=np.float32)