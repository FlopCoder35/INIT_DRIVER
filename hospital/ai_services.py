import ast
import base64
import io
import json
import os
import re
from functools import lru_cache

import numpy as np
import pandas as pd
import requests
from django.conf import settings
from pypdf import PdfReader
from sklearn.svm import SVC


DISEASE_DEPARTMENT_MAP = {
    'Fungal infection': 'Dermatologists',
    'Acne': 'Dermatologists',
    'Psoriasis': 'Dermatologists',
    'Impetigo': 'Dermatologists',
    'Allergy': 'Allergists/Immunologists',
    'Drug Reaction': 'Allergists/Immunologists',
    'Heart attack': 'Cardiologist',
    'Hypertension ': 'Cardiologist',
    'Hypertension': 'Cardiologist',
    'Varicose veins': 'Cardiologist',
    'GERD': 'Gastroenterologist',
    'Peptic ulcer diseae': 'Gastroenterologist',
    'Gastroenteritis': 'Gastroenterologist',
    'Chronic cholestasis': 'Hepatologist',
    'Jaundice': 'Hepatologist',
    'hepatitis A': 'Hepatologist',
    'Hepatitis B': 'Hepatologist',
    'Hepatitis C': 'Hepatologist',
    'Hepatitis D': 'Hepatologist',
    'Hepatitis E': 'Hepatologist',
    'Alcoholic hepatitis': 'Hepatologist',
    'Migraine': 'Neurologist',
    'Paralysis (brain hemorrhage)': 'Emergency Medicine Specialists',
    '(vertigo) Paroymsal  Positional Vertigo': 'Neurologist',
    'Cervical spondylosis': 'Orthopedic Specialist',
    'Arthritis': 'Orthopedic Specialist',
    'Osteoarthristis': 'Orthopedic Specialist',
    'Bronchial Asthma': 'Pulmonologist',
    'Tuberculosis': 'Pulmonologist',
    'Pneumonia': 'Pulmonologist',
    'Diabetes ': 'Endocrinologist',
    'Diabetes': 'Endocrinologist',
    'Hypothyroidism': 'Endocrinologist',
    'Hyperthyroidism': 'Endocrinologist',
    'Hypoglycemia': 'Endocrinologist',
    'Dimorphic hemmorhoids(piles)': 'Colon and Rectal Surgeons',
    'Urinary tract infection': 'Urologist',
}

LAB_TEST_ALIASES = {
    'hemoglobin': 'Hemoglobin',
    'hb': 'Hemoglobin',
    'hgb': 'Hemoglobin',
    'wbc': 'WBC',
    'white blood cell': 'WBC',
    'white blood cells': 'WBC',
    'rbc': 'RBC',
    'red blood cell': 'RBC',
    'red blood cells': 'RBC',
    'platelets': 'Platelets',
    'platelet': 'Platelets',
    'plt': 'Platelets',
    'cholesterol_total': 'Cholesterol_Total',
    'total cholesterol': 'Cholesterol_Total',
    'cholesterol': 'Cholesterol_Total',
    'glucose_fasting': 'Glucose_Fasting',
    'fasting glucose': 'Glucose_Fasting',
    'fasting blood sugar': 'Glucose_Fasting',
    'fbs': 'Glucose_Fasting',
    'glucose': 'Glucose_Fasting',
    'creatinine': 'Creatinine',
    'serum creatinine': 'Creatinine',
    'bilirubin_total': 'Bilirubin_Total',
    'total bilirubin': 'Bilirubin_Total',
    'bilirubin': 'Bilirubin_Total',
    'tsh': 'TSH',
    'thyroid stimulating hormone': 'TSH',
}


def _med_data_dir():
    return os.path.join(settings.BASE_DIR, 'templates', 'medical_recommendation')


def _lab_dataset_path():
    return os.path.join(settings.BASE_DIR, 'medical-report-analyser-main', 'advanced_lab_dataset.csv')


def _normalize_symptom_key(text: str) -> str:
    cleaned = re.sub(r'[\s\-]+', '_', str(text).strip().lower())
    return re.sub(r'_+', '_', cleaned).strip('_')


