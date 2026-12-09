from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models

from .normalization import (
    grade_answer,
    normalize_correct_answer,
    normalize_difficulty,
    normalize_options,
    normalize_question_type,
)


class OwnedQuerySet(models.QuerySet):
    """QuerySet helper enforcing explicit per-user ownership filtering."""

    def for_user(self, user):
        if user is None:
            return self.none()
        user_id = getattr(user, 'pk', user)
        return self.filter(user_id=user_id)


class OwnedManager(models.Manager.from_queryset(OwnedQuerySet)):
    """Default manager exposing `.for_user(user)` on all user-owned models."""


class Subject(models.Model):
    subject_id = models.AutoField(primary_key=True)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='subjects',
    )
    name = models.CharField(max_length=100)
    created_at = models.DateTimeField(auto_now_add=True)

    objects = OwnedManager()

    class Meta:
        ordering = ['name']
        constraints = [
            models.UniqueConstraint(fields=['user', 'name'], name='uniq_subject_user_name'),
        ]

    def clean(self):
        self.name = (self.name or '').strip()
        if not self.name:
            raise ValidationError({'name': 'Subject name is required.'})
        if self.user_id:
            dup = Subject.objects.filter(user_id=self.user_id, name__iexact=self.name)
            if self.pk:
                dup = dup.exclude(pk=self.pk)
            if dup.exists():
                raise ValidationError({'name': f"Subject '{self.name}' already exists for this user."})

    def save(self, *args, **kwargs):
        self.full_clean()
        return super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.name} (user={self.user_id})"


class RevisionTopic(models.Model):
    revision_topic_id = models.AutoField(primary_key=True)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='revision_topics',
    )
    subject = models.ForeignKey(
        Subject,
        on_delete=models.CASCADE,
        related_name='topics',
        null=True,
        blank=True,
    )
    subject_name = models.CharField(max_length=100)
    topic_name = models.CharField(max_length=100)
    created_at = models.DateTimeField(auto_now_add=True)

    # Smart Revision Scheduling
    last_revised_at = models.DateTimeField(null=True, blank=True)
    next_revision_at = models.DateTimeField(null=True, blank=True)
    revision_interval_days = models.PositiveIntegerField(default=0)

    objects = OwnedManager()

    class Meta:
        ordering = ['subject_name', 'topic_name']
        constraints = [
            models.UniqueConstraint(
                fields=['user', 'subject_name', 'topic_name'],
                name='uniq_topic_user_subject_name',
            ),
        ]

    def clean(self):
        self.topic_name = (self.topic_name or '').strip()
        if self.subject_id:
            if self.user_id and self.subject.user_id != self.user_id:
                raise ValidationError({'subject': 'Subject does not belong to this user.'})
            self.subject_name = self.subject.name
        else:
            self.subject_name = (self.subject_name or '').strip()

        if not self.subject_name:
            raise ValidationError({'subject_name': 'Subject name is required.'})
        if not self.topic_name:
            raise ValidationError({'topic_name': 'Topic name is required.'})

        if self.user_id:
            dup = RevisionTopic.objects.filter(
                user_id=self.user_id,
                subject_name__iexact=self.subject_name,
                topic_name__iexact=self.topic_name,
            )
            if self.pk:
                dup = dup.exclude(pk=self.pk)
            if dup.exists():
                raise ValidationError(
                    {'topic_name': f"Topic '{self.topic_name}' already exists under '{self.subject_name}'."}
                )

    def save(self, *args, **kwargs):
        if self.subject_id is None and self.user_id and (self.subject_name or '').strip():
            clean_subj = self.subject_name.strip()
            subj_obj = Subject.objects.filter(user_id=self.user_id, name__iexact=clean_subj).first()
            if subj_obj is None:
                subj_obj = Subject.objects.create(user_id=self.user_id, name=clean_subj)
            self.subject = subj_obj
            self.subject_name = subj_obj.name
        elif self.subject_id is not None:
            self.subject_name = self.subject.name

        self.full_clean()
        return super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.subject_name} - {self.topic_name}"


class UploadedDocument(models.Model):
    DOC_KINDS = [
        ('NOTES', 'Study Notes PDF'),
        ('QUESTION_BANK', 'Question Bank PDF'),
    ]

    document_id = models.AutoField(primary_key=True)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='uploaded_documents',
    )
    doc_kind = models.CharField(max_length=20, choices=DOC_KINDS, default='NOTES')
    filename = models.CharField(max_length=255)
    file_path = models.CharField(max_length=500)
    extracted_text = models.TextField(blank=True, default='')
    page_count = models.PositiveIntegerField(default=1)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    objects = OwnedManager()

    class Meta:
        ordering = ['-uploaded_at']

    def __str__(self):
        return f"{self.filename} ({self.doc_kind})"


