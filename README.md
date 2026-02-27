# Lead RAG Call-Prep Demo (SQLite + Streamlit)

## What it does
- Ingests a CSV of leads into SQLite
- Builds embeddings for searchable lead "context"
- Retrieves top-matching context for a selected lead
- Generates a cited "call prep card" + next steps
- Logs requests/responses for auditability
- Includes basic prompt-injection hardening + response schema validation

## Setup
```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
source .venv/bin/activate

pip install -r requirements.txt
python ingest.py data/leads.csv
streamlit run app.py
```
export OPENAI_API_KEY="your_key"
# optional:
export OPENAI_MODEL="gpt-4.1-mini"
export OPENAI_EMBED_MODEL="text-embedding-3-small"