def _parse_list_cell(raw_value) -> list[str]:
    text = str(raw_value or '').strip()
    if not text:
        return []
    if text.startswith('[') and text.endswith(']'):
        try:
            parsed = ast.literal_eval(text)
            if isinstance(parsed, list):
                return [str(item).strip() for item in parsed if str(item).strip()]
        except (ValueError, SyntaxError):
            pass
    return [text]


@lru_cache(maxsize=1)
def _load_triage_artifacts():
    data_dir = _med_data_dir()
    train_df = pd.read_csv(os.path.join(data_dir, 'Training.csv'))
    feature_cols = [col for col in train_df.columns if col != 'prognosis']
    X = train_df[feature_cols].values
    y = train_df['prognosis'].astype(str).values

    classifier = SVC(kernel='linear', probability=True, random_state=42)
    classifier.fit(X, y)

    symptom_lookup = {}
    pretty_symptoms = []
    for idx, col in enumerate(feature_cols):
        norm = _normalize_symptom_key(col)
        symptom_lookup[norm] = idx
        # Also map version without any underscores for forgiving user input
        symptom_lookup[norm.replace('_', '')] = idx
        pretty_symptoms.append(norm)

    descriptions_df = pd.read_csv(os.path.join(data_dir, 'description.csv'))
    precautions_df = pd.read_csv(os.path.join(data_dir, 'precautions_df.csv'))
    medications_df = pd.read_csv(os.path.join(data_dir, 'medications.csv'))
    diets_df = pd.read_csv(os.path.join(data_dir, 'diets.csv'))
    workout_df = pd.read_csv(os.path.join(data_dir, 'workout_df.csv'))

    return {
        'classifier': classifier,
        'feature_count': len(feature_cols),
        'symptom_lookup': symptom_lookup,
        'pretty_symptoms': sorted(set(pretty_symptoms)),
        'descriptions': descriptions_df,
        'precautions': precautions_df,
        'medications': medications_df,
        'diets': diets_df,
        'workouts': workout_df,
    }


def list_supported_symptoms() -> list[str]:
    return _load_triage_artifacts()['pretty_symptoms']


def _lookup_disease_metadata(disease: str, artifacts: dict) -> dict:
    desc_rows = artifacts['descriptions'][artifacts['descriptions']['Disease'] == disease]['Description']
    description = ' '.join(str(x) for x in desc_rows.tolist()).strip()

    prec_rows = artifacts['precautions'][artifacts['precautions']['Disease'] == disease][
        ['Precaution_1', 'Precaution_2', 'Precaution_3', 'Precaution_4']
    ]
    precautions = []
    if not prec_rows.empty:
        precautions = [
            str(val).strip()
            for val in prec_rows.iloc[0].tolist()
            if pd.notna(val) and str(val).strip()
        ]

    med_rows = artifacts['medications'][artifacts['medications']['Disease'] == disease]['Medication']
    medications = []
    for row in med_rows.tolist():
        medications.extend(_parse_list_cell(row))

    diet_rows = artifacts['diets'][artifacts['diets']['Disease'] == disease]['Diet']
    diets = []
    for row in diet_rows.tolist():
        diets.extend(_parse_list_cell(row))

    work_rows = artifacts['workouts'][artifacts['workouts']['disease'] == disease]['workout']
    workouts = [str(w).strip() for w in work_rows.tolist() if pd.notna(w) and str(w).strip()]

    return {
        'description': description,
        'precautions': precautions,
        'medications': medications,
        'diets': diets,
        'workouts': workouts,
    }


