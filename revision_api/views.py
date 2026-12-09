from django.shortcuts import render
from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework import status
from django.db import transaction
from .serializers import (QuestionBankSerializer, RevisionSessionSerializer,QuestionSerializer,AnswerAttemptSerializer,RevisionTopicSerializer)
from .models import RevisionSession, Question, AnswerAttempt, RevisionTopic, QuestionBank
from django.utils import timezone
from django.db.models import Count, Avg, Q
from datetime import timedelta


# ---------------- QUESTION PRIORITY ALGORITHM ----------------

def calculate_question_priority(user_id, question_id):

    # Get all attempts for this question by the user
    attempts = AnswerAttempt.objects.filter(
        user_id=user_id,
        question_id=question_id
    ).order_by('-attempted_at')

    total_attempts = attempts.count()

    # ----------------------------------
    # 1. NEVER ATTEMPTED
    # ----------------------------------

    if total_attempts == 0:
        return {
            "priority": "NORMAL",
            "reason": "Not attempted yet",
            "priority_score": 0,
            "total_attempts": 0,
            "correct_attempts": 0,
            "incorrect_attempts": 0,
            "accuracy": 0,
            "average_time": 0
        }

    # ----------------------------------
    # 2. PERFORMANCE CALCULATIONS
    # ----------------------------------

    correct_attempts = attempts.filter(
        is_correct=True
    ).count()

    incorrect_attempts = attempts.filter(
        is_correct=False
    ).count()

    accuracy = (
        correct_attempts / total_attempts
    ) * 100

    average_time = attempts.aggregate(
        Avg('time_taken')
    )['time_taken__avg'] or 0

    latest_attempt = attempts.first()

    # ----------------------------------
    # 3. PRIORITY SCORE CALCULATION
    # ----------------------------------

    priority_score = 0

    # Incorrect attempts
    priority_score += incorrect_attempts * 5

    # Low accuracy
    if accuracy < 30:
        priority_score += 30

    elif accuracy < 50:
        priority_score += 20

    elif accuracy < 70:
        priority_score += 10

    # Latest attempt incorrect
    if not latest_attempt.is_correct:
        priority_score += 25

    # Latest attempt correct
    else:
        priority_score -= 10

    # Multiple incorrect attempts
    if incorrect_attempts >= 3:
        priority_score += 15

    # ----------------------------------
    # 4. PRIORITY CLASSIFICATION
    # ----------------------------------

    if not latest_attempt.is_correct:
        priority = "HIGH"
        reason = "Latest attempt was incorrect"

    elif accuracy < 50 and total_attempts >= 2:
        priority = "HIGH"
        reason = "Low overall accuracy"

    elif incorrect_attempts > 0:
        priority = "MEDIUM"
        reason = "Inconsistent performance"

    elif average_time > 30:
        priority = "MEDIUM"
        reason = "Correct answers but slow response"

    else:
        priority = "LOW"
        reason = "Consistently answered correctly"

    # ----------------------------------
    # 5. RETURN RESULTS
    # ----------------------------------

    return {
        "priority": priority,
        "reason": reason,
        "priority_score": max(priority_score, 0),
        "total_attempts": total_attempts,
        "correct_attempts": correct_attempts,
        "incorrect_attempts": incorrect_attempts,
        "accuracy": round(accuracy, 2),
        "average_time": round(average_time, 2)
    }
# ---------------- SMART REVISION ALGORITHM ----------------

def calculate_accuracy_score(accuracy):
    """Calculate score based on overall accuracy (30 points)."""

    if accuracy <= 30:
        return 30
    elif accuracy <= 50:
        return 25
    elif accuracy <= 65:
        return 20
    elif accuracy <= 75:
        return 12
    elif accuracy <= 90:
        return 5
    else:
        return 0


def calculate_recent_accuracy_score(accuracy):
    """Calculate score based on recent accuracy (35 points)."""

    if accuracy <= 30:
        return 35
    elif accuracy <= 50:
        return 30
    elif accuracy <= 65:
        return 24
    elif accuracy <= 75:
        return 15
    elif accuracy <= 90:
        return 7
    else:
        return 0


def calculate_recency_score(days_since_revision):
    """Calculate score based on revision recency (20 points)."""

    if days_since_revision is None:
        return 20

    if days_since_revision > 14:
        return 20
    elif days_since_revision >= 7:
        return 15
    elif days_since_revision >= 3:
        return 10
    elif days_since_revision >= 1:
        return 5
    else:
        return 0


def calculate_frequency_score(total_attempts):
    """Calculate score based on practice frequency (10 points)."""

    if total_attempts == 0:
        return 10
    elif total_attempts <= 3:
        return 8
    elif total_attempts <= 5:
        return 5
    elif total_attempts <= 10:
        return 3
    else:
        return 0


def calculate_topic_status_score(total_attempts, incorrect_attempts):
    """Calculate score based on topic status (5 points)."""

    if total_attempts == 0:
        return 5
    elif incorrect_attempts > 0:
        return 3
    else:
        return 0



