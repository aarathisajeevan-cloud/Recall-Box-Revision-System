import os
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.db.models import Q
from rest_framework import status
from rest_framework.decorators import api_view, parser_classes
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response

from revision_api.models import (
    Question,
    QuestionBank,
    QuestionGenerationSession,
    UploadedDocument,
)
from revision_api.normalization import normalize_difficulty, normalize_question_type
from revision_api.serializers import (
    QuestionGenerationSessionSerializer,
    QuestionSerializer,
    UploadedDocumentDetailSerializer,
    UploadedDocumentListSerializer,
    resolve_or_create_topic,
)

from .services.document_storage import store_uploaded_pdf_file
from .services.pdf_extractor import extract_text_from_pdf
from .services.question_generation_service import generate_questions_from_text


def _compute_question_stats(user):
    qs = Question.objects.for_user(user).filter(is_active=True)
    return {
        'total': qs.count(),
        'mcq': qs.filter(question_type='MCQ').count(),
        'true_false': qs.filter(question_type='TRUE_FALSE').count(),
        'short_answer': qs.filter(question_type='SHORT_ANSWER').count(),
        'notes_generated': qs.filter(source_type='NOTES_GENERATED').count(),
        'qb_extracted': qs.filter(source_type='QB_EXTRACTED').count(),
        'manual': qs.filter(source_type='MANUAL').count(),
        'unassigned_topic': qs.filter(topic__isnull=True).count(),
    }


def _create_question_from_payload(user, item, default_source_type='MANUAL', default_doc=None, default_gen=None):
    topic_id = item.get('topic_id')
    subject_name = item.get('subject') or item.get('subject_name')
    topic_name = item.get('topic') or item.get('topic_name')
    bank_id = item.get('bank_id') or item.get('bank')

    bank = None
    if bank_id is not None:
        bank = QuestionBank.objects.for_user(user).filter(bank_id=bank_id).first()
        if not bank:
            raise DjangoValidationError({'bank_id': 'Question bank not found for this account.'})
        topic = bank.topic
    else:
        topic = resolve_or_create_topic(user, subject_name=subject_name, topic_name=topic_name, topic_id=topic_id)

    doc = default_doc
    if item.get('document_id') is not None:
        doc = UploadedDocument.objects.for_user(user).filter(document_id=item.get('document_id')).first()
        if not doc:
            raise DjangoValidationError({'document_id': 'Document not found for this account.'})

    gen = default_gen
    if item.get('generation_id') is not None:
        gen = QuestionGenerationSession.objects.for_user(user).filter(
            generation_id=item.get('generation_id')
        ).first()
        if not gen:
            raise DjangoValidationError({'generation_id': 'Generation session not found for this account.'})

    raw_options = item.get('options_json') if 'options_json' in item else item.get('options')
    raw_answer = item.get('correct_answer') if 'correct_answer' in item else item.get('answer', '')

    marks_val = item.get('marks', 1.0)
    try:
        marks = float(marks_val)
    except (TypeError, ValueError):
        marks = 1.0

    source_page = item.get('source_page')
    if source_page is not None:
        try:
            source_page = max(1, int(source_page))
        except (TypeError, ValueError):
            source_page = None

    return Question.objects.create(
        user=user,
        topic=topic,
        bank=bank,
        document=doc,
        generation_session=gen,
        subject_name=topic.subject_name,
        topic_name=topic.topic_name,
        question_text=item.get('question_text', ''),
        question_type=item.get('question_type', 'MCQ'),
        options_json=raw_options,
        correct_answer=raw_answer,
        explanation=item.get('explanation', ''),
        difficulty=item.get('difficulty', 'Medium'),
        marks=marks,
        source_page=source_page,
        source_type=item.get('source_type') or default_source_type,
        is_active=item.get('is_active', True),
    )


@api_view(['POST'])
@parser_classes([MultiPartParser, FormParser])
def upload_notes_pdf(request):
    """Case A: Upload a Notes PDF, extract text with PyMuPDF (+ optional OCR), and record UploadedDocument."""
    uploaded_file = request.FILES.get('file')
    if not uploaded_file:
        return Response({'error': 'A PDF file is required.'}, status=status.HTTP_400_BAD_REQUEST)

    use_ocr = str(request.data.get('use_ocr', 'false')).strip().lower() in ('1', 'true', 'yes')

    try:
        abs_path, rel_path, original_name = store_uploaded_pdf_file(uploaded_file, request.user.id)
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)

    extraction = extract_text_from_pdf(abs_path, use_ocr=use_ocr)
    if not extraction['success']:
        if os.path.exists(abs_path):
            try:
                os.remove(abs_path)
            except OSError:
                pass
        return Response(
            {
                'error': extraction['error'],
                'is_scanned': extraction.get('is_scanned', False),
                'page_count': extraction.get('page_count', 0),
                'filename': original_name,
            },
            status=status.HTTP_400_BAD_REQUEST,
        )

    doc = UploadedDocument.objects.create(
        user=request.user,
        doc_kind='NOTES',
        filename=original_name,
        file_path=rel_path,
        extracted_text=extraction['text'],
        page_count=extraction.get('page_count', 1),
    )

    return Response(
        {
            'message': 'Notes PDF uploaded and extracted successfully.',
            'document': UploadedDocumentDetailSerializer(doc).data,
            'used_ocr': extraction.get('used_ocr', False),
        },
        status=status.HTTP_201_CREATED,
    )


