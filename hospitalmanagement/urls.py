from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.contrib.auth.views import LoginView
from django.urls import path

from hospital import api_views, views

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', views.home_view, name='home'),

    # Unified AI Clinical Modules (no external microservice redirects)
    path('chatbot/', views.chatbot_view, name='chatbot'),
    path('labview/', views.lab_analyzer_view, name='labview'),
    path('lab-tests/', views.lab_analyzer_view, name='medical_report_analyzer'),
    path('prescription', views.prescription, name='prescription'),
    path('getpres', views.getpres, name='getpres'),

    # DRF REST APIs
    path('api/health/', api_views.health_api, name='api_health'),
    path('api/symptoms/', api_views.symptoms_api, name='api_symptoms'),
    path('api/triage/', api_views.triage_api, name='api_triage'),
    path('api/lab-analyze/', api_views.lab_analyze_api, name='api_lab_analyze'),
    path('api/chat/', api_views.chat_api, name='api_chat'),
    path('api/doctors/', api_views.doctors_api, name='api_doctors'),
    path('api/appointments/', api_views.appointments_api, name='api_appointments'),

    # Utility & OTP routes
    path('weather', views.weather),
    path('nearbyhospital', views.nearbyhospital),
    path('emergency/', views.emergency_view, name='emergency'),
    path('faq/', views.faq_view, name='faq'),
    path('aboutus', views.aboutus_view),
    path('contactus/', views.contactus_view, name='contactus'),
    path('send-otp/', views.send_otp, name='send_otp'),
    path('verify-otp/', views.verify_otp, name='verify_otp'),

    # Portal & Role Auth
    path('adminclick', views.adminclick_view),
    path('doctorclick', views.doctorclick_view),
    path('patientclick', views.patientclick_view),
    path('adminsignup', views.admin_signup_view),
    path('doctorsignup', views.doctor_signup_view, name='doctorsignup'),
    path('patientsignup', views.patient_signup_view),
    path('adminlogin', LoginView.as_view(template_name='admin/adminlogin.html')),
    path('doctorlogin', LoginView.as_view(template_name='doctor/doctorlogin.html')),
    path('patientlogin', LoginView.as_view(template_name='patient/patientlogin.html')),
    path('afterlogin', views.afterlogin_view, name='afterlogin'),
    path('logout/', views.custom_logout, name='logout'),

    # Admin Portal
    path('admin-dashboard', views.admin_dashboard_view, name='admin-dashboard'),
    path('admin-doctor', views.admin_doctor_view, name='admin-doctor'),
    path('admin-view-doctor', views.admin_view_doctor_view, name='admin-view-doctor'),
    path('delete-doctor-from-hospital/<int:pk>', views.delete_doctor_from_hospital_view, name='delete-doctor-from-hospital'),
    path('update-doctor/<int:pk>', views.update_doctor_view, name='update-doctor'),
    path('admin-add-doctor', views.admin_add_doctor_view, name='admin-add-doctor'),
    path('admin-approve-doctor', views.admin_approve_doctor_view, name='admin-approve-doctor'),
    path('approve-doctor/<int:pk>', views.approve_doctor_view, name='approve-doctor'),
    path('reject-doctor/<int:pk>', views.reject_doctor_view, name='reject-doctor'),
    path('admin-view-doctor-specialisation', views.admin_view_doctor_specialisation_view, name='admin-view-doctor-specialisation'),

    path('admin-patient', views.admin_patient_view, name='admin-patient'),
    path('admin-view-patient', views.admin_view_patient_view, name='admin-view-patient'),
    path('delete-patient-from-hospital/<int:pk>', views.delete_patient_from_hospital_view, name='delete-patient-from-hospital'),
    path('update-patient/<int:pk>', views.update_patient_view, name='update-patient'),
    path('admin-add-patient', views.admin_add_patient_view, name='admin-add-patient'),
    path('admin-approve-patient', views.admin_approve_patient_view, name='admin-approve-patient'),
    path('approve-patient/<int:pk>', views.approve_patient_view, name='approve-patient'),
    path('reject-patient/<int:pk>', views.reject_patient_view, name='reject-patient'),
    path('admin-discharge-patient', views.admin_discharge_patient_view, name='admin-discharge-patient'),
    path('discharge-patient/<int:pk>', views.discharge_patient_view, name='discharge-patient'),
    path('download-pdf/<int:pk>', views.download_pdf_view, name='download-pdf'),

    path('admin-appointment', views.admin_appointment_view, name='admin-appointment'),
    path('admin-view-appointment', views.admin_view_appointment_view, name='admin-view-appointment'),
    path('admin-add-appointment', views.admin_add_appointment_view, name='admin-add-appointment'),
    path('admin-approve-appointment', views.admin_approve_appointment_view, name='admin-approve-appointment'),
    path('approve-appointment/<int:pk>', views.approve_appointment_view, name='approve-appointment'),
    path('reject-appointment/<int:pk>', views.reject_appointment_view, name='reject-appointment'),

    # Doctor Portal
    path('doctor-dashboard', views.doctor_dashboard_view, name='doctor-dashboard'),
    path('search', views.search_view, name='search'),
    path('doctor-patient', views.doctor_patient_view, name='doctor-patient'),
    path('doctor-view-patient', views.doctor_view_patient_view, name='doctor-view-patient'),
    path('doctor-view-discharge-patient', views.doctor_view_discharge_patient_view, name='doctor-view-discharge-patient'),
    path('doctor-appointment', views.doctor_appointment_view, name='doctor-appointment'),
    path('doctor-view-appointment', views.doctor_view_appointment_view, name='doctor-view-appointment'),
    path('doctor-delete-appointment', views.doctor_delete_appointment_view, name='doctor-delete-appointment'),
    path('delete-appointment/<int:pk>', views.delete_appointment_view, name='delete-appointment'),

    # Patient Portal
    path('patient-dashboard', views.patient_dashboard_view, name='patient-dashboard'),
    path('patient-appointment', views.patient_appointment_view, name='patient-appointment'),
    path('patient-book-appointment', views.patient_book_appointment_view, name='patient-book-appointment'),
    path('patient-view-appointment', views.patient_view_appointment_view, name='patient-view-appointment'),
    path('patient-view-doctor', views.patient_view_doctor_view, name='patient-view-doctor'),
    path('searchdoctor', views.search_doctor_view, name='searchdoctor'),
    path('patient-discharge', views.patient_discharge_view, name='patient-discharge'),
] + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