def predict_symptoms(raw_symptoms) -> dict:
    """Predict disease probabilities and clinical care guidance from symptoms."""
    artifacts = _load_triage_artifacts()
    if isinstance(raw_symptoms, str):
        tokens = [item.strip("[]'\" ") for item in raw_symptoms.split(',') if item.strip("[]'\" ")]
    elif isinstance(raw_symptoms, (list, tuple)):
        tokens = [str(item).strip() for item in raw_symptoms if str(item).strip()]
    else:
        tokens = []

    input_vector = np.zeros((1, artifacts['feature_count']), dtype=float)
    matched = []
    unrecognized = []

    for token in tokens:
        norm = _normalize_symptom_key(token)
        idx = artifacts['symptom_lookup'].get(norm)
        if idx is None:
            idx = artifacts['symptom_lookup'].get(norm.replace('_', ''))
        if idx is not None:
            input_vector[0, idx] = 1.0
            if norm not in matched:
                matched.append(norm)
        else:
            unrecognized.append(token)

    if not matched:
        raise ValueError(
            'No recognized symptoms found. Use clinical symptoms such as itching, skin_rash, high_fever, headache, cough.'
        )

    clf = artifacts['classifier']
    probs = clf.predict_proba(input_vector)[0]
    classes = clf.classes_
    top_indices = np.argsort(probs)[::-1][:3]

    top_predictions = [
        {
            'disease': str(classes[i]).strip(),
            'confidence_pct': round(float(probs[i]) * 100.0, 2),
        }
        for i in top_indices
    ]

    primary_disease_raw = str(classes[top_indices[0]])
    primary_disease = primary_disease_raw.strip()
    primary_confidence = top_predictions[0]['confidence_pct']
    metadata = _lookup_disease_metadata(primary_disease_raw, artifacts)

    department = DISEASE_DEPARTMENT_MAP.get(
        primary_disease_raw,
        DISEASE_DEPARTMENT_MAP.get(primary_disease, 'General Physician'),
    )

    return {
        'predicted_disease': primary_disease,
        'confidence_pct': primary_confidence,
        'top_predictions': top_predictions,
        'matched_symptoms': matched,
        'unrecognized_symptoms': unrecognized,
        'recommended_department': department,
        'description': metadata['description'],
        'precautions': metadata['precautions'],
        'medications': metadata['medications'],
        'diets': metadata['diets'],
        'workouts': metadata['workouts'],
        'disclaimer': 'AI triage provides decision support only and does not replace a licensed physician evaluation.',
    }


@lru_cache(maxsize=1)
def _load_lab_reference_ranges() -> dict:
    df = pd.read_csv(_lab_dataset_path())
    ranges = {}
    for test_name in df['Test_Name'].unique():
        normal_df = df[(df['Test_Name'] == test_name) & (df['Status'] == 'Normal')]
        unit_series = df[df['Test_Name'] == test_name]['Unit']
        unit = str(unit_series.iloc[0]) if not unit_series.empty else ''
        if not normal_df.empty:
            ranges[str(test_name)] = {
                'min': round(float(normal_df['Value'].min()), 2),
                'max': round(float(normal_df['Value'].max()), 2),
                'mean': round(float(normal_df['Value'].mean()), 2),
                'unit': unit,
            }
    return ranges


def extract_text_from_pdf_bytes(pdf_bytes: bytes) -> str:
    reader = PdfReader(io.BytesIO(pdf_bytes))
    chunks = []
    for page in reader.pages:
        page_text = page.extract_text() or ''
        if page_text.strip():
            chunks.append(page_text)
    return '\n'.join(chunks).strip()


def _extract_lab_text_via_gemini_vision(image_bytes: bytes, mime_type: str) -> str:
    api_key = getattr(settings, 'GEMINI_API_KEY', '').strip()
    if not api_key:
        return ''
    model = getattr(settings, 'GEMINI_MODEL', 'gemini-2.5-flash')
    url = f'https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}'
    encoded = base64.b64encode(image_bytes).decode('ascii')
    prompt = (
        'Extract medical lab biomarker names and numeric values from this lab report image. '
        'Output one line per test in format "<TestName>: <NumericValue> <Unit>". '
        'Use standard names like Hemoglobin, WBC, RBC, Platelets, Cholesterol_Total, Glucose_Fasting, Creatinine, Bilirubin_Total, TSH when applicable.'
    )
    payload = {
        'contents': [
            {
                'parts': [
                    {'text': prompt},
                    {'inline_data': {'mime_type': mime_type, 'data': encoded}},
                ]
            }
        ]
    }
    try:
        resp = requests.post(url, json=payload, timeout=20)
        if resp.status_code != 200:
            return ''
        data = resp.json()
        parts = data.get('candidates', [{}])[0].get('content', {}).get('parts', [])
        return '\n'.join(p.get('text', '') for p in parts if p.get('text')).strip()
    except requests.RequestException:
        return ''