def calculate_smart_revision_score(user_id, topic_id):
    """
    Calculate Smart Revision priority score for a topic.
    Maximum score: 100
    """

    # Get all attempts for this topic
    attempts = AnswerAttempt.objects.filter(
        user_id=user_id,
        question__topic_id=topic_id
    ).order_by('-attempted_at')

    total_attempts = attempts.count()

    # ----------------------------------
    # 1. OVERALL PERFORMANCE
    # ----------------------------------

    correct_attempts = attempts.filter(
        is_correct=True
    ).count()

    incorrect_attempts = attempts.filter(
        is_correct=False
    ).count()

    overall_accuracy = 0

    if total_attempts > 0:
        overall_accuracy = (
            correct_attempts / total_attempts
        ) * 100

    overall_score = calculate_accuracy_score(
        overall_accuracy
    )

    # ----------------------------------
    # 2. RECENT PERFORMANCE
    # ----------------------------------

    recent_attempts = attempts[:10]

    recent_total = len(recent_attempts)

    recent_correct = sum(
        1 for attempt in recent_attempts
        if attempt.is_correct
    )

    recent_accuracy = 0

    if recent_total > 0:
        recent_accuracy = (
            recent_correct / recent_total
        ) * 100

    recent_score = calculate_recent_accuracy_score(
        recent_accuracy
    )

    # ----------------------------------
    # 3. REVISION RECENCY
    # ----------------------------------

    last_revision = RevisionSession.objects.filter(
        user_id=user_id,
        topic_id=topic_id,
        status='COMPLETED'
    ).order_by('-ended_at').first()

    days_since_revision = None

    if last_revision and last_revision.ended_at:

        days_since_revision = (
            timezone.now() - last_revision.ended_at
        ).days

    recency_score = calculate_recency_score(
        days_since_revision
    )

    # ----------------------------------
    # 4. PRACTICE FREQUENCY
    # ----------------------------------

    frequency_score = calculate_frequency_score(
        total_attempts
    )

    # ----------------------------------
    # 5. TOPIC STATUS
    # ----------------------------------

    topic_status_score = calculate_topic_status_score(
        total_attempts,
        incorrect_attempts
    )

    # ----------------------------------
    # FINAL PRIORITY SCORE
    # ----------------------------------

    priority_score = (
        overall_score
        + recent_score
        + recency_score
        + frequency_score
        + topic_status_score
    )

    # ----------------------------------
    # PRIORITY CLASSIFICATION
    # ----------------------------------
# Determine revision priority
    if recent_accuracy < 40 and total_attempts > 0:
        revision_priority = "HIGH"

    elif priority_score >= 70:
        revision_priority = "HIGH"

    elif priority_score >= 40:
        revision_priority = "MEDIUM"

    else:
        revision_priority = "LOW"

    # ----------------------------------
    # PERFORMANCE LEVEL
    # ----------------------------------

    if total_attempts == 0:
        performance_level = "NOT_ATTEMPTED"

    elif overall_accuracy < 50:
        performance_level = "WEAK"

    elif overall_accuracy < 75:
        performance_level = "AVERAGE"

    else:
        performance_level = "STRONG"

    # ----------------------------------
    # RETURN RESULTS
    # ----------------------------------

    return {
        "topic_id": topic_id,
        "total_attempts": total_attempts,
        "correct_attempts": correct_attempts,
        "incorrect_attempts": incorrect_attempts,

        "overall_accuracy": round(
            overall_accuracy, 2
        ),

        "recent_accuracy": round(
            recent_accuracy, 2
        ),

        "recent_attempts": recent_total,

        "days_since_revision": days_since_revision,

        "performance_level": performance_level,

        "priority_score": priority_score,

        "revision_priority": revision_priority,

        "score_breakdown": {
            "overall_accuracy": overall_score,
            "recent_accuracy": recent_score,
            "revision_recency": recency_score,
            "practice_frequency": frequency_score,
            "topic_status": topic_status_score
        }
    }


# ---------------- SMART REVISION TOPIC RANKING ----------------

@api_view(['GET'])
def smart_revision_topics(request):

    user_id = request.query_params.get('user_id')

    if not user_id:
        return Response(
            {"error": "User ID is required"},
            status=status.HTTP_400_BAD_REQUEST
        )

    # Get all topics belonging to the user
    topics = RevisionTopic.objects.filter(
        user_id=user_id
    )

    topic_results = []

    for topic in topics:

        # Calculate priority score for each topic
        performance = calculate_smart_revision_score(
            user_id,
            topic.revision_topic_id
        )

        # Add topic information
        performance["subject_name"] = topic.subject_name
        performance["topic_name"] = topic.topic_name

        # Check question availability
        available_questions = Question.objects.filter(
            topic_id=topic.revision_topic_id,
            is_active=True
        ).count()

        performance["available_questions"] = available_questions

        topic_results.append(performance)

    # Sort by priority score (highest first)
    topic_results.sort(
        key=lambda topic: (
            topic["priority_score"],
            -topic["overall_accuracy"]
        ),
        reverse=True
    )

    return Response(
        {
            "total_topics": len(topic_results),
            "topics": topic_results
        },
        status=status.HTTP_200_OK
    )




@api_view(['POST'])
def start_revision_session(request):

    data = request.data.copy() if hasattr(request.data, 'copy') else dict(request.data)

    topic_ids = data.get('topic_ids')
    if data.get('session_mode') == 'MIXED' and topic_ids is not None:
        if not isinstance(topic_ids, list) or len(topic_ids) == 0:
            return Response(
                {"error": "At least one topic ID is required for mixed revision"},
                status=status.HTTP_400_BAD_REQUEST
            )
        try:
            clean_ids = [int(tid) for tid in topic_ids]
        except (TypeError, ValueError):
            return Response(
                {"error": "Invalid topic_ids format"},
                status=status.HTTP_400_BAD_REQUEST
            )

        user_id = data.get('user_id')
        topics = RevisionTopic.objects.filter(revision_topic_id__in=clean_ids)
        if user_id is not None:
            topics = topics.filter(user_id=user_id)

        subject_names = set(topics.values_list('subject_name', flat=True))
        if topics.count() != len(set(clean_ids)):
            return Response(
                {"error": "One or more selected topics were not found"},
                status=status.HTTP_404_NOT_FOUND
            )
        if len(subject_names) > 1:
            return Response(
                {"error": "Mixed revision topics must belong to the same subject"},
                status=status.HTTP_400_BAD_REQUEST
            )

        data['topic_ids'] = clean_ids
        if not data.get('subject_name') and subject_names:
            data['subject_name'] = next(iter(subject_names))

    serializer = RevisionSessionSerializer(data=data)

    if serializer.is_valid():
        session = serializer.save()

        return Response(
            {
                "message": "Revision session started successfully",
                "session": RevisionSessionSerializer(session).data
            },
            status=status.HTTP_201_CREATED
        )

    return Response(
        serializer.errors,
        status=status.HTTP_400_BAD_REQUEST
    )

