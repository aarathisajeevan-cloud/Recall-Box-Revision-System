from datetime import timedelta

from django.db.models import Count, Q
from django.utils import timezone
from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.response import Response

from revision_api.models import (
    AnswerAttempt,
    Question,
    RevisionSession,
    RevisionTopic,
    Subject,
)
from revision_api.views import calculate_smart_revision_score


def _local_date(dt):
    return timezone.localtime(dt).date() if timezone.is_aware(dt) else dt.date()


@api_view(['GET'])
def dashboard_summary(request):
    """Summary payload powering DashboardPage cards."""
    user = request.user
    today = timezone.localdate()

    topics = list(RevisionTopic.objects.for_user(user).order_by('next_revision_at', 'topic_name'))
    topic_ids = [t.revision_topic_id for t in topics]
    question_counts = dict(
        Question.objects.for_user(user).filter(
            topic_id__in=topic_ids,
            is_active=True,
        ).values('topic_id').annotate(count=Count('question_id')).values_list('topic_id', 'count')
    )

    upcoming_revisions = []
    pending_revisions = []

    for topic in topics:
        if not topic.next_revision_at:
            continue
        day_diff = (_local_date(topic.next_revision_at) - today).days
        q_count = question_counts.get(topic.revision_topic_id, 0)

        if day_diff < 0:
            days_over = abs(day_diff)
            label = 'Yesterday' if days_over == 1 else f'{days_over} days ago'
            pending_revisions.append({
                'topic_id': topic.revision_topic_id,
                'subject_name': topic.subject_name,
                'topic_name': topic.topic_name,
                'days_overdue': days_over,
                'available_questions': q_count,
                'label': label,
            })
        else:
            if day_diff == 0:
                label = 'Today'
            elif day_diff == 1:
                label = 'Tomorrow'
            else:
                label = f'In {day_diff} days'
            upcoming_revisions.append({
                'topic_id': topic.revision_topic_id,
                'subject_name': topic.subject_name,
                'topic_name': topic.topic_name,
                'days_until_due': day_diff,
                'available_questions': q_count,
                'label': label,
            })

    pending_revisions.sort(key=lambda item: item['days_overdue'], reverse=True)
    upcoming_revisions.sort(key=lambda item: item['days_until_due'])

    attempts_agg = AnswerAttempt.objects.for_user(user).aggregate(
        total=Count('attempt_id'),
        correct=Count('attempt_id', filter=Q(is_correct=True)),
    )
    total_attempts = attempts_agg['total'] or 0
    correct_attempts = attempts_agg['correct'] or 0
    overall_performance = round((correct_attempts / total_attempts) * 100, 1) if total_attempts > 0 else 0.0

    completed_sessions = RevisionSession.objects.for_user(user).filter(status='COMPLETED').count()
    active_subjects_count = Subject.objects.for_user(user).count()
    total_questions_count = Question.objects.for_user(user).filter(is_active=True).count()

    return Response(
        {
            'upcoming_revisions': upcoming_revisions,
            'pending_revisions': pending_revisions,
            'overall_performance': overall_performance,
            'study_sessions_count': completed_sessions,
            'active_subjects_count': active_subjects_count,
            'total_questions_count': total_questions_count,
            'total_topics_count': len(topics),
        },
        status=status.HTTP_200_OK,
    )


@api_view(['GET'])
def dashboard_performance(request):
    """Analytics payload powering PerformancePage cards, charts, and insights."""
    user = request.user
    today = timezone.localdate()

    sessions = list(
        RevisionSession.objects.for_user(user)
        .select_related('topic')
        .order_by('started_at')
    )
    completed_sessions = [s for s in sessions if s.status == 'COMPLETED']

    attempts_qs = AnswerAttempt.objects.for_user(user)
    agg = attempts_qs.aggregate(
        total=Count('attempt_id'),
        correct=Count('attempt_id', filter=Q(is_correct=True)),
    )
    total_attempts = agg['total'] or 0
    correct_attempts = agg['correct'] or 0
    overall_accuracy = round((correct_attempts / total_attempts) * 100, 1) if total_attempts > 0 else None

    test_analysis = []
    session_scores = []
    for s in completed_sessions:
        s_agg = s.answer_attempts.aggregate(
            total=Count('attempt_id'),
            correct=Count('attempt_id', filter=Q(is_correct=True)),
        )
        s_total = s_agg['total'] or 0
        if s_total == 0:
            continue
        score_pct = round(((s_agg['correct'] or 0) / s_total) * 100, 1)
        session_scores.append(score_pct)
        local_dt = timezone.localtime(s.started_at) if timezone.is_aware(s.started_at) else s.started_at
        test_analysis.append({
            'session_id': s.session_id,
            'label': f'Test {len(test_analysis) + 1}',
            'score': score_pct,
            'date': local_dt.strftime('%b %d'),
            'topic_name': s.topic.topic_name if s.topic else (s.subject_name or 'Mixed'),
            'subject_name': s.subject_name or (s.topic.subject_name if s.topic else 'General'),
        })

    average_marks = round(sum(session_scores) / len(session_scores), 1) if session_scores else None

    week_start = today - timedelta(days=today.weekday())
    day_labels = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']
    weekly_counts = [0] * 7
    for s in sessions:
        s_date = _local_date(s.started_at)
        diff = (s_date - week_start).days
        if 0 <= diff < 7:
            weekly_counts[diff] += 1

    active_days = set()
    window_start = today - timedelta(days=6)
    for s in sessions:
        s_date = _local_date(s.started_at)
        if window_start <= s_date <= today:
            active_days.add(s_date)
    consistency = round((len(active_days) / 7) * 100, 1) if sessions else None

    topics = list(RevisionTopic.objects.for_user(user))
    topic_map = {t.revision_topic_id: t for t in topics}

    continue_learning = []
    seen_recent = set()
    for s in reversed(sessions):
        tid = s.topic_id
        if tid and tid in topic_map and tid not in seen_recent:
            seen_recent.add(tid)
            t = topic_map[tid]
            score_info = calculate_smart_revision_score(user, tid)
            continue_learning.append({
                'topic_id': tid,
                'subject_name': t.subject_name,
                'topic_name': t.topic_name,
                'accuracy': round(score_info['overall_accuracy'], 1),
                'last_studied_at': s.started_at,
            })
        if len(continue_learning) >= 3:
            break

    main_focus = []
    for t in topics:
        score_info = calculate_smart_revision_score(user, t.revision_topic_id)
        if score_info['total_attempts'] > 0 and (
            score_info['overall_accuracy'] < 60 or score_info['revision_priority'] == 'HIGH'
        ):
            main_focus.append({
                'topic_id': t.revision_topic_id,
                'subject_name': t.subject_name,
                'topic_name': t.topic_name,
                'accuracy': round(score_info['overall_accuracy'], 1),
                'revision_priority': score_info['revision_priority'],
                'priority_score': score_info['priority_score'],
            })
    main_focus.sort(key=lambda item: (item['priority_score'], -item['accuracy']), reverse=True)
    main_focus = main_focus[:3]

    return Response(
        {
            'cards': {
                'tests_attended': len(completed_sessions),
                'average_marks': average_marks,
                'consistency': consistency,
                'accuracy': overall_accuracy,
            },
            'weekly_activity': {
                'days': day_labels,
                'sessions': weekly_counts,
            },
            'test_analysis': test_analysis,
            'insights': {
                'continue_learning': continue_learning,
                'main_focus': main_focus,
            },
        },
        status=status.HTTP_200_OK,
    )