@api_view(['GET'])
def list_documents(request):
    """List uploaded PDF documents owned by the authenticated user."""
    qs = UploadedDocument.objects.for_user(request.user)
    doc_kind = request.query_params.get('doc_kind')
    if doc_kind in ('NOTES', 'QUESTION_BANK'):
        qs = qs.filter(doc_kind=doc_kind)
    return Response(
        {
            'total_documents': qs.count(),
            'documents': UploadedDocumentListSerializer(qs, many=True).data,
        },
        status=status.HTTP_200_OK,
    )


@api_view(['GET', 'DELETE'])
def document_detail(request, document_id):
    """Retrieve or delete an owned UploadedDocument (saved questions remain intact)."""
    doc = UploadedDocument.objects.for_user(request.user).filter(document_id=document_id).first()
    if not doc:
        return Response({'error': 'Document not found.'}, status=status.HTTP_404_NOT_FOUND)

    if request.method == 'GET':
        return Response({'document': UploadedDocumentDetailSerializer(doc).data}, status=status.HTTP_200_OK)

    doc.delete()
    return Response({'message': 'Document deleted. Saved questions remain preserved.'}, status=status.HTTP_200_OK)


@api_view(['POST'])
def generate_questions(request):
    """Case A: Generate preview MCQ / True-False questions from an owned PDF or pasted study text."""
    document_id = request.data.get('document_id')
    source_text = request.data.get('source_text') or ''
    source_name = (request.data.get('source_name') or '').strip()

    doc = None
    if document_id is not None:
        doc = UploadedDocument.objects.for_user(request.user).filter(document_id=document_id).first()
        if not doc:
            return Response({'error': 'Document not found.'}, status=status.HTTP_404_NOT_FOUND)
        source_text = doc.extracted_text
        source_name = source_name or doc.filename

    subject_name = (request.data.get('subject') or request.data.get('subject_name') or 'General').strip() or 'General'
    topic_name = (request.data.get('topic') or request.data.get('topic_name') or 'General').strip() or 'General'
    count = request.data.get('count', 5)
    question_types = request.data.get('question_types') or ['MCQ', 'True/False']
    if isinstance(question_types, str):
        question_types = [t.strip() for t in question_types.split(',') if t.strip()]
    difficulty = request.data.get('difficulty', 'Medium')
    source_page = request.data.get('source_page')

    result = generate_questions_from_text(
        source_text,
        count=count,
        question_types=question_types,
        difficulty=difficulty,
        subject=subject_name,
        topic=topic_name,
        source_page=source_page,
    )

    if not result['success']:
        return Response(
            {
                'error': result['message'],
                'source': result['source'],
                'questions': [],
            },
            status=status.HTTP_400_BAD_REQUEST,
        )

    try:
        req_count = max(1, min(int(count), 100))
    except (TypeError, ValueError):
        req_count = 5

    session = QuestionGenerationSession.objects.create(
        user=request.user,
        document=doc,
        source_name=source_name or f'Topic: {topic_name}',
        subject_name=subject_name,
        topic_name=topic_name,
        question_type=', '.join(question_types),
        difficulty=str(difficulty),
        requested_count=req_count,
        generated_count=len(result['questions']),
        generated_json=result['questions'],
    )

    return Response(
        {
            'message': result['message'],
            'source': result['source'],
            'generation_id': session.generation_id,
            'questions': result['questions'],
        },
        status=status.HTTP_201_CREATED,
    )


@api_view(['GET'])
def list_generation_sessions(request):
    """List question generation sessions owned by the user."""
    sessions = QuestionGenerationSession.objects.for_user(request.user)[:100]
    return Response(
        {'generations': QuestionGenerationSessionSerializer(sessions, many=True).data},
        status=status.HTTP_200_OK,
    )


