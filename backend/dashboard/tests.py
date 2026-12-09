from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from revision_api.models import AnswerAttempt, Question, RevisionSession, RevisionTopic

User = get_user_model()


class DashboardApiTests(TestCase):
    def setUp(self):
        self.user_a = User.objects.create_user(username='alice', email='alice@example.com', password='Password123!')
        self.user_b = User.objects.create_user(username='bob', email='bob@example.com', password='Password123!')
        self.client_a = APIClient()
        self.client_a.force_authenticate(user=self.user_a)
        self.client_b = APIClient()
        self.client_b.force_authenticate(user=self.user_b)

    def test_dashboard_summary_and_performance_endpoints(self):
        empty_sum = self.client_a.get('/api/dashboard/summary/')
        self.assertEqual(empty_sum.status_code, 200)
        self.assertEqual(empty_sum.data['overall_performance'], 0.0)
        self.assertEqual(empty_sum.data['study_sessions_count'], 0)

        empty_perf = self.client_a.get('/api/dashboard/performance/')
        self.assertEqual(empty_perf.status_code, 200)
        self.assertEqual(empty_perf.data['cards']['tests_attended'], 0)
        self.assertIsNone(empty_perf.data['cards']['average_marks'])
        self.assertEqual(len(empty_perf.data['weekly_activity']['days']), 7)

        now = timezone.now()
        t_over = RevisionTopic.objects.create(
            user=self.user_a,
            subject_name='Python',
            topic_name='Loops',
            last_revised_at=now - timedelta(days=4),
            next_revision_at=now - timedelta(days=2),
            revision_interval_days=2,
        )
        t_up = RevisionTopic.objects.create(
            user=self.user_a,
            subject_name='SQL',
            topic_name='Joins',
            last_revised_at=now,
            next_revision_at=now + timedelta(days=1),
            revision_interval_days=1,
        )

        q1 = Question.objects.create(
            user=self.user_a,
            topic=t_over,
            question_text='What stops a loop early?',
            question_type='MCQ',
            options_json={'A': 'break', 'B': 'pass'},
            correct_answer='A',
        )
        q2 = Question.objects.create(
            user=self.user_a,
            topic=t_up,
            question_text='True or False: INNER JOIN returns matching rows.',
            question_type='TRUE_FALSE',
            options_json={'A': 'True', 'B': 'False'},
            correct_answer='True',
        )

        sess = RevisionSession.objects.create(
            user=self.user_a,
            topic=t_over,
            subject_name='Python',
            session_mode='TOPIC_PRACTICE',
            status='COMPLETED',
            ended_at=now,
        )
        AnswerAttempt.objects.create(
            user=self.user_a,
            session=sess,
            question=q1,
            selected_answer='B',
            time_taken=6.0,
        )
        AnswerAttempt.objects.create(
            user=self.user_a,
            session=sess,
            question=q2,
            selected_answer='A',
            time_taken=4.0,
        )

        sum_res = self.client_a.get('/api/dashboard/summary/')
        self.assertEqual(sum_res.status_code, 200)
        self.assertEqual(len(sum_res.data['pending_revisions']), 1)
        self.assertEqual(sum_res.data['pending_revisions'][0]['label'], '2 days ago')
        self.assertEqual(len(sum_res.data['upcoming_revisions']), 1)
        self.assertEqual(sum_res.data['upcoming_revisions'][0]['label'], 'Tomorrow')
        self.assertEqual(sum_res.data['overall_performance'], 50.0)
        self.assertEqual(sum_res.data['study_sessions_count'], 1)
        self.assertEqual(sum_res.data['active_subjects_count'], 2)
        self.assertEqual(sum_res.data['total_questions_count'], 2)

        perf_res = self.client_a.get('/api/dashboard/performance/')
        self.assertEqual(perf_res.status_code, 200)
        self.assertEqual(perf_res.data['cards']['tests_attended'], 1)
        self.assertEqual(perf_res.data['cards']['average_marks'], 50.0)
        self.assertEqual(perf_res.data['cards']['accuracy'], 50.0)
        self.assertEqual(sum(perf_res.data['weekly_activity']['sessions']), 1)
        self.assertEqual(len(perf_res.data['test_analysis']), 1)
        self.assertEqual(perf_res.data['insights']['continue_learning'][0]['topic_name'], 'Loops')
        self.assertEqual(perf_res.data['insights']['main_focus'][0]['topic_name'], 'Loops')

        bob_sum = self.client_b.get('/api/dashboard/summary/')
        self.assertEqual(bob_sum.data['active_subjects_count'], 0)
        self.assertEqual(bob_sum.data['total_questions_count'], 0)
