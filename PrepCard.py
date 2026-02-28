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

# ---------- Session state ----------
# Cache generated artifacts per lead so tab changes / text edits don't wipe output.
if "prepcard_by_lead" not in st.session_state:
    st.session_state.prepcard_by_lead = {}  # lead_id -> {"output":..., "retrieved":..., "ok":..., "errs":...}

# Persist edited email per lead.
if "edited_email_by_lead" not in st.session_state:
    st.session_state.edited_email_by_lead = {}  # lead_id -> str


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

a, b = st.columns([1, 1])

with a:
    st.subheader("Lead record")
    st.json({k: lead[k] for k in ["lead_id","name","company","title","email","phone","source","status","last_contact"]})
    st.text_area("Notes", lead.get("notes",""), height=160, disabled=True)
    st.text_area("Objections", lead.get("objections",""), height=120, disabled=True)

with b:
    st.subheader("Generate")
    intent = safe_user_intent(st.text_input("Intent", "Prepare for next call; focus on objections and next steps."))
    top_k = st.slider("Retrieved chunks", 3, 12, 6)

    generate_clicked = st.button("Generate PrepCard", type="primary")

    # ----- Compute ONLY on click -----
    if generate_clicked:
        query = f"{lead['name']} {lead['company']} {intent}"
        retrieved = retrieve_context(query=query, top_k=top_k)
        retrieved["results"] = [r for r in retrieved["results"] if int(r["lead_id"]) == lead_id]

        output = generate_call_prep(lead=lead, retrieved=retrieved)
        ok, errs = validate_output(output)

        # Cache for persistence across reruns/tab switches/text edits
        st.session_state.prepcard_by_lead[lead_id] = {
            "output": output,
            "retrieved": retrieved,
            "ok": ok,
            "errs": errs,
            "intent": intent,
            "top_k": top_k,
        }

        # Initialize editable email for this lead on first generation (or overwrite each generation—your choice)
        st.session_state.edited_email_by_lead[lead_id] = output.get("email_draft", "")

        # Log once per generation
        log_interaction(lead_id=lead_id, user_intent=intent, retrieved=retrieved, output=output)

    # ----- Render from cached state every rerun -----
    pc = st.session_state.prepcard_by_lead.get(lead_id)

    if not pc:
        st.info("Click **Generate PrepCard** to create results for this lead.")
    else:
        output = pc["output"]
        retrieved = pc["retrieved"]
        ok = pc["ok"]
        errs = pc["errs"]

        tab1, tab2, tab3, tab4 = st.tabs(["PrepCard", "Email", "Citations", "Debug"])

        with tab1:
            st.subheader("PrepCard")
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
            if ok:
                st.success("Schema-valid output")
            else:
                st.error("Schema validation failed")
                st.write(errs)

        with tab2:
            st.subheader("Email draft")
            st.info("Demo note: this email is a scripted template (offline/no LLM). Swap-in point: 'generate_call_prep()' in `prepcard/rag.py` can replace `email_draft` with an LLM-generated draft using `lead + retrieved` context.")

            # Persist edits per lead
            if lead_id not in st.session_state.edited_email_by_lead:
                st.session_state.edited_email_by_lead[lead_id] = output.get("email_draft", "")

            st.session_state.edited_email_by_lead[lead_id] = st.text_area(
                "Edit before sending",
                value=st.session_state.edited_email_by_lead[lead_id],
                height=220,
                key=f"email_editor_{lead_id}",  # ensures widget stability per lead
            )

            st.download_button(
                "Download email.txt",
                st.session_state.edited_email_by_lead[lead_id],
                file_name=f"email_lead_{lead_id}.txt",
            )

        with tab3:
            st.subheader("Citations")
            cits = output.get("citations", [])
            if cits:
                st.dataframe(pd.DataFrame(cits), use_container_width=True)
            else:
                st.info("No citations returned.")

        with tab4:
            st.subheader("Debug (dev)")
            st.markdown("**Raw output JSON**")
            st.json(output)
            st.markdown("**Retrieved context**")
            st.json(retrieved)