@api_view(['GET', 'PUT', 'PATCH'])
def generation_session_detail(request, generation_id):
    """Retrieve or update preview questions in an owned QuestionGenerationSession."""
    session = QuestionGenerationSession.objects.for_user(request.user).filter(
        generation_id=generation_id
    ).first()
    if not session:
        return Response({'error': 'Generation session not found.'}, status=status.HTTP_404_NOT_FOUND)

    if request.method == 'GET':
        return Response({'generation': QuestionGenerationSessionSerializer(session).data}, status=status.HTTP_200_OK)

    preview = request.data.get('generated_questions') or request.data.get('generated_json')
    if not isinstance(preview, list):
        return Response({'error': 'generated_questions must be a list.'}, status=status.HTTP_400_BAD_REQUEST)

    session.generated_json = preview
    session.generated_count = len(preview)
    session.save()
    return Response({'generation': QuestionGenerationSessionSerializer(session).data}, status=status.HTTP_200_OK)


@api_view(['POST'])
@parser_classes([JSONParser])
def save_generated_questions(request):
    """Save selected/edited generated questions into the common Question repository."""
    questions_payload = request.data.get('questions') or []
    if not isinstance(questions_payload, list) or not questions_payload:
        return Response({'error': 'At least one question is required to save.'}, status=status.HTTP_400_BAD_REQUEST)

    generation_id = request.data.get('generation_id')
    document_id = request.data.get('document_id')
    bank_id = request.data.get('bank_id')
    bank_name = (request.data.get('bank_name') or '').strip()

    gen_session = None
    if generation_id is not None:
        gen_session = QuestionGenerationSession.objects.for_user(request.user).filter(
            generation_id=generation_id
        ).first()
        if not gen_session:
            return Response({'error': 'Generation session not found.'}, status=status.HTTP_404_NOT_FOUND)

    doc = None
    if document_id is not None:
        doc = UploadedDocument.objects.for_user(request.user).filter(document_id=document_id).first()
        if not doc:
            return Response({'error': 'Document not found.'}, status=status.HTTP_404_NOT_FOUND)
    elif gen_session and gen_session.document_id:
        doc = gen_session.document

    explicit_bank = None
    if bank_id is not None:
        explicit_bank = QuestionBank.objects.for_user(request.user).filter(bank_id=bank_id).first()
        if not explicit_bank:
            return Response({'error': 'Question bank not found.'}, status=status.HTTP_404_NOT_FOUND)

    created_questions = []
    try:
        with transaction.atomic():
            auto_bank_cache = {}
            for raw_item in questions_payload:
                item = dict(raw_item)
                if explicit_bank is not None:
                    item['bank_id'] = explicit_bank.bank_id
                elif bank_name and 'bank_id' not in item:
                    topic = resolve_or_create_topic(
                        request.user,
                        subject_name=item.get('subject') or item.get('subject_name') or (gen_session.subject_name if gen_session else 'General'),
                        topic_name=item.get('topic') or item.get('topic_name') or (gen_session.topic_name if gen_session else 'General'),
                        topic_id=item.get('topic_id'),
                    )
                    if topic.revision_topic_id not in auto_bank_cache:
                        auto_bank_cache[topic.revision_topic_id] = QuestionBank.objects.create(
                            user=request.user,
                            topic=topic,
                            source_document=doc,
                            source_kind='GENERATED_NOTES',
                            bank_name=bank_name,
                        )
                    item['bank_id'] = auto_bank_cache[topic.revision_topic_id].bank_id

                if gen_session and not item.get('subject') and not item.get('subject_name'):
                    item['subject_name'] = gen_session.subject_name
                if gen_session and not item.get('topic') and not item.get('topic_name'):
                    item['topic_name'] = gen_session.topic_name

                q = _create_question_from_payload(
                    request.user,
                    item,
                    default_source_type='NOTES_GENERATED',
                    default_doc=doc,
                    default_gen=gen_session,
                )
                created_questions.append(q)
    except DjangoValidationError as exc:
        return Response({'error': exc.message_dict if hasattr(exc, 'message_dict') else exc.messages}, status=status.HTTP_400_BAD_REQUEST)
    except Exception as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)

    return Response(
        {
            'message': f'Saved {len(created_questions)} question(s) to the common repository.',
            'saved_count': len(created_questions),
            'questions': QuestionSerializer(created_questions, many=True).data,
        },
        status=status.HTTP_201_CREATED,
    )


