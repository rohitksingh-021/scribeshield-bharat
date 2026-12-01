import json
import re
import time
import requests
from google import genai
from google.genai import types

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

    # Build ordered fallback queue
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
            # Automatically fall over to the next model on demand spikes, quota limits, or unavailability
            if any(code in err_msg for code in ["503", "429", "404", "UNAVAILABLE", "OVERLOADED", "RESOURCE_EXHAUSTED", "NOT_FOUND"]):
                continue
            raise e

    raise RuntimeError(f"All cloud models are temporarily busy. Last error: {last_error}")

def run_with_ollama(transcript_text, model_name="gemma3:4b", base_url="http://localhost:11434"):
    """Runs 100% offline local inference via Ollama."""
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
    fhir_bundle = build_fhir_bundle(parsed)
    return parsed, fhir_bundle, f"Offline Edge ({model_name})"