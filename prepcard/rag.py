import numpy as np
from .local_embed import local_embed
from .guardrails import harden_retrieved_text
from .db import get_chunks_for_scoring, blob_to_vec

def embed_text(text: str) -> np.ndarray:
    # Local deterministic embedding (no API keys needed)
    return local_embed(text)

def retrieve_context(query: str, top_k: int = 6) -> dict:
    q = embed_text(query)
    rows = get_chunks_for_scoring()
    scored = []
    for (chunk_id, lead_id, field_name, content, emb_blob, norm) in rows:
        v = blob_to_vec(emb_blob)
        score = float(np.dot(q, v)) if q.size == v.size else 0.0
        scored.append((score, {
            "chunk_id": chunk_id,
            "lead_id": int(lead_id),
            "field_name": field_name,
            "content": harden_retrieved_text(content),
            "score": score,
        }))
    scored.sort(key=lambda x: x[0], reverse=True)
    return {"query": query, "top_k": top_k, "results": [x[1] for x in scored[:top_k]]}

def generate_call_prep(lead: dict, retrieved: dict) -> dict:
    citations = [{
        "field_name": r["field_name"],
        "snippet": (r["content"][:220] + "…") if len(r["content"]) > 220 else r["content"]
    } for r in retrieved.get("results", [])[:8]]

    notes = (lead.get("notes") or "").strip()
    objections = (lead.get("objections") or "").strip()

    key_points = []
    if lead.get("source"): key_points.append(f"Source: {lead['source']}")
    if lead.get("last_contact"): key_points.append(f"Last contact: {lead['last_contact']}")
    if notes: key_points.append(f"Notes: {notes[:180]}{'…' if len(notes)>180 else ''}")

    risks = []
    if objections:
        risks.append(f"Objections: {objections[:180]}{'…' if len(objections)>180 else ''}")
    else:
        risks.append("Objections unknown: confirm early.")

    next_steps = [
        "Confirm space constraints and install timeline.",
        "Clarify support expectations and reliability concerns.",
        "Define a measurable pilot (success metrics + check-in cadence).",
    ]

    email = (
        f"Subject: Next steps for {lead.get('company','')}\n\n"
        f"Hi {lead.get('name','')},\n\n"
        f"Thanks again for the conversation. I’d love to align on (1) space/timeline, "
        f"(2) support expectations, and (3) what a successful pilot looks like.\n\n"
        f"If you’re open to it, I can send a short pilot outline and a checklist.\n\n"
        f"Best,\n[Your Name]\n"
    )

    return {
        "lead_id": int(lead["lead_id"]),
        "lead_name": lead.get("name",""),
        "company": lead.get("company",""),
        "call_prep": f"Prep for call with {lead.get('name','')} at {lead.get('company','')}. Focus on constraints, objections, and pilot definition.",
        "key_points": key_points[:6],
        "risks": risks[:6],
        "next_steps": next_steps[:6],
        "email_draft": email,
        "citations": citations[:10],
    }