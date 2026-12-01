# 🩺 ScribeShield Bharat

**Offline-First Ambient Clinical Intelligence for Indian Primary Health Centres (PHCs) & Tier-2/3 Clinics.**

ScribeShield Bharat listens to natural Hindi, Hinglish, and English doctor-patient consultations and automatically generates structured clinical notes, ABDM-aligned interoperability records, and vernacular patient dosage slips—designed to run on any standard clinic PC, laptop, or tablet, online or 100% offline.

🔗 **Live Web Demo:** [scribeshield-bharat.streamlit.app](https://scribeshield-bharat.streamlit.app/)

---

## 🚨 The Problem

Doctors in Indian PHCs and Tier-2/3 clinics manage **80–120 OPD consultations daily** under three structural constraints:
- **Unreliable Connectivity:** Rural internet dropouts break cloud-only AI medical scribes mid-consultation.
- **Data Privacy (DPDP Act 2023):** Sensitive patient audio and clinical histories require privacy-first, zero-egress local processing options.
- **Documentation Burnout:** Handwritten notes and manual prescriptions consume up to 40% of consultation time and often lead to unclear patient dosage instructions.

---

## ⚡ Key Capabilities

- **Multimodal Consultation Capture:** Supports live microphone recording (`st.audio_input`) and text transcripts in Hindi, Hinglish, and English.
- **100% Offline Voice-to-FHIR Pipeline:** Runs completely air-gapped on a standard CPU using a 2-stage local edge stack (**Whisper.cpp** for speech-to-text + **Ollama** for structured clinical extraction)—zero cloud calls and zero FFmpeg dependencies.
- **Multi-Model Cloud Auto-Fallback:** Automatically routes across multiple Gemini multimodal models (`gemini-3.5-flash-lite`, `gemini-3.6-flash`, `gemini-3.8-flash`, `gemini-3.1-flash-lite`, `gemini-4-hydrogen`) to prevent `503`/`429` disruptions, with automatic failover to local edge models when installed.
- **Instant Clinical Deliverables:**
  - **Doctor's SOAP Note:** Structured Subjective, Objective, Assessment, and Plan summary.
  - **ABDM FHIR R4 Bundle:** Downloadable JSON aligned with NRCeS `OPConsultationRecord` profiles using **SNOMED CT** and **ICD-10** clinical coding.
  - **Vernacular Patient Slip:** Printable Devanagari Hindi dosage instructions formatted for desk thermal printers (सुबह / दोपहर / रात).
  - **Verbatim Transcript:** Clean consultation log for clinical audit and verification.
- **Store-and-Forward Resiliency:** Persists every consultation immediately into a local **SQLite** buffer (`PENDING_SYNC`) and supports batch synchronization (`SYNCED_ABDM`) once connectivity returns.

---

## 🏗️ Hybrid Edge + Cloud Architecture

```text
🎙️ Doctor-Patient Consultation (Voice / Text)
                    │
        ┌───────────┴───────────┐
        ▼                       ▼
[100% Offline Edge Mode]   [Live Cloud Mode]
  1. Whisper.cpp (STT)      Multi-Model Gemini Router
     (small-q5_1, CPU)      (Auto-Fallback on 503/429)
  2. Ollama Local LLM                 │
     (qwen3:4b / gemma3:4b)           │
        │                             │
        └───────────┬─────────────────┘
                    ▼
   Structured JSON Extraction & ABDM FHIR R4 Builder
   ├── 📝 SOAP Note
   ├── 🏛️ ABDM FHIR R4 Bundle (SNOMED CT + ICD-10)
   └── 🖨️ Hindi Thermal Printer Slip
                    │
                    ▼
   💾 Local SQLite Store-and-Forward Buffer
   (Zero data loss offline -> Batch sync to ABDM)
```

---

## 📂 Project Structure

```text
scribeshield-bharat/
├── app.py                  # Streamlit UI, audio capture & SQLite store-and-forward buffer
├── engine.py               # Hybrid AI engine (Gemini fallback + Offline Whisper.cpp/Ollama + FHIR builder)
├── requirements.txt        # Lightweight cloud dependencies (streamlit, google-genai, requests, numpy)
├── .gitignore              # Excludes secrets, local SQLite DBs, and offline Whisper model weights
└── .streamlit/
    └── secrets.toml        # Local API key configuration (git-ignored)
```

---

## 🛠️ Local Setup & Installation

### 1. Standard Setup (Live Cloud Mode)

```bash
git clone [https://github.com/rohitksingh-021/scribeshield-bharat.git](https://github.com/rohitksingh-021/scribeshield-bharat.git)
cd scribeshield-bharat

python -m venv venv
# Windows:
venv\Scripts\activate
# macOS / Linux:
source venv/bin/activate

pip install -r requirements.txt
```

Create `.streamlit/secrets.toml` in the project root:

```toml
GEMINI_API_KEY = "your-gemini-api-key-here"
```

Launch the app:

```bash
streamlit run app.py
```

### 2. Optional: Enable 100% Offline Edge Mode (Local Voice + LLM)

Local edge packages are intentionally omitted from `requirements.txt` so cloud deployments stay lightweight. To run completely offline on a clinic PC:

1. **Install [Ollama](https://ollama.com/download)** and pull a lightweight multilingual model:
   ```bash
   ollama pull qwen3:4b
   ```
2. **Install local Whisper.cpp bindings** in your virtual environment:
   ```bash
   pip install pywhispercpp
   ```
3. **Pre-download the quantized multilingual Whisper model (`small-q5_1`, ~190 MB)** into `local_models/`:
   ```bash
   python -c "import os; from pywhispercpp.model import Model; os.makedirs('local_models', exist_ok=True); Model('small-q5_1', models_dir='local_models', redirect_whispercpp_logs_to=None); print('Offline Whisper ready!')"
   ```
4. Restart `streamlit run app.py`—the sidebar automatically detects Ollama and Whisper and unlocks **Local Edge AI (100% Offline Voice + Text)**.

---

## ☁️ Streamlit Community Cloud Deployment

1. Connect this repository on [share.streamlit.io](https://share.streamlit.io/) with **`app.py`** as the main file.
2. Open **Settings → Secrets** and add:
   ```toml
   GEMINI_API_KEY = "your-gemini-api-key-here"
   ```
3. Save and deploy—cloud mode automatically activates with multi-model Gemini fallback.

---

## 🧰 Tech Stack

| Layer | Technology |
| :--- | :--- |
| **Frontend & Audio Capture** | Streamlit (`st.audio_input`) |
| **Cloud Inference** | Google GenAI SDK (`google-genai`) with multi-model fallback |
| **Offline Speech-to-Text** | `pywhispercpp` (`whisper.cpp` + pure NumPy WAV resampling) |
| **Offline Clinical LLM** | Ollama (`qwen3:4b`, `gemma3:4b`) |
| **Interoperability** | ABDM FHIR R4 (`OPConsultationRecord`), SNOMED CT, ICD-10 |
| **Local Persistence** | SQLite3 (Store-and-Forward clinic buffer) |

---

## 🛡️ Privacy & Clinical Disclaimer

- **Zero-Egress Option:** In Local Edge Mode, neither consultation audio nor patient records leave the local clinic machine, aligning with **DPDP Act 2023** data minimization principles.
- **Clinical Oversight:** ScribeShield Bharat is a clinical documentation assistant. All generated SOAP notes, diagnostic codes, and dosage instructions must be reviewed and signed off by a registered medical practitioner before patient handover.