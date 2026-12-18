import io
import json
from unittest.mock import patch
from django.contrib.auth.models import Group, User
from django.core.management import call_command
from django.test import Client, TestCase, override_settings

from .ai_services import _post_gemini_generate, analyze_lab_report
from .models import Appointment, ChatMessage, Doctor, LabReportAnalysis, Patient, TriageLog


class MediCareApiAndViewsTests(TestCase):
    def setUp(self):
        self.client = Client()

    def test_health_and_symptoms_endpoints(self):
        health_res = self.client.get('/api/health/')
        self.assertEqual(health_res.status_code, 200)
        health_data = health_res.json()
        self.assertTrue(health_data['ok'])
        self.assertGreaterEqual(health_data['supported_symptoms'], 130)

        sym_res = self.client.get('/api/symptoms/')
        self.assertEqual(sym_res.status_code, 200)
        self.assertIn('high_fever', sym_res.json()['symptoms'])

    def test_ml_triage_normalizes_symptoms_and_logs_prediction(self):
        res = self.client.post(
            '/api/triage/',
            data=json.dumps({'symptoms': 'itching, skin rash, nodal skin eruptions'}),
            content_type='application/json',
        )
        self.assertEqual(res.status_code, 200)
        body = res.json()
        self.assertEqual(body['predicted_disease'], 'Fungal infection')
        self.assertGreater(body['confidence_pct'], 0)
        self.assertEqual(len(body['top_predictions']), 3)
        self.assertEqual(body['recommended_department'], 'Dermatologists')
        self.assertIsInstance(body['medications'], list)
        self.assertGreater(len(body['medications']), 1)
        self.assertEqual(TriageLog.objects.count(), 1)

    def test_ml_triage_rejects_unrecognized_symptoms(self):
        res = self.client.post(
            '/api/triage/',
            data=json.dumps({'symptoms': 'totally_unknown_symptom_xyz'}),
            content_type='application/json',
        )
        self.assertEqual(res.status_code, 400)

    def test_lab_report_analysis_flags_low_normal_and_high_biomarkers(self):
        sample_report = (
            'Hemoglobin: 10.5 g/dL\n'
            'WBC: 13200 per uL\n'
            'Glucose_Fasting: 86 mg/dL\n'
            'Cholesterol_Total: 240 mg/dL\n'
        )
        res = self.client.post(
            '/api/lab-analyze/',
            data=json.dumps({'raw_text': sample_report}),
            content_type='application/json',
        )
        self.assertEqual(res.status_code, 200)
        data = res.json()
        by_name = {item['test_name']: item for item in data['biomarkers']}
        self.assertEqual(by_name['Hemoglobin']['status'], 'Low')
        self.assertEqual(by_name['WBC']['status'], 'High')
        self.assertEqual(by_name['Glucose_Fasting']['status'], 'Normal')
        self.assertEqual(by_name['Cholesterol_Total']['status'], 'High')
        self.assertEqual(data['abnormal_count'], 3)
        self.assertEqual(LabReportAnalysis.objects.count(), 1)

    def test_lab_analyzer_parses_pdf_bytes(self):
        from PIL import Image, ImageDraw
        # Generate a valid PDF byte stream using Pillow so pypdf can read text or verify graceful handling
        buf = io.BytesIO()
        img = Image.new('RGB', (100, 40), color='white')
        ImageDraw.Draw(img)
        img.save(buf, format='PDF')
        result = analyze_lab_report(
            raw_text='Hemoglobin: 15.1 g/dL\nTSH: 2.0 mIU/L',
            file_bytes=buf.getvalue(),
            filename='report.pdf',
            content_type='application/pdf',
        )
        self.assertEqual(result['source_type'], 'pdf')
        self.assertEqual(result['abnormal_count'], 0)

    def test_chat_history_is_isolated_per_session(self):
        client_a = Client()
        client_b = Client()

        res_a = client_a.post(
            '/api/chat/',
            data=json.dumps({'message': 'Tell me about my lab report values'}),
            content_type='application/json',
        )
        self.assertEqual(res_a.status_code, 200)
        self.assertIn('reply', res_a.json())

        hist_a = client_a.get('/api/chat/').json()['messages']
        hist_b = client_b.get('/api/chat/').json()['messages']
        self.assertEqual(len(hist_a), 2)
        self.assertEqual(len(hist_b), 0)

        del_res = client_a.delete('/api/chat/')
        self.assertEqual(del_res.status_code, 200)
        self.assertEqual(ChatMessage.objects.filter(session_key=client_a.session.session_key).count(), 0)

    @override_settings(DEBUG=True)
    def test_otp_and_server_session_enforced_patient_signup(self):
        doc_user = User.objects.create_user(username='doc_assign', password='pw', first_name='Meera')
        Doctor.objects.create(user=doc_user, address='Kota', mobile='9123456780', department='Cardiologist', status=True)

        bad_res = self.client.post('/send-otp/', data=json.dumps({'mobile': '123'}), content_type='application/json')
        self.assertEqual(bad_res.status_code, 400)

        # Spoofed client-side otp_verified=true without server OTP verification must be rejected
        spoof_res = self.client.post('/patientsignup', {
            'first_name': 'Ravi',
            'last_name': 'Sharma',
            'username': 'ravi_spoof',
            'password': 'StrongPass123!',
            'address': 'Jaipur',
            'symptoms': 'Fever',
            'mobile': '9876543210',
            'assignedDoctorId': doc_user.id,
            'otp_verified': 'true',
        })
        self.assertEqual(spoof_res.status_code, 200)
        self.assertFalse(User.objects.filter(username='ravi_spoof').exists())

        # Real OTP flow sets server session and allows registration
        send_res = self.client.post('/send-otp/', data=json.dumps({'mobile': '9876543210'}), content_type='application/json')
        self.assertEqual(send_res.status_code, 200)
        demo_otp = send_res.json()['demo_otp']

        verify_res = self.client.post(
            '/verify-otp/',
            data=json.dumps({'mobile': '9876543210', 'otp': demo_otp}),
            content_type='application/json',
        )
        self.assertEqual(verify_res.status_code, 200)

        signup_res = self.client.post('/patientsignup', {
            'first_name': 'Ravi',
            'last_name': 'Sharma',
            'username': 'ravi_real',
            'password': 'StrongPass123!',
            'address': 'Jaipur',
            'symptoms': 'Fever',
            'mobile': '9876543210',
            'assignedDoctorId': doc_user.id,
        })
        self.assertEqual(signup_res.status_code, 302)
        self.assertTrue(User.objects.filter(username='ravi_real').exists())

    def test_patient_portal_and_appointment_booking_without_external_keys(self):
        doc_user = User.objects.create_user(username='doc1', password='pw', first_name='Asha', last_name='Rao')
        Doctor.objects.create(user=doc_user, address='Jaipur', mobile='9998887776', department='Cardiologist', status=True)

        patient_user = User.objects.create_user(username='pat1', password='pw', first_name='Rohan', last_name='Verma')
        patient_group, _ = Group.objects.get_or_create(name='PATIENT')
        patient_group.user_set.add(patient_user)
        Patient.objects.create(user=patient_user, address='Kota', mobile='9876501234', symptoms='Chest checkup', assignedDoctorId=doc_user.id, status=True)

        self.client.force_login(patient_user)
        dash_res = self.client.get('/patient-dashboard')
        self.assertEqual(dash_res.status_code, 200)

        book_get = self.client.get('/patient-book-appointment')
        self.assertEqual(book_get.status_code, 200)

        book_post = self.client.post('/patient-book-appointment', {
            'doctorId': doc_user.id,
            'description': 'Follow-up cardiac consultation',
            'status': False,
        })
        self.assertEqual(book_post.status_code, 302)
        self.assertEqual(Appointment.objects.count(), 1)

        api_book = self.client.post(
            '/api/appointments/',
            data=json.dumps({'doctorId': doc_user.id, 'description': 'Annual cardiac checkup'}),
            content_type='application/json',
        )
        self.assertEqual(api_book.status_code, 201)

    def test_admin_and_doctor_dashboards_render_without_profile_pic(self):
        admin_user = User.objects.create_user(username='adm1', password='pw', first_name='Admin')
        admin_group, _ = Group.objects.get_or_create(name='ADMIN')
        admin_group.user_set.add(admin_user)

        doc_user = User.objects.create_user(username='doc2', password='pw', first_name='DrBob')
        doc_group, _ = Group.objects.get_or_create(name='DOCTOR')
        doc_group.user_set.add(doc_user)
        Doctor.objects.create(user=doc_user, address='Delhi', mobile='9811111111', department='Dermatologists', status=True)

        pat_user = User.objects.create_user(username='pat2', password='pw', first_name='PatBob')
        Patient.objects.create(user=pat_user, address='Kota', mobile='9822222222', symptoms='Rash', assignedDoctorId=doc_user.id, status=True)
        Appointment.objects.create(patientId=pat_user.id, doctorId=doc_user.id, patientName='PatBob', doctorName='DrBob', description='Skin rash', status=True)

        self.client.force_login(admin_user)
        self.assertEqual(self.client.get('/admin-dashboard').status_code, 200)
        self.assertEqual(self.client.get('/admin-view-doctor').status_code, 200)
        self.assertEqual(self.client.get('/admin-view-patient').status_code, 200)

        self.client.force_login(doc_user)
        self.assertEqual(self.client.get('/doctor-dashboard').status_code, 200)
        self.assertEqual(self.client.get('/doctor-view-patient').status_code, 200)
        self.assertEqual(self.client.get('/doctor-view-appointment').status_code, 200)

    def test_seed_demo_data_command_and_aq_gemini_routing(self):
        call_command('seed_demo_data')
        self.assertTrue(User.objects.filter(username='admin').exists())
        self.assertTrue(User.objects.filter(username='doctor1').exists())
        self.assertTrue(User.objects.filter(username='patient1').exists())
        self.assertEqual(Appointment.objects.count(), 1)
        # Idempotent re-run does not duplicate records
        call_command('seed_demo_data')
        self.assertEqual(Appointment.objects.count(), 1)

        with override_settings(GEMINI_API_KEY='AQ.dummyTestKey123', GEMINI_MODEL='gemini-2.5-flash'):
            with patch('hospital.ai_services.requests.post') as mock_post:
                mock_post.return_value.status_code = 200
                mock_post.return_value.json.return_value = {
                    'candidates': [{'content': {'parts': [{'text': 'Hello from Vertex'}]}}],
                }
                reply = _post_gemini_generate({'contents': [{'role': 'user', 'parts': [{'text': 'Hi'}]}]})
                self.assertEqual(reply, 'Hello from Vertex')
                called_url = mock_post.call_args[0][0]
                self.assertIn('aiplatform.googleapis.com', called_url)
                self.assertEqual(mock_post.call_args[1]['headers']['x-goog-api-key'], 'AQ.dummyTestKey123')

    def test_all_public_and_unified_routes_return_200(self):
        for route in ('/', '/chatbot/', '/lab-tests/', '/labview/', '/prescription', '/weather', '/nearbyhospital', '/emergency/', '/faq/', '/aboutus', '/contactus/'):
            res = self.client.get(route)
            self.assertEqual(res.status_code, 200, f'Route {route} failed')

        post_res = self.client.post('/getpres', {'symptoms': 'itching, skin_rash, nodal_skin_eruptions'})
        self.assertEqual(post_res.status_code, 200)
        self.assertContains(post_res, 'Fungal infection')
