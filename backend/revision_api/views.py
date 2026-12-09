import os
import random
import re
from datetime import timedelta

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.db.models import Avg, Count, Q
from django.utils import timezone
from rest_framework import status
from rest_framework.decorators import api_view, parser_classes
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response

from question_bank.services.document_storage import store_uploaded_pdf_file

from .models import (
    AnswerAttempt,
    Question,
    QuestionBank,
    RevisionSession,
    RevisionTopic,
    Subject,
    UploadedDocument,
)
from .serializers import (
    AnswerAttemptSerializer,
    QuestionBankSerializer,
    QuestionSerializer,
    RevisionSessionSerializer,
    RevisionTopicSerializer,
    SubjectSerializer,
    UploadedDocumentListSerializer,
    resolve_or_create_topic,
)
from .services.pdf_question_extractor import extract_pdf_text, parse_questions


# ---------------- QUESTION PRIORITY ALGORITHM ----------------

def calculate_question_priority(user, question_id):
    attempts = AnswerAttempt.objects.for_user(user).filter(
        question_id=question_id,
    ).order_by('-attempted_at')

    total_attempts = attempts.count()

    if total_attempts == 0:
        return {
            'priority': 'NORMAL',
            'reason': 'Not attempted yet',
            'priority_score': 0,
            'total_attempts': 0,
            'correct_attempts': 0,
            'incorrect_attempts': 0,
            'accuracy': 0,
            'average_time': 0,
        }

    correct_attempts = attempts.filter(is_correct=True).count()
    incorrect_attempts = attempts.filter(is_correct=False).count()
    accuracy = (correct_attempts / total_attempts) * 100
    average_time = attempts.aggregate(Avg('time_taken'))['time_taken__avg'] or 0
    latest_attempt = attempts.first()

    priority_score = 0
    priority_score += incorrect_attempts * 5

    if accuracy < 30:
        priority_score += 30
    elif accuracy < 50:
        priority_score += 20
    elif accuracy < 70:
        priority_score += 10

    if not latest_attempt.is_correct:
        priority_score += 25
    else:
        priority_score -= 10

    if incorrect_attempts >= 3:
        priority_score += 15

    if not latest_attempt.is_correct:
        priority = 'HIGH'
        reason = 'Latest attempt was incorrect'
    elif accuracy < 50 and total_attempts >= 2:
        priority = 'HIGH'
        reason = 'Low overall accuracy'
    elif incorrect_attempts > 0:
        priority = 'MEDIUM'
        reason = 'Inconsistent performance'
    elif average_time > 30:
        priority = 'MEDIUM'
        reason = 'Correct answers but slow response'
    else:
        priority = 'LOW'
        reason = 'Consistently answered correctly'

    return {
        'priority': priority,
        'reason': reason,
        'priority_score': max(priority_score, 0),
        'total_attempts': total_attempts,
        'correct_attempts': correct_attempts,
        'incorrect_attempts': incorrect_attempts,
        'accuracy': round(accuracy, 2),
        'average_time': round(average_time, 2),
    }


# ---------------- SMART REVISION ALGORITHM ----------------

def calculate_accuracy_score(accuracy):
    if accuracy <= 30:
        return 30
    if accuracy <= 50:
        return 25
    if accuracy <= 65:
        return 20
    if accuracy <= 75:
        return 12
    if accuracy <= 90:
        return 5
    return 0


def calculate_recent_accuracy_score(accuracy):
    if accuracy <= 30:
        return 35
    if accuracy <= 50:
        return 30
    if accuracy <= 65:
        return 24
    if accuracy <= 75:
        return 15
    if accuracy <= 90:
        return 7
    return 0


def calculate_recency_score(days_since_revision):
    if days_since_revision is None:
        return 20
    if days_since_revision > 14:
        return 20
    if days_since_revision >= 7:
        return 15
    if days_since_revision >= 3:
        return 10
    if days_since_revision >= 1:
        return 5
    return 0


def calculate_frequency_score(total_attempts):
    if total_attempts == 0:
        return 10
    if total_attempts <= 3:
        return 8
    if total_attempts <= 5:
        return 5
    if total_attempts <= 10:
        return 3
    return 0


def calculate_topic_status_score(total_attempts, incorrect_attempts):
    if total_attempts == 0:
        return 5
    if incorrect_attempts > 0:
        return 3
    return 0


def calculate_smart_revision_score(user, topic_id):
    """Calculate Smart Revision priority score (0-100) for an owned topic."""
    attempts = AnswerAttempt.objects.for_user(user).filter(
        question__topic_id=topic_id,
    ).order_by('-attempted_at')

    total_attempts = attempts.count()
    correct_attempts = attempts.filter(is_correct=True).count()
    incorrect_attempts = attempts.filter(is_correct=False).count()

    overall_accuracy = (correct_attempts / total_attempts) * 100 if total_attempts > 0 else 0
    overall_score = calculate_accuracy_score(overall_accuracy)

    recent_attempts = list(attempts[:10])
    recent_total = len(recent_attempts)
    recent_correct = sum(1 for attempt in recent_attempts if attempt.is_correct)
    recent_accuracy = (recent_correct / recent_total) * 100 if recent_total > 0 else 0
    recent_score = calculate_recent_accuracy_score(recent_accuracy)

    last_revision = RevisionSession.objects.for_user(user).filter(
        topic_id=topic_id,
        status='COMPLETED',
    ).order_by('-ended_at').first()

    days_since_revision = None
    if last_revision and last_revision.ended_at:
        days_since_revision = (timezone.now() - last_revision.ended_at).days

    recency_score = calculate_recency_score(days_since_revision)
    frequency_score = calculate_frequency_score(total_attempts)
    topic_status_score = calculate_topic_status_score(total_attempts, incorrect_attempts)

    priority_score = (
        overall_score
        + recent_score
        + recency_score
        + frequency_score
        + topic_status_score
    )

    if recent_accuracy < 40 and total_attempts > 0:
        revision_priority = 'HIGH'
    elif priority_score >= 70:
        revision_priority = 'HIGH'
    elif priority_score >= 40:
        revision_priority = 'MEDIUM'
    else:
        revision_priority = 'LOW'

    if total_attempts == 0:
        performance_level = 'NOT_ATTEMPTED'
    elif overall_accuracy < 50:
        performance_level = 'WEAK'
    elif overall_accuracy < 75:
        performance_level = 'AVERAGE'
    else:
        performance_level = 'STRONG'

    return {
        'topic_id': topic_id,
        'total_attempts': total_attempts,
        'correct_attempts': correct_attempts,
        'incorrect_attempts': incorrect_attempts,
        'overall_accuracy': round(overall_accuracy, 2),
        'recent_accuracy': round(recent_accuracy, 2),
        'recent_attempts': recent_total,
        'days_since_revision': days_since_revision,
        'performance_level': performance_level,
        'priority_score': priority_score,
        'revision_priority': revision_priority,
        'score_breakdown': {
            'overall_accuracy': overall_score,
            'recent_accuracy': recent_score,
            'revision_recency': recency_score,
            'practice_frequency': frequency_score,
            'topic_status': topic_status_score,
        },
    }