def _parse_biomarkers_from_text(text: str, ranges: dict) -> dict[str, float]:
    extracted = {}
    alias_keys = sorted(LAB_TEST_ALIASES.keys(), key=len, reverse=True)
    for line in str(text or '').splitlines():
        lower_line = line.lower().strip()
        if not lower_line:
            continue
        matched_test = None
        for test_name in ranges:
            if test_name.lower() in lower_line or test_name.lower().replace('_', ' ') in lower_line:
                matched_test = test_name
                break
        if matched_test is None:
            for alias in alias_keys:
                if re.search(rf'\b{re.escape(alias)}\b', lower_line):
                    matched_test = LAB_TEST_ALIASES[alias]
                    break
        if matched_test is None:
            continue

        number_matches = re.findall(r'[-+]?\d[\d,]*\.?\d*', line)
        for num_str in number_matches:
            cleaned_num = num_str.replace(',', '')
            try:
                extracted[matched_test] = float(cleaned_num)
                break
            except ValueError:
                continue
    return extracted


def analyze_lab_report(*, raw_text: str = '', file_bytes: bytes | None = None, filename: str = '', content_type: str = '') -> dict:
    """Analyze lab report from PDF, image, or text against clinical reference ranges."""
    ranges = _load_lab_reference_ranges()
    source_type = 'text'
    extracted_text = str(raw_text or '').strip()

    lower_name = filename.lower()
    if file_bytes:
        if lower_name.endswith('.pdf') or 'pdf' in content_type.lower():
            source_type = 'pdf'
            pdf_text = extract_text_from_pdf_bytes(file_bytes)
            if pdf_text:
                extracted_text = f'{pdf_text}\n{extracted_text}'.strip()
        else:
            source_type = 'image'
            mime = content_type if content_type.startswith('image/') else 'image/png'
            vision_text = _extract_lab_text_via_gemini_vision(file_bytes, mime)
            if vision_text:
                extracted_text = f'{vision_text}\n{extracted_text}'.strip()
            elif not extracted_text:
                raise ValueError(
                    'Image OCR requires GEMINI_API_KEY to be configured, or paste your report text/values alongside the upload.'
                )

    parsed_values = _parse_biomarkers_from_text(extracted_text, ranges)
    if not parsed_values:
        raise ValueError(
            'Could not extract recognized biomarkers (e.g., Hemoglobin, WBC, RBC, Platelets, Glucose_Fasting, Cholesterol_Total, Creatinine, Bilirubin_Total, TSH).'
        )

    biomarkers = []
    abnormal_count = 0
    for test_name, value in parsed_values.items():
        ref = ranges[test_name]
        if value < ref['min']:
            status = 'Low'
            abnormal_count += 1
        elif value > ref['max']:
            status = 'High'
            abnormal_count += 1
        else:
            status = 'Normal'

        biomarkers.append({
            'test_name': test_name,
            'value': round(value, 2),
            'unit': ref['unit'],
            'normal_min': ref['min'],
            'normal_max': ref['max'],
            'normal_mean': ref['mean'],
            'status': status,
        })

    if abnormal_count == 0:
        summary = f'All {len(biomarkers)} extracted biomarkers fall within reference clinical ranges.'
    else:
        flagged = [f"{b['test_name']} ({b['status']})" for b in biomarkers if b['status'] != 'Normal']
        summary = f"{abnormal_count} of {len(biomarkers)} biomarkers are out of range: {', '.join(flagged)}. Follow-up with a physician is recommended."

    return {
        'source_type': source_type,
        'filename': filename,
        'extracted_text': extracted_text,
        'biomarkers': biomarkers,
        'abnormal_count': abnormal_count,
        'summary': summary,
        'chart_data': {
            'labels': [b['test_name'] for b in biomarkers],
            'patient_values': [b['value'] for b in biomarkers],
            'reference_means': [b['normal_mean'] for b in biomarkers],
            'reference_mins': [b['normal_min'] for b in biomarkers],
            'reference_maxs': [b['normal_max'] for b in biomarkers],
        },
    }


