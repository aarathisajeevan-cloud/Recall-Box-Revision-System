from django.contrib import admin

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

admin.site.register(Subject)
admin.site.register(RevisionTopic)
admin.site.register(UploadedDocument)
admin.site.register(QuestionGenerationSession)
admin.site.register(QuestionBank)
admin.site.register(Question)
admin.site.register(RevisionSession)
admin.site.register(AnswerAttempt)
