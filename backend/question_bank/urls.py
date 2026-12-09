from django.urls import path

from . import views

urlpatterns = [
    # Case A: Notes PDF upload, document library, and offline generation
    path('upload-notes-pdf/', views.upload_notes_pdf, name='qb_upload_notes_pdf'),
    path('documents/', views.list_documents, name='qb_list_documents'),
    path('documents/<int:document_id>/', views.document_detail, name='qb_document_detail'),
    path('generate/', views.generate_questions, name='qb_generate_questions'),
    path('generations/', views.list_generation_sessions, name='qb_list_generations'),
    path('generations/<int:generation_id>/', views.generation_session_detail, name='qb_generation_detail'),
    path('save-generated/', views.save_generated_questions, name='qb_save_generated'),

    # Common Question Repository CRUD (includes Notes-generated, QB-extracted, manual, and unassigned questions)
    path('questions/', views.question_list_create, name='qb_question_list_create'),
    path('questions/<int:question_id>/', views.question_detail, name='qb_question_detail'),
]