@api_view(['GET'])
def smart_revision_topics(request):
    topics = RevisionTopic.objects.for_user(request.user)
    topic_results = []

    for topic in topics:
        performance = calculate_smart_revision_score(request.user, topic.revision_topic_id)
        performance['subject_name'] = topic.subject_name
        performance['topic_name'] = topic.topic_name
        performance['available_questions'] = Question.objects.for_user(request.user).filter(
            topic_id=topic.revision_topic_id,
            is_active=True,
        ).count()
        topic_results.append(performance)

    topic_results.sort(
        key=lambda item: (item['priority_score'], -item['overall_accuracy']),
        reverse=True,
    )

    return Response(
        {'total_topics': len(topic_results), 'topics': topic_results},
        status=status.HTTP_200_OK,
    )


# ---------------- SUBJECTS & TOPICS CRUD ----------------

@api_view(['POST'])
def add_subject(request):
    name = (request.data.get('name') or request.data.get('subject_name') or '').strip()
    if not name:
        return Response({'error': 'Subject name is required.'}, status=status.HTTP_400_BAD_REQUEST)

    try:
        subject = Subject.objects.create(user=request.user, name=name)
    except DjangoValidationError as exc:
        return Response({'error': exc.message_dict if hasattr(exc, 'message_dict') else exc.messages}, status=status.HTTP_400_BAD_REQUEST)

    return Response(
        {
            'message': 'Subject added successfully.',
            'subject': SubjectSerializer(subject).data,
        },
        status=status.HTTP_201_CREATED,
    )


@api_view(['GET'])
def get_revision_subjects(request):
    subjects = Subject.objects.for_user(request.user).order_by('name')
    return Response(
        {
            'subjects': list(subjects.values_list('name', flat=True)),
            'subject_details': SubjectSerializer(subjects, many=True).data,
        },
        status=status.HTTP_200_OK,
    )


@api_view(['PUT', 'PATCH'])
def update_subject(request, subject_id):
    subject = Subject.objects.for_user(request.user).filter(subject_id=subject_id).first()
    if not subject:
        return Response({'error': 'Subject not found.'}, status=status.HTTP_404_NOT_FOUND)

    new_name = (request.data.get('name') or request.data.get('subject_name') or '').strip()
    if not new_name:
        return Response({'error': 'Subject name is required.'}, status=status.HTTP_400_BAD_REQUEST)

    old_name = subject.name
    try:
        with transaction.atomic():
            subject.name = new_name
            subject.save()
            topic_ids = list(subject.topics.values_list('revision_topic_id', flat=True))
            subject.topics.update(subject_name=subject.name)
            if topic_ids:
                Question.objects.for_user(request.user).filter(topic_id__in=topic_ids).update(
                    subject_name=subject.name,
                )
            RevisionSession.objects.for_user(request.user).filter(
                subject_name__iexact=old_name,
            ).update(subject_name=subject.name)
    except DjangoValidationError as exc:
        return Response(
            {'error': exc.message_dict if hasattr(exc, 'message_dict') else exc.messages},
            status=status.HTTP_400_BAD_REQUEST,
        )

    return Response(
        {
            'message': 'Subject updated successfully.',
            'subject': SubjectSerializer(subject).data,
        },
        status=status.HTTP_200_OK,
    )


@api_view(['DELETE'])
def delete_subject(request, subject_id):
    subject = Subject.objects.for_user(request.user).filter(subject_id=subject_id).first()
    if not subject:
        return Response({'error': 'Subject not found.'}, status=status.HTTP_404_NOT_FOUND)

    with transaction.atomic():
        topic_ids = list(subject.topics.values_list('revision_topic_id', flat=True))
        if topic_ids:
            RevisionSession.objects.for_user(request.user).filter(
                topic_id__in=topic_ids,
                subject_name__isnull=True,
            ).update(subject_name=subject.name)
        subject.delete()

    return Response(
        {'message': 'Subject deleted. Saved questions remain preserved in the common repository.'},
        status=status.HTTP_200_OK,
    )


@api_view(['POST'])
def add_revision_topic(request):
    subject_name = (request.data.get('subject_name') or '').strip()
    topic_name = (request.data.get('topic_name') or '').strip()
    subject_id = request.data.get('subject_id') or request.data.get('subject')

    subject = None
    if subject_id is not None:
        subject = Subject.objects.for_user(request.user).filter(subject_id=subject_id).first()
        if not subject:
            return Response({'error': 'Subject not found.'}, status=status.HTTP_404_NOT_FOUND)
        subject_name = subject.name

    if not subject_name or not topic_name:
        return Response(
            {'error': 'Subject name and topic name are required.'},
            status=status.HTTP_400_BAD_REQUEST,
        )

    try:
        topic = RevisionTopic.objects.create(
            user=request.user,
            subject=subject,
            subject_name=subject_name,
            topic_name=topic_name,
        )
    except DjangoValidationError as exc:
        return Response({'error': exc.message_dict if hasattr(exc, 'message_dict') else exc.messages}, status=status.HTTP_400_BAD_REQUEST)

    return Response(
        {
            'message': 'Topic added successfully.',
            'topic': RevisionTopicSerializer(topic).data,
        },
        status=status.HTTP_201_CREATED,
    )


@api_view(['GET'])
def get_revision_topics(request):
    subject_name = (request.query_params.get('subject_name') or '').strip()
    subject_id = request.query_params.get('subject_id')

    topics = RevisionTopic.objects.for_user(request.user)
    if subject_id:
        topics = topics.filter(subject_id=subject_id)
    elif subject_name:
        topics = topics.filter(subject_name__iexact=subject_name)

    return Response(
        {'topics': RevisionTopicSerializer(topics, many=True).data},
        status=status.HTTP_200_OK,
    )


@api_view(['PUT', 'PATCH'])
def update_revision_topic(request, topic_id):
    topic = RevisionTopic.objects.for_user(request.user).filter(revision_topic_id=topic_id).first()
    if not topic:
        return Response({'error': 'Topic not found.'}, status=status.HTTP_404_NOT_FOUND)

    new_topic_name = (request.data.get('topic_name') or '').strip()
    new_subject_name = (request.data.get('subject_name') or '').strip()
    new_subject_id = request.data.get('subject_id') or request.data.get('subject')

    try:
        with transaction.atomic():
            if new_subject_id is not None:
                subj = Subject.objects.for_user(request.user).filter(subject_id=new_subject_id).first()
                if not subj:
                    return Response({'error': 'Subject not found.'}, status=status.HTTP_404_NOT_FOUND)
                topic.subject = subj
                topic.subject_name = subj.name
            elif new_subject_name:
                subj = Subject.objects.for_user(request.user).filter(name__iexact=new_subject_name).first()
                if subj is None:
                    subj = Subject.objects.create(user=request.user, name=new_subject_name)
                topic.subject = subj
                topic.subject_name = subj.name

            if new_topic_name:
                topic.topic_name = new_topic_name

            topic.save()
            Question.objects.for_user(request.user).filter(topic_id=topic.revision_topic_id).update(
                subject_name=topic.subject_name,
                topic_name=topic.topic_name,
            )
    except DjangoValidationError as exc:
        return Response(
            {'error': exc.message_dict if hasattr(exc, 'message_dict') else exc.messages},
            status=status.HTTP_400_BAD_REQUEST,
        )

    return Response(
        {
            'message': 'Topic updated successfully.',
            'topic': RevisionTopicSerializer(topic).data,
        },
        status=status.HTTP_200_OK,
    )


