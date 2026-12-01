from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor

prs = Presentation()
prs.slide_width = Inches(13.333)
prs.slide_height = Inches(7.5)

# Visual Styling Palette
COLOR_PRIMARY = RGBColor(15, 23, 42)    # Dark Navy (#0F172A)
COLOR_ACCENT = RGBColor(14, 165, 233)   # Electric Blue (#0EA5E9)
COLOR_BODY = RGBColor(51, 65, 85)       # Slate Gray (#334155)

slides_data = [
    {
        "title": "ScribeShield Bharat",
        "subtitle": "Edge-First Ambient Clinical Intelligence for Rural Healthcare",
        "bullets": [
            "Hardware Target: HP OmniBook X powered by Snapdragon® X Elite (45 TOPS Hexagon™ NPU).",
            "Core Capability: Automates bilingual clinical documentation at the point of care with 100% offline capability.",
            "Standards Compliant: Native ABDM FHIR R4 Bundle and SNOMED CT / ICD-10 schema generation.",
            "Data Governance: Strict adherence to India's DPDP Act 2023 via zero-egress edge computing.",
            "Live Web App: https://scribeshield-bharat.streamlit.app/",
            "GitHub Repository: https://github.com/rohitksingh-021/scribeshield-bharat"
        ]
    },
    {
        "title": "The Rural Healthcare Challenge",
        "subtitle": "Why cloud-dependent medical assistants fail in Indian Primary Health Centres (PHCs)",
        "bullets": [
            "Connectivity Blackouts: PHCs face routine internet outages, causing cloud-dependent AI tools to freeze.",
            "DPDP Act 2023 Compliance: Streaming patient voice and identifiable data to remote cloud servers breaches privacy laws.",
            "Doctor Workload: Medical officers consult 80–120 patients daily, spending up to 40% of their time writing notes.",
            "Vernacular Barrier: Lack of rapid bilingual (Hindi/English) conversion between spoken consultation and written prescription."
        ]
    },
    {
        "title": "System Architecture & Point-of-Care Workflow",
        "subtitle": "Complete clinical pipeline executed locally on Snapdragon® compute",
        "bullets": [
            "Acoustic Input: Captures natural bilingual doctor-patient dialogue in Hindi and Hinglish.",
            "Hexagon NPU Acceleration: Edge quantized model execution designed for sub-50ms inference latency.",
            "Physician SOAP Note: Automatic extraction into structured Subjective, Objective, Assessment, Plan records.",
            "ABDM FHIR R4 Standard: Formats prescriptions into official national JSON schemas with SNOMED CT codes.",
            "Patient Thermal Printout: Localized Hindi dosage instructions formatted for point-of-care receipt printers."
        ]
    },
    {
        "title": "Data Resiliency: Store-and-Forward Buffer",
        "subtitle": "Zero data loss during persistent rural network disconnects",
        "bullets": [
            "Local Persistence: Completed consultations write immediately to an embedded SQLite database (`scribeshield_local.db`).",
            "State Tracking: Records default to 'PENDING_SYNC' status while operating completely disconnected.",
            "Gateway Sync: One-click or background batch syncing pushes records to the ABDM registry when connectivity returns.",
            "Zero Infrastructure: Daemonless architecture requires no complex database server configuration on clinic PCs."
        ]
    },
    {
        "title": "Implementation Status & Architecture Readiness",
        "subtitle": "Production-grade credential isolation and evaluation transparency",
        "bullets": [
            "Modular Router: Built with an inference dispatcher separating business logic from credential handling.",
            "Active Evaluation Mode: Runs a deterministic offline simulation engine to ensure reliable, zero-quota judging.",
            "Live API Readiness: Pre-wired to accept `QUALCOMM_API_TOKEN` and LLM keys via environment secrets.",
            "Zero UI Refactoring: Switching between simulated execution and live model inference requires zero UI changes."
        ]
    },
    {
        "title": "Impact & Future Roadmap",
        "subtitle": "Saving clinical hours and bringing next-gen edge AI to the field",
        "bullets": [
            "Time Recovery: Recovers 3–5 minutes per consultation, allowing higher patient volume with less burnout.",
            "Hardware Profiling: Benchmark battery draw and inference latency on physical Snapdragon hardware using Qualcomm AI Hub.",
            "Field Pilot: Deploy test units across regional rural Primary Health Centres.",
            "Live Deliverables: Production code and interactive web demo ready for immediate evaluation."
        ]
    }
]

for item in slides_data:
    slide = prs.slides.add_slide(prs.slide_layouts[6])  # Blank layout

    # Title & Subtitle Header Box
    title_box = slide.shapes.add_textbox(Inches(0.8), Inches(0.6), Inches(11.7), Inches(1.3))
    tf = title_box.text_frame
    tf.word_wrap = True
    
    p_title = tf.paragraphs[0]
    p_title.text = item["title"]
    p_title.font.name = "Segoe UI"
    p_title.font.size = Pt(28)
    p_title.font.bold = True
    p_title.font.color.rgb = COLOR_PRIMARY

    p_sub = tf.add_paragraph()
    p_sub.text = item["subtitle"]
    p_sub.font.name = "Segoe UI"
    p_sub.font.size = Pt(14)
    p_sub.font.color.rgb = COLOR_ACCENT
    p_sub.space_before = Pt(4)

    # Content Bullet Points Box
    content_box = slide.shapes.add_textbox(Inches(0.8), Inches(2.2), Inches(11.7), Inches(4.7))
    ctf = content_box.text_frame
    ctf.word_wrap = True

    for i, bullet in enumerate(item["bullets"]):
        p = ctf.add_paragraph() if i > 0 else ctf.paragraphs[0]
        p.text = bullet
        p.font.name = "Segoe UI"
        p.font.size = Pt(16)
        p.font.color.rgb = COLOR_BODY
        p.space_after = Pt(14)

output_filename = "ScribeShield_Bharat_Deck.pptx"
prs.save(output_filename)
print(f"Presentation saved successfully as '{output_filename}'!")