@api_view(['POST'])
def save_questions(request):

    questions_data = request.data.get('questions', [])

    if not questions_data:
        return Response(
            {"error": "No questions provided"},
            status=status.HTTP_400_BAD_REQUEST
        )

    bank_id = request.data.get('bank_id')

    if not bank_id:
        return Response(
            {"error": "Question Bank ID is required"},
            status=status.HTTP_400_BAD_REQUEST
        )

    bank = QuestionBank.objects.filter(
        bank_id=bank_id
    ).first()

    if not bank:
        return Response(
            {"error": "Question Bank not found"},
            status=status.HTTP_404_NOT_FOUND
        )

    for question in questions_data:
        question['bank'] = bank.bank_id

        try:
            q_topic_id = int(question.get('topic_id', 0))
        except (TypeError, ValueError):
            return Response(
                {"error": "Invalid topic ID in question data"},
                status=status.HTTP_400_BAD_REQUEST
            )

        if q_topic_id != bank.topic_id:
            return Response(
                {"error": "Question topic does not match bank topic"},
                status=status.HTTP_400_BAD_REQUEST
            )

    serializer = QuestionSerializer(
        data=questions_data,
        many=True
    )

    if serializer.is_valid():

        with transaction.atomic():
            saved_questions = serializer.save()

        return Response(
            {
                "message": "Questions saved successfully",
                "total_questions": len(saved_questions),
                "questions": QuestionSerializer(
                    saved_questions,
                    many=True
                ).data
            },
            status=status.HTTP_201_CREATED
        )

    return Response(
        serializer.errors,
        status=status.HTTP_400_BAD_REQUEST
    )


import random
import re


@api_view(['GET'])
def get_questions(request):

    topic_id = request.query_params.get('topic_id')
    topic_ids_param = request.query_params.get('topic_ids')

    topic_id_list = []
    if topic_ids_param:
        try:
            topic_id_list = [int(t.strip()) for t in topic_ids_param.split(',') if t.strip()]
        except ValueError:
            return Response(
                {"error": "Invalid topic_ids parameter"},
                status=status.HTTP_400_BAD_REQUEST
            )
    elif topic_id:
        try:
            topic_id_list = [int(topic_id)]
        except ValueError:
            return Response(
                {"error": "Invalid topic_id parameter"},
                status=status.HTTP_400_BAD_REQUEST
            )

    if not topic_id_list:
        return Response(
            {"error": "Topic ID is required"},
            status=status.HTTP_400_BAD_REQUEST
        )

    topic_name_map = dict(
        RevisionTopic.objects.filter(
            revision_topic_id__in=topic_id_list
        ).values_list('revision_topic_id', 'topic_name')
    )

    questions = Question.objects.filter(
        topic_id__in=topic_id_list,
        is_active=True
    )

    unique_questions = []
    seen_questions = set()

    for question in questions:

        # Normalize question text
        normalized_text = re.sub(
            r'\s+',
            ' ',
            question.question_text.lower().strip()
        )

        # Remove punctuation for comparison
        normalized_text = re.sub(
            r'[^\w\s]',
            '',
            normalized_text
        )

        if normalized_text not in seen_questions:

            seen_questions.add(normalized_text)
            unique_questions.append(question)

    # ----------------------------------
    # QUESTION PRIORITY CALCULATION
    # ----------------------------------

    priority_order = {
        "HIGH": 1,
        "MEDIUM": 2,
        "NORMAL": 3,
        "LOW": 4
    }

    prioritized_questions = []

    user_id = request.query_params.get('user_id')

    for question in unique_questions:

        # Calculate question priority
        performance = calculate_question_priority(
            user_id,
            question.question_id
        )

        # Store question and its priority information
        prioritized_questions.append({
            "question": question,
            "priority": performance["priority"],
            "priority_reason": performance["reason"],
            "performance": performance
        })


# ----------------------------------
# MIX & SORT QUESTIONS BY PRIORITY AND SCORE
# ----------------------------------

    if len(topic_id_list) > 1:
        random.shuffle(prioritized_questions)

    prioritized_questions.sort(
        key=lambda item: (
            priority_order.get(item["priority"], 5),
            -item["performance"]["priority_score"]
        )
    )


    # ----------------------------------
    # SERIALIZE QUESTIONS
    # ----------------------------------

    questions_data = []

    for item in prioritized_questions:

        question_data = QuestionSerializer(
            item["question"]
        ).data

        question_data["topic_name"] = topic_name_map.get(
            item["question"].topic_id,
            "Unknown Topic"
        )

       # Add priority information
        question_data["priority"] = item["priority"]
        question_data["priority_reason"] = item["priority_reason"]

        # Add priority score
        question_data["priority_score"] = item["performance"]["priority_score"]

        # Add performance details
        question_data["performance"] = item["performance"]

        questions_data.append(question_data)


    return Response({
        "total_questions": len(questions_data),
        "questions": questions_data
    }, status=status.HTTP_200_OK)



@api_view(['POST'])
def save_answer_attempt(request):

    data = request.data.copy()

    session_id = data.get('session')
    question_id = data.get('question')
    selected_answer = data.get('selected_answer', '').strip()
    time_taken = data.get('time_taken')

    if not session_id or not question_id or not selected_answer or time_taken is None:
        return Response(
            {"error": "Required answer details are missing"},
            status=status.HTTP_400_BAD_REQUEST
        )

    question = Question.objects.filter(
        question_id=question_id,
        is_active=True
    ).first()

    if not question:
        return Response(
            {"error": "Question not found"},
            status=status.HTTP_404_NOT_FOUND
        )

    if question.question_type == 'MCQ':
        correct_answer = question.correct_answer.strip().upper()[0]
        selected = selected_answer.upper()[0]
        data['is_correct'] = selected == correct_answer
    else:
        data['is_correct'] = (
            selected_answer.strip().lower()
            == question.correct_answer.strip().lower()
        )

    serializer = AnswerAttemptSerializer(data=data)

    if serializer.is_valid():
        attempt = serializer.save()

        return Response(
            {
                "message": "Answer saved successfully",
                "is_correct": attempt.is_correct,
                "attempt": AnswerAttemptSerializer(attempt).data
            },
            status=status.HTTP_201_CREATED
        )

    return Response(
        serializer.errors,
        status=status.HTTP_400_BAD_REQUEST
    )


