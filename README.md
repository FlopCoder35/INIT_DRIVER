# MediCare AI

*1st Runner-Up Overall & Healthcare Theme Winner — Reckon 6.0 National Hackathon*

Healthcare management, clinical triage, and lab report analysis platform built with Django, Django REST Framework, Scikit-learn, and the Google Gemini API.

## Overview

MediCare AI consolidates role-based hospital workflows (Admin, Doctor, and Patient portals) with automated clinical decision support in a single Django + PostgreSQL application:

- **ML Symptom Triage (`hospital/ai_services.py`):** Trains and caches a calibrated linear `SVC(probability=True)` classifier on `4,920` clinical records covering `132` normalized symptoms and `41` conditions, returning primary prediction, confidence score, top-3 differentials, precautions, diet/workout guidance, and specialist routing.
- **Lab Report Analyzer (`/lab-tests/`, `POST /api/lab-analyze/`):** Extracts biomarkers from uploaded PDFs (`pypdf`), lab report images (Gemini Vision when `GEMINI_API_KEY` is configured), or pasted text; flags `Low` / `Normal` / `High` values against `[min, max]` intervals derived from `45,000+` rows in `advanced_lab_dataset.csv`; and renders normalized comparison charts via Chart.js.
- **Session-Scoped Clinical Assistant (`/chatbot/`, `POST /api/chat/`):** Stores per-session `ChatMessage` history in the database and connects to the Gemini REST API (with a deterministic clinical triage fallback when running offline).
- **Hospital Portals & OTP Verification:** Role-scoped dashboards, appointment scheduling, discharge billing with printable invoices, Open-Meteo weather lookup, Leaflet nearby hospital locator, and cache-backed Twilio SMS OTP verification enforced via server session.

## Architecture

```mermaid
flowchart TB
  subgraph Clients["Clients"]
    WEB["Django Templates + Bootstrap + Chart.js"]
    API_C["REST Clients (/api/*)"]
  end

  subgraph DjangoApp["Django 5.1 + DRF Service"]
    AUTH["Role Auth (Admin / Doctor / Patient)\n+ Server-Session OTP"]
    PORTAL["Appointments, Discharge & Billing Views"]
    DRF["DRF Endpoints + Rate Throttling"]
    subgraph AI["AI & ML Layer (hospital/ai_services.py)"]
      SVC["Calibrated SVC Symptom Classifier\n(132 symptoms, 41 conditions)"]
      LAB["Lab Biomarker Parser\n(pypdf + Gemini Vision + 45k Reference Rows)"]
      CHAT["Gemini REST Assistant + Fallback"]
    end
  end

  subgraph Storage["Data & Static Assets"]
    DB["PostgreSQL (DATABASE_URL) / SQLite\nDoctor, Patient, Appointment, TriageLog,\nLabReportAnalysis, ChatMessage"]
    WN["WhiteNoise Static Files"]
  end

  WEB --> AUTH
  WEB --> PORTAL
  WEB --> DRF
  API_C --> DRF
  DRF --> AI
  PORTAL --> SVC
  AI --> DB
  AUTH --> DB
  PORTAL --> DB
  DjangoApp --> WN
```

## REST API Reference

| Method & Endpoint | Access | Description |
| :--- | :--- | :--- |
| `GET /api/health/` | Public | DB status, supported symptom count (`132`), and Gemini availability |
| `GET /api/symptoms/` | Public | List of normalized clinical symptom keys |
| `POST /api/triage/` | Public | Symptom prediction, top-3 differentials, confidence, and care plan |
| `POST /api/lab-analyze/` | Public | PDF/Image/Text biomarker extraction and reference range check |
| `GET` / `POST` / `DELETE /api/chat/` | Session | Session-scoped clinical assistant conversation endpoints |
| `GET /api/doctors/` | Public | Approved doctors list (supports `?department=` filter) |
| `GET` / `POST /api/appointments/` | Authenticated | Role-scoped appointment retrieval and creation |

## Local Setup & Tests

```bash
pip install -r requirements.txt
python manage.py migrate
python manage.py collectstatic --noinput
python manage.py test hospital
python manage.py runserver
```

## Environment Variables & Deployment

| Variable | Purpose | Default |
| :--- | :--- | :--- |
| `SECRET_KEY` | Django cryptographic signing key | Dev fallback |
| `DEBUG` | Enable debug mode (`True` / `False`) | `True` |
| `DATABASE_URL` | PostgreSQL connection URI (uses SQLite if omitted) | `""` |
| `GEMINI_API_KEY` | Enables Gemini AI chat & multimodal image lab OCR | `""` |
| `TWILIO_ACCOUNT_SID` / `AUTH_TOKEN` / `PHONE_NUMBER` | Live SMS OTP delivery (runs in demo mode if omitted) | `""` |

Includes [`Dockerfile`](./Dockerfile) and [`render.yaml`](./render.yaml) for Gunicorn + WhiteNoise + PostgreSQL deployment.
