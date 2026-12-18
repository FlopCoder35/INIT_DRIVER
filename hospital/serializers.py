from rest_framework import serializers
from .models import Appointment, ChatMessage, Doctor, LabReportAnalysis, TriageLog


class TriageRequestSerializer(serializers.Serializer):
    symptoms = serializers.JSONField(
        help_text='Comma-separated string or list of symptom strings (e.g. ["itching", "skin_rash"]).'
    )


class TriageLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = TriageLog
        fields = [
            'id',
            'raw_symptoms',
            'matched_symptoms',
            'predicted_disease',
            'confidence_pct',
            'top_predictions',
            'recommended_department',
            'created_at',
        ]


class LabReportAnalysisSerializer(serializers.ModelSerializer):
    class Meta:
        model = LabReportAnalysis
        fields = [
            'id',
            'source_type',
            'filename',
            'biomarkers',
            'abnormal_count',
            'summary',
            'created_at',
        ]


class ChatRequestSerializer(serializers.Serializer):
    message = serializers.CharField(max_length=2000)


class ChatMessageSerializer(serializers.ModelSerializer):
    class Meta:
        model = ChatMessage
        fields = ['id', 'role', 'content', 'created_at']


class DoctorDirectorySerializer(serializers.ModelSerializer):
    name = serializers.CharField(source='get_name', read_only=True)
    user_id = serializers.IntegerField(source='user.id', read_only=True)

    class Meta:
        model = Doctor
        fields = ['id', 'user_id', 'name', 'department', 'address', 'mobile', 'status']


class AppointmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Appointment
        fields = [
            'id',
            'patientId',
            'doctorId',
            'patientName',
            'doctorName',
            'appointmentDate',
            'description',
            'status',
        ]
        read_only_fields = ['id', 'appointmentDate', 'status', 'patientName', 'doctorName']