@api_view(['POST'])
def complete_revision_session(request):

    session_id = request.data.get('session_id')

    if not session_id:
        return Response(
            {"error": "Session ID is required"},
            status=status.HTTP_400_BAD_REQUEST
        )

    session = RevisionSession.objects.filter(
        session_id=session_id
    ).first()

    if not session:
        return Response(
            {"error": "Revision session not found"},
            status=status.HTTP_404_NOT_FOUND
        )

    session.status = 'COMPLETED'
    session.ended_at = timezone.now()
    session.save()

    # Calculate total session duration
    duration = session.ended_at - session.started_at
    total_seconds = int(duration.total_seconds())

    minutes = total_seconds // 60
    seconds = total_seconds % 60

    # ---------------- SMART REVISION SCHEDULING ----------------

    scheduling_data = None

    # Get answers from this session
    attempts = AnswerAttempt.objects.filter(
        session=session
    ).select_related('question')

    total_questions = attempts.count()

    def _compute_interval(acc):
        if acc < 40:
            return 1
        elif acc < 60:
            return 3
        elif acc <= 80:
            return 5
        return 7

    if total_questions > 0 and session.topic_id:

        correct_answers = attempts.filter(
            is_correct=True
        ).count()

        accuracy = (correct_answers / total_questions) * 100
        interval = _compute_interval(accuracy)

        # Calculate next revision date
        last_revised = timezone.now()
        next_revision = last_revised + timedelta(days=interval)

        # Update topic schedule
        topic = RevisionTopic.objects.filter(
            revision_topic_id=session.topic_id,
            user_id=session.user_id
        ).first()

        if topic:
            topic.last_revised_at = last_revised
            topic.next_revision_at = next_revision
            topic.revision_interval_days = interval

            topic.save()

            scheduling_data = {
                "accuracy": round(accuracy, 2),
                "revision_interval_days": interval,
                "next_revision_at": next_revision
            }

    elif total_questions > 0 and session.topic_ids:

        topic_buckets = {}
        for att in attempts:
            t_id = att.question.topic_id
            bucket = topic_buckets.setdefault(t_id, {"total": 0, "correct": 0})
            bucket["total"] += 1
            if att.is_correct:
                bucket["correct"] += 1

        last_revised = timezone.now()
        updated_topics = []

        for t_id, stats_bucket in topic_buckets.items():
            t_acc = (stats_bucket["correct"] / stats_bucket["total"]) * 100
            interval = _compute_interval(t_acc)
            next_revision = last_revised + timedelta(days=interval)

            topic = RevisionTopic.objects.filter(
                revision_topic_id=t_id,
                user_id=session.user_id
            ).first()

            if topic:
                topic.last_revised_at = last_revised
                topic.next_revision_at = next_revision
                topic.revision_interval_days = interval
                topic.save()
                updated_topics.append({
                    "topic_id": t_id,
                    "topic_name": topic.topic_name,
                    "accuracy": round(t_acc, 2),
                    "revision_interval_days": interval,
                    "next_revision_at": next_revision
                })

        if updated_topics:
            overall_acc = (attempts.filter(is_correct=True).count() / total_questions) * 100
            scheduling_data = {
                "accuracy": round(overall_acc, 2),
                "topics_updated": updated_topics
            }

    return Response(
        {
            "message": "Revision session completed successfully",
            "session_id": session.session_id,
            "status": session.status,
            "ended_at": session.ended_at,
            "total_seconds": total_seconds,
            "duration": f"{minutes} min {seconds} sec",
            "scheduling": scheduling_data
        },
        status=status.HTTP_200_OK
    )

# ---------------- SMART REVISION SCHEDULE ----------------

# ---------------- GET REVISION SCHEDULE ----------------

@api_view(['GET'])
def get_revision_schedule(request):

    user_id = request.query_params.get('user_id')

    if not user_id:
        return Response(
            {"error": "User ID is required"},
            status=status.HTTP_400_BAD_REQUEST
        )

    today = timezone.localdate()

    # Get all topics belonging to the user
    all_topics = RevisionTopic.objects.filter(
        user_id=user_id
    )

    topic_ids = list(all_topics.values_list('revision_topic_id', flat=True))
    question_counts = dict(
        Question.objects.filter(
            topic_id__in=topic_ids,
            is_active=True
        ).values('topic_id').annotate(count=Count('question_id')).values_list('topic_id', 'count')
    )

    # Topics with saved revision schedules
    scheduled_topics = all_topics.filter(
        next_revision_at__isnull=False
    ).order_by('next_revision_at')

    # Topics without revision schedules
    unscheduled_topics = all_topics.filter(
        next_revision_at__isnull=True
    ).order_by('subject_name', 'topic_name')

    due_topics = []
    upcoming_topics = []
    unscheduled_list = []

    # Prepare scheduled topics
    for topic in scheduled_topics:
        next_dt = topic.next_revision_at
        next_local_date = (
            timezone.localtime(next_dt).date()
            if timezone.is_aware(next_dt)
            else next_dt.date()
        )
        day_diff = (next_local_date - today).days

        if day_diff < 0:
            topic_status = "OVERDUE"
        elif day_diff == 0:
            topic_status = "DUE TODAY"
        else:
            topic_status = "UPCOMING"

        topic_data = {
            "topic_id": topic.revision_topic_id,
            "subject_name": topic.subject_name,
            "topic_name": topic.topic_name,
            "last_revised_at": topic.last_revised_at,
            "next_revision_at": topic.next_revision_at,
            "revision_interval_days": topic.revision_interval_days,
            "status": topic_status,
            "days_overdue": abs(day_diff) if day_diff < 0 else 0,
            "days_until_due": day_diff if day_diff > 0 else 0,
            "available_questions": question_counts.get(topic.revision_topic_id, 0)
        }

        if day_diff <= 0:
            due_topics.append(topic_data)
        else:
            upcoming_topics.append(topic_data)

    # Prepare unscheduled topics
    for topic in unscheduled_topics:

        unscheduled_list.append({
            "topic_id": topic.revision_topic_id,
            "subject_name": topic.subject_name,
            "topic_name": topic.topic_name,
            "last_revised_at": topic.last_revised_at,
            "next_revision_at": None,
            "revision_interval_days": 0,
            "status": "NOT SCHEDULED",
            "days_overdue": 0,
            "days_until_due": 0,
            "available_questions": question_counts.get(topic.revision_topic_id, 0)
        })

    return Response({

        "due_count": len(due_topics),
        "upcoming_count": len(upcoming_topics),
        "unscheduled_count": len(unscheduled_list),

        "due_topics": due_topics,
        "upcoming_topics": upcoming_topics,
        "unscheduled_topics": unscheduled_list

    }, status=status.HTTP_200_OK)

