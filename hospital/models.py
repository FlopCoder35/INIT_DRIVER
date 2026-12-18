from django.db import models
from django.contrib.auth.models import User


departments = [
    ('Cardiologist', 'Cardiologist'),
    ('Dermatologists', 'Dermatologists'),
    ('Emergency Medicine Specialists', 'Emergency Medicine Specialists'),
    ('Allergists/Immunologists', 'Allergists/Immunologists'),
    ('Anesthesiologists', 'Anesthesiologists'),
    ('Colon and Rectal Surgeons', 'Colon and Rectal Surgeons'),
]


class Doctor(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    profile_pic = models.ImageField(upload_to='profile_pic/DoctorProfilePic/', null=True, blank=True)
    address = models.CharField(max_length=40)
    mobile = models.CharField(max_length=20, null=True)
    department = models.CharField(max_length=50, choices=departments, default='Cardiologist')
    status = models.BooleanField(default=False)

    @property
    def get_name(self):
        return self.user.first_name + ' ' + self.user.last_name

    @property
    def get_id(self):
        return self.user.id

    def __str__(self):
        return '{} ({})'.format(self.user.first_name, self.department)


class Patient(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    profile_pic = models.ImageField(upload_to='profile_pic/PatientProfilePic/', null=True, blank=True)
    address = models.CharField(max_length=40)
    mobile = models.CharField(max_length=20, null=False)
    symptoms = models.CharField(max_length=100, null=False)
    assignedDoctorId = models.PositiveIntegerField(null=True)
    admitDate = models.DateField(auto_now=True)
    status = models.BooleanField(default=False)

    @property
    def get_name(self):
        return self.user.first_name + ' ' + self.user.last_name

    @property
    def get_id(self):
        return self.user.id

    def __str__(self):
        return self.user.first_name + ' (' + self.symptoms + ')'


class Appointment(models.Model):
    patientId = models.PositiveIntegerField(null=True)
    doctorId = models.PositiveIntegerField(null=True)
    patientName = models.CharField(max_length=40, null=True)
    doctorName = models.CharField(max_length=40, null=True)
    appointmentDate = models.DateField(auto_now=True)
    description = models.TextField(max_length=500)
    status = models.BooleanField(default=False)


class PatientDischargeDetails(models.Model):
    patientId = models.PositiveIntegerField(null=True)
    patientName = models.CharField(max_length=40)
    assignedDoctorName = models.CharField(max_length=40)
    address = models.CharField(max_length=40)
    mobile = models.CharField(max_length=20, null=True)
    symptoms = models.CharField(max_length=100, null=True)

    admitDate = models.DateField(null=False)
    releaseDate = models.DateField(null=False)
    daySpent = models.PositiveIntegerField(null=False)

    roomCharge = models.PositiveIntegerField(null=False)
    medicineCost = models.PositiveIntegerField(null=False)
    doctorFee = models.PositiveIntegerField(null=False)
    OtherCharge = models.PositiveIntegerField(null=False)
    total = models.PositiveIntegerField(null=False)


class TriageLog(models.Model):
    """Stores ML symptom triage predictions with top differential probabilities."""

    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='triage_logs')
    raw_symptoms = models.TextField()
    matched_symptoms = models.JSONField(default=list)
    predicted_disease = models.CharField(max_length=120)
    confidence_pct = models.FloatField(default=0.0)
    top_predictions = models.JSONField(default=list)
    recommended_department = models.CharField(max_length=80, default='General Physician')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.predicted_disease} ({self.confidence_pct:.1f}%)'


class LabReportAnalysis(models.Model):
    """Stores parsed lab report biomarkers, clinical status flags, and summary."""

    SOURCE_TEXT = 'text'
    SOURCE_PDF = 'pdf'
    SOURCE_IMAGE = 'image'
    SOURCE_CHOICES = [
        (SOURCE_TEXT, 'Text'),
        (SOURCE_PDF, 'PDF'),
        (SOURCE_IMAGE, 'Image'),
    ]

    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='lab_analyses')
    source_type = models.CharField(max_length=12, choices=SOURCE_CHOICES, default=SOURCE_TEXT)
    filename = models.CharField(max_length=255, blank=True, default='')
    extracted_text = models.TextField(blank=True, default='')
    biomarkers = models.JSONField(default=list)
    abnormal_count = models.PositiveIntegerField(default=0)
    summary = models.TextField(blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'LabAnalysis ({self.source_type}, {self.abnormal_count} abnormal)'


class ChatMessage(models.Model):
    """Session-scoped clinical chatbot message history (prevents cross-user leakage)."""

    ROLE_USER = 'user'
    ROLE_ASSISTANT = 'assistant'
    ROLE_CHOICES = [
        (ROLE_USER, 'User'),
        (ROLE_ASSISTANT, 'Assistant'),
    ]

    session_key = models.CharField(max_length=64, db_index=True)
    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='chat_messages')
    role = models.CharField(max_length=16, choices=ROLE_CHOICES)
    content = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at', 'id']

    def __str__(self):
        return f'[{self.session_key}] {self.role}: {self.content[:40]}'
