from rest_framework import serializers

from .models import (
    AnswerAttempt,
    Question,
    QuestionBank,
    QuestionGenerationSession,
    RevisionSession,
    RevisionTopic,
    Subject,
    UploadedDocument,
)


def resolve_or_create_topic(user, subject_name=None, topic_name=None, topic_id=None):
    """Resolve an owned RevisionTopic by ID or case-insensitively create it from subject/topic names."""
    if topic_id is not None:
        topic = RevisionTopic.objects.for_user(user).filter(revision_topic_id=topic_id).first()
        if not topic:
            raise serializers.ValidationError({'topic_id': 'Topic not found for this account.'})
        return topic

    subj = (subject_name or 'General').strip() or 'General'
    top = (topic_name or 'General').strip() or 'General'
    topic = RevisionTopic.objects.for_user(user).filter(
        subject_name__iexact=subj,
        topic_name__iexact=top,
    ).first()
    if topic:
        return topic

    return RevisionTopic.objects.create(
        user=user,
        subject_name=subj,
        topic_name=top,
    )


class SubjectSerializer(serializers.ModelSerializer):
    topic_count = serializers.SerializerMethodField()

    class Meta:
        model = Subject
        fields = ['subject_id', 'name', 'topic_count', 'created_at']
        read_only_fields = ['subject_id', 'topic_count', 'created_at']

    def get_topic_count(self, obj):
        return obj.topics.count()


class RevisionTopicSerializer(serializers.ModelSerializer):
    user_id = serializers.IntegerField(source='user.id', read_only=True)
    subject_id = serializers.IntegerField(source='subject.subject_id', read_only=True)

    class Meta:
        model = RevisionTopic
        fields = [
            'revision_topic_id',
            'user_id',
            'subject_id',
            'subject_name',
            'topic_name',
            'created_at',
            'last_revised_at',
            'next_revision_at',
            'revision_interval_days',
        ]
        read_only_fields = [
            'revision_topic_id',
            'user_id',
            'subject_id',
            'created_at',
            'last_revised_at',
            'next_revision_at',
            'revision_interval_days',
        ]


class UploadedDocumentListSerializer(serializers.ModelSerializer):
    text_length = serializers.SerializerMethodField()

    class Meta:
        model = UploadedDocument
        fields = [
            'document_id',
            'doc_kind',
            'filename',
            'page_count',
            'text_length',
            'uploaded_at',
        ]

    def get_text_length(self, obj):
        return len(obj.extracted_text or '')


class UploadedDocumentDetailSerializer(UploadedDocumentListSerializer):
    class Meta(UploadedDocumentListSerializer.Meta):
        fields = UploadedDocumentListSerializer.Meta.fields + ['extracted_text']


class QuestionGenerationSessionSerializer(serializers.ModelSerializer):
    document_id = serializers.IntegerField(source='document.document_id', read_only=True, allow_null=True)

    class Meta:
        model = QuestionGenerationSession
        fields = [
            'generation_id',
            'document_id',
            'source_name',
            'subject_name',
            'topic_name',
            'question_type',
            'difficulty',
            'requested_count',
            'generated_count',
            'generated_json',
            'created_at',
        ]
        read_only_fields = ['generation_id', 'created_at']


class QuestionBankSerializer(serializers.ModelSerializer):
    topic_id = serializers.IntegerField(source='topic.revision_topic_id', read_only=True)
    subject_name = serializers.CharField(source='topic.subject_name', read_only=True)
    topic_name = serializers.CharField(source='topic.topic_name', read_only=True)
    document_id = serializers.IntegerField(source='source_document.document_id', read_only=True, allow_null=True)
    question_count = serializers.SerializerMethodField()

    class Meta:
        model = QuestionBank
        fields = [
            'bank_id',
            'topic_id',
            'subject_name',
            'topic_name',
            'document_id',
            'source_kind',
            'bank_name',
            'question_count',
            'uploaded_at',
        ]
        read_only_fields = ['bank_id', 'uploaded_at']

    def get_question_count(self, obj):
        return obj.questions.filter(is_active=True).count()


class QuestionSerializer(serializers.ModelSerializer):
    user_id = serializers.IntegerField(source='user.id', read_only=True)
    topic_id = serializers.IntegerField(source='topic.revision_topic_id', read_only=True, allow_null=True)
    bank_id = serializers.IntegerField(source='bank.bank_id', read_only=True, allow_null=True)
    document_id = serializers.IntegerField(source='document.document_id', read_only=True, allow_null=True)
    generation_id = serializers.IntegerField(source='generation_session.generation_id', read_only=True, allow_null=True)
    topic_deleted = serializers.SerializerMethodField()

    class Meta:
        model = Question
        fields = [
            'question_id',
            'user_id',
            'topic_id',
            'topic_deleted',
            'bank_id',
            'document_id',
            'generation_id',
            'subject_name',
            'topic_name',
            'question_text',
            'question_type',
            'options_json',
            'correct_answer',
            'explanation',
            'difficulty',
            'marks',
            'source_page',
            'source_type',
            'is_active',
            'created_at',
            'updated_at',
        ]
        read_only_fields = [
            'question_id',
            'user_id',
            'topic_deleted',
            'created_at',
            'updated_at',
        ]

    def get_topic_deleted(self, obj):
        return obj.topic_id is None


class RevisionSessionSerializer(serializers.ModelSerializer):
    user_id = serializers.IntegerField(source='user.id', read_only=True)
    topic_id = serializers.IntegerField(source='topic.revision_topic_id', read_only=True, allow_null=True)

    class Meta:
        model = RevisionSession
        fields = [
            'session_id',
            'user_id',
            'topic_id',
            'topic_ids',
            'subject_name',
            'session_mode',
            'status',
            'started_at',
            'ended_at',
        ]
        read_only_fields = ['session_id', 'user_id', 'started_at']


class AnswerAttemptSerializer(serializers.ModelSerializer):
    user_id = serializers.IntegerField(source='user.id', read_only=True)

    class Meta:
        model = AnswerAttempt
        fields = [
            'attempt_id',
            'user_id',
            'session',
            'question',
            'selected_answer',
            'is_correct',
            'time_taken',
            'attempted_at',
        ]
        read_only_fields = ['attempt_id', 'user_id', 'is_correct', 'attempted_at']
