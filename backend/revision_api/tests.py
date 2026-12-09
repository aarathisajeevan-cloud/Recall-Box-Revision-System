from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase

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

User = get_user_model()


class UnifiedRepositoryModelTests(TestCase):
    def setUp(self):
        self.user_a = User.objects.create_user(username='alice', email='alice@example.com', password='Password123!')
        self.user_b = User.objects.create_user(username='bob', email='bob@example.com', password='Password123!')

    def test_subject_and_topic_auto_linking_and_persistence(self):
        # Empty subject persists independently
        empty_subj = Subject.objects.create(user=self.user_a, name='Mathematics')
        self.assertEqual(Subject.objects.for_user(self.user_a).count(), 1)
        self.assertEqual(empty_subj.name, 'Mathematics')

        # Creating a RevisionTopic by subject_name auto-links/creates Subject
        topic = RevisionTopic.objects.create(
            user=self.user_a,
            subject_name='Python',
            topic_name='Functions',
        )
        self.assertIsNotNone(topic.subject)
        self.assertEqual(topic.subject.name, 'Python')
        self.assertEqual(Subject.objects.for_user(self.user_a).count(), 2)

    def test_deleting_question_bank_and_document_preserves_saved_questions(self):
        topic = RevisionTopic.objects.create(
            user=self.user_a,
            subject_name='Databases',
            topic_name='Normalization',
        )
        doc = UploadedDocument.objects.create(
            user=self.user_a,
            doc_kind='QUESTION_BANK',
            filename='dbms_qb.pdf',
            file_path='uploaded_pdfs/1/dbms_qb.pdf',
            extracted_text='Sample text',
        )
        gen_sess = QuestionGenerationSession.objects.create(
            user=self.user_a,
            document=doc,
            source_name='dbms_qb.pdf',
            subject_name='Databases',
            topic_name='Normalization',
            question_type='MCQ',
            difficulty='Medium',
            requested_count=2,
            generated_count=1,
        )
        bank = QuestionBank.objects.create(
            user=self.user_a,
            topic=topic,
            source_document=doc,
            source_kind='EXTRACTED_QB',
            bank_name='DBMS Unit 1 Bank',
        )
        q = Question.objects.create(
            user=self.user_a,
            topic=topic,
            bank=bank,
            document=doc,
            generation_session=gen_sess,
            question_text='Which normal form removes transitive dependency?',
            question_type='MCQ',
            options_json={'A': '1NF', 'B': '2NF', 'C': '3NF', 'D': 'BCNF'},
            correct_answer='C',
            source_type='QB_EXTRACTED',
        )
        rev_sess = RevisionSession.objects.create(
            user=self.user_a,
            topic=topic,
            session_mode='TOPIC_PRACTICE',
        )
        attempt = AnswerAttempt.objects.create(
            user=self.user_a,
            session=rev_sess,
            question=q,
            selected_answer='C',
            time_taken=4.5,
        )
        self.assertTrue(attempt.is_correct)

        # Delete the QuestionBank, UploadedDocument, and QuestionGenerationSession
        bank.delete()
        doc.delete()
        gen_sess.delete()

        # Saved Question and AnswerAttempt MUST remain intact in the common repository
        q.refresh_from_db()
        attempt.refresh_from_db()
        self.assertIsNone(q.bank)
        self.assertIsNone(q.document)
        self.assertIsNone(q.generation_session)
        self.assertEqual(q.topic_id, topic.revision_topic_id)
        self.assertEqual(q.subject_name, 'Databases')
        self.assertEqual(q.topic_name, 'Normalization')
        self.assertEqual(Question.objects.for_user(self.user_a).count(), 1)
        self.assertEqual(AnswerAttempt.objects.for_user(self.user_a).count(), 1)

    def test_mcq_and_true_false_normalization_and_grading_consistency(self):
        topic = RevisionTopic.objects.create(user=self.user_a, subject_name='Python', topic_name='Basics')

        # Question Bank style list-of-dicts MCQ without explicit correct_answer string
        q_mcq = Question.objects.create(
            user=self.user_a,
            topic=topic,
            question_text='What defines a function in Python?',
            question_type='Multiple Choice',
            difficulty='Mixed Levels',
            options_json=[
                {'letter': 'a', 'text': 'func', 'is_correct': False},
                {'letter': 'b', 'text': 'def', 'is_correct': True},
                {'letter': 'c', 'text': 'fn', 'is_correct': False},
            ],
            correct_answer='',
            source_type='NOTES_GENERATED',
        )
        self.assertEqual(q_mcq.question_type, 'MCQ')
        self.assertEqual(q_mcq.difficulty, 'Medium')
        self.assertEqual(q_mcq.options_json, {'A': 'func', 'B': 'def', 'C': 'fn'})
        self.assertEqual(q_mcq.correct_answer, 'B')
        self.assertTrue(q_mcq.check_answer('B'))
        self.assertTrue(q_mcq.check_answer('b'))
        self.assertTrue(q_mcq.check_answer('B. def'))
        self.assertFalse(q_mcq.check_answer('A'))

        # True/False from Question Bank ("True/False", "True") graded against both "A" and "True"
        q_tf_true = Question.objects.create(
            user=self.user_a,
            topic=topic,
            question_text='True or False: Python lists are mutable.',
            question_type='True/False',
            options_json=[
                {'letter': 'A', 'text': 'True', 'is_correct': True},
                {'letter': 'B', 'text': 'False', 'is_correct': False},
            ],
            correct_answer='True',
            source_type='NOTES_GENERATED',
        )
        self.assertEqual(q_tf_true.question_type, 'TRUE_FALSE')
        self.assertEqual(q_tf_true.options_json, {'A': 'True', 'B': 'False'})
        self.assertEqual(q_tf_true.correct_answer, 'True')
        self.assertTrue(q_tf_true.check_answer('A'))
        self.assertTrue(q_tf_true.check_answer('True'))
        self.assertTrue(q_tf_true.check_answer('true'))
        self.assertFalse(q_tf_true.check_answer('B'))
        self.assertFalse(q_tf_true.check_answer('False'))

        # True/False stored with letter 'B' normalizes to canonical 'False'
        q_tf_false = Question.objects.create(
            user=self.user_a,
            topic=topic,
            question_text='True or False: Tuples are mutable in Python.',
            question_type='TRUE_FALSE',
            options_json={'A': 'True', 'B': 'False'},
            correct_answer='B',
        )
        self.assertEqual(q_tf_false.correct_answer, 'False')
        self.assertTrue(q_tf_false.check_answer('B'))
        self.assertTrue(q_tf_false.check_answer('False'))
        self.assertFalse(q_tf_false.check_answer('A'))

    def test_user_ownership_isolation_and_cross_user_validation(self):
        topic_a = RevisionTopic.objects.create(user=self.user_a, subject_name='OS', topic_name='Threads')
        topic_b = RevisionTopic.objects.create(user=self.user_b, subject_name='OS', topic_name='Deadlocks')

        Question.objects.create(
            user=self.user_a,
            topic=topic_a,
            question_text='User A question?',
            question_type='MCQ',
            options_json={'A': 'Yes', 'B': 'No'},
            correct_answer='A',
        )
        Question.objects.create(
            user=self.user_b,
            topic=topic_b,
            question_text='User B question?',
            question_type='MCQ',
            options_json={'A': 'Yes', 'B': 'No'},
            correct_answer='B',
        )

        # for_user scoping isolates data strictly
        self.assertEqual(Question.objects.for_user(self.user_a).count(), 1)
        self.assertEqual(Question.objects.for_user(self.user_b).count(), 1)
        self.assertEqual(Question.objects.for_user(None).count(), 0)
        self.assertEqual(RevisionTopic.objects.for_user(self.user_a).count(), 1)

        # Cross-user FK references must fail validation
        with self.assertRaises(ValidationError):
            Question.objects.create(
                user=self.user_b,
                topic=topic_a,
                question_text='Cross-user attempt',
                question_type='MCQ',
                options_json={'A': '1', 'B': '2'},
                correct_answer='A',
            )

        with self.assertRaises(ValidationError):
            QuestionBank.objects.create(
                user=self.user_b,
                topic=topic_a,
                bank_name='Stolen Topic Bank',
            )

        with self.assertRaises(ValidationError):
            RevisionSession.objects.create(
                user=self.user_b,
                session_mode='MIXED',
                topic_ids=[topic_a.revision_topic_id],
            )



