# MediCare AI — Clinical Triage, Lab Report Intelligence & Healthcare Platform

*(Reckon 6.0 National Hackathon — 1st Runner-Up Overall & Healthcare Theme Winner)*

A unified, production-ready **Python + Django 5.1 + Django REST Framework + PostgreSQL + Scikit-learn + Gemini AI** clinical intelligence and healthcare management platform.

## System Architecture

```mermaid
flowchart TB
  subgraph Client["Web & API Clients"]
    UI["Django Templates + Bootstrap 5 + Chart.js"]
    REST["REST Clients (/api/*)"]
  end

  subgraph WebApp["Unified Django 5.1 + DRF Application"]
    AUTH["Role Auth (Admin / Doctor / Patient)\n+ Server-Session Twilio OTP"]
    PORTAL["Appointment, Discharge & Printable Billing Views"]
    DRF["DRF API Views + Rate Throttling"]
    subgraph AI["AI & ML Services (hospital/ai_services.py)"]
      SVC["Calibrated SVC Symptom Triage\n(4,920 rows, 132 symptoms, 41 conditions)"]
      LAB["Lab Report Analyzer\npypdf + Gemini Vision + 45k Reference Ranges"]
      CHAT["Session-Scoped Clinical Assistant\nGemini REST API + Deterministic Fallback"]
    end
  end

  subgraph Storage["Persistence & Static Serving"]
    DB["PostgreSQL (prod) / SQLite (dev)\nDoctor, Patient, Appointment, TriageLog,\nLabReportAnalysis, ChatMessage"]
    WN["WhiteNoise Static Assets"]
  end

  UI --> AUTH
  UI --> PORTAL
  UI --> DRF
  REST --> DRF
  DRF --> AI
  PORTAL --> SVC
  AI --> DB
  AUTH --> DB
  PORTAL --> DB
  WebApp --> WN
```

## SDE / Backend / AI-ML Engineering Highlights

- **Unified Production Architecture:** Consolidated previously fragmented Node.js/Streamlit scripts into a single **Django 5.1 + DRF + Gunicorn + WhiteNoise + PostgreSQL** service with zero external localhost redirects.
- **ML Symptom Triage Engine (`hospital/ai_services.py`):** Eliminates legacy `pickle` version skew by training and `@lru_cache`-caching a calibrated linear `SVC(probability=True)` classifier over `4,920` records (`132` normalized symptoms, `41` conditions). Exposes `POST /api/triage/` returning top-3 differential diagnoses, confidence percentages, medications, precautions, diets, and specialist department routing (`TriageLog`).
- **Automated Lab Report Intelligence (`/lab-tests/`, `POST /api/lab-analyze/`):** Extracts biomarkers from uploaded PDFs (`pypdf`), lab report images (Gemini Vision multimodal OCR), or pasted text; computes clinical `[min, max]` normal intervals from `45,000+` rows in `advanced_lab_dataset.csv`; and renders normalized `% of Normal Mean` Chart.js comparisons (`LabReportAnalysis`).
- **Session-Scoped Gemini AI Clinical Assistant (`/chatbot/`, `POST /api/chat/`):** Persists isolated conversation context per `session_key` in `ChatMessage` (eliminating cross-user memory leakage) with medical safety prompts and deterministic offline fallback when `GEMINI_API_KEY` is absent.
- **Security & Reliability Fixes:** Server-session enforced OTP verification (no client-side hidden-field bypass), throttled DRF endpoints (`120/min`), environment-driven secrets (`DATABASE_URL`, `GEMINI_API_KEY`, `TWILIO_*`), keyless Open-Meteo weather integration, and `8` automated Django/DRF unit + integration tests.

## API Endpoints

| Method & Endpoint | Auth | Description |
| :--- | :--- | :--- |
| `GET /api/health/` | Public | Database connectivity, symptom count (`132`), and Gemini status |
| `GET /api/symptoms/` | Public | Supported normalized clinical symptom vocabulary |
| `POST /api/triage/` | Public | ML symptom prediction, top-3 differentials, confidence & care plan |
| `POST /api/lab-analyze/` | Public | PDF/Image/Text biomarker extraction & normal-range benchmarking |
| `GET / POST / DELETE /api/chat/` | Session | Session-scoped clinical AI conversation history |
| `GET /api/doctors/` | Public | Approved specialist directory filterable by `?department=` |
| `GET / POST /api/appointments/` | Authenticated | Role-scoped appointment retrieval and booking |

## Running Locally & Verification

```bash
pip install -r requirements.txt
python manage.py migrate
python manage.py collectstatic --noinput
python manage.py test hospital
python manage.py runserver
```

## Cloud Deployment (Render / Docker)

- **Render Blueprint:** Connect `FlopCoder35/INIT_DRIVER` on Render and deploy via [`render.yaml`](./render.yaml) (provisions Django + Gunicorn + WhiteNoise + PostgreSQL). Add `GEMINI_API_KEY` (and optional `TWILIO_*`) in Render Environment Variables.
- **Docker:** `docker build -t medicare-ai . && docker run -p 8000:8000 -e DATABASE_URL=... -e SECRET_KEY=... medicare-ai`
- See [`.env.example`](./.env.example) for environment variables. Never commit `.env` or secret keys.