@api_view(['GET'])
def question_performance(request):
    user_id = request.query_params.get('user_id')
    question_id = request.query_params.get('question_id')

    if not user_id or not question_id:
        return Response(
            {"error": "User ID and Question ID are required"},
            status=status.HTTP_400_BAD_REQUEST
        )

    performance = AnswerAttempt.objects.filter(
        user_id=user_id,
        question_id=question_id
    ).aggregate(
        total_attempts=Count('attempt_id'),
        correct_attempts=Count(
            'attempt_id',
            filter=Q(is_correct=True)
        ),
        incorrect_attempts=Count(
            'attempt_id',
            filter=Q(is_correct=False)
        ),
        average_time=Avg('time_taken')
    )

    total = performance['total_attempts']

    accuracy = 0
    if total > 0:
        accuracy = round(
            (performance['correct_attempts'] / total) * 100, 2
        )

    return Response({
        "question_id": question_id,
        "total_attempts": total,
        "correct_attempts": performance['correct_attempts'],
        "incorrect_attempts": performance['incorrect_attempts'],
        "accuracy": accuracy,
        "average_time": round(performance['average_time'] or 0, 2)
    })


@api_view(['GET'])
def topic_performance(request):
    user_id = request.query_params.get('user_id')
    topic_id = request.query_params.get('topic_id')

    if not user_id or not topic_id:
        return Response(
            {"error": "User ID and Topic ID are required"},
            status=status.HTTP_400_BAD_REQUEST
        )

    performance = AnswerAttempt.objects.filter(
        user_id=user_id,
        question__topic_id=topic_id
    ).aggregate(
        total_attempts=Count('attempt_id'),
        correct_attempts=Count(
            'attempt_id',
            filter=Q(is_correct=True)
        ),
        incorrect_attempts=Count(
            'attempt_id',
            filter=Q(is_correct=False)
        ),
        average_time=Avg('time_taken')
    )

    total = performance['total_attempts']

    accuracy = 0
    if total > 0:
        accuracy = round(
            (performance['correct_attempts'] / total) * 100, 2
        )
    # Weak Topic Detection
    if total == 0:
        performance_level = "NOT_ATTEMPTED"
        priority = "NOT_AVAILABLE"

    elif accuracy < 50:
        performance_level = "WEAK"
        priority = "HIGH"

    elif accuracy < 75:
        performance_level = "AVERAGE"
        priority = "MEDIUM"

    else:
        performance_level = "STRONG"
        priority = "LOW"

    return Response({
        "topic_id": topic_id,
        "total_attempts": total,
        "correct_attempts": performance['correct_attempts'],
        "incorrect_attempts": performance['incorrect_attempts'],
        "accuracy": accuracy,
        "performance_level": performance_level,
        "revision_priority": priority,
        "average_time": round(performance['average_time'] or 0, 2)
    }, status=status.HTTP_200_OK)


# Add Subject and Topic
@api_view(['POST'])
def add_revision_topic(request):

    serializer = RevisionTopicSerializer(data=request.data)

    if serializer.is_valid():
        topic = serializer.save()

        return Response({
            "message": "Topic added successfully",
            "topic": RevisionTopicSerializer(topic).data
        }, status=status.HTTP_201_CREATED)

    return Response(
        serializer.errors,
        status=status.HTTP_400_BAD_REQUEST
    )


# Get Subjects
@api_view(['GET'])
def get_revision_subjects(request):

    user_id = request.query_params.get('user_id')

    if not user_id:
        return Response(
            {"error": "User ID is required"},
            status=status.HTTP_400_BAD_REQUEST
        )

    subjects = RevisionTopic.objects.filter(
        user_id=user_id
    ).values_list(
        'subject_name', flat=True
    ).distinct()

    return Response({
        "subjects": list(subjects)
    })


# Get Topics
@api_view(['GET'])
def get_revision_topics(request):

    user_id = request.query_params.get('user_id')
    subject_name = request.query_params.get('subject_name')

    if not user_id or not subject_name:
        return Response(
            {"error": "User ID and subject name are required"},
            status=status.HTTP_400_BAD_REQUEST
        )

    topics = RevisionTopic.objects.filter(
        user_id=user_id,
        subject_name=subject_name
    )

    serializer = RevisionTopicSerializer(topics, many=True)

    return Response({
        "topics": serializer.data
    })


# Delete Topic
@api_view(['DELETE'])
def delete_revision_topic(request, topic_id):

    topic = RevisionTopic.objects.filter(
        revision_topic_id=topic_id
    ).first()

    if not topic:
        return Response(
            {"error": "Topic not found"},
            status=status.HTTP_404_NOT_FOUND
        )

    topic.delete()

    return Response({
        "message": "Topic deleted successfully"
    })


