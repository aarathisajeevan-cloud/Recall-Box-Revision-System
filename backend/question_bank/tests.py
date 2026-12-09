import sys
import tempfile
import types
from unittest.mock import patch

import pymupdf
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from revision_api.models import Question, RevisionTopic, UploadedDocument

from .services.pdf_extractor import extract_text_from_pdf

User = get_user_model()


def _build_notes_pdf_bytes():
    text = (
        "Python Data Structures Notes\n"
        "A Stack is defined as a linear data structure that follows the LIFO principle.\n"
        "A Queue refers to a linear data structure that follows the FIFO principle.\n"
        "A Binary Tree means a hierarchical data structure with at most two children per node.\n"
        "A Hash Table is defined as a structure that maps keys to values using a hash function.\n"
        "Recursion refers to a programming technique where a function calls itself directly.\n"
    )
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((50, 50), text)
    pdf_bytes = doc.tobytes()
    doc.close()
    return pdf_bytes


def _build_blank_pdf_bytes():
    doc = pymupdf.open()
    doc.new_page()
    pdf_bytes = doc.tobytes()
    doc.close()
    return pdf_bytes


class QuestionBankWorkflowTests(TestCase):
    def setUp(self):
        self._tmp_media = tempfile.TemporaryDirectory()
        self._override = override_settings(MEDIA_ROOT=self._tmp_media.name)
        self._override.enable()

        self.user_a = User.objects.create_user(username='alice', email='alice@example.com', password='Password123!')
        self.user_b = User.objects.create_user(username='bob', email='bob@example.com', password='Password123!')
        self.client_a = APIClient()
        self.client_a.force_authenticate(user=self.user_a)
        self.client_b = APIClient()
        self.client_b.force_authenticate(user=self.user_b)

    def tearDown(self):
        self._override.disable()
        self._tmp_media.cleanup()

    def test_ocr_fallback_does_not_fail_on_closed_document(self):
        with tempfile.NamedTemporaryFile(suffix='.pdf', delete=False) as tmp:
            tmp.write(_build_blank_pdf_bytes())
            blank_path = tmp.name

        fake_pytesseract = types.SimpleNamespace(
            image_to_string=lambda img: (
                "A Graph is defined as a collection of vertices connected by edges in memory."
            )
        )
        try:
            with patch.dict(sys.modules, {'pytesseract': fake_pytesseract}):
                res = extract_text_from_pdf(blank_path, use_ocr=True)
            self.assertTrue(res['success'])
            self.assertTrue(res.get('used_ocr'))
            self.assertIn('Graph is defined as', res['text'])
        finally:
            import os
            if os.path.exists(blank_path):
                os.remove(blank_path)

    def test_case_a_notes_pdf_generation_preview_and_shared_repository_access(self):
        upload_file = SimpleUploadedFile('ds_notes.pdf', _build_notes_pdf_bytes(), content_type='application/pdf')
        up_res = self.client_a.post('/api/question-bank/upload-notes-pdf/', {'file': upload_file}, format='multipart')
        self.assertEqual(up_res.status_code, 201)
        doc_id = up_res.data['document']['document_id']
        self.assertEqual(up_res.data['document']['doc_kind'], 'NOTES')

        # Generate MCQ & True/False preview questions
        gen_res = self.client_a.post(
            '/api/question-bank/generate/',
            {
                'document_id': doc_id,
                'subject': 'Computer Science',
                'topic': 'Data Structures',
                'count': 6,
                'question_types': ['MCQ', 'True/False'],
                'difficulty': 'Mixed',
            },
            format='json',
        )
        self.assertEqual(gen_res.status_code, 201)
        gen_id = gen_res.data['generation_id']
        preview_questions = gen_res.data['questions']
        self.assertGreaterEqual(len(preview_questions), 2)

        # Edit preview inside generation session
        preview_questions[0]['question_text'] = preview_questions[0]['question_text'] + ' (Edited)'
        upd_gen = self.client_a.put(
            f'/api/question-bank/generations/{gen_id}/',
            {'generated_questions': preview_questions},
            format='json',
        )
        self.assertEqual(upd_gen.status_code, 200)

        # Save selected generated questions into common repository
        save_res = self.client_a.post(
            '/api/question-bank/save-generated/',
            {
                'generation_id': gen_id,
                'document_id': doc_id,
                'questions': preview_questions,
            },
            format='json',
        )
        self.assertEqual(save_res.status_code, 201)
        self.assertEqual(save_res.data['saved_count'], len(preview_questions))
        topic_id = save_res.data['questions'][0]['topic_id']
        self.assertIsNotNone(topic_id)

        # Available in Question Bank list
        qb_list = self.client_a.get('/api/question-bank/questions/')
        self.assertEqual(qb_list.status_code, 200)
        self.assertEqual(qb_list.data['total_questions'], len(preview_questions))
        self.assertEqual(qb_list.data['questions'][0]['source_type'], 'NOTES_GENERATED')

        # Immediately available to Revision module for the auto-created RevisionTopic
        rev_list = self.client_a.get('/api/revision/get-questions/', {'topic_id': topic_id})
        self.assertEqual(rev_list.status_code, 200)
        self.assertEqual(rev_list.data['total_questions'], len(preview_questions))

        # Ownership isolation: User B cannot access User A's document, generation, or questions
        self.assertEqual(self.client_b.get(f'/api/question-bank/documents/{doc_id}/').status_code, 404)
        self.assertEqual(
            self.client_b.post(
                '/api/question-bank/generate/',
                {'document_id': doc_id, 'subject': 'CS', 'topic': 'DS'},
                format='json',
            ).status_code,
            404,
        )
        self.assertEqual(self.client_b.get(f'/api/question-bank/generations/{gen_id}/').status_code, 404)
        self.assertEqual(
            self.client_b.post(
                '/api/question-bank/save-generated/',
                {'generation_id': gen_id, 'questions': preview_questions},
                format='json',
            ).status_code,
            404,
        )
        self.assertEqual(self.client_b.get('/api/question-bank/questions/').data['total_questions'], 0)

    def test_manual_question_and_deleted_topic_preservation_and_reassignment(self):
        # Create manual True/False question
        create_res = self.client_a.post(
            '/api/question-bank/questions/',
            {
                'subject': 'Linux',
                'topic': 'Permissions',
                'question_text': 'True or False: chmod changes file permissions.',
                'question_type': 'True/False',
                'answer': 'True',
                'difficulty': 'Easy',
                'marks': 2.0,
            },
            format='json',
        )
        self.assertEqual(create_res.status_code, 201)
        q_id = create_res.data['question']['question_id']
        topic_id = create_res.data['question']['topic_id']

        # Delete the topic
        del_topic = self.client_a.delete(f'/api/revision/delete-topic/{topic_id}/')
        self.assertEqual(del_topic.status_code, 200)

        # Saved question must remain accessible in both Question Bank and Revision unassigned query
        qb_res = self.client_a.get('/api/question-bank/questions/', {'unassigned': 'true'})
        self.assertEqual(qb_res.status_code, 200)
        self.assertEqual(qb_res.data['total_questions'], 1)
        self.assertTrue(qb_res.data['questions'][0]['topic_deleted'])
        self.assertEqual(qb_res.data['questions'][0]['subject_name'], 'Linux')
        self.assertEqual(qb_res.data['questions'][0]['topic_name'], 'Permissions')

        rev_unassigned = self.client_a.get('/api/revision/get-questions/', {'unassigned': 'true'})
        self.assertEqual(rev_unassigned.status_code, 200)
        self.assertEqual(rev_unassigned.data['total_questions'], 1)

        # Reassign question to a new topic
        new_topic = RevisionTopic.objects.create(user=self.user_a, subject_name='Linux', topic_name='Shell')
        patch_res = self.client_a.patch(
            f'/api/question-bank/questions/{q_id}/',
            {'topic_id': new_topic.revision_topic_id},
            format='json',
        )
        self.assertEqual(patch_res.status_code, 200)
        self.assertFalse(patch_res.data['question']['topic_deleted'])
        self.assertEqual(patch_res.data['question']['topic_id'], new_topic.revision_topic_id)
