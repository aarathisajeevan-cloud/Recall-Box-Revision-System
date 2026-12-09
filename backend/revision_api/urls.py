from django.urls import path

from . import views

urlpatterns = [
    # Revision Sessions
    path('start-session/', views.start_revision_session, name='start_revision_session'),
    path('complete-session/', views.complete_revision_session, name='complete_revision_session'),
    path('revision-history/', views.revision_history, name='revision_history'),
    path('session-details/', views.revision_session_details, name='revision_session_details'),
    path('smart-revision-topics/', views.smart_revision_topics, name='smart_revision_topics'),
    path('revision-schedule/', views.get_revision_schedule, name='get_revision_schedule'),
    path('analytics/', views.analytics_dashboard, name='analytics_dashboard'),
    path('notifications/', views.revision_notifications, name='revision_notifications'),

    # Question Management & Case B Question Bank PDF Upload
    path('upload-qb-pdf/', views.upload_qb_pdf, name='upload_qb_pdf'),
    path('save-questions/', views.save_questions, name='save_questions'),
    path('get-questions/', views.get_questions, name='get_questions'),
    path('update-question/<int:question_id>/', views.update_question, name='update_question'),
    path('delete-question/<int:question_id>/', views.delete_question, name='delete_question'),

    # Answer Submission & Performance
    path('save-answer/', views.save_answer_attempt, name='save_answer_attempt'),
    path('question-performance/', views.question_performance, name='question_performance'),
    path('topic-performance/', views.topic_performance, name='topic_performance'),

    # Subjects, Topics & Question Banks CRUD
    path('add-subject/', views.add_subject, name='add_subject'),
    path('get-subjects/', views.get_revision_subjects, name='get_revision_subjects'),
    path('update-subject/<int:subject_id>/', views.update_subject, name='update_subject'),
    path('delete-subject/<int:subject_id>/', views.delete_subject, name='delete_subject'),
    path('add-topic/', views.add_revision_topic, name='add_revision_topic'),
    path('get-topics/', views.get_revision_topics, name='get_revision_topics'),
    path('update-topic/<int:topic_id>/', views.update_revision_topic, name='update_revision_topic'),
    path('delete-topic/<int:topic_id>/', views.delete_revision_topic, name='delete_revision_topic'),
    path('create-bank/', views.create_question_bank, name='create_question_bank'),
    path('get-banks/', views.get_question_banks, name='get_question_banks'),
    path('delete-bank/<int:bank_id>/', views.delete_question_bank, name='delete_question_bank'),
    path('get-bank-questions/', views.get_bank_questions, name='get_bank_questions'),
]
