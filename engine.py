import io
import json
import os
import re
import time
import wave
import numpy as np
import requests
from google import genai
from google.genai import types

# Optional local offline Speech-to-Text (auto-detected on local PC, skipped on Streamlit Cloud)
try:
    from pywhispercpp.model import Model as WhisperCppModel
    LOCAL_WHISPER_AVAILABLE = True
except ImportError:
    WhisperCppModel = None
    LOCAL_WHISPER_AVAILABLE = False

LOCAL_WHISPER_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "local_models")
WHISPER_MODELS = ["small-q5_1", "base-q5_1", "small"]
_WHISPER_CACHE = {}

# Free-tier multimodal models ordered by speed & availability (all support audio + text)
CLOUD_MODELS = [
    "gemini-3.5-flash-lite",
    "gemini-3.6-flash",
    "gemini-3.8-flash",
    "gemini-3.1-flash-lite",
    "gemini-4-hydrogen",
]

CLINICAL_SYSTEM_PROMPT = """
You are ScribeShield Bharat, an expert clinical documentation AI built for Indian Primary Health Centres (PHCs) and Tier-2/3 clinics.
Analyze the provided doctor-patient consultation (audio or text in Hindi, Hinglish, or English) and return ONLY a valid JSON object matching this exact schema:

{
  "patient_name": "Extracted patient name, or 'Walk-in Patient' if not mentioned",
  "transcript": "Clean verbatim transcript of the consultation (if audio was provided; otherwise echo the input text)",
  "diagnosis": "Primary clinical diagnosis",
  "icd10_code": "Standard ICD-10 code (e.g., R50.9, A09, J06.9)",
  "snomed_diagnosis_code": "SNOMED CT concept ID for the diagnosis",
  "primary_medication": "Main prescribed medication with dosage",
  "snomed_medication_code": "SNOMED CT concept ID for the medication",
  "soap": {
    "Subjective": "Patient symptoms, duration, and history",
    "Objective": "Vitals, physical findings, or 'Not recorded'",
    "Assessment": "Diagnosis with ICD-10 code",
    "Plan": "Medications, dosages, advice, and follow-up"
  },
  "hindi_slip": "Clear, polite, easy-to-read patient dosage instructions in Devanagari Hindi formatted for a thermal receipt printer, including medicine timing (सुबह/दोपहर/रात), duration, and precautions."
}

Ensure medical accuracy, never invent vitals that were not mentioned, and output strictly valid JSON with no markdown fences.
"""

def parse_json_safely(raw_text):
    """Safely extracts JSON even if a smaller local model wraps it in markdown fences."""
    cleaned = raw_text.strip()
    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
    cleaned = re.sub(r"\s*```$", "", cleaned)
    return json.loads(cleaned)

def build_fhir_bundle(data):
    """Constructs a standards-aligned ABDM FHIR R4 OPConsultationRecord Bundle."""
    return {
        "resourceType": "Bundle",
        "id": f"abdm-opd-{int(time.time())}",
        "type": "document",
        "meta": {
            "profile": [
                "https://nrces.in/ndhm/fhir/r4/StructureDefinition/OPConsultationRecord"
            ]
        },
        "entry": [
            {
                "resource": {
                    "resourceType": "Patient",
                    "name": [{"text": data.get("patient_name", "Walk-in Patient")}]
                }
            },
            {
                "resource": {
                    "resourceType": "Condition",
                    "clinicalStatus": {
                        "coding": [{
                            "system": "http://terminology.hl7.org/CodeSystem/condition-clinical",
                            "code": "active"
                        }]
                    },
                    "code": {
                        "coding": [
                            {
                                "system": "http://snomed.info/sct",
                                "code": str(data.get("snomed_diagnosis_code", "404684003")),
                                "display": data.get("diagnosis", "Clinical Finding")
                            },
                            {
                                "system": "http://hl7.org/fhir/sid/icd-10",
                                "code": str(data.get("icd10_code", "R69")),
                                "display": data.get("diagnosis", "Clinical Finding")
                            }
                        ]
                    }
                }
            },
            {
                "resource": {
                    "resourceType": "MedicationRequest",
                    "status": "active",
                    "intent": "order",
                    "medicationCodeableConcept": {
                        "coding": [{
                            "system": "http://snomed.info/sct",
                            "code": str(data.get("snomed_medication_code", "410942007")),
                            "display": data.get("primary_medication", "Prescribed Medication")
                        }]
                    }
                }
            }
        ]
    }

def check_ollama_available(base_url="http://localhost:11434"):
    """Checks if a local Ollama server is running on this machine."""
    try:
        r = requests.get(f"{base_url}/api/tags", timeout=1.5)
        if r.status_code == 200:
            models = [m["name"] for m in r.json().get("models", [])]
            return True, models
    except Exception:
        pass
    return False, []

def check_whisper_available():
    """Returns whether local offline Whisper STT is installed on this machine."""
    return LOCAL_WHISPER_AVAILABLE