@api_view(['GET', 'POST'])
def question_list_create(request):
    """List/filter all user questions (including unassigned/deleted-topic questions) or create a manual question."""
    if request.method == 'GET':
        qs = Question.objects.for_user(request.user).filter(is_active=True).select_related('topic', 'bank')

        search = (request.query_params.get('search') or '').strip()
        if search:
            qs = qs.filter(
                Q(question_text__icontains=search)
                | Q(correct_answer__icontains=search)
                | Q(subject_name__icontains=search)
                | Q(topic_name__icontains=search)
                | Q(explanation__icontains=search)
            )

        subject = (request.query_params.get('subject') or '').strip()
        if subject and subject != 'All Subjects':
            qs = qs.filter(subject_name__iexact=subject)

        topic_param = (request.query_params.get('topic') or '').strip()
        if topic_param and topic_param != 'All Topics':
            qs = qs.filter(topic_name__iexact=topic_param)

        topic_id = request.query_params.get('topic_id')
        if topic_id:
            try:
                qs = qs.filter(topic_id=int(topic_id))
            except (TypeError, ValueError):
                return Response({'error': 'Invalid topic_id.'}, status=status.HTTP_400_BAD_REQUEST)

        unassigned = str(request.query_params.get('unassigned', '')).strip().lower()
        if unassigned in ('1', 'true', 'yes'):
            qs = qs.filter(topic__isnull=True)

        q_type = (request.query_params.get('question_type') or '').strip()
        if q_type and q_type != 'All Types':
            try:
                qs = qs.filter(question_type=normalize_question_type(q_type))
            except DjangoValidationError as exc:
                return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        difficulty = (request.query_params.get('difficulty') or '').strip()
        if difficulty and difficulty not in ('All Levels', 'All'):
            try:
                qs = qs.filter(difficulty=normalize_difficulty(difficulty))
            except DjangoValidationError as exc:
                return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        source_type = (request.query_params.get('source_type') or '').strip()
        if source_type and source_type in ('NOTES_GENERATED', 'QB_EXTRACTED', 'MANUAL'):
            qs = qs.filter(source_type=source_type)

        sort_by = request.query_params.get('sort_by', 'recent')
        if sort_by == 'alphabetical':
            qs = qs.order_by('question_text', '-question_id')
        elif sort_by == 'marks_high':
            qs = qs.order_by('-marks', '-question_id')
        else:
            qs = qs.order_by('-created_at', '-question_id')

        return Response(
            {
                'total_questions': qs.count(),
                'stats': _compute_question_stats(request.user),
                'questions': QuestionSerializer(qs, many=True).data,
            },
            status=status.HTTP_200_OK,
        )

    # POST: Create manual question
    try:
        with transaction.atomic():
            q = _create_question_from_payload(request.user, request.data, default_source_type='MANUAL')
    except DjangoValidationError as exc:
        return Response({'error': exc.message_dict if hasattr(exc, 'message_dict') else exc.messages}, status=status.HTTP_400_BAD_REQUEST)
    except Exception as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)

    return Response(
        {
            'message': 'Question saved successfully.',
            'question': QuestionSerializer(q).data,
        },
        status=status.HTTP_201_CREATED,
    )


@api_view(['GET', 'PUT', 'PATCH', 'DELETE'])
def question_detail(request, question_id):
    """Retrieve, update, reassign topic, or delete an owned Question."""
    q = Question.objects.for_user(request.user).filter(question_id=question_id).first()
    if not q:
        return Response({'error': 'Question not found.'}, status=status.HTTP_404_NOT_FOUND)

    if request.method == 'GET':
        return Response({'question': QuestionSerializer(q).data}, status=status.HTTP_200_OK)

    if request.method == 'DELETE':
        q.delete()
        return Response({'message': 'Question deleted successfully.'}, status=status.HTTP_200_OK)

    data = request.data
    try:
        with transaction.atomic():
            if 'topic_id' in data:
                if data['topic_id'] is None:
                    q.topic = None
                else:
                    q.topic = resolve_or_create_topic(request.user, topic_id=data['topic_id'])
            elif 'subject' in data or 'subject_name' in data or 'topic' in data or 'topic_name' in data:
                q.topic = resolve_or_create_topic(
                    request.user,
                    subject_name=data.get('subject') or data.get('subject_name') or q.subject_name or 'General',
                    topic_name=data.get('topic') or data.get('topic_name') or q.topic_name or 'General',
                )

            if 'question_text' in data:
                q.question_text = data['question_text']
            if 'question_type' in data:
                q.question_type = data['question_type']
            if 'options_json' in data:
                q.options_json = data['options_json']
            elif 'options' in data:
                q.options_json = data['options']
            if 'correct_answer' in data:
                q.correct_answer = data['correct_answer']
            elif 'answer' in data:
                q.correct_answer = data['answer']
            if 'explanation' in data:
                q.explanation = data['explanation']
            if 'difficulty' in data:
                q.difficulty = data['difficulty']
            if 'marks' in data:
                q.marks = float(data['marks'])
            if 'is_active' in data:
                q.is_active = bool(data['is_active'])

            q.save()
    except DjangoValidationError as exc:
        return Response({'error': exc.message_dict if hasattr(exc, 'message_dict') else exc.messages}, status=status.HTTP_400_BAD_REQUEST)
    except Exception as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)

    return Response(
        {
            'message': 'Question updated successfully.',
            'question': QuestionSerializer(q).data,
        },
        status=status.HTTP_200_OK,
    )
