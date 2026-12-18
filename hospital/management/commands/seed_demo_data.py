import os
from django.contrib.auth.models import Group, User
from django.core.management.base import BaseCommand
from hospital.models import Appointment, Doctor, Patient


class Command(BaseCommand):
    help = 'Seed initial Admin, Doctor, and Patient demo accounts when database has no users.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--force',
            action='store_true',
            help='Ensure demo accounts exist even if other users already exist.',
        )

    def handle(self, *args, **options):
        admin_group, _ = Group.objects.get_or_create(name='ADMIN')
        doctor_group, _ = Group.objects.get_or_create(name='DOCTOR')
        patient_group, _ = Group.objects.get_or_create(name='PATIENT')

        admin_pw = os.getenv('DEMO_ADMIN_PASSWORD', 'Admin@1234')
        doctor_pw = os.getenv('DEMO_DOCTOR_PASSWORD', 'Doctor@1234')
        patient_pw = os.getenv('DEMO_PATIENT_PASSWORD', 'Patient@1234')

        admin_user, created = User.objects.get_or_create(
            username='admin',
            defaults={'first_name': 'Hospital', 'last_name': 'Admin', 'is_staff': True},
        )
        if created:
            admin_user.set_password(admin_pw)
            admin_user.save()
        admin_group.user_set.add(admin_user)

        doc1_user, created = User.objects.get_or_create(
            username='doctor1',
            defaults={'first_name': 'Dr. Aarav', 'last_name': 'Sharma'},
        )
        if created:
            doc1_user.set_password(doctor_pw)
            doc1_user.save()
        doctor_group.user_set.add(doc1_user)
        Doctor.objects.get_or_create(
            user=doc1_user,
            defaults={
                'address': 'Jaipur',
                'mobile': '9876543210',
                'department': 'Cardiologist',
                'status': True,
            },
        )

        doc2_user, created = User.objects.get_or_create(
            username='doctor2',
            defaults={'first_name': 'Dr. Priya', 'last_name': 'Nair'},
        )
        if created:
            doc2_user.set_password(doctor_pw)
            doc2_user.save()
        doctor_group.user_set.add(doc2_user)
        Doctor.objects.get_or_create(
            user=doc2_user,
            defaults={
                'address': 'Kota',
                'mobile': '9876543211',
                'department': 'Dermatologists',
                'status': True,
            },
        )

        pat_user, created = User.objects.get_or_create(
            username='patient1',
            defaults={'first_name': 'Rohan', 'last_name': 'Verma'},
        )
        if created:
            pat_user.set_password(patient_pw)
            pat_user.save()
        patient_group.user_set.add(pat_user)
        Patient.objects.get_or_create(
            user=pat_user,
            defaults={
                'address': 'Kota',
                'mobile': '9876543212',
                'symptoms': 'Mild chest discomfort',
                'assignedDoctorId': doc1_user.id,
                'status': True,
            },
        )

        if not Appointment.objects.filter(patientId=pat_user.id, doctorId=doc1_user.id).exists():
            Appointment.objects.create(
                patientId=pat_user.id,
                doctorId=doc1_user.id,
                patientName=pat_user.first_name,
                doctorName=doc1_user.first_name,
                description='Routine cardiac follow-up',
                status=True,
            )

        self.stdout.write(self.style.SUCCESS('Seeded MediCare AI demo accounts successfully.'))