@api_view(['DELETE'])
def delete_revision_topic(request, topic_id):
    topic = RevisionTopic.objects.for_user(request.user).filter(revision_topic_id=topic_id).first()
    if not topic:
        return Response({'error': 'Topic not found.'}, status=status.HTTP_404_NOT_FOUND)

    with transaction.atomic():
        RevisionSession.objects.for_user(request.user).filter(
            topic_id=topic.revision_topic_id,
        ).filter(Q(subject_name__isnull=True) | Q(subject_name='')).update(subject_name=topic.subject_name)

        # Ensure Question snapshots are populated before SET_NULL clears topic FK
        Question.objects.for_user(request.user).filter(
            topic_id=topic.revision_topic_id,
        ).update(subject_name=topic.subject_name, topic_name=topic.topic_name)

        topic.delete()

    return Response(
        {'message': 'Topic deleted. Saved questions remain accessible in the common repository.'},
        status=status.HTTP_200_OK,
    )


# ---------------- CASE B: QUESTION BANK PDF UPLOAD & BANKS CRUD ----------------

@api_view(['POST'])
@parser_classes([MultiPartParser, FormParser])
def upload_qb_pdf(request):
    """Case B: Upload an existing Question Bank PDF, parse MCQs, and return preview items."""
    uploaded_file = request.FILES.get('file')
    if not uploaded_file:
        return Response({'error': 'A PDF file is required.'}, status=status.HTTP_400_BAD_REQUEST)

    topic_id = request.data.get('topic_id')
    if topic_id is not None and str(topic_id).strip() != '':
        topic = RevisionTopic.objects.for_user(request.user).filter(revision_topic_id=topic_id).first()
        if not topic:
            return Response({'error': 'Topic not found for this account.'}, status=status.HTTP_404_NOT_FOUND)

    try:
        abs_path, rel_path, original_name = store_uploaded_pdf_file(uploaded_file, request.user.id)
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)

    extraction = extract_pdf_text(abs_path)
    if not extraction['success']:
        if os.path.exists(abs_path):
            try:
                os.remove(abs_path)
            except OSError:
                pass
        return Response({'error': extraction['error']}, status=status.HTTP_400_BAD_REQUEST)

    questions = parse_questions(extraction['text'])
    if not questions:
        if os.path.exists(abs_path):
            try:
                os.remove(abs_path)
            except OSError:
                pass
        return Response(
            {'error': 'No questions were detected in this Question Bank PDF.'},
            status=status.HTTP_400_BAD_REQUEST,
        )

    doc = UploadedDocument.objects.create(
        user=request.user,
        doc_kind='QUESTION_BANK',
        filename=original_name,
        file_path=rel_path,
        extracted_text=extraction['text'],
    )

    return Response(
        {
            'message': f'Extracted {len(questions)} question(s) from {original_name}.',
            'document': UploadedDocumentListSerializer(doc).data,
            'total_extracted': len(questions),
            'questions': questions,
        },
        status=status.HTTP_201_CREATED,
    )


@api_view(['POST'])
def create_question_bank(request):
    topic_id = request.data.get('topic_id')
    bank_name = (request.data.get('bank_name') or '').strip()
    document_id = request.data.get('document_id')
    source_kind = request.data.get('source_kind', 'EXTRACTED_QB')

    if not topic_id or not bank_name:
        return Response(
            {'error': 'Topic ID and bank name are required.'},
            status=status.HTTP_400_BAD_REQUEST,
        )

    topic = RevisionTopic.objects.for_user(request.user).filter(revision_topic_id=topic_id).first()
    if not topic:
        return Response({'error': 'Topic not found.'}, status=status.HTTP_404_NOT_FOUND)

    doc = None
    if document_id is not None:
        doc = UploadedDocument.objects.for_user(request.user).filter(document_id=document_id).first()
        if not doc:
            return Response({'error': 'Source document not found.'}, status=status.HTTP_404_NOT_FOUND)

    try:
        bank = QuestionBank.objects.create(
            user=request.user,
            topic=topic,
            source_document=doc,
            source_kind=source_kind,
            bank_name=bank_name,
        )
    except DjangoValidationError as exc:
        return Response({'error': exc.message_dict if hasattr(exc, 'message_dict') else exc.messages}, status=status.HTTP_400_BAD_REQUEST)

    return Response(
        {
            'message': 'Question bank created successfully.',
            'bank': QuestionBankSerializer(bank).data,
        },
        status=status.HTTP_201_CREATED,
    )


@api_view(['GET'])
def get_question_banks(request):
    topic_id = request.query_params.get('topic_id')
    banks = QuestionBank.objects.for_user(request.user).select_related('topic')

    if topic_id is not None and str(topic_id).strip() != '':
        try:
            banks = banks.filter(topic_id=int(topic_id))
        except (TypeError, ValueError):
            return Response({'error': 'Invalid topic_id.'}, status=status.HTTP_400_BAD_REQUEST)

    return Response(
        {
            'total_banks': banks.count(),
            'banks': QuestionBankSerializer(banks, many=True).data,
        },
        status=status.HTTP_200_OK,
    )


@api_view(['GET'])
def get_bank_questions(request):
    bank_id = request.query_params.get('bank_id')
    if not bank_id:
        return Response({'error': 'Bank ID is required.'}, status=status.HTTP_400_BAD_REQUEST)

    bank = QuestionBank.objects.for_user(request.user).filter(bank_id=bank_id).first()
    if not bank:
        return Response({'error': 'Question bank not found.'}, status=status.HTTP_404_NOT_FOUND)

    questions = Question.objects.for_user(request.user).filter(
        bank_id=bank.bank_id,
        is_active=True,
    ).order_by('question_id')

    return Response(
        {
            'bank_name': bank.bank_name,
            'total_questions': questions.count(),
            'questions': QuestionSerializer(questions, many=True).data,
        },
        status=status.HTTP_200_OK,
    )


@api_view(['DELETE'])
def delete_question_bank(request, bank_id):
    bank = QuestionBank.objects.for_user(request.user).filter(bank_id=bank_id).first()
    if not bank:
        return Response({'error': 'Question bank not found.'}, status=status.HTTP_404_NOT_FOUND)

    bank.delete()
    return Response(
        {'message': 'Question bank deleted. Saved questions remain preserved in the common repository.'},
        status=status.HTTP_200_OK,
    )


# ---------------- COMMON QUESTION SAVE / FETCH / UPDATE / DELETE ----------------