def generate_clinical_chat_reply(message: str, history: list[dict] | None = None) -> dict:
    """Generate a session-aware medical assistant reply via Gemini or safe local clinical fallback."""
    clean_message = str(message or '').strip()
    if not clean_message:
        raise ValueError('Message cannot be empty.')

    api_key = getattr(settings, 'GEMINI_API_KEY', '').strip()
    model = getattr(settings, 'GEMINI_MODEL', 'gemini-2.5-flash')

    if api_key:
        system_prompt = (
            'You are MediCare AI, a supportive clinical triage and patient navigation assistant. '
            'Provide clear, evidence-aligned educational guidance, ask clarifying symptom questions when useful, '
            'recommend consulting a licensed doctor for diagnosis/prescriptions, and flag urgent red-flag symptoms (chest pain, breathing difficulty, sudden weakness) to seek immediate emergency care.'
        )
        contents = []
        for item in (history or [])[-8:]:
            gemini_role = 'model' if item.get('role') == 'assistant' else 'user'
            contents.append({'role': gemini_role, 'parts': [{'text': str(item.get('content', ''))}]})
        contents.append({'role': 'user', 'parts': [{'text': clean_message}]})

        url = f'https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}'
        payload = {
            'system_instruction': {'parts': [{'text': system_prompt}]},
            'contents': contents,
            'generationConfig': {'temperature': 0.5, 'maxOutputTokens': 700},
        }
        try:
            resp = requests.post(url, json=payload, timeout=20)
            if resp.status_code == 200:
                data = resp.json()
                parts = data.get('candidates', [{}])[0].get('content', {}).get('parts', [])
                reply_text = '\n'.join(p.get('text', '') for p in parts if p.get('text')).strip()
                if reply_text:
                    return {'reply': reply_text, 'provider': f'gemini ({model})'}
        except requests.RequestException:
            pass

    # Safe deterministic fallback when GEMINI_API_KEY is unset or external API is unreachable
    lower = clean_message.lower()
    if any(word in lower for word in ('chest pain', 'breathless', 'unconscious', 'bleeding', 'emergency')):
        fallback = (
            '⚠️ Urgent Notice: Symptoms such as chest pain, severe breathlessness, sudden weakness, or heavy bleeding require immediate emergency medical attention. '
            'Please visit the nearest emergency department (you can use our Nearby Hospital Locator at /nearbyhospital).'
        )
    elif any(word in lower for word in ('lab', 'report', 'hemoglobin', 'wbc', 'cholesterol', 'glucose', 'tsh')):
        fallback = (
            'You can upload your PDF lab report or paste biomarker values directly into our Lab Report Analyzer (/lab-tests) '
            'to compare Hemoglobin, WBC, RBC, Platelets, Glucose, Cholesterol, Creatinine, Bilirubin, and TSH against clinical reference ranges.'
        )
    elif any(word in lower for word in ('appointment', 'doctor', 'book')):
        fallback = (
            'To book an appointment with an approved specialist, visit the Patient Portal (/patientclick) or run our ML Symptom Triage (/prescription) first to find the right specialist department.'
        )
    else:
        fallback = (
            'I am MediCare AI Clinical Assistant. You can describe your symptoms in our ML Symptom Triage (/prescription) for differential predictions, '
            'analyze lab reports in /lab-tests, or locate nearby emergency hospitals in /nearbyhospital. '
            '(Note: Connect GEMINI_API_KEY in environment variables for full generative Gemini responses.)'
        )
    return {'reply': fallback, 'provider': 'medicare-clinical-fallback'}
