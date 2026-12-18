from django.conf import settings
from django.db import connection
from rest_framework import permissions, status
from rest_framework.decorators import api_view, parser_classes, permission_classes
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response

from .ai_services import (
    analyze_lab_report,
    generate_clinical_chat_reply,
    list_supported_symptoms,
    predict_symptoms,
)
from .models import Appointment, ChatMessage, Doctor, LabReportAnalysis, TriageLog
from .serializers import (
    AppointmentSerializer,
    ChatMessageSerializer,
    ChatRequestSerializer,
    DoctorDirectorySerializer,
    TriageRequestSerializer,
)


def _ensure_session_key(request) -> str:
    if not request.session.session_key:
        request.session.save()
    return request.session.session_key or 'anonymous'


@api_view(['GET'])
@permission_classes([permissions.AllowAny])
def health_api(request):
    db_ok = True
    try:
        with connection.cursor() as cursor:
            cursor.execute('SELECT 1')
    except Exception:
        db_ok = False

    return Response({
        'ok': db_ok,
        'service': 'medicare-ai-api',
        'database': connection.vendor,
        'supported_symptoms': len(list_supported_symptoms()),
        'gemini_configured': bool(getattr(settings, 'GEMINI_API_KEY', '').strip()),
    })


@api_view(['GET'])
@permission_classes([permissions.AllowAny])
def symptoms_api(request):
    return Response({'symptoms': list_supported_symptoms()})


@api_view(['POST'])
@permission_classes([permissions.AllowAny])
def triage_api(request):
    serializer = TriageRequestSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    raw_symptoms = serializer.validated_data['symptoms']

    try:
        result = predict_symptoms(raw_symptoms)
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)

    TriageLog.objects.create(
        user=request.user if request.user.is_authenticated else None,
        raw_symptoms=raw_symptoms if isinstance(raw_symptoms, str) else ', '.join(map(str, raw_symptoms)),
        matched_symptoms=result['matched_symptoms'],
        predicted_disease=result['predicted_disease'],
        confidence_pct=result['confidence_pct'],
        top_predictions=result['top_predictions'],
        recommended_department=result['recommended_department'],
    )
    return Response(result, status=status.HTTP_200_OK)


@api_view(['POST'])
@permission_classes([permissions.AllowAny])
@parser_classes([MultiPartParser, FormParser, JSONParser])
def lab_analyze_api(request):
    raw_text = request.data.get('raw_text', '') or request.data.get('text', '')
    uploaded_file = request.FILES.get('report_file') or request.FILES.get('file')

    file_bytes = None
    filename = ''
    content_type = ''
    if uploaded_file is not None:
        if uploaded_file.size > 10 * 1024 * 1024:
            return Response(
                {'error': 'Uploaded file exceeds 10 MB limit.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        file_bytes = uploaded_file.read()
        filename = uploaded_file.name
        content_type = getattr(uploaded_file, 'content_type', '')

    try:
        analysis = analyze_lab_report(
            raw_text=raw_text,
            file_bytes=file_bytes,
            filename=filename,
            content_type=content_type,
        )
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)

    record = LabReportAnalysis.objects.create(
        user=request.user if request.user.is_authenticated else None,
        source_type=analysis['source_type'],
        filename=analysis['filename'],
        extracted_text=analysis['extracted_text'],
        biomarkers=analysis['biomarkers'],
        abnormal_count=analysis['abnormal_count'],
        summary=analysis['summary'],
    )
    analysis['analysis_id'] = record.id
    return Response(analysis, status=status.HTTP_200_OK)


@api_view(['GET', 'POST', 'DELETE'])
@permission_classes([permissions.AllowAny])
def chat_api(request):
    session_key = _ensure_session_key(request)

    if request.method == 'GET':
        messages = ChatMessage.objects.filter(session_key=session_key)[:30]
        return Response({'messages': ChatMessageSerializer(messages, many=True).data})

    if request.method == 'DELETE':
        deleted_count, _ = ChatMessage.objects.filter(session_key=session_key).delete()
        return Response({'cleared': deleted_count})

    serializer = ChatRequestSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    user_text = serializer.validated_data['message']

    prior = list(
        ChatMessage.objects.filter(session_key=session_key)
        .order_by('-created_at', '-id')[:10]
        .values('role', 'content')
    )
    prior.reverse()

    try:
        ai_result = generate_clinical_chat_reply(user_text, history=prior)
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)

    user_ref = request.user if request.user.is_authenticated else None
    ChatMessage.objects.create(
        session_key=session_key,
        user=user_ref,
        role=ChatMessage.ROLE_USER,
        content=user_text,
    )
    assistant_msg = ChatMessage.objects.create(
        session_key=session_key,
        user=user_ref,
        role=ChatMessage.ROLE_ASSISTANT,
        content=ai_result['reply'],
    )

    return Response({
        'reply': ai_result['reply'],
        'provider': ai_result['provider'],
        'message': ChatMessageSerializer(assistant_msg).data,
    })


@api_view(['GET'])
@permission_classes([permissions.AllowAny])
def doctors_api(request):
    qs = Doctor.objects.filter(status=True).select_related('user').order_by('id')
    department = request.query_params.get('department', '').strip()
    if department:
        qs = qs.filter(department__icontains=department)
    return Response({'doctors': DoctorDirectorySerializer(qs, many=True).data})


@api_view(['GET', 'POST'])
@permission_classes([permissions.IsAuthenticated])
def appointments_api(request):
    if request.method == 'GET':
        if request.user.is_staff or request.user.groups.filter(name='ADMIN').exists():
            qs = Appointment.objects.all().order_by('-id')
        elif request.user.groups.filter(name='DOCTOR').exists():
            qs = Appointment.objects.filter(doctorId=request.user.id).order_by('-id')
        else:
            qs = Appointment.objects.filter(patientId=request.user.id).order_by('-id')
        return Response({'appointments': AppointmentSerializer(qs, many=True).data})

    doctor_id = request.data.get('doctorId')
    description = str(request.data.get('description', '')).strip()
    if not doctor_id or not description:
        return Response(
            {'error': 'doctorId and description are required.'},
            status=status.HTTP_400_BAD_REQUEST,
        )

    doctor = Doctor.objects.filter(user_id=doctor_id, status=True).select_related('user').first()
    if not doctor:
        return Response({'error': 'Approved doctor not found.'}, status=status.HTTP_404_NOT_FOUND)

    patient_id = request.user.id
    patient_name = f'{request.user.first_name} {request.user.last_name}'.strip() or request.user.username

    appointment = Appointment.objects.create(
        patientId=patient_id,
        doctorId=doctor.user.id,
        patientName=patient_name[:40],
        doctorName=doctor.user.first_name[:40],
        description=description[:500],
        status=False,
    )
    return Response(AppointmentSerializer(appointment).data, status=status.HTTP_201_CREATED)