def wav_bytes_to_16k_float32(audio_bytes):
    """Converts WAV bytes from st.audio_input into a 16kHz mono float32 array without FFmpeg."""
    with wave.open(io.BytesIO(audio_bytes), "rb") as wf:
        n_channels = wf.getnchannels()
        sampwidth = wf.getsampwidth()
        framerate = wf.getframerate()
        raw_frames = wf.readframes(wf.getnframes())

    if sampwidth == 2:
        audio = np.frombuffer(raw_frames, dtype=np.int16).astype(np.float32) / 32768.0
    elif sampwidth == 4:
        audio = np.frombuffer(raw_frames, dtype=np.int32).astype(np.float32) / 2147483648.0
    elif sampwidth == 1:
        audio = (np.frombuffer(raw_frames, dtype=np.uint8).astype(np.float32) - 128.0) / 128.0
    else:
        raise ValueError(f"Unsupported WAV sample width: {sampwidth} bytes")

    if n_channels > 1:
        audio = audio.reshape(-1, n_channels).mean(axis=1)

    target_rate = 16000
    if framerate != target_rate and len(audio) > 0:
        target_length = int(round(len(audio) * target_rate / framerate))
        old_idx = np.linspace(0, len(audio) - 1, num=len(audio))
        new_idx = np.linspace(0, len(audio) - 1, num=target_length)
        audio = np.interp(new_idx, old_idx, audio).astype(np.float32)

    return audio

def get_whisper_model(model_name="small-q5_1"):
    """Loads and caches the local Whisper.cpp model from local_models/."""
    if not LOCAL_WHISPER_AVAILABLE:
        raise RuntimeError("pywhispercpp is not installed in this environment.")

    if model_name not in _WHISPER_CACHE:
        os.makedirs(LOCAL_WHISPER_DIR, exist_ok=True)
        n_threads = max(2, (os.cpu_count() or 4) // 2)
        _WHISPER_CACHE[model_name] = WhisperCppModel(
            model_name,
            models_dir=LOCAL_WHISPER_DIR,
            n_threads=n_threads,
            redirect_whispercpp_logs_to=None,
        )
    return _WHISPER_CACHE[model_name]

def transcribe_audio_offline(audio_bytes, model_name="small-q5_1", language="auto"):
    """Stage 1 (Offline): Transcribes recorded consultation audio locally using Whisper.cpp."""
    audio_16k = wav_bytes_to_16k_float32(audio_bytes)
    model = get_whisper_model(model_name)

    transcribe_kwargs = {}
    if language and language != "auto":
        transcribe_kwargs["language"] = language

    segments = model.transcribe(audio_16k, **transcribe_kwargs)
    transcript = " ".join(seg.text.strip() for seg in segments if seg.text.strip()).strip()
    if not transcript:
        raise RuntimeError("No speech detected in the recording. Please speak clearly closer to the mic.")
    return transcript

def run_with_gemini(api_key, transcript_text=None, audio_bytes=None, preferred_model="Auto-Fallback (Recommended)"):
    """Runs clinical extraction with automatic fallback across multiple Gemini models."""
    client = genai.Client(api_key=api_key)
    contents = [CLINICAL_SYSTEM_PROMPT]

    if audio_bytes:
        contents.append(
            types.Part.from_bytes(data=audio_bytes, mime_type="audio/wav")
        )
        contents.append("Listen to this consultation audio and generate the structured JSON.")
    else:
        contents.append(f"Consultation Transcript:\n{transcript_text}")

    if preferred_model in CLOUD_MODELS:
        model_queue = [preferred_model] + [m for m in CLOUD_MODELS if m != preferred_model]
    else:
        model_queue = list(CLOUD_MODELS)

    last_error = None
    for model_name in model_queue:
        try:
            response = client.models.generate_content(
                model=model_name,
                contents=contents,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    temperature=0.2
                )
            )
            parsed = parse_json_safely(response.text)
            fhir_bundle = build_fhir_bundle(parsed)
            return parsed, fhir_bundle, model_name
        except Exception as e:
            last_error = e
            err_msg = str(e).upper()
            if any(code in err_msg for code in ["503", "429", "404", "UNAVAILABLE", "OVERLOADED", "RESOURCE_EXHAUSTED", "NOT_FOUND"]):
                continue
            raise e

    raise RuntimeError(f"All cloud models are temporarily busy. Last error: {last_error}")

def run_with_ollama(transcript_text, model_name="qwen3:4b", base_url="http://localhost:11434"):
    """Stage 2 (Offline): Runs 100% offline clinical extraction via local Ollama."""
    payload = {
        "model": model_name,
        "prompt": f"{CLINICAL_SYSTEM_PROMPT}\n\nConsultation Transcript:\n{transcript_text}",
        "format": "json",
        "stream": False,
        "options": {"temperature": 0.2}
    }
    response = requests.post(f"{base_url}/api/generate", json=payload, timeout=120)
    response.raise_for_status()
    parsed = parse_json_safely(response.json()["response"])
    if not parsed.get("transcript"):
        parsed["transcript"] = transcript_text
    fhir_bundle = build_fhir_bundle(parsed)
    return parsed, fhir_bundle, f"Offline Edge ({model_name})"

def run_offline_voice_pipeline(audio_bytes, ollama_model="qwen3:4b", whisper_model="small-q5_1", language="auto"):
    """Full 2-Stage 100% Offline Pipeline: Local Whisper STT -> Local Ollama Clinical Extraction."""
    transcript = transcribe_audio_offline(audio_bytes, model_name=whisper_model, language=language)
    parsed, fhir_bundle, _ = run_with_ollama(transcript, model_name=ollama_model)
    parsed["transcript"] = transcript
    return parsed, fhir_bundle, f"100% Offline (Whisper {whisper_model} + {ollama_model})"