@api_view(['POST'])
def create_question_bank(request):

    topic_id = request.data.get('topic_id')
    bank_name = request.data.get('bank_name')

    if not topic_id or not bank_name:
        return Response(
            {"error": "Topic ID and bank name are required"},
            status=status.HTTP_400_BAD_REQUEST
        )

    topic = RevisionTopic.objects.filter(
        revision_topic_id=topic_id
    ).first()

    if not topic:
        return Response(
            {"error": "Topic not found"},
            status=status.HTTP_404_NOT_FOUND
        )

    bank = QuestionBank.objects.create(
        topic_id=topic_id,
        bank_name=bank_name
    )

    return Response({
        "message": "Question bank created successfully",
        "bank": QuestionBankSerializer(bank).data
    }, status=status.HTTP_201_CREATED)


@api_view(['GET'])
def get_question_banks(request):

    topic_id = request.query_params.get('topic_id')

    if not topic_id:
        return Response(
            {"error": "Topic ID is required"},
            status=status.HTTP_400_BAD_REQUEST
        )

    banks = QuestionBank.objects.filter(
        topic_id=topic_id
    ).order_by('-uploaded_at')

    serializer = QuestionBankSerializer(
        banks,
        many=True
    )

    return Response({
        "total_banks": banks.count(),
        "banks": serializer.data
    }, status=status.HTTP_200_OK)


@api_view(['GET'])
def get_bank_questions(request):

    bank_id = request.query_params.get('bank_id')

    if not bank_id:
        return Response(
            {"error": "Bank ID is required"},
            status=status.HTTP_400_BAD_REQUEST
        )

    bank = QuestionBank.objects.filter(
        bank_id=bank_id
    ).first()

    if not bank:
        return Response(
            {"error": "Question bank not found"},
            status=status.HTTP_404_NOT_FOUND
        )

    questions = Question.objects.filter(
        bank_id=bank_id,
        is_active=True
    ).order_by('question_id')

    serializer = QuestionSerializer(
        questions,
        many=True
    )

    return Response({
        "bank_name": bank.bank_name,
        "total_questions": questions.count(),
        "questions": serializer.data
    }, status=status.HTTP_200_OK)


@api_view(['PUT'])
def update_question(request, question_id):

    question = Question.objects.filter(
        question_id=question_id
    ).first()

    if not question:
        return Response(
            {"error": "Question not found"},
            status=status.HTTP_404_NOT_FOUND
        )

    serializer = QuestionSerializer(
        question,
        data=request.data,
        partial=True
    )

    if serializer.is_valid():
        serializer.save()

        return Response({
            "message": "Question updated successfully",
            "question": serializer.data
        })

    return Response(
        serializer.errors,
        status=status.HTTP_400_BAD_REQUEST
    )


# ---------------- REVISION HISTORY ----------------

@api_view(['GET'])
def revision_history(request):

    user_id = request.query_params.get('user_id')

    if not user_id:
        return Response(
            {"error": "User ID is required"},
            status=status.HTTP_400_BAD_REQUEST
        )

    sessions = RevisionSession.objects.filter(
        user_id=user_id
    ).order_by('-started_at')

    history = []

    for session in sessions:

        attempts = session.answer_attempts.all()

        total_questions = attempts.count()

        correct_answers = attempts.filter(
            is_correct=True
        ).count()

        incorrect_answers = total_questions - correct_answers

        accuracy = 0

        if total_questions > 0:
            accuracy = round(
                (correct_answers / total_questions) * 100, 1
            )

        # Get topic name
        if session.topic_id:
            topic = RevisionTopic.objects.filter(
                revision_topic_id=session.topic_id
            ).first()
            topic_name = topic.topic_name if topic else "Unknown Topic"
        elif session.topic_ids:
            mixed_topics = list(
                RevisionTopic.objects.filter(
                    revision_topic_id__in=session.topic_ids
                ).values_list('topic_name', flat=True)
            )
            subj = session.subject_name or "Mixed"
            if mixed_topics:
                preview = ", ".join(mixed_topics[:3])
                if len(mixed_topics) > 3:
                    preview += f" +{len(mixed_topics) - 3} more"
                topic_name = f"{subj}: {preview}"
            else:
                topic_name = f"{subj} (Mixed)"
        else:
            topic_name = "Unknown Topic"

        # Calculate duration
        total_seconds = 0

        if session.ended_at:
            duration = session.ended_at - session.started_at
            total_seconds = int(duration.total_seconds())

        history.append({
            "session_id": session.session_id,
            "date": session.started_at,
            "revision_mode": session.session_mode,
            "topic_name": topic_name,
            "status": session.status,
            "total_questions": total_questions,
            "correct_answers": correct_answers,
            "incorrect_answers": incorrect_answers,
            "accuracy": accuracy,
            "total_seconds": total_seconds
        })

    return Response({
        "total_sessions": len(history),
        "history": history
    }, status=status.HTTP_200_OK)


# ---------------- REVISION SESSION DETAILS ----------------

@api_view(['GET'])
def revision_session_details(request):

    session_id = request.query_params.get('session_id')

    if not session_id:
        return Response(
            {"error": "Session ID is required"},
            status=status.HTTP_400_BAD_REQUEST
        )

    session = RevisionSession.objects.filter(
        session_id=session_id
    ).first()

    if not session:
        return Response(
            {"error": "Session not found"},
            status=status.HTTP_404_NOT_FOUND
        )

    attempts = session.answer_attempts.select_related(
        'question'
    ).all().order_by('attempted_at')

    questions = []

    for attempt in attempts:

        question = attempt.question

        questions.append({
            "question_id": question.question_id,
            "question_text": question.question_text,
            "selected_answer": attempt.selected_answer,
            "correct_answer": question.correct_answer,
            "is_correct": attempt.is_correct,
            "time_taken": attempt.time_taken,
            "explanation": question.explanation
        })

    return Response({
        "session_id": session.session_id,
        "questions": questions,
        "total_questions": len(questions)
    }, status=status.HTTP_200_OK)


# ---------------- QUESTION & BANK DELETION ----------------

