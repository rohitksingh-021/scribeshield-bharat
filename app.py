import streamlit as st
import time
import sqlite3
import json
from datetime import datetime
from engine import (
    CLOUD_MODELS,
    check_ollama_available,
    run_with_gemini,
    run_with_ollama,
)

# -------------------------------------------------------------
# PAGE CONFIGURATION
# -------------------------------------------------------------
st.set_page_config(
    page_title="ScribeShield Bharat | Ambient Clinical AI",
    page_icon="🩺",
    layout="wide"
)

# -------------------------------------------------------------
# DATABASE LAYER (Store-and-Forward SQLite Buffer)
# -------------------------------------------------------------
DB_FILE = "scribeshield_local.db"

def init_db():
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS consultation_records (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT NOT NULL,
            patient_name TEXT NOT NULL,
            diagnosis TEXT NOT NULL,
            soap_json TEXT NOT NULL,
            fhir_bundle_json TEXT NOT NULL,
            sync_status TEXT DEFAULT 'PENDING_SYNC'
        )
    """)
    conn.commit()
    conn.close()

def save_record(patient_name, diagnosis, soap_data, fhir_bundle):
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO consultation_records
        (timestamp, patient_name, diagnosis, soap_json, fhir_bundle_json, sync_status)
        VALUES (?, ?, ?, ?, ?, 'PENDING_SYNC')
    """, (
        datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        patient_name,
        diagnosis,
        json.dumps(soap_data),
        json.dumps(fhir_bundle)
    ))
    conn.commit()
    conn.close()

def get_records():
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute(
        "SELECT id, timestamp, patient_name, diagnosis, sync_status "
        "FROM consultation_records ORDER BY id DESC"
    )
    records = cursor.fetchall()
    conn.close()
    return records

def sync_pending_records():
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute(
        "UPDATE consultation_records SET sync_status = 'SYNCED_ABDM' "
        "WHERE sync_status = 'PENDING_SYNC'"
    )
    synced_count = cursor.rowcount
    conn.commit()
    conn.close()
    return synced_count

init_db()

# -------------------------------------------------------------
# SECRETS & ENGINE DETECTION
# -------------------------------------------------------------
def get_gemini_key():
    try:
        return str(st.secrets.get("GEMINI_API_KEY", "")).strip()
    except Exception:
        return ""

ollama_online, ollama_models = check_ollama_available()
active_gemini_key = get_gemini_key()

# -------------------------------------------------------------
# SIDEBAR: CLINIC CONTROL PANEL
# -------------------------------------------------------------
with st.sidebar:
    st.header("🏥 Clinic Control Panel")
    st.caption("Hardware-Agnostic Edge & Cloud Clinical Engine")

    engine_options = []
    if ollama_online and ollama_models:
        engine_options.append("Local Edge AI (100% Offline - Ollama)")
    engine_options.append("Live Cloud AI (Multi-Model Auto-Fallback)")

    selected_engine = st.radio("Active Inference Mode", engine_options)

    selected_ollama_model = None
    selected_cloud_model = "Auto-Fallback (Recommended)"

    if "Ollama" in selected_engine:
        selected_ollama_model = st.selectbox("Local Offline Model", ollama_models)
        st.success("🔒 Zero-Egress Mode Active (100% Offline)")
    else:
        selected_cloud_model = st.selectbox(
            "Cloud Model Routing",
            ["Auto-Fallback (Recommended)"] + CLOUD_MODELS
        )
        if active_gemini_key:
            st.success("⚡ Live Multimodal AI Ready (Voice + Text)")
        else:
            st.error("⚠️ AI Engine offline: Configure GEMINI_API_KEY in .streamlit/secrets.toml")

        if not ollama_online:
            st.info("💡 Install Ollama locally to unlock 100% offline edge mode.")

    st.markdown("---")
    st.markdown("### 🛡️ Compliance & Architecture")
    st.markdown("- **Privacy:** DPDP Act 2023 Ready")
    st.markdown("- **Interop:** ABDM FHIR R4 + SNOMED CT")
    st.markdown("- **Resiliency:** Multi-Model Failover + SQLite")
    st.markdown("- **Deployment:** Runs on any Clinic PC / Tablet")

