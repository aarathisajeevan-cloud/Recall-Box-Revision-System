import os
import tempfile
from datetime import timedelta

import pymupdf
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from revision.pdf_question_extractor import extract_pdf_text, parse_questions
from .models import AnswerAttempt, Question, QuestionBank, RevisionSession, RevisionTopic


class RevisionModuleTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user_id = 1

    def _create_topic_with_questions(self, subject_name="Python", topic_name="Functions", count=2):
        topic = RevisionTopic.objects.create(
            user_id=self.user_id,
            subject_name=subject_name,
            topic_name=topic_name,
        )
        bank = QuestionBank.objects.create(
            topic_id=topic.revision_topic_id,
            bank_name=f"{topic_name} Bank",
        )
        questions = []
        for idx in range(1, count + 1):
            q = Question.objects.create(
                topic_id=topic.revision_topic_id,
                bank=bank,
                question_text=f"{topic_name} Question {idx}?",
                question_type="MCQ",
                options_json={"A": "Opt A", "B": "Opt B", "C": "Opt C", "D": "Opt D"},
                correct_answer="B",
                explanation=f"Explanation {idx}",
            )
            questions.append(q)
        return topic, bank, questions

    # 1. Topic & Question Bank Management
    def test_topic_and_bank_crud_flow(self):
        res = self.client.post(
            "/api/revision/add-topic/",
            {"user_id": self.user_id, "subject_name": "Databases", "topic_name": "SQL Joins"},
            format="json",
        )
        self.assertEqual(res.status_code, 201)
        topic_id = res.data["topic"]["revision_topic_id"]

        subj_res = self.client.get("/api/revision/get-subjects/", {"user_id": self.user_id})
        self.assertEqual(subj_res.status_code, 200)
        self.assertIn("Databases", subj_res.data["subjects"])

        bank_res = self.client.post(
            "/api/revision/create-bank/",
            {"topic_id": topic_id, "bank_name": "SQL Basics"},
            format="json",
        )
        self.assertEqual(bank_res.status_code, 201)
        bank_id = bank_res.data["bank"]["bank_id"]

        save_res = self.client.post(
            "/api/revision/save-questions/",
            {
                "bank_id": bank_id,
                "questions": [
                    {
                        "topic_id": topic_id,
                        "question_text": "Which SQL keyword retrieves rows?",
                        "question_type": "MCQ",
                        "options_json": {"A": "INSERT", "B": "SELECT", "C": "DROP", "D": "ALTER"},
                        "correct_answer": "B",
                        "explanation": "SELECT retrieves data.",
                    }
                ],
            },
            format="json",
        )
        self.assertEqual(save_res.status_code, 201)
        q_id = save_res.data["questions"][0]["question_id"]

        upd_res = self.client.put(
            f"/api/revision/update-question/{q_id}/",
            {"explanation": "SELECT queries rows from tables."},
            format="json",
        )
        self.assertEqual(upd_res.status_code, 200)
        self.assertEqual(upd_res.data["question"]["explanation"], "SELECT queries rows from tables.")

        del_q = self.client.delete(f"/api/revision/delete-question/{q_id}/")
        self.assertEqual(del_q.status_code, 200)

        del_b = self.client.delete(f"/api/revision/delete-bank/{bank_id}/")
        self.assertEqual(del_b.status_code, 200)

    # 2. Question-Level & Smart Topic Prioritisation + Session Lifecycle
    def test_session_prioritisation_and_smart_scheduling(self):
        topic, _, questions = self._create_topic_with_questions(count=2)
        q1, q2 = questions

        # Before any attempts, both questions should be NORMAL
        q_res = self.client.get(
            "/api/revision/get-questions/",
            {"topic_id": topic.revision_topic_id, "user_id": self.user_id},
        )
        self.assertEqual(q_res.status_code, 200)
        self.assertEqual(q_res.data["total_questions"], 2)
        self.assertEqual(q_res.data["questions"][0]["priority"], "NORMAL")

        # Start session
        s_res = self.client.post(
            "/api/revision/start-session/",
            {"user_id": self.user_id, "topic_id": topic.revision_topic_id, "session_mode": "TOPIC_PRACTICE"},
            format="json",
        )
        self.assertEqual(s_res.status_code, 201)
        session_id = s_res.data["session"]["session_id"]

        # Answer q1 incorrectly, q2 correctly -> 50% accuracy (interval = 3 days)
        a1 = self.client.post(
            "/api/revision/save-answer/",
            {
                "user_id": self.user_id,
                "session": session_id,
                "question": q1.question_id,
                "selected_answer": "A",
                "time_taken": 12.5,
            },
            format="json",
        )
        self.assertEqual(a1.status_code, 201)
        self.assertFalse(a1.data["is_correct"])

        a2 = self.client.post(
            "/api/revision/save-answer/",
            {
                "user_id": self.user_id,
                "session": session_id,
                "question": q2.question_id,
                "selected_answer": "B",
                "time_taken": 8.0,
            },
            format="json",
        )
        self.assertEqual(a2.status_code, 201)
        self.assertTrue(a2.data["is_correct"])

        # Priority updates dynamically: q1 should now be HIGH and ranked before q2 (LOW)
        q_res_after = self.client.get(
            "/api/revision/get-questions/",
            {"topic_id": topic.revision_topic_id, "user_id": self.user_id},
        )
        self.assertEqual(q_res_after.data["questions"][0]["question_id"], q1.question_id)
        self.assertEqual(q_res_after.data["questions"][0]["priority"], "HIGH")
        self.assertEqual(q_res_after.data["questions"][1]["priority"], "LOW")

        # Complete session -> updates last_revised_at, next_revision_at, interval=3
        comp = self.client.post(
            "/api/revision/complete-session/",
            {"session_id": session_id},
            format="json",
        )
        self.assertEqual(comp.status_code, 200)
        self.assertEqual(comp.data["scheduling"]["revision_interval_days"], 3)

        topic.refresh_from_db()
        self.assertIsNotNone(topic.last_revised_at)
        self.assertEqual(topic.revision_interval_days, 3)

        # History & details
        hist = self.client.get("/api/revision/revision-history/", {"user_id": self.user_id})
        self.assertEqual(hist.status_code, 200)
        self.assertEqual(hist.data["total_sessions"], 1)
        self.assertEqual(hist.data["history"][0]["accuracy"], 50.0)

        det = self.client.get("/api/revision/session-details/", {"session_id": session_id})
        self.assertEqual(det.status_code, 200)
        self.assertEqual(det.data["total_questions"], 2)

    # 3. Complete Revision Schedule (Overdue, Due Today, Upcoming, Not Scheduled)
    def test_revision_schedule_all_categories(self):
        now = timezone.now()

        overdue_topic, _, _ = self._create_topic_with_questions("OS", "Deadlocks", count=1)
        overdue_topic.last_revised_at = now - timedelta(days=5)
        overdue_topic.next_revision_at = now - timedelta(days=2)
        overdue_topic.revision_interval_days = 3
        overdue_topic.save()

        due_today_topic, _, _ = self._create_topic_with_questions("OS", "Scheduling", count=1)
        due_today_topic.last_revised_at = now - timedelta(days=1)
        due_today_topic.next_revision_at = now
        due_today_topic.revision_interval_days = 1
        due_today_topic.save()

        upcoming_topic, _, _ = self._create_topic_with_questions("DBMS", "Normalization", count=2)
        upcoming_topic.last_revised_at = now
        upcoming_topic.next_revision_at = now + timedelta(days=4)
        upcoming_topic.revision_interval_days = 4
        upcoming_topic.save()

        unscheduled_topic, _, _ = self._create_topic_with_questions("DBMS", "Indexing", count=1)

        res = self.client.get("/api/revision/revision-schedule/", {"user_id": self.user_id})
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data["due_count"], 2)
        self.assertEqual(res.data["upcoming_count"], 1)
        self.assertEqual(res.data["unscheduled_count"], 1)

        due_statuses = {item["topic_id"]: item for item in res.data["due_topics"]}
        self.assertEqual(due_statuses[overdue_topic.revision_topic_id]["status"], "OVERDUE")
        self.assertEqual(due_statuses[overdue_topic.revision_topic_id]["days_overdue"], 2)
        self.assertEqual(due_statuses[due_today_topic.revision_topic_id]["status"], "DUE TODAY")
        self.assertEqual(due_statuses[due_today_topic.revision_topic_id]["days_overdue"], 0)

        self.assertEqual(res.data["upcoming_topics"][0]["status"], "UPCOMING")
        self.assertEqual(res.data["upcoming_topics"][0]["days_until_due"], 4)
        self.assertEqual(res.data["unscheduled_topics"][0]["status"], "NOT SCHEDULED")
        self.assertEqual(res.data["unscheduled_topics"][0]["topic_id"], unscheduled_topic.revision_topic_id)

    # 4. Analytics Dashboard Endpoint
    def test_analytics_dashboard_aggregations(self):
        # Empty state
        empty_res = self.client.get("/api/revision/analytics/", {"user_id": self.user_id})
        self.assertEqual(empty_res.status_code, 200)
        self.assertEqual(empty_res.data["summary"]["total_questions_attempted"], 0)
        self.assertEqual(empty_res.data["summary"]["overall_accuracy"], 0.0)

        t1, _, q_list1 = self._create_topic_with_questions("Python", "Loops", count=2)
        t2, _, q_list2 = self._create_topic_with_questions("SQL", "Joins", count=1)

        s1 = RevisionSession.objects.create(
            user_id=self.user_id, topic_id=t1.revision_topic_id, session_mode="TOPIC_PRACTICE", status="COMPLETED"
        )
        s1.ended_at = s1.started_at + timedelta(seconds=30)
        s1.save()

        AnswerAttempt.objects.create(
            user_id=self.user_id, session=s1, question=q_list1[0], selected_answer="B", is_correct=True, time_taken=10.0
        )
        AnswerAttempt.objects.create(
            user_id=self.user_id, session=s1, question=q_list1[1], selected_answer="A", is_correct=False, time_taken=20.0
        )

        s2 = RevisionSession.objects.create(
            user_id=self.user_id, topic_id=t2.revision_topic_id, session_mode="SCHEDULED", status="COMPLETED"
        )
        s2.ended_at = s2.started_at + timedelta(seconds=15)
        s2.save()
        AnswerAttempt.objects.create(
            user_id=self.user_id, session=s2, question=q_list2[0], selected_answer="B", is_correct=True, time_taken=15.0
        )

        res = self.client.get("/api/revision/analytics/", {"user_id": self.user_id})
        self.assertEqual(res.status_code, 200)
        summary = res.data["summary"]
        self.assertEqual(summary["total_subjects"], 2)
        self.assertEqual(summary["total_topics"], 2)
        self.assertEqual(summary["total_questions_available"], 3)
        self.assertEqual(summary["total_questions_attempted"], 3)
        self.assertEqual(summary["correct_answers"], 2)
        self.assertEqual(summary["incorrect_answers"], 1)
        self.assertEqual(summary["overall_accuracy"], 66.7)
        self.assertEqual(summary["completed_sessions"], 2)
        self.assertEqual(len(res.data["subject_performance"]), 2)
        self.assertEqual(len(res.data["topic_performance"]), 2)
        self.assertEqual(len(res.data["performance_trends"]), 2)

    # 5. Notifications & Reminders Endpoint
    def test_revision_notifications_categorization(self):
        now = timezone.now()

        t_over, _, _ = self._create_topic_with_questions("Math", "Calculus", count=1)
        t_over.next_revision_at = now - timedelta(days=3)
        t_over.save()

        t_today, _, _ = self._create_topic_with_questions("Math", "Algebra", count=1)
        t_today.next_revision_at = now
        t_today.save()

        t_soon, _, _ = self._create_topic_with_questions("Physics", "Optics", count=1)
        t_soon.next_revision_at = now + timedelta(days=2)
        t_soon.save()

        # Far future (> 7 days) should not trigger upcoming alert
        t_far, _, _ = self._create_topic_with_questions("Physics", "Waves", count=1)
        t_far.next_revision_at = now + timedelta(days=12)
        t_far.save()

        res = self.client.get("/api/revision/notifications/", {"user_id": self.user_id})
        self.assertEqual(res.status_code, 200)
        counts = res.data["counts"]
        self.assertEqual(counts["overdue_count"], 1)
        self.assertEqual(counts["due_today_count"], 1)
        self.assertEqual(counts["upcoming_count"], 1)
        self.assertEqual(counts["urgent_count"], 2)
        self.assertEqual(counts["total_alerts"], 3)
        self.assertEqual(res.data["overdue"][0]["days_overdue"], 3)
        self.assertEqual(res.data["upcoming"][0]["days_until_due"], 2)

    # 6. PDF Extraction Accuracy (PyMuPDF + Parser)
    def test_pdf_extraction_with_pymupdf_and_answer_key(self):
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

        with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp:
            pdf_path = tmp.name

        try:
            doc = pymupdf.open()
            p1 = doc.new_page()
            p1.insert_text((50, 50), page1_text)
            p2 = doc.new_page()
            p2.insert_text((50, 50), page2_text)
            doc.save(pdf_path)
            doc.close()

            extracted = extract_pdf_text(pdf_path)
            self.assertTrue(extracted["success"])

            questions = parse_questions(extracted["text"])
            self.assertEqual(len(questions), 3)

            self.assertEqual(questions[0]["correct_answer"], "B")
            self.assertIn("def keyword", questions[0]["explanation"])

            # Cross-page question 2 should not contain "--- Page 2 ---"
            self.assertEqual(len(questions[1]["options"]), 4)
            self.assertEqual(questions[1]["options"]["C"], "O(log n)")
            self.assertEqual(questions[1]["correct_answer"], "C")

            # Last question should not absorb the Answer Key block
            self.assertEqual(questions[2]["options"]["D"], "Tree")
            self.assertEqual(questions[2]["correct_answer"], "B")
        finally:
            if os.path.exists(pdf_path):
                os.remove(pdf_path)

    # 7. Mixed Revision (Multiple Topics within One Subject Only)
    def test_mixed_revision_single_subject_multi_topic(self):
        t_py1, _, q_py1 = self._create_topic_with_questions("Python", "Lists", count=2)
        t_py2, _, q_py2 = self._create_topic_with_questions("Python", "Dictionaries", count=2)
        t_sql, _, _ = self._create_topic_with_questions("SQL", "Joins", count=1)

        # Reject mixing topics across different subjects
        bad_res = self.client.post(
            "/api/revision/start-session/",
            {
                "user_id": self.user_id,
                "session_mode": "MIXED",
                "topic_ids": [t_py1.revision_topic_id, t_sql.revision_topic_id],
            },
            format="json",
        )
        self.assertEqual(bad_res.status_code, 400)

        # Fetch combined questions for Python topics
        q_res = self.client.get(
            "/api/revision/get-questions/",
            {
                "topic_ids": f"{t_py1.revision_topic_id},{t_py2.revision_topic_id}",
                "user_id": self.user_id,
            },
        )
        self.assertEqual(q_res.status_code, 200)
        self.assertEqual(q_res.data["total_questions"], 4)
        returned_topics = {q["topic_name"] for q in q_res.data["questions"]}
        self.assertEqual(returned_topics, {"Lists", "Dictionaries"})

        # Start MIXED session within Python
        s_res = self.client.post(
            "/api/revision/start-session/",
            {
                "user_id": self.user_id,
                "session_mode": "MIXED",
                "topic_ids": [t_py1.revision_topic_id, t_py2.revision_topic_id],
            },
            format="json",
        )
        self.assertEqual(s_res.status_code, 201)
        self.assertEqual(s_res.data["session"]["subject_name"], "Python")
        session_id = s_res.data["session"]["session_id"]

        # Answer 1 question from Lists (wrong -> 0% -> 1 day) and 1 from Dictionaries (correct -> 100% -> 7 days)
        self.client.post(
            "/api/revision/save-answer/",
            {
                "user_id": self.user_id,
                "session": session_id,
                "question": q_py1[0].question_id,
                "selected_answer": "A",
                "time_taken": 5.0,
            },
            format="json",
        )
        self.client.post(
            "/api/revision/save-answer/",
            {
                "user_id": self.user_id,
                "session": session_id,
                "question": q_py2[0].question_id,
                "selected_answer": "B",
                "time_taken": 4.0,
            },
            format="json",
        )

        comp = self.client.post(
            "/api/revision/complete-session/",
            {"session_id": session_id},
            format="json",
        )
        self.assertEqual(comp.status_code, 200)
        self.assertEqual(len(comp.data["scheduling"]["topics_updated"]), 2)

        t_py1.refresh_from_db()
        t_py2.refresh_from_db()
        self.assertEqual(t_py1.revision_interval_days, 1)
        self.assertEqual(t_py2.revision_interval_days, 7)

        hist = self.client.get("/api/revision/revision-history/", {"user_id": self.user_id})
        self.assertEqual(hist.status_code, 200)
        self.assertIn("Python:", hist.data["history"][0]["topic_name"])