class QuestionGenerationSession(models.Model):
    generation_id = models.AutoField(primary_key=True)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='generation_sessions',
    )
    document = models.ForeignKey(
        UploadedDocument,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='generation_sessions',
    )
    source_name = models.CharField(max_length=255)
    subject_name = models.CharField(max_length=100)
    topic_name = models.CharField(max_length=100)
    question_type = models.CharField(max_length=50)
    difficulty = models.CharField(max_length=20)
    requested_count = models.PositiveIntegerField(default=5)
    generated_count = models.PositiveIntegerField(default=0)
    generated_json = models.JSONField(default=list, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    objects = OwnedManager()

    class Meta:
        ordering = ['-created_at']

    def clean(self):
        if self.document_id and self.user_id and self.document.user_id != self.user_id:
            raise ValidationError({'document': 'Document does not belong to this user.'})

    def save(self, *args, **kwargs):
        self.full_clean()
        return super().save(*args, **kwargs)

    def __str__(self):
        return f"GenSession {self.generation_id} - {self.subject_name}/{self.topic_name}"


class QuestionBank(models.Model):
    SOURCE_KINDS = [
        ('EXTRACTED_QB', 'Extracted from Question Bank PDF'),
        ('GENERATED_NOTES', 'Generated from Notes PDF'),
        ('MANUAL', 'Manually Created'),
    ]

    bank_id = models.AutoField(primary_key=True)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='question_banks',
    )
    topic = models.ForeignKey(
        RevisionTopic,
        on_delete=models.CASCADE,
        related_name='question_banks',
    )
    source_document = models.ForeignKey(
        UploadedDocument,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='question_banks',
    )
    source_kind = models.CharField(max_length=20, choices=SOURCE_KINDS, default='EXTRACTED_QB')
    bank_name = models.CharField(max_length=200)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    objects = OwnedManager()

    class Meta:
        ordering = ['-uploaded_at']

    def clean(self):
        self.bank_name = (self.bank_name or '').strip()
        if not self.bank_name:
            raise ValidationError({'bank_name': 'Question bank name is required.'})
        if self.topic_id and self.user_id and self.topic.user_id != self.user_id:
            raise ValidationError({'topic': 'Topic does not belong to this user.'})
        if self.source_document_id and self.user_id and self.source_document.user_id != self.user_id:
            raise ValidationError({'source_document': 'Source document does not belong to this user.'})

    def save(self, *args, **kwargs):
        self.full_clean()
        return super().save(*args, **kwargs)

    def __str__(self):
        return self.bank_name