@api_view(['DELETE'])
def delete_question_bank(request, bank_id):

    bank = QuestionBank.objects.filter(bank_id=bank_id).first()

    if not bank:
        return Response(
            {"error": "Question bank not found"},
            status=status.HTTP_404_NOT_FOUND
        )

    bank.delete()

    return Response(
        {"message": "Question bank deleted successfully"},
        status=status.HTTP_200_OK
    )


@api_view(['DELETE'])
def delete_question(request, question_id):

    question = Question.objects.filter(question_id=question_id).first()

    if not question:
        return Response(
            {"error": "Question not found"},
            status=status.HTTP_404_NOT_FOUND
        )

    question.delete()

    return Response(
        {"message": "Question deleted successfully"},
        status=status.HTTP_200_OK
    )


# ---------------- ANALYTICS DASHBOARD ----------------

@api_view(['GET'])
def analytics_dashboard(request):

    user_id = request.query_params.get('user_id')

    if not user_id:
        return Response(
            {"error": "User ID is required"},
            status=status.HTTP_400_BAD_REQUEST
        )

    topics = list(RevisionTopic.objects.filter(user_id=user_id).order_by('subject_name', 'topic_name'))
    topic_map = {t.revision_topic_id: t for t in topics}
    topic_ids = list(topic_map.keys())

    total_questions_available = Question.objects.filter(
        topic_id__in=topic_ids,
        is_active=True
    ).count()

    question_counts_by_topic = dict(
        Question.objects.filter(
            topic_id__in=topic_ids,
            is_active=True
        ).values('topic_id').annotate(count=Count('question_id')).values_list('topic_id', 'count')
    )

    attempts_qs = AnswerAttempt.objects.filter(user_id=user_id).select_related('question', 'session')
    agg = attempts_qs.aggregate(
        total_attempts=Count('attempt_id'),
        correct_answers=Count('attempt_id', filter=Q(is_correct=True)),
        incorrect_answers=Count('attempt_id', filter=Q(is_correct=False)),
        average_time=Avg('time_taken')
    )

    total_attempts = agg['total_attempts'] or 0
    correct_answers = agg['correct_answers'] or 0
    incorrect_answers = agg['incorrect_answers'] or 0
    overall_accuracy = round((correct_answers / total_attempts) * 100, 1) if total_attempts > 0 else 0.0
    average_time = round(agg['average_time'] or 0.0, 1)
    unique_questions_attempted = attempts_qs.values('question_id').distinct().count()

    sessions = RevisionSession.objects.filter(user_id=user_id).order_by('started_at')
    total_sessions = sessions.count()
    completed_sessions = sessions.filter(status='COMPLETED').count()

    total_study_seconds = 0
    for s in sessions:
        if s.ended_at and s.started_at:
            total_study_seconds += max(0, int((s.ended_at - s.started_at).total_seconds()))

    today = timezone.localdate()
    due_topics_count = 0
    for t in topics:
        if t.next_revision_at:
            next_local = (
                timezone.localtime(t.next_revision_at).date()
                if timezone.is_aware(t.next_revision_at)
                else t.next_revision_at.date()
            )
            if next_local <= today:
                due_topics_count += 1

    # Topic-wise and Subject-wise performance
    topic_performance_list = []
    subject_buckets = {}

    for t in topics:
        score_data = calculate_smart_revision_score(user_id, t.revision_topic_id)
        t_attempts = score_data['total_attempts']
        t_correct = score_data['correct_attempts']
        t_incorrect = score_data['incorrect_attempts']
        t_accuracy = round(score_data['overall_accuracy'], 1)

        t_avg_time = attempts_qs.filter(question__topic_id=t.revision_topic_id).aggregate(
            avg=Avg('time_taken')
        )['avg'] or 0.0

        topic_performance_list.append({
            "topic_id": t.revision_topic_id,
            "subject_name": t.subject_name,
            "topic_name": t.topic_name,
            "available_questions": question_counts_by_topic.get(t.revision_topic_id, 0),
            "total_attempts": t_attempts,
            "correct_answers": t_correct,
            "incorrect_answers": t_incorrect,
            "accuracy": t_accuracy,
            "average_time": round(t_avg_time, 1),
            "performance_level": score_data['performance_level'],
            "revision_priority": score_data['revision_priority'],
            "priority_score": score_data['priority_score']
        })

        bucket = subject_buckets.setdefault(t.subject_name, {
            "subject_name": t.subject_name,
            "topic_count": 0,
            "total_attempts": 0,
            "correct_answers": 0,
            "incorrect_answers": 0,
            "weighted_time": 0.0
        })
        bucket["topic_count"] += 1
        bucket["total_attempts"] += t_attempts
        bucket["correct_answers"] += t_correct
        bucket["incorrect_answers"] += t_incorrect
        bucket["weighted_time"] += t_avg_time * t_attempts

    subject_performance_list = []
    for bucket in subject_buckets.values():
        s_attempts = bucket["total_attempts"]
        s_acc = round((bucket["correct_answers"] / s_attempts) * 100, 1) if s_attempts > 0 else 0.0
        s_avg_time = round(bucket["weighted_time"] / s_attempts, 1) if s_attempts > 0 else 0.0
        subject_performance_list.append({
            "subject_name": bucket["subject_name"],
            "topic_count": bucket["topic_count"],
            "total_attempts": s_attempts,
            "correct_answers": bucket["correct_answers"],
            "incorrect_answers": bucket["incorrect_answers"],
            "accuracy": s_acc,
            "average_time": s_avg_time
        })

    # Performance trends across sessions (chronological)
    performance_trends = []
    for s in sessions:
        s_attempts = s.answer_attempts.all()
        s_total = s_attempts.count()
        if s_total == 0:
            continue
        s_correct = s_attempts.filter(is_correct=True).count()
        s_incorrect = s_total - s_correct
        s_acc = round((s_correct / s_total) * 100, 1)
        topic_obj = topic_map.get(s.topic_id) if s.topic_id else None
        if topic_obj:
            trend_topic_name = topic_obj.topic_name
            trend_subject_name = topic_obj.subject_name
        elif s.topic_ids:
            mixed_names = [
                topic_map[tid].topic_name for tid in s.topic_ids if tid in topic_map
            ]
            trend_subject_name = s.subject_name or "Mixed"
            trend_topic_name = ", ".join(mixed_names) if mixed_names else f"{trend_subject_name} (Mixed)"
        else:
            trend_topic_name = "Unknown Topic"
            trend_subject_name = s.subject_name or "Unknown"

        s_seconds = (
            max(0, int((s.ended_at - s.started_at).total_seconds()))
            if s.ended_at and s.started_at
            else 0
        )
        local_dt = (
            timezone.localtime(s.started_at)
            if timezone.is_aware(s.started_at)
            else s.started_at
        )
        performance_trends.append({
            "session_id": s.session_id,
            "date": local_dt.strftime("%Y-%m-%d %H:%M"),
            "short_date": local_dt.strftime("%b %d"),
            "topic_name": trend_topic_name,
            "subject_name": trend_subject_name,
            "revision_mode": s.session_mode,
            "total_questions": s_total,
            "correct_answers": s_correct,
            "incorrect_answers": s_incorrect,
            "accuracy": s_acc,
            "total_seconds": s_seconds
        })

    return Response({
        "summary": {
            "total_subjects": len(subject_buckets),
            "total_topics": len(topics),
            "total_questions_available": total_questions_available,
            "total_questions_attempted": total_attempts,
            "unique_questions_attempted": unique_questions_attempted,
            "correct_answers": correct_answers,
            "incorrect_answers": incorrect_answers,
            "overall_accuracy": overall_accuracy,
            "total_sessions": total_sessions,
            "completed_sessions": completed_sessions,
            "average_time": average_time,
            "total_study_seconds": total_study_seconds,
            "due_topics_count": due_topics_count
        },
        "subject_performance": subject_performance_list,
        "topic_performance": topic_performance_list,
        "performance_trends": performance_trends
    }, status=status.HTTP_200_OK)


