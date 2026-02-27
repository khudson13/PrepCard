import streamlit as st
import pandas as pd
from prepcard.db import init_db, list_leads, get_lead, log_interaction
from prepcard.guardrails import safe_user_intent
from prepcard.rag import retrieve_context, generate_call_prep
from prepcard.schema import validate_output

def lead_row_to_dict(row):
    cols = ["lead_id","name","company","title","email","phone","source","status","last_contact","notes","objections"]
    return {cols[i]: row[i] for i in range(len(cols))}

st.set_page_config(page_title="PrepCard", layout="wide")
init_db()

st.title("PrepCard — Lead RAG Call Prep (Demo)")
st.caption("CSV → SQLite → retrieval w/ citations → structured call prep → logs")

leads = list_leads()
if not leads:
    st.warning("No leads found. Run ingestion first.")
    st.stop()

lead_options = {f"{lid} — {name} ({company})": lid for (lid, name, company, title, status) in leads}
selected = st.selectbox("Select a lead", list(lead_options.keys()))
lead_id = int(lead_options[selected])

lead_row = get_lead(lead_id)
lead = lead_row_to_dict(lead_row)

a, b = st.columns([1,1])
with a:
    st.subheader("Lead record")
    st.json({k: lead[k] for k in ["lead_id","name","company","title","email","phone","source","status","last_contact"]})
    st.text_area("Notes", lead.get("notes",""), height=160, disabled=True)
    st.text_area("Objections", lead.get("objections",""), height=120, disabled=True)

with b:
    st.subheader("Generate")
    intent = safe_user_intent(st.text_input("Intent", "Prepare for next call; focus on objections and next steps."))
    top_k = st.slider("Retrieved chunks", 3, 12, 6)

    if st.button("Generate PrepCard", type="primary"):
        query = f"{lead['name']} {lead['company']} {intent}"
        retrieved = retrieve_context(query=query, top_k=top_k)
        retrieved["results"] = [r for r in retrieved["results"] if int(r["lead_id"]) == lead_id]

        output = generate_call_prep(lead=lead, retrieved=retrieved)
        ok, errs = validate_output(output)

        if ok:
            st.success("Schema-valid output")
        else:
            st.error("Schema validation failed")
            st.write(errs)

        # ---- Pretty PrepCard rendering ----
        st.subheader("PrepCard")

        # Headline summary
        st.markdown(output.get("call_prep", ""))

        c1, c2, c3 = st.columns(3)
        with c1:
            st.markdown("### Key points")
            for x in output.get("key_points", []):
                st.markdown(f"- {x}")
        with c2:
            st.markdown("### Risks / objections")
            for x in output.get("risks", []):
                st.markdown(f"- {x}")
        with c3:
            st.markdown("### Next steps")
            for x in output.get("next_steps", []):
                st.markdown(f"- {x}")

        st.markdown("---")

        # Email draft
        st.markdown("### Email draft")
        st.code(output.get("email_draft", ""), language="text")
        st.caption("Tip: click inside the box, Ctrl+A then Ctrl+C to copy.")

        # Citations
        st.markdown("### Citations")
        cits = output.get("citations", [])
        if cits:
            st.dataframe(pd.DataFrame(cits), use_container_width=True)
        else:
            st.info("No citations returned.")

        # Optional: keep raw JSON + retrieval debug collapsible
        with st.expander("Raw output JSON"):
            st.json(output)

        with st.expander("Retrieved context (debug)"):
            st.json(retrieved)

        st.subheader("Output (JSON)")
        st.json(output)

        st.subheader("Citations")
        cits = output.get("citations", [])
        st.dataframe(pd.DataFrame(cits), use_container_width=True)

        st.subheader("Retrieved (debug)")
        st.json(retrieved)

        log_interaction(lead_id=lead_id, user_intent=intent, retrieved=retrieved, output=output)
        st.caption("Logged.")