import tempfile
from datetime import timedelta

import pymupdf
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APIClient


def _build_qb_pdf_bytes():
    page1_text = (
        "RecallBox Practice Questions\n"
        "Question 1: Which keyword defines a function in Python?\n"
        "A. class\n"
        "B. def\n"
        "C. func\n"
        "D. lambda\n"
        "Answer: B. def\n"
        "Explanation: The def keyword starts a function definition.\n\n"
        "2) What is the time complexity of binary search?\n"
        "(A) O(n)\n"
        "(B) O(n^2)\n"
    )
    page2_text = (
        "(C) O(log n)\n"
        "(D) O(1)\n\n"
        "Q3. Which data structure uses LIFO?\n"
        "A) Queue\n"
        "B) Stack\n"
        "C) Heap\n"
        "D) Tree\n\n"
        "Answer Key:\n"
        "2. C   3. B\n"
    )
    doc = pymupdf.open()
    p1 = doc.new_page()
    p1.insert_text((50, 50), page1_text)
    p2 = doc.new_page()
    p2.insert_text((50, 50), page2_text)
    pdf_bytes = doc.tobytes()
    doc.close()
    return pdf_bytes


class RevisionApiWorkflowTests(TestCase):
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

    def test_case_b_qb_pdf_upload_shared_repository_and_bank_deletion_safety(self):
        # Create Subject & Topic
        subj_res = self.client_a.post('/api/revision/add-subject/', {'name': 'Python'}, format='json')
        self.assertEqual(subj_res.status_code, 201)
        topic_res = self.client_a.post(
            '/api/revision/add-topic/',
            {'subject_name': 'Python', 'topic_name': 'Algorithms'},
            format='json',
        )
        self.assertEqual(topic_res.status_code, 201)
        topic_id = topic_res.data['topic']['revision_topic_id']

        # Case B: Upload Question Bank PDF
        pdf_file = SimpleUploadedFile('python_qb.pdf', _build_qb_pdf_bytes(), content_type='application/pdf')
        up_res = self.client_a.post(
            '/api/revision/upload-qb-pdf/',
            {'file': pdf_file, 'topic_id': topic_id},
            format='multipart',
        )
        self.assertEqual(up_res.status_code, 201)
        self.assertEqual(up_res.data['total_extracted'], 3)
        doc_id = up_res.data['document']['document_id']
        extracted = up_res.data['questions']

        # Create Question Bank and save extracted questions
        bank_res = self.client_a.post(
            '/api/revision/create-bank/',
            {'topic_id': topic_id, 'bank_name': 'Python QB 1', 'document_id': doc_id},
            format='json',
        )
        self.assertEqual(bank_res.status_code, 201)
        bank_id = bank_res.data['bank']['bank_id']

        save_res = self.client_a.post(
            '/api/revision/save-questions/',
            {
                'bank_id': bank_id,
                'questions': [
                    {
                        'topic_id': topic_id,
                        'question_text': q['question_text'],
                        'question_type': 'MCQ',
                        'options_json': q['options'],
                        'correct_answer': q['correct_answer'],
                        'explanation': q['explanation'],
                    }
                    for q in extracted
                ],
            },
            format='json',
        )
        self.assertEqual(save_res.status_code, 201)
        self.assertEqual(save_res.data['total_questions'], 3)

        # Immediately visible in Question Bank common repository
        qb_res = self.client_a.get('/api/question-bank/questions/')
        self.assertEqual(qb_res.status_code, 200)
        self.assertEqual(qb_res.data['total_questions'], 3)
        self.assertEqual(qb_res.data['questions'][0]['source_type'], 'QB_EXTRACTED')

        # Deleting the Question Bank preserves saved questions!
        del_bank = self.client_a.delete(f'/api/revision/delete-bank/{bank_id}/')
        self.assertEqual(del_bank.status_code, 200)
        self.assertEqual(Question.objects.for_user(self.user_a).count(), 3)
        rev_qs = self.client_a.get('/api/revision/get-questions/', {'topic_id': topic_id})
        self.assertEqual(rev_qs.data['total_questions'], 3)

    def test_revision_session_true_false_and_mcq_grading_scheduling_and_mixed(self):
        t1 = RevisionTopic.objects.create(user=self.user_a, subject_name='Python', topic_name='Lists')
        t2 = RevisionTopic.objects.create(user=self.user_a, subject_name='Python', topic_name='Dicts')
        t_sql = RevisionTopic.objects.create(user=self.user_a, subject_name='SQL', topic_name='Joins')

        q_mcq = Question.objects.create(
            user=self.user_a,
            topic=t1,
            question_text='Which method appends to a list?',
            question_type='MCQ',
            options_json={'A': 'push', 'B': 'append', 'C': 'add'},
            correct_answer='B',
        )
        q_tf = Question.objects.create(
            user=self.user_a,
            topic=t2,
            question_text='True or False: Dict keys must be hashable.',
            question_type='True/False',
            options_json=[
                {'letter': 'A', 'text': 'True', 'is_correct': True},
                {'letter': 'B', 'text': 'False', 'is_correct': False},
            ],
            correct_answer='True',
        )

        # Reject mixing topics across different subjects
        bad_mix = self.client_a.post(
            '/api/revision/start-session/',
            {'session_mode': 'MIXED', 'topic_ids': [t1.revision_topic_id, t_sql.revision_topic_id]},
            format='json',
        )
        self.assertEqual(bad_mix.status_code, 400)

        # Start single-subject mixed session
        mix_res = self.client_a.post(
            '/api/revision/start-session/',
            {'session_mode': 'MIXED', 'topic_ids': [t1.revision_topic_id, t2.revision_topic_id]},
            format='json',
        )
        self.assertEqual(mix_res.status_code, 201)
        sess_id = mix_res.data['session']['session_id']

        # Submit wrong MCQ ('A') and right True/False ('A' representing 'True')
        a1 = self.client_a.post(
            '/api/revision/save-answer/',
            {'session': sess_id, 'question': q_mcq.question_id, 'selected_answer': 'A', 'time_taken': 7.0},
            format='json',
        )
        self.assertEqual(a1.status_code, 201)
        self.assertFalse(a1.data['is_correct'])

        a2 = self.client_a.post(
            '/api/revision/save-answer/',
            {'session': sess_id, 'question': q_tf.question_id, 'selected_answer': 'A', 'time_taken': 4.0},
            format='json',
        )
        self.assertEqual(a2.status_code, 201)
        self.assertTrue(a2.data['is_correct'])

        # Complete session updates intervals (0% -> 1 day, 100% -> 7 days)
        comp = self.client_a.post('/api/revision/complete-session/', {'session_id': sess_id}, format='json')
        self.assertEqual(comp.status_code, 200)
        self.assertEqual(len(comp.data['scheduling']['topics_updated']), 2)
        t1.refresh_from_db()
        t2.refresh_from_db()
        self.assertEqual(t1.revision_interval_days, 1)
        self.assertEqual(t2.revision_interval_days, 7)

        # Schedule, smart revision, notifications, history, analytics
        self.assertEqual(self.client_a.get('/api/revision/smart-revision-topics/').status_code, 200)
        self.assertEqual(self.client_a.get('/api/revision/revision-schedule/').status_code, 200)
        self.assertEqual(self.client_a.get('/api/revision/notifications/').status_code, 200)
        hist = self.client_a.get('/api/revision/revision-history/')
        self.assertEqual(hist.status_code, 200)
        self.assertEqual(hist.data['total_sessions'], 1)
        det = self.client_a.get('/api/revision/session-details/', {'session_id': sess_id})
        self.assertEqual(det.status_code, 200)
        self.assertEqual(det.data['total_questions'], 2)
        ana = self.client_a.get('/api/revision/analytics/')
        self.assertEqual(ana.status_code, 200)
        self.assertEqual(ana.data['summary']['overall_accuracy'], 50.0)

    def test_api_ownership_isolation_across_revision_endpoints(self):
        subj_a = Subject.objects.create(user=self.user_a, name='OS')
        topic_a = RevisionTopic.objects.create(user=self.user_a, subject=subj_a, subject_name='OS', topic_name='Locks')
        bank_a = QuestionBank.objects.create(user=self.user_a, topic=topic_a, bank_name='OS Bank')
        q_a = Question.objects.create(
            user=self.user_a,
            topic=topic_a,
            bank=bank_a,
            question_text='What is a mutex?',
            question_type='MCQ',
            options_json={'A': 'Lock', 'B': 'Queue'},
            correct_answer='A',
        )
        sess_a = RevisionSession.objects.create(user=self.user_a, topic=topic_a, session_mode='TOPIC_PRACTICE')

        # User B must receive 404 on every direct resource / bulk endpoint targeting User A's records
        self.assertEqual(self.client_b.delete(f'/api/revision/delete-subject/{subj_a.subject_id}/').status_code, 404)
        self.assertEqual(self.client_b.delete(f'/api/revision/delete-topic/{topic_a.revision_topic_id}/').status_code, 404)
        self.assertEqual(self.client_b.post('/api/revision/create-bank/', {'topic_id': topic_a.revision_topic_id, 'bank_name': 'X'}, format='json').status_code, 404)
        self.assertEqual(self.client_b.get('/api/revision/get-bank-questions/', {'bank_id': bank_a.bank_id}).status_code, 404)
        self.assertEqual(self.client_b.delete(f'/api/revision/delete-bank/{bank_a.bank_id}/').status_code, 404)
        self.assertEqual(
            self.client_b.post(
                '/api/revision/save-questions/',
                {'bank_id': bank_a.bank_id, 'questions': [{'question_text': 'X', 'options': {'A': '1', 'B': '2'}, 'answer': 'A'}]},
                format='json',
            ).status_code,
            404,
        )
        self.assertEqual(self.client_b.get('/api/revision/get-questions/', {'topic_id': topic_a.revision_topic_id}).status_code, 404)
        self.assertEqual(self.client_b.put(f'/api/revision/update-question/{q_a.question_id}/', {'explanation': 'Hacked'}, format='json').status_code, 404)
        self.assertEqual(self.client_b.delete(f'/api/revision/delete-question/{q_a.question_id}/').status_code, 404)
        self.assertEqual(self.client_b.post('/api/revision/start-session/', {'topic_id': topic_a.revision_topic_id, 'session_mode': 'TOPIC_PRACTICE'}, format='json').status_code, 404)
        self.assertEqual(self.client_b.post('/api/revision/save-answer/', {'session': sess_a.session_id, 'question': q_a.question_id, 'selected_answer': 'A', 'time_taken': 1.0}, format='json').status_code, 404)
        self.assertEqual(self.client_b.post('/api/revision/complete-session/', {'session_id': sess_a.session_id}, format='json').status_code, 404)
        self.assertEqual(self.client_b.get('/api/revision/session-details/', {'session_id': sess_a.session_id}).status_code, 404)
        self.assertEqual(self.client_b.get('/api/revision/question-performance/', {'question_id': q_a.question_id}).status_code, 404)
        self.assertEqual(self.client_b.get('/api/revision/topic-performance/', {'topic_id': topic_a.revision_topic_id}).status_code, 404)
        self.assertEqual(self.client_b.get('/api/revision/get-subjects/').data['subjects'], [])
        self.assertEqual(self.client_b.get('/api/revision/revision-history/').data['total_sessions'], 0)


    def test_subject_and_topic_rename_updates_question_snapshots_and_enforces_ownership(self):
        subj_res = self.client_a.post('/api/revision/add-subject/', {'name': 'Math'}, format='json')
        self.assertEqual(subj_res.status_code, 201)
        subject_id = subj_res.data['subject']['subject_id']

        topic_res = self.client_a.post(
            '/api/revision/add-topic/',
            {'subject_id': subject_id, 'topic_name': 'Calc'},
            format='json',
        )
        self.assertEqual(topic_res.status_code, 201)
        topic_id = topic_res.data['topic']['revision_topic_id']

        q = Question.objects.create(
            user=self.user_a,
            topic_id=topic_id,
            question_text='What is d/dx of x^2?',
            question_type='MCQ',
            options_json={'A': 'x', 'B': '2x'},
            correct_answer='B',
        )

        # Rename subject & topic
        upd_s = self.client_a.patch(
            f'/api/revision/update-subject/{subject_id}/',
            {'name': 'Mathematics'},
            format='json',
        )
        self.assertEqual(upd_s.status_code, 200)
        self.assertEqual(upd_s.data['subject']['name'], 'Mathematics')

        upd_t = self.client_a.patch(
            f'/api/revision/update-topic/{topic_id}/',
            {'topic_name': 'Calculus'},
            format='json',
        )
        self.assertEqual(upd_t.status_code, 200)
        self.assertEqual(upd_t.data['topic']['topic_name'], 'Calculus')

        q.refresh_from_db()
        self.assertEqual(q.subject_name, 'Mathematics')
        self.assertEqual(q.topic_name, 'Calculus')

        # Cross-user update blocked with 404
        self.assertEqual(
            self.client_b.patch(f'/api/revision/update-subject/{subject_id}/', {'name': 'Hacked'}, format='json').status_code,
            404,
        )
        self.assertEqual(
            self.client_b.patch(f'/api/revision/update-topic/{topic_id}/', {'topic_name': 'Hacked'}, format='json').status_code,
            404,
        )