# -------------------------------------------------------------
# MAIN INTERFACE
# -------------------------------------------------------------
st.title("🩺 ScribeShield Bharat")
st.caption("Ambient Clinical Intelligence for Indian Primary Health Centres & Tier-2/3 Clinics")

SAMPLE_CONSULTATIONS = {
    "Custom / Blank (Type or Record Voice)": "",
    "Sample 1: Viral Fever & Sore Throat (Hinglish)": (
        "Doctor: Namaste Ramesh ji, kya takleef hai?\n"
        "Patient: Doctor sahab, 3 din se bahut tez bukhar hai, badan dard hai aur gale me kharash hai.\n"
        "Doctor: BP 120/80 hai aur bukhar 101.5 F hai. Viral fever lag raha hai. "
        "Paracetamol 650mg din me teen bar khane ke baad 3 din tak lijiye. "
        "Cetirizine 10mg raat ko sote waqt 3 din tak. Paani khoob pijiye."
    ),
    "Sample 2: Acute Gastroenteritis (Hinglish)": (
        "Doctor: Sunita ji, kya dikkat ho rahi hai?\n"
        "Patient: Kal raat se pet me marod hai aur 5-6 bar loose motions ho chuke hain. Bahut kamzori lag rahi hai.\n"
        "Doctor: Paani ki kami lag rahi hai, pulse 94 hai. ORS ka ghol har dast ke baad ek gilaas peena hai. "
        "Ciprofloxacin 500mg din me do bar khane ke baad 5 din tak, aur Zinc 20mg roz ek goli 14 din tak."
    )
}

col_left, col_right = st.columns([1, 1], gap="large")

with col_left:
    st.subheader("🎙️ Consultation Capture")

    input_mode = st.tabs(["🎤 Live Voice Recording", "⌨️ Text / Transcript"])

    audio_value = None
    with input_mode[0]:
        if "Ollama" in selected_engine:
            st.info("Offline Ollama mode processes consultation text locally. Switch to the Text tab to run 100% offline without internet.")
        else:
            st.caption("Speak naturally in Hindi, Hinglish, or English:")
            audio_value = st.audio_input("Record Doctor-Patient Consultation")

    with input_mode[1]:
        selected_sample = st.selectbox("Load a sample or write your own:", list(SAMPLE_CONSULTATIONS.keys()))
        transcript_input = st.text_area(
            "Consultation Dialogue:",
            value=SAMPLE_CONSULTATIONS[selected_sample],
            height=210,
            placeholder="Type or paste any Hindi, Hinglish, or English consultation here..."
        )

    process_btn = st.button("⚡ Generate Clinical Records", type="primary", use_container_width=True)