# ---------------- NOTIFICATIONS & REMINDERS ----------------

@api_view(['GET'])
def revision_notifications(request):

    user_id = request.query_params.get('user_id')

    if not user_id:
        return Response(
            {"error": "User ID is required"},
            status=status.HTTP_400_BAD_REQUEST
        )

    today = timezone.localdate()
    topics = RevisionTopic.objects.filter(user_id=user_id).order_by('next_revision_at', 'topic_name')

    topic_ids = list(topics.values_list('revision_topic_id', flat=True))
    question_counts = dict(
        Question.objects.filter(
            topic_id__in=topic_ids,
            is_active=True
        ).values('topic_id').annotate(count=Count('question_id')).values_list('topic_id', 'count')
    )

    overdue_list = []
    due_today_list = []
    upcoming_list = []
    unscheduled_count = 0

    for topic in topics:
        available_q = question_counts.get(topic.revision_topic_id, 0)

        if not topic.next_revision_at:
            unscheduled_count += 1
            continue

        next_dt = topic.next_revision_at
        next_local_date = (
            timezone.localtime(next_dt).date()
            if timezone.is_aware(next_dt)
            else next_dt.date()
        )
        day_diff = (next_local_date - today).days

        if day_diff < 0:
            days_overdue = abs(day_diff)
            day_word = "day" if days_overdue == 1 else "days"
            overdue_list.append({
                "type": "OVERDUE",
                "severity": "HIGH",
                "topic_id": topic.revision_topic_id,
                "subject_name": topic.subject_name,
                "topic_name": topic.topic_name,
                "next_revision_at": topic.next_revision_at,
                "days_overdue": days_overdue,
                "days_until_due": 0,
                "available_questions": available_q,
                "title": f"Overdue: {topic.topic_name}",
                "message": (
                    f"{topic.subject_name} • {topic.topic_name} is {days_overdue} {day_word} overdue. "
                    "Revise now to prevent forgetting."
                )
            })
        elif day_diff == 0:
            due_today_list.append({
                "type": "DUE_TODAY",
                "severity": "MEDIUM",
                "topic_id": topic.revision_topic_id,
                "subject_name": topic.subject_name,
                "topic_name": topic.topic_name,
                "next_revision_at": topic.next_revision_at,
                "days_overdue": 0,
                "days_until_due": 0,
                "available_questions": available_q,
                "title": f"Due Today: {topic.topic_name}",
                "message": (
                    f"{topic.subject_name} • {topic.topic_name} is scheduled for revision today."
                )
            })
        elif day_diff <= 7:
            day_word = "day" if day_diff == 1 else "days"
            upcoming_list.append({
                "type": "UPCOMING",
                "severity": "INFO",
                "topic_id": topic.revision_topic_id,
                "subject_name": topic.subject_name,
                "topic_name": topic.topic_name,
                "next_revision_at": topic.next_revision_at,
                "days_overdue": 0,
                "days_until_due": day_diff,
                "available_questions": available_q,
                "title": f"Upcoming: {topic.topic_name}",
                "message": (
                    f"{topic.subject_name} • {topic.topic_name} is scheduled in {day_diff} {day_word} "
                    f"({next_local_date.strftime('%Y-%m-%d')})."
                )
            })

    overdue_list.sort(key=lambda item: item["days_overdue"], reverse=True)
    upcoming_list.sort(key=lambda item: item["days_until_due"])

    notifications = overdue_list + due_today_list + upcoming_list
    urgent_count = len(overdue_list) + len(due_today_list)

    return Response({
        "counts": {
            "total_alerts": len(notifications),
            "urgent_count": urgent_count,
            "overdue_count": len(overdue_list),
            "due_today_count": len(due_today_list),
            "upcoming_count": len(upcoming_list),
            "unscheduled_count": unscheduled_count
        },
        "overdue": overdue_list,
        "due_today": due_today_list,
        "upcoming": upcoming_list,
        "notifications": notifications
    }, status=status.HTTP_200_OK)