@api_view(['POST'])
@parser_classes([JSONParser])
def save_questions(request):
    """Bulk-save extracted or authored questions into a QuestionBank owned by request.user."""
    questions_data = request.data.get('questions', [])
    if not isinstance(questions_data, list) or not questions_data:
        return Response({'error': 'No questions provided.'}, status=status.HTTP_400_BAD_REQUEST)

    bank_id = request.data.get('bank_id')
    if not bank_id:
        return Response({'error': 'Question Bank ID is required.'}, status=status.HTTP_400_BAD_REQUEST)

    bank = QuestionBank.objects.for_user(request.user).select_related('topic').filter(bank_id=bank_id).first()
    if not bank:
        return Response({'error': 'Question Bank not found.'}, status=status.HTTP_404_NOT_FOUND)

    doc = bank.source_document
    document_id = request.data.get('document_id')
    if document_id is not None:
        doc = UploadedDocument.objects.for_user(request.user).filter(document_id=document_id).first()
        if not doc:
            return Response({'error': 'Document not found.'}, status=status.HTTP_404_NOT_FOUND)

    saved_questions = []
    try:
        with transaction.atomic():
            for raw in questions_data:
                if not isinstance(raw, dict):
                    raise DjangoValidationError('Each question entry must be an object.')

                q_topic_id = raw.get('topic_id')
                if q_topic_id is not None:
                    try:
                        q_topic_id = int(q_topic_id)
                    except (TypeError, ValueError):
                        raise DjangoValidationError({'topic_id': 'Invalid topic ID in question data.'})
                    if q_topic_id != bank.topic_id:
                        raise DjangoValidationError({'topic_id': 'Question topic does not match bank topic.'})

                raw_options = raw.get('options_json') if 'options_json' in raw else raw.get('options')
                raw_answer = raw.get('correct_answer') if 'correct_answer' in raw else raw.get('answer', '')

                marks_val = raw.get('marks', 1.0)
                try:
                    marks = float(marks_val)
                except (TypeError, ValueError):
                    marks = 1.0

                q = Question.objects.create(
                    user=request.user,
                    topic=bank.topic,
                    bank=bank,
                    document=doc,
                    subject_name=bank.topic.subject_name,
                    topic_name=bank.topic.topic_name,
                    question_text=raw.get('question_text', ''),
                    question_type=raw.get('question_type', 'MCQ'),
                    options_json=raw_options,
                    correct_answer=raw_answer,
                    explanation=raw.get('explanation', ''),
                    difficulty=raw.get('difficulty', 'Medium'),
                    marks=marks,
                    source_page=raw.get('source_page'),
                    source_type=raw.get('source_type', 'QB_EXTRACTED'),
                    is_active=raw.get('is_active', True),
                )
                saved_questions.append(q)
    except DjangoValidationError as exc:
        return Response(
            {'error': exc.message_dict if hasattr(exc, 'message_dict') else exc.messages},
            status=status.HTTP_400_BAD_REQUEST,
        )

    return Response(
        {
            'message': 'Questions saved successfully.',
            'total_questions': len(saved_questions),
            'questions': QuestionSerializer(saved_questions, many=True).data,
        },
        status=status.HTTP_201_CREATED,
    )


@api_view(['GET'])
def get_questions(request):
    """Fetch prioritized questions for revision across topic_id, topic_ids, subject_name, or unassigned."""
    topic_id = request.query_params.get('topic_id')
    topic_ids_param = request.query_params.get('topic_ids')
    subject_name = (request.query_params.get('subject_name') or '').strip()
    unassigned = str(request.query_params.get('unassigned', '')).strip().lower() in ('1', 'true', 'yes')
    include_all = str(request.query_params.get('all', '')).strip().lower() in ('1', 'true', 'yes')

    topic_id_list = []
    if topic_ids_param:
        try:
            topic_id_list = [int(t.strip()) for t in topic_ids_param.split(',') if t.strip()]
        except ValueError:
            return Response({'error': 'Invalid topic_ids parameter.'}, status=status.HTTP_400_BAD_REQUEST)
    elif topic_id:
        try:
            topic_id_list = [int(topic_id)]
        except ValueError:
            return Response({'error': 'Invalid topic_id parameter.'}, status=status.HTTP_400_BAD_REQUEST)

    qs = Question.objects.for_user(request.user).filter(is_active=True).select_related('topic')

    if topic_id_list:
        owned_count = RevisionTopic.objects.for_user(request.user).filter(
            revision_topic_id__in=topic_id_list,
        ).count()
        if owned_count != len(set(topic_id_list)):
            return Response({'error': 'One or more topics were not found.'}, status=status.HTTP_404_NOT_FOUND)
        qs = qs.filter(topic_id__in=topic_id_list)
    elif unassigned:
        qs = qs.filter(topic__isnull=True)
    elif subject_name:
        qs = qs.filter(subject_name__iexact=subject_name)
    elif not include_all:
        return Response({'error': 'Topic ID, topic_ids, subject_name, unassigned, or all is required.'}, status=status.HTTP_400_BAD_REQUEST)

    topic_name_map = dict(
        RevisionTopic.objects.for_user(request.user).values_list('revision_topic_id', 'topic_name')
    )

    unique_questions = []
    seen_questions = set()
    for question in qs:
        normalized_text = re.sub(r'\s+', ' ', question.question_text.lower().strip())
        normalized_text = re.sub(r'[^\w\s]', '', normalized_text)
        if normalized_text not in seen_questions:
            seen_questions.add(normalized_text)
            unique_questions.append(question)

    priority_order = {'HIGH': 1, 'MEDIUM': 2, 'NORMAL': 3, 'LOW': 4}
    prioritized_questions = []
    for question in unique_questions:
        performance = calculate_question_priority(request.user, question.question_id)
        prioritized_questions.append({
            'question': question,
            'priority': performance['priority'],
            'priority_reason': performance['reason'],
            'performance': performance,
        })

    if len(topic_id_list) > 1 or unassigned or include_all or subject_name:
        random.shuffle(prioritized_questions)

    prioritized_questions.sort(
        key=lambda item: (
            priority_order.get(item['priority'], 5),
            -item['performance']['priority_score'],
        )
    )

    questions_data = []
    for item in prioritized_questions:
        q_obj = item['question']
        question_data = QuestionSerializer(q_obj).data
        question_data['topic_name'] = topic_name_map.get(q_obj.topic_id) or q_obj.topic_name or 'Unassigned Topic'
        question_data['priority'] = item['priority']
        question_data['priority_reason'] = item['priority_reason']
        question_data['priority_score'] = item['performance']['priority_score']
        question_data['performance'] = item['performance']
        questions_data.append(question_data)

    return Response(
        {'total_questions': len(questions_data), 'questions': questions_data},
        status=status.HTTP_200_OK,
    )


@api_view(['PUT', 'PATCH'])
def update_question(request, question_id):
    question = Question.objects.for_user(request.user).filter(question_id=question_id).first()
    if not question:
        return Response({'error': 'Question not found.'}, status=status.HTTP_404_NOT_FOUND)

    data = request.data
    try:
        with transaction.atomic():
            if 'topic_id' in data:
                if data['topic_id'] is None:
                    question.topic = None
                else:
                    question.topic = resolve_or_create_topic(request.user, topic_id=data['topic_id'])
            elif 'subject_name' in data or 'topic_name' in data or 'subject' in data or 'topic' in data:
                question.topic = resolve_or_create_topic(
                    request.user,
                    subject_name=data.get('subject') or data.get('subject_name') or question.subject_name or 'General',
                    topic_name=data.get('topic') or data.get('topic_name') or question.topic_name or 'General',
                )

            if 'question_text' in data:
                question.question_text = data['question_text']
            if 'question_type' in data:
                question.question_type = data['question_type']
            if 'options_json' in data:
                question.options_json = data['options_json']
            elif 'options' in data:
                question.options_json = data['options']
            if 'correct_answer' in data:
                question.correct_answer = data['correct_answer']
            elif 'answer' in data:
                question.correct_answer = data['answer']
            if 'explanation' in data:
                question.explanation = data['explanation']
            if 'difficulty' in data:
                question.difficulty = data['difficulty']
            if 'marks' in data:
                question.marks = float(data['marks'])
            if 'is_active' in data:
                question.is_active = bool(data['is_active'])

            question.save()
    except DjangoValidationError as exc:
        return Response(
            {'error': exc.message_dict if hasattr(exc, 'message_dict') else exc.messages},
            status=status.HTTP_400_BAD_REQUEST,
        )

    return Response(
        {
            'message': 'Question updated successfully.',
            'question': QuestionSerializer(question).data,
        },
        status=status.HTTP_200_OK,
    )