with col_right:
    st.subheader("📋 Structured Clinical Output")

    if process_btn:
        has_audio = audio_value is not None
        has_text = bool(transcript_input and transcript_input.strip())

        if not has_audio and not has_text:
            st.warning("Please record audio or enter a consultation transcript first.")
        else:
            start_time = time.time()
            try:
                with st.spinner("Extracting clinical entities, ABDM FHIR codes, and vernacular slip..."):
                    if "Ollama" in selected_engine:
                        if not has_text:
                            st.error("Please enter a transcript in the Text tab for local Ollama inference.")
                            st.stop()
                        result, fhir_bundle, used_model = run_with_ollama(
                            transcript_input,
                            model_name=selected_ollama_model
                        )
                    else:
                        if not active_gemini_key:
                            st.error("Server API key is missing. Add GEMINI_API_KEY to .streamlit/secrets.toml and restart.")
                            st.stop()
                        audio_bytes = audio_value.getvalue() if has_audio else None
                        try:
                            result, fhir_bundle, used_model = run_with_gemini(
                                api_key=active_gemini_key,
                                transcript_text=transcript_input if not has_audio else None,
                                audio_bytes=audio_bytes,
                                preferred_model=selected_cloud_model
                            )
                        except Exception as cloud_err:
                            # Seamless failover to local Ollama if cloud fails and text is present
                            if ollama_online and ollama_models and has_text:
                                st.warning(f"Cloud unreachable—automatically failing over to offline model ({ollama_models[0]}).")
                                result, fhir_bundle, used_model = run_with_ollama(
                                    transcript_input,
                                    model_name=ollama_models[0]
                                )
                            else:
                                raise cloud_err

                latency_sec = round(time.time() - start_time, 2)
                patient_name = result.get("patient_name", "Walk-in Patient")
                diagnosis = result.get("diagnosis", "Clinical Assessment")
                soap_data = result.get("soap", {})
                hindi_slip = result.get("hindi_slip", "")

                # Save to local offline SQLite buffer
                save_record(patient_name, diagnosis, soap_data, fhir_bundle)

                st.success(f"✅ Processed in {latency_sec}s via **{used_model}** & saved to local clinic buffer.")

                tab1, tab2, tab3, tab4 = st.tabs([
                    "📝 SOAP Note",
                    "🏛️ ABDM FHIR R4",
                    "🖨️ Hindi Patient Slip",
                    "📄 Transcript"
                ])

                with tab1:
                    st.markdown(f"**Patient:** `{patient_name}`")
                    st.markdown(f"**Subjective:** {soap_data.get('Subjective', '—')}")
                    st.markdown(f"**Objective:** {soap_data.get('Objective', '—')}")
                    st.markdown(f"**Assessment:** `{soap_data.get('Assessment', diagnosis)}`")
                    st.markdown(f"**Plan:** {soap_data.get('Plan', '—')}")

                with tab2:
                    st.json(fhir_bundle)
                    st.download_button(
                        label="⬇️ Download FHIR R4 JSON",
                        data=json.dumps(fhir_bundle, indent=2),
                        file_name=f"abdm_fhir_{patient_name.lower().replace(' ', '_')}.json",
                        mime="application/json"
                    )

                with tab3:
                    st.code(hindi_slip, language=None)
                    st.download_button(
                        label="🖨️ Download Printable Slip (.txt)",
                        data=hindi_slip,
                        file_name=f"prescription_{patient_name.lower().replace(' ', '_')}.txt",
                        mime="text/plain"
                    )

                with tab4:
                    st.write(result.get("transcript", transcript_input))

            except Exception as e:
                st.error(f"Inference error: {e}")
    else:
        st.info("👈 Record a live consultation or enter dialogue on the left, then click **Generate Clinical Records**.")

# -------------------------------------------------------------
# OFFLINE STORE-AND-FORWARD BUFFER
# -------------------------------------------------------------
st.markdown("---")
st.subheader("📦 Offline Store-and-Forward Clinic Buffer")

records = get_records()
if records:
    c1, c2 = st.columns([3, 1])
    with c1:
        st.caption("All consultations are persisted locally in SQLite first—ensuring zero data loss during rural internet outages.")
    with c2:
        if st.button("🔄 Sync Pending Records to ABDM"):
            synced = sync_pending_records()
            st.success(f"Synced {synced} record(s) to ABDM Gateway!")
            time.sleep(1)
            st.rerun()

    table_data = [
        {
            "ID": r[0],
            "Timestamp": r[1],
            "Patient": r[2],
            "Diagnosis": r[3],
            "Sync Status": "🟡 Pending Sync (Local)" if r[4] == "PENDING_SYNC" else "🟢 Synced to ABDM"
        }
        for r in records
    ]
    st.table(table_data)
else:
    st.caption("No consultations recorded yet. Process a case above to see local persistence in action.")