import pandas as pd
import numpy as np
from .db import init_db, reset_db, upsert_leads, clear_chunks, insert_chunks, vec_to_blob
from .guardrails import sanitize_field
from .rag import embed_text

CHUNK_FIELDS = ["notes", "objections", "company", "title", "source", "status", "last_contact"]

def make_chunks(row: dict):
    lead_id = int(row["lead_id"])
    chunks = []
    for field in CHUNK_FIELDS:
        val = sanitize_field(row.get(field, ""))
        if val:
            chunks.append((lead_id, field, f"{field}: {val}"))
    composite = []
    for field in ["name", "company", "title", "notes", "objections"]:
        val = sanitize_field(row.get(field, ""))
        if val:
            composite.append(f"{field}: {val}")
    if composite:
        chunks.append((lead_id, "composite", "\n".join(composite)))
    return chunks

def ingest(csv_path: str, fresh: bool = True) -> None:
    init_db()
    if fresh:
        reset_db()

    df = pd.read_csv(csv_path, dtype=str, keep_default_na=False, encoding="utf-8-sig")
    df.columns = [c.strip().lstrip("\ufeff") for c in df.columns]

    if "lead_id" not in df.columns:
        raise ValueError(f"CSV must include lead_id column. Found: {df.columns.tolist()}")

    df["lead_id"] = pd.to_numeric(df["lead_id"].astype(str).str.strip(), errors="raise").astype(int)

    lead_cols = ["lead_id","name","company","title","email","phone","source","status","last_contact","notes","objections"]
    for c in lead_cols:
        if c not in df.columns:
            df[c] = ""

    rows = []
    for _, r in df.iterrows():
        row = [r.get(c, "") for c in lead_cols]
        row[0] = int(row[0])
        rows.append(tuple(row))
    upsert_leads(rows)

    clear_chunks()
    chunk_rows = []
    for _, r in df.iterrows():
        row = r.to_dict()
        for (lead_id, field_name, content) in make_chunks(row):
            vec = embed_text(content)
            norm = float(np.linalg.norm(vec))
            chunk_rows.append((int(lead_id), field_name, content, vec_to_blob(vec), norm if norm > 0 else 1.0))
    insert_chunks(chunk_rows)
    print(f"Ingested {len(df)} leads, created {len(chunk_rows)} chunks.")