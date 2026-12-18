from django.contrib import admin
from .models import (
    Appointment,
    ChatMessage,
    Doctor,
    LabReportAnalysis,
    Patient,
    PatientDischargeDetails,
    TriageLog,
)


admin.site.register(Doctor)
admin.site.register(Patient)
admin.site.register(Appointment)
admin.site.register(PatientDischargeDetails)
admin.site.register(TriageLog)
admin.site.register(LabReportAnalysis)
admin.site.register(ChatMessage)