class Question(models.Model):
    """Common Question Repository shared across Question Bank and Revision modules."""

    QUESTION_TYPES = [
        ('MCQ', 'Multiple Choice'),
        ('TRUE_FALSE', 'True or False'),
        ('SHORT_ANSWER', 'Short Answer'),
    ]

    DIFFICULTY_LEVELS = [
        ('Easy', 'Easy'),
        ('Medium', 'Medium'),
        ('Hard', 'Hard'),
    ]

    SOURCE_TYPES = [
        ('NOTES_GENERATED', 'Generated from Notes'),
        ('QB_EXTRACTED', 'Extracted from Question Bank PDF'),
        ('MANUAL', 'Manually Added'),
    ]

    question_id = models.AutoField(primary_key=True)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='questions',
    )
    topic = models.ForeignKey(
        RevisionTopic,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='questions',
    )
    # Deleting a QuestionBank preserves saved questions in the common repository (bank -> NULL).
    bank = models.ForeignKey(
        QuestionBank,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='questions',
    )
    document = models.ForeignKey(
        UploadedDocument,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='questions',
    )
    generation_session = models.ForeignKey(
        QuestionGenerationSession,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='questions',
    )
    subject_name = models.CharField(max_length=100, blank=True, default='')
    topic_name = models.CharField(max_length=100, blank=True, default='')
    question_text = models.TextField()
    question_type = models.CharField(
        max_length=20,
        choices=QUESTION_TYPES,
        default='MCQ',
    )
    options_json = models.JSONField(null=True, blank=True)
    correct_answer = models.TextField()
    explanation = models.TextField(null=True, blank=True)
    difficulty = models.CharField(
        max_length=10,
        choices=DIFFICULTY_LEVELS,
        default='Medium',
    )
    marks = models.FloatField(default=1.0)
    source_page = models.PositiveIntegerField(null=True, blank=True)
    source_type = models.CharField(
        max_length=20,
        choices=SOURCE_TYPES,
        default='MANUAL',
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = OwnedManager()

    class Meta:
        ordering = ['-created_at', '-question_id']

    def _sync_and_normalize(self):
        self.question_text = (self.question_text or '').strip()

        if self.topic_id:
            if self.user_id and self.topic.user_id != self.user_id:
                raise ValidationError({'topic': 'Topic does not belong to this user.'})
            self.subject_name = self.topic.subject_name
            self.topic_name = self.topic.topic_name

        if self.bank_id:
            if self.user_id and self.bank.user_id != self.user_id:
                raise ValidationError({'bank': 'Question bank does not belong to this user.'})
            if self.topic_id and self.bank.topic_id != self.topic_id:
                raise ValidationError({'bank': 'Question topic must match the selected Question Bank topic.'})
            if not self.topic_id:
                self.topic = self.bank.topic
                self.subject_name = self.bank.topic.subject_name
                self.topic_name = self.bank.topic.topic_name

        if self.document_id and self.user_id and self.document.user_id != self.user_id:
            raise ValidationError({'document': 'Document does not belong to this user.'})

        if self.generation_session_id and self.user_id and self.generation_session.user_id != self.user_id:
            raise ValidationError({'generation_session': 'Generation session does not belong to this user.'})

        raw_options = self.options_json
        self.question_type = normalize_question_type(self.question_type)
        self.difficulty = normalize_difficulty(self.difficulty)
        self.options_json = normalize_options(self.question_type, raw_options)
        self.correct_answer = normalize_correct_answer(
            self.question_type,
            self.correct_answer,
            options_dict=self.options_json,
            raw_options=raw_options,
        )

    def clean(self):
        self._sync_and_normalize()
        if not self.question_text:
            raise ValidationError({'question_text': 'Question text is required.'})

    def save(self, *args, **kwargs):
        self._sync_and_normalize()
        self.full_clean()
        return super().save(*args, **kwargs)

    def check_answer(self, selected_answer):
        """Evaluate a submitted answer consistently across MCQ, True/False, and Short Answer."""
        return grade_answer(
            self.question_type,
            self.correct_answer,
            selected_answer,
            options_dict=self.options_json,
        )

    def __str__(self):
        return self.question_text[:60]


class RevisionSession(models.Model):
    SESSION_STATUS = [
        ('IN_PROGRESS', 'In Progress'),
        ('COMPLETED', 'Completed'),
        ('ABANDONED', 'Abandoned'),
    ]

    SESSION_MODE = [
        ('SCHEDULED', 'Scheduled'),
        ('TOPIC_PRACTICE', 'Topic Practice'),
        ('MIXED', 'Mixed'),
    ]

    session_id = models.AutoField(primary_key=True)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='revision_sessions',
    )
    topic = models.ForeignKey(
        RevisionTopic,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='revision_sessions',
    )
    topic_ids = models.JSONField(null=True, blank=True)
    subject_name = models.CharField(max_length=100, null=True, blank=True)
    session_mode = models.CharField(max_length=20, choices=SESSION_MODE)
    status = models.CharField(max_length=20, choices=SESSION_STATUS, default='IN_PROGRESS')
    started_at = models.DateTimeField(auto_now_add=True)
    ended_at = models.DateTimeField(null=True, blank=True)

    objects = OwnedManager()

    class Meta:
        ordering = ['-started_at']

    def clean(self):
        if self.topic_id and self.user_id and self.topic.user_id != self.user_id:
            raise ValidationError({'topic': 'Topic does not belong to this user.'})

        if self.topic_ids is not None:
            if not isinstance(self.topic_ids, list) or not self.topic_ids:
                raise ValidationError({'topic_ids': 'topic_ids must be a non-empty list of topic IDs.'})
            clean_ids = [int(tid) for tid in self.topic_ids]
            owned_topics = RevisionTopic.objects.filter(
                user_id=self.user_id,
                revision_topic_id__in=clean_ids,
            )
            if owned_topics.count() != len(set(clean_ids)):
                raise ValidationError({'topic_ids': 'One or more topics do not exist or belong to this user.'})
            self.topic_ids = clean_ids

    def save(self, *args, **kwargs):
        self.full_clean()
        return super().save(*args, **kwargs)

    def __str__(self):
        return f"Revision Session {self.session_id} (user={self.user_id})"


class AnswerAttempt(models.Model):
    attempt_id = models.AutoField(primary_key=True)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='answer_attempts',
    )
    session = models.ForeignKey(
        RevisionSession,
        on_delete=models.CASCADE,
        related_name='answer_attempts',
    )
    question = models.ForeignKey(
        Question,
        on_delete=models.CASCADE,
        related_name='answer_attempts',
    )
    selected_answer = models.TextField()
    is_correct = models.BooleanField(blank=True)
    time_taken = models.FloatField(
        default=0.0,
        help_text='Time taken to answer in seconds',
    )
    attempted_at = models.DateTimeField(auto_now_add=True)

    objects = OwnedManager()

    class Meta:
        ordering = ['-attempted_at']

    def clean(self):
        if self.session_id and self.user_id and self.session.user_id != self.user_id:
            raise ValidationError({'session': 'Session does not belong to this user.'})
        if self.question_id and self.user_id and self.question.user_id != self.user_id:
            raise ValidationError({'question': 'Question does not belong to this user.'})
        if self.question_id and (self.is_correct is None):
            self.is_correct = self.question.check_answer(self.selected_answer)

    def save(self, *args, **kwargs):
        if self.question_id and self.is_correct is None:
            self.is_correct = self.question.check_answer(self.selected_answer)
        self.full_clean()
        return super().save(*args, **kwargs)

    def __str__(self):
        return f"User {self.user_id} - Question {self.question_id}"