@api_view(['DELETE'])
def delete_question(request, question_id):
    question = Question.objects.for_user(request.user).filter(question_id=question_id).first()
    if not question:
        return Response({'error': 'Question not found.'}, status=status.HTTP_404_NOT_FOUND)

    question.delete()
    return Response({'message': 'Question deleted successfully.'}, status=status.HTTP_200_OK)


# ---------------- REVISION SESSION LIFECYCLE & ANSWERS ----------------

@api_view(['POST'])
def start_revision_session(request):
    data = request.data
    session_mode = data.get('session_mode')
    if session_mode not in ('SCHEDULED', 'TOPIC_PRACTICE', 'MIXED'):
        return Response({'error': 'Invalid session_mode.'}, status=status.HTTP_400_BAD_REQUEST)

    topic_obj = None
    clean_ids = None
    subject_name = (data.get('subject_name') or '').strip() or None

    if session_mode == 'MIXED':
        topic_ids = data.get('topic_ids')
        if topic_ids is not None:
            if not isinstance(topic_ids, list) or not topic_ids:
                return Response(
                    {'error': 'At least one topic ID is required for mixed revision.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            try:
                clean_ids = [int(tid) for tid in topic_ids]
            except (TypeError, ValueError):
                return Response({'error': 'Invalid topic_ids format.'}, status=status.HTTP_400_BAD_REQUEST)

            topics = RevisionTopic.objects.for_user(request.user).filter(revision_topic_id__in=clean_ids)
            if topics.count() != len(set(clean_ids)):
                return Response(
                    {'error': 'One or more selected topics were not found.'},
                    status=status.HTTP_404_NOT_FOUND,
                )
            subject_names = set(topics.values_list('subject_name', flat=True))
            if len(subject_names) > 1:
                return Response(
                    {'error': 'Mixed revision topics must belong to the same subject.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            if not subject_name and subject_names:
                subject_name = next(iter(subject_names))
    else:
        topic_id = data.get('topic_id')
        if topic_id is not None:
            topic_obj = RevisionTopic.objects.for_user(request.user).filter(revision_topic_id=topic_id).first()
            if not topic_obj:
                return Response({'error': 'Topic not found.'}, status=status.HTTP_404_NOT_FOUND)
            if not subject_name:
                subject_name = topic_obj.subject_name

    try:
        session = RevisionSession.objects.create(
            user=request.user,
            topic=topic_obj,
            topic_ids=clean_ids,
            subject_name=subject_name,
            session_mode=session_mode,
            status='IN_PROGRESS',
        )
    except DjangoValidationError as exc:
        return Response(
            {'error': exc.message_dict if hasattr(exc, 'message_dict') else exc.messages},
            status=status.HTTP_400_BAD_REQUEST,
        )

    return Response(
        {
            'message': 'Revision session started successfully.',
            'session': RevisionSessionSerializer(session).data,
        },
        status=status.HTTP_201_CREATED,
    )


@api_view(['POST'])
def save_answer_attempt(request):
    session_id = request.data.get('session') or request.data.get('session_id')
    question_id = request.data.get('question') or request.data.get('question_id')
    selected_answer = str(request.data.get('selected_answer') or '').strip()
    time_taken = request.data.get('time_taken')

    if not session_id or not question_id or not selected_answer or time_taken is None:
        return Response({'error': 'Required answer details are missing.'}, status=status.HTTP_400_BAD_REQUEST)

    session = RevisionSession.objects.for_user(request.user).filter(session_id=session_id).first()
    if not session:
        return Response({'error': 'Revision session not found.'}, status=status.HTTP_404_NOT_FOUND)
    if session.status != 'IN_PROGRESS':
        return Response({'error': 'Cannot submit answers to a completed or abandoned session.'}, status=status.HTTP_400_BAD_REQUEST)

    question = Question.objects.for_user(request.user).filter(
        question_id=question_id,
        is_active=True,
    ).first()
    if not question:
        return Response({'error': 'Question not found.'}, status=status.HTTP_404_NOT_FOUND)

    try:
        time_val = max(0.0, float(time_taken))
    except (TypeError, ValueError):
        return Response({'error': 'Invalid time_taken value.'}, status=status.HTTP_400_BAD_REQUEST)

    is_correct = question.check_answer(selected_answer)

    attempt = AnswerAttempt.objects.create(
        user=request.user,
        session=session,
        question=question,
        selected_answer=selected_answer,
        is_correct=is_correct,
        time_taken=time_val,
    )

    return Response(
        {
            'message': 'Answer saved successfully.',
            'is_correct': attempt.is_correct,
            'correct_answer': question.correct_answer,
            'attempt': AnswerAttemptSerializer(attempt).data,
        },
        status=status.HTTP_201_CREATED,
    )


@api_view(['POST'])
def complete_revision_session(request):
    session_id = request.data.get('session_id')
    if not session_id:
        return Response({'error': 'Session ID is required.'}, status=status.HTTP_400_BAD_REQUEST)

    session = RevisionSession.objects.for_user(request.user).filter(session_id=session_id).first()
    if not session:
        return Response({'error': 'Revision session not found.'}, status=status.HTTP_404_NOT_FOUND)

    session.status = 'COMPLETED'
    session.ended_at = timezone.now()
    session.save()

    duration = session.ended_at - session.started_at
    total_seconds = max(0, int(duration.total_seconds()))
    minutes = total_seconds // 60
    seconds = total_seconds % 60

    def _compute_interval(acc):
        if acc < 40:
            return 1
        if acc < 60:
            return 3
        if acc <= 80:
            return 5
        return 7

    attempts = AnswerAttempt.objects.for_user(request.user).filter(
        session=session,
    ).select_related('question')
    total_questions = attempts.count()
    scheduling_data = None

    if total_questions > 0 and session.topic_id:
        correct_answers = attempts.filter(is_correct=True).count()
        accuracy = (correct_answers / total_questions) * 100
        interval = _compute_interval(accuracy)
        last_revised = timezone.now()
        next_revision = last_revised + timedelta(days=interval)

        topic = RevisionTopic.objects.for_user(request.user).filter(
            revision_topic_id=session.topic_id,
        ).first()
        if topic:
            topic.last_revised_at = last_revised
            topic.next_revision_at = next_revision
            topic.revision_interval_days = interval
            topic.save()
            scheduling_data = {
                'accuracy': round(accuracy, 2),
                'revision_interval_days': interval,
                'next_revision_at': next_revision,
            }

    elif total_questions > 0 and session.topic_ids:
        topic_buckets = {}
        for att in attempts:
            t_id = att.question.topic_id
            if not t_id:
                continue
            bucket = topic_buckets.setdefault(t_id, {'total': 0, 'correct': 0})
            bucket['total'] += 1
            if att.is_correct:
                bucket['correct'] += 1

        last_revised = timezone.now()
        updated_topics = []
        for t_id, stats_bucket in topic_buckets.items():
            t_acc = (stats_bucket['correct'] / stats_bucket['total']) * 100
            interval = _compute_interval(t_acc)
            next_revision = last_revised + timedelta(days=interval)
            topic = RevisionTopic.objects.for_user(request.user).filter(revision_topic_id=t_id).first()
            if topic:
                topic.last_revised_at = last_revised
                topic.next_revision_at = next_revision
                topic.revision_interval_days = interval
                topic.save()
                updated_topics.append({
                    'topic_id': t_id,
                    'topic_name': topic.topic_name,
                    'accuracy': round(t_acc, 2),
                    'revision_interval_days': interval,
                    'next_revision_at': next_revision,
                })

        if updated_topics:
            overall_acc = (attempts.filter(is_correct=True).count() / total_questions) * 100
            scheduling_data = {
                'accuracy': round(overall_acc, 2),
                'topics_updated': updated_topics,
            }

    return Response(
        {
            'message': 'Revision session completed successfully.',
            'session_id': session.session_id,
            'status': session.status,
            'ended_at': session.ended_at,
            'total_seconds': total_seconds,
            'duration': f'{minutes} min {seconds} sec',
            'scheduling': scheduling_data,
        },
        status=status.HTTP_200_OK,
    )


# ---------------- SCHEDULE, PERFORMANCE, HISTORY & ANALYTICS ----------------

@api_view(['GET'])
def get_revision_schedule(request):
    today = timezone.localdate()
    all_topics = RevisionTopic.objects.for_user(request.user)
    topic_ids = list(all_topics.values_list('revision_topic_id', flat=True))

    question_counts = dict(
        Question.objects.for_user(request.user).filter(
            topic_id__in=topic_ids,
            is_active=True,
        ).values('topic_id').annotate(count=Count('question_id')).values_list('topic_id', 'count')
    )

    scheduled_topics = all_topics.filter(next_revision_at__isnull=False).order_by('next_revision_at')
    unscheduled_topics = all_topics.filter(next_revision_at__isnull=True).order_by('subject_name', 'topic_name')

    due_topics = []
    upcoming_topics = []
    unscheduled_list = []

    for topic in scheduled_topics:
        next_dt = topic.next_revision_at
        next_local_date = (
            timezone.localtime(next_dt).date() if timezone.is_aware(next_dt) else next_dt.date()
        )
        day_diff = (next_local_date - today).days

        if day_diff < 0:
            topic_status = 'OVERDUE'
        elif day_diff == 0:
            topic_status = 'DUE TODAY'
        else:
            topic_status = 'UPCOMING'

        topic_data = {
            'topic_id': topic.revision_topic_id,
            'subject_name': topic.subject_name,
            'topic_name': topic.topic_name,
            'last_revised_at': topic.last_revised_at,
            'next_revision_at': topic.next_revision_at,
            'revision_interval_days': topic.revision_interval_days,
            'status': topic_status,
            'days_overdue': abs(day_diff) if day_diff < 0 else 0,
            'days_until_due': day_diff if day_diff > 0 else 0,
            'available_questions': question_counts.get(topic.revision_topic_id, 0),
        }

        if day_diff <= 0:
            due_topics.append(topic_data)
        else:
            upcoming_topics.append(topic_data)

    for topic in unscheduled_topics:
        unscheduled_list.append({
            'topic_id': topic.revision_topic_id,
            'subject_name': topic.subject_name,
            'topic_name': topic.topic_name,
            'last_revised_at': topic.last_revised_at,
            'next_revision_at': None,
            'revision_interval_days': 0,
            'status': 'NOT SCHEDULED',
            'days_overdue': 0,
            'days_until_due': 0,
            'available_questions': question_counts.get(topic.revision_topic_id, 0),
        })

    return Response(
        {
            'due_count': len(due_topics),
            'upcoming_count': len(upcoming_topics),
            'unscheduled_count': len(unscheduled_list),
            'due_topics': due_topics,
            'upcoming_topics': upcoming_topics,
            'unscheduled_topics': unscheduled_list,
        },
        status=status.HTTP_200_OK,
    )


@api_view(['GET'])
def question_performance(request):
    question_id = request.query_params.get('question_id')
    if not question_id:
        return Response({'error': 'Question ID is required.'}, status=status.HTTP_400_BAD_REQUEST)

    question = Question.objects.for_user(request.user).filter(question_id=question_id).first()
    if not question:
        return Response({'error': 'Question not found.'}, status=status.HTTP_404_NOT_FOUND)

    perf = AnswerAttempt.objects.for_user(request.user).filter(
        question_id=question.question_id,
    ).aggregate(
        total_attempts=Count('attempt_id'),
        correct_attempts=Count('attempt_id', filter=Q(is_correct=True)),
        incorrect_attempts=Count('attempt_id', filter=Q(is_correct=False)),
        average_time=Avg('time_taken'),
    )

    total = perf['total_attempts'] or 0
    accuracy = round((perf['correct_attempts'] / total) * 100, 2) if total > 0 else 0

    return Response(
        {
            'question_id': question.question_id,
            'total_attempts': total,
            'correct_attempts': perf['correct_attempts'] or 0,
            'incorrect_attempts': perf['incorrect_attempts'] or 0,
            'accuracy': accuracy,
            'average_time': round(perf['average_time'] or 0, 2),
        },
        status=status.HTTP_200_OK,
    )


@api_view(['GET'])
def topic_performance(request):
    topic_id = request.query_params.get('topic_id')
    if not topic_id:
        return Response({'error': 'Topic ID is required.'}, status=status.HTTP_400_BAD_REQUEST)

    topic = RevisionTopic.objects.for_user(request.user).filter(revision_topic_id=topic_id).first()
    if not topic:
        return Response({'error': 'Topic not found.'}, status=status.HTTP_404_NOT_FOUND)

    perf = AnswerAttempt.objects.for_user(request.user).filter(
        question__topic_id=topic.revision_topic_id,
    ).aggregate(
        total_attempts=Count('attempt_id'),
        correct_attempts=Count('attempt_id', filter=Q(is_correct=True)),
        incorrect_attempts=Count('attempt_id', filter=Q(is_correct=False)),
        average_time=Avg('time_taken'),
    )

    total = perf['total_attempts'] or 0
    accuracy = round((perf['correct_attempts'] / total) * 100, 2) if total > 0 else 0

    if total == 0:
        performance_level = 'NOT_ATTEMPTED'
        priority = 'NOT_AVAILABLE'
    elif accuracy < 50:
        performance_level = 'WEAK'
        priority = 'HIGH'
    elif accuracy < 75:
        performance_level = 'AVERAGE'
        priority = 'MEDIUM'
    else:
        performance_level = 'STRONG'
        priority = 'LOW'

    return Response(
        {
            'topic_id': topic.revision_topic_id,
            'total_attempts': total,
            'correct_attempts': perf['correct_attempts'] or 0,
            'incorrect_attempts': perf['incorrect_attempts'] or 0,
            'accuracy': accuracy,
            'performance_level': performance_level,
            'revision_priority': priority,
            'average_time': round(perf['average_time'] or 0, 2),
        },
        status=status.HTTP_200_OK,
    )


@api_view(['GET'])
def revision_history(request):
    sessions = RevisionSession.objects.for_user(request.user).select_related('topic').order_by('-started_at')
    topic_map = dict(
        RevisionTopic.objects.for_user(request.user).values_list('revision_topic_id', 'topic_name')
    )
    history = []

    for session in sessions:
        attempts = session.answer_attempts.select_related('question').all()
        total_questions = attempts.count()
        correct_answers = attempts.filter(is_correct=True).count()
        incorrect_answers = total_questions - correct_answers
        accuracy = round((correct_answers / total_questions) * 100, 1) if total_questions > 0 else 0

        if session.topic:
            topic_name = session.topic.topic_name
        elif session.topic_ids:
            mixed_topics = [topic_map[tid] for tid in session.topic_ids if tid in topic_map]
            subj = session.subject_name or 'Mixed'
            if mixed_topics:
                preview = ', '.join(mixed_topics[:3])
                if len(mixed_topics) > 3:
                    preview += f' +{len(mixed_topics) - 3} more'
                topic_name = f'{subj}: {preview}'
            else:
                topic_name = f'{subj} (Mixed)'
        else:
            first_attempt = attempts.first()
            if first_attempt and first_attempt.question.topic_name:
                topic_name = first_attempt.question.topic_name
            elif session.subject_name:
                topic_name = session.subject_name
            else:
                topic_name = 'Archived Topic'

        total_seconds = 0
        if session.ended_at and session.started_at:
            total_seconds = max(0, int((session.ended_at - session.started_at).total_seconds()))

        history.append({
            'session_id': session.session_id,
            'date': session.started_at,
            'revision_mode': session.session_mode,
            'topic_name': topic_name,
            'subject_name': session.subject_name,
            'status': session.status,
            'total_questions': total_questions,
            'correct_answers': correct_answers,
            'incorrect_answers': incorrect_answers,
            'accuracy': accuracy,
            'total_seconds': total_seconds,
        })

    return Response(
        {'total_sessions': len(history), 'history': history},
        status=status.HTTP_200_OK,
    )


@api_view(['GET'])
def revision_session_details(request):
    session_id = request.query_params.get('session_id')
    if not session_id:
        return Response({'error': 'Session ID is required.'}, status=status.HTTP_400_BAD_REQUEST)

    session = RevisionSession.objects.for_user(request.user).filter(session_id=session_id).first()
    if not session:
        return Response({'error': 'Session not found.'}, status=status.HTTP_404_NOT_FOUND)

    attempts = session.answer_attempts.select_related('question').all().order_by('attempted_at')
    questions = []
    for attempt in attempts:
        q = attempt.question
        questions.append({
            'question_id': q.question_id,
            'question_text': q.question_text,
            'question_type': q.question_type,
            'selected_answer': attempt.selected_answer,
            'correct_answer': q.correct_answer,
            'is_correct': attempt.is_correct,
            'time_taken': attempt.time_taken,
            'explanation': q.explanation,
        })

    return Response(
        {
            'session_id': session.session_id,
            'questions': questions,
            'total_questions': len(questions),
        },
        status=status.HTTP_200_OK,
    )


@api_view(['GET'])
def analytics_dashboard(request):
    user = request.user
    topics = list(RevisionTopic.objects.for_user(user).order_by('subject_name', 'topic_name'))
    topic_map = {t.revision_topic_id: t for t in topics}
    topic_ids = list(topic_map.keys())

    # Count ALL active user questions (including unassigned/deleted-topic questions)
    total_questions_available = Question.objects.for_user(user).filter(is_active=True).count()
    question_counts_by_topic = dict(
        Question.objects.for_user(user).filter(
            topic_id__in=topic_ids,
            is_active=True,
        ).values('topic_id').annotate(count=Count('question_id')).values_list('topic_id', 'count')
    )

    attempts_qs = AnswerAttempt.objects.for_user(user).select_related('question', 'session')
    agg = attempts_qs.aggregate(
        total_attempts=Count('attempt_id'),
        correct_answers=Count('attempt_id', filter=Q(is_correct=True)),
        incorrect_answers=Count('attempt_id', filter=Q(is_correct=False)),
        average_time=Avg('time_taken'),
    )

    total_attempts = agg['total_attempts'] or 0
    correct_answers = agg['correct_answers'] or 0
    incorrect_answers = agg['incorrect_answers'] or 0
    overall_accuracy = round((correct_answers / total_attempts) * 100, 1) if total_attempts > 0 else 0.0
    average_time = round(agg['average_time'] or 0.0, 1)
    unique_questions_attempted = attempts_qs.values('question_id').distinct().count()

    sessions = RevisionSession.objects.for_user(user).order_by('started_at')
    total_sessions = sessions.count()
    completed_sessions = sessions.filter(status='COMPLETED').count()

    total_study_seconds = 0
    for s in sessions:
        if s.ended_at and s.started_at:
            total_study_seconds += max(0, int((s.ended_at - s.started_at).total_seconds()))

    today = timezone.localdate()
    due_topics_count = 0
    for t in topics:
        if t.next_revision_at:
            next_local = (
                timezone.localtime(t.next_revision_at).date()
                if timezone.is_aware(t.next_revision_at)
                else t.next_revision_at.date()
            )
            if next_local <= today:
                due_topics_count += 1

    topic_performance_list = []
    subject_buckets = {}

    for t in topics:
        score_data = calculate_smart_revision_score(user, t.revision_topic_id)
        t_attempts = score_data['total_attempts']
        t_correct = score_data['correct_attempts']
        t_incorrect = score_data['incorrect_attempts']
        t_accuracy = round(score_data['overall_accuracy'], 1)
        t_avg_time = attempts_qs.filter(question__topic_id=t.revision_topic_id).aggregate(
            avg=Avg('time_taken')
        )['avg'] or 0.0

        topic_performance_list.append({
            'topic_id': t.revision_topic_id,
            'subject_name': t.subject_name,
            'topic_name': t.topic_name,
            'available_questions': question_counts_by_topic.get(t.revision_topic_id, 0),
            'total_attempts': t_attempts,
            'correct_answers': t_correct,
            'incorrect_answers': t_incorrect,
            'accuracy': t_accuracy,
            'average_time': round(t_avg_time, 1),
            'performance_level': score_data['performance_level'],
            'revision_priority': score_data['revision_priority'],
            'priority_score': score_data['priority_score'],
        })

        bucket = subject_buckets.setdefault(t.subject_name, {
            'subject_name': t.subject_name,
            'topic_count': 0,
            'total_attempts': 0,
            'correct_answers': 0,
            'incorrect_answers': 0,
            'weighted_time': 0.0,
        })
        bucket['topic_count'] += 1
        bucket['total_attempts'] += t_attempts
        bucket['correct_answers'] += t_correct
        bucket['incorrect_answers'] += t_incorrect
        bucket['weighted_time'] += t_avg_time * t_attempts

    subject_performance_list = []
    for bucket in subject_buckets.values():
        s_attempts = bucket['total_attempts']
        s_acc = round((bucket['correct_answers'] / s_attempts) * 100, 1) if s_attempts > 0 else 0.0
        s_avg_time = round(bucket['weighted_time'] / s_attempts, 1) if s_attempts > 0 else 0.0
        subject_performance_list.append({
            'subject_name': bucket['subject_name'],
            'topic_count': bucket['topic_count'],
            'total_attempts': s_attempts,
            'correct_answers': bucket['correct_answers'],
            'incorrect_answers': bucket['incorrect_answers'],
            'accuracy': s_acc,
            'average_time': s_avg_time,
        })

    performance_trends = []
    for s in sessions:
        s_attempts = s.answer_attempts.all()
        s_total = s_attempts.count()
        if s_total == 0:
            continue
        s_correct = s_attempts.filter(is_correct=True).count()
        s_incorrect = s_total - s_correct
        s_acc = round((s_correct / s_total) * 100, 1)

        topic_obj = topic_map.get(s.topic_id) if s.topic_id else None
        if topic_obj:
            trend_topic_name = topic_obj.topic_name
            trend_subject_name = topic_obj.subject_name
        elif s.topic_ids:
            mixed_names = [topic_map[tid].topic_name for tid in s.topic_ids if tid in topic_map]
            trend_subject_name = s.subject_name or 'Mixed'
            trend_topic_name = ', '.join(mixed_names) if mixed_names else f'{trend_subject_name} (Mixed)'
        else:
            trend_topic_name = 'Archived Topic'
            trend_subject_name = s.subject_name or 'Unknown'

        s_seconds = (
            max(0, int((s.ended_at - s.started_at).total_seconds()))
            if s.ended_at and s.started_at
            else 0
        )
        local_dt = timezone.localtime(s.started_at) if timezone.is_aware(s.started_at) else s.started_at
        performance_trends.append({
            'session_id': s.session_id,
            'date': local_dt.strftime('%Y-%m-%d %H:%M'),
            'short_date': local_dt.strftime('%b %d'),
            'topic_name': trend_topic_name,
            'subject_name': trend_subject_name,
            'revision_mode': s.session_mode,
            'total_questions': s_total,
            'correct_answers': s_correct,
            'incorrect_answers': s_incorrect,
            'accuracy': s_acc,
            'total_seconds': s_seconds,
        })

    total_subjects = Subject.objects.for_user(user).count() or len(subject_buckets)

    return Response(
        {
            'summary': {
                'total_subjects': total_subjects,
                'total_topics': len(topics),
                'total_questions_available': total_questions_available,
                'total_questions_attempted': total_attempts,
                'unique_questions_attempted': unique_questions_attempted,
                'correct_answers': correct_answers,
                'incorrect_answers': incorrect_answers,
                'overall_accuracy': overall_accuracy,
                'total_sessions': total_sessions,
                'completed_sessions': completed_sessions,
                'average_time': average_time,
                'total_study_seconds': total_study_seconds,
                'due_topics_count': due_topics_count,
            },
            'subject_performance': subject_performance_list,
            'topic_performance': topic_performance_list,
            'performance_trends': performance_trends,
        },
        status=status.HTTP_200_OK,
    )


@api_view(['GET'])
def revision_notifications(request):
    today = timezone.localdate()
    topics = RevisionTopic.objects.for_user(request.user).order_by('next_revision_at', 'topic_name')
    topic_ids = list(topics.values_list('revision_topic_id', flat=True))
    question_counts = dict(
        Question.objects.for_user(request.user).filter(
            topic_id__in=topic_ids,
            is_active=True,
        ).values('topic_id').annotate(count=Count('question_id')).values_list('topic_id', 'count')
    )

    overdue_list = []
    due_today_list = []
    upcoming_list = []
    unscheduled_count = 0

    for topic in topics:
        available_q = question_counts.get(topic.revision_topic_id, 0)
        if not topic.next_revision_at:
            unscheduled_count += 1
            continue

        next_dt = topic.next_revision_at
        next_local_date = (
            timezone.localtime(next_dt).date() if timezone.is_aware(next_dt) else next_dt.date()
        )
        day_diff = (next_local_date - today).days

        if day_diff < 0:
            days_overdue = abs(day_diff)
            day_word = 'day' if days_overdue == 1 else 'days'
            overdue_list.append({
                'type': 'OVERDUE',
                'severity': 'HIGH',
                'topic_id': topic.revision_topic_id,
                'subject_name': topic.subject_name,
                'topic_name': topic.topic_name,
                'next_revision_at': topic.next_revision_at,
                'days_overdue': days_overdue,
                'days_until_due': 0,
                'available_questions': available_q,
                'title': f'Overdue: {topic.topic_name}',
                'message': (
                    f'{topic.subject_name} • {topic.topic_name} is {days_overdue} {day_word} overdue. '
                    'Revise now to prevent forgetting.'
                ),
            })
        elif day_diff == 0:
            due_today_list.append({
                'type': 'DUE_TODAY',
                'severity': 'MEDIUM',
                'topic_id': topic.revision_topic_id,
                'subject_name': topic.subject_name,
                'topic_name': topic.topic_name,
                'next_revision_at': topic.next_revision_at,
                'days_overdue': 0,
                'days_until_due': 0,
                'available_questions': available_q,
                'title': f'Due Today: {topic.topic_name}',
                'message': f'{topic.subject_name} • {topic.topic_name} is scheduled for revision today.',
            })
        elif day_diff <= 7:
            day_word = 'day' if day_diff == 1 else 'days'
            upcoming_list.append({
                'type': 'UPCOMING',
                'severity': 'INFO',
                'topic_id': topic.revision_topic_id,
                'subject_name': topic.subject_name,
                'topic_name': topic.topic_name,
                'next_revision_at': topic.next_revision_at,
                'days_overdue': 0,
                'days_until_due': day_diff,
                'available_questions': available_q,
                'title': f'Upcoming: {topic.topic_name}',
                'message': (
                    f'{topic.subject_name} • {topic.topic_name} is scheduled in {day_diff} {day_word} '
                    f"({next_local_date.strftime('%Y-%m-%d')})."
                ),
            })

    overdue_list.sort(key=lambda item: item['days_overdue'], reverse=True)
    upcoming_list.sort(key=lambda item: item['days_until_due'])

    notifications = overdue_list + due_today_list + upcoming_list
    urgent_count = len(overdue_list) + len(due_today_list)

    return Response(
        {
            'counts': {
                'total_alerts': len(notifications),
                'urgent_count': urgent_count,
                'overdue_count': len(overdue_list),
                'due_today_count': len(due_today_list),
                'upcoming_count': len(upcoming_list),
                'unscheduled_count': unscheduled_count,
            },
            'overdue': overdue_list,
            'due_today': due_today_list,
            'upcoming': upcoming_list,
            'notifications': notifications,
        },
        status=status.HTTP_200_OK,
    )
