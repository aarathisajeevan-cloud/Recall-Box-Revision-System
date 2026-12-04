"""
Admin Service Layer for RecallBox.

Provides data aggregation, filtering, and reporting utilities for the
Admin Management & Analytics Console.
"""

from revision_api.database import (
    get_system_kpis,
    get_all_students_for_admin,
    get_student_detailed_analytics,
    get_all_questions_for_admin
)


def get_admin_kpis():
    """Retrieve top-level KPI metrics for the executive dashboard."""
    return get_system_kpis()


def get_students_list(search_query=None, filter_status="All Students", sort_by="default"):
    """
    Retrieve and filter students directory for the admin console.
    """
    students = get_all_students_for_admin()

    # Search filter
    if search_query and search_query.strip():
        q = search_query.strip().lower()
        students = [
            s for s in students
            if q in s["username"].lower() or q in (s["full_name"] or "").lower() or q in s["email"].lower()
        ]

    # Status filter
    if filter_status and filter_status != "All Students":
        if filter_status == "Needs Attention (<60%)":
            students = [s for s in students if s["status_badge"] == "Needs Attention"]
        elif filter_status == "Mastered (>=75%)":
            students = [s for s in students if s["status_badge"] == "Mastered"]
        elif filter_status == "Satisfactory (60-74%)":
            students = [s for s in students if s["status_badge"] == "Satisfactory"]
        elif filter_status == "New Students":
            students = [s for s in students if s["status_badge"] == "New Student"]

    # Sorting
    if sort_by == "highest_accuracy":
        students.sort(key=lambda x: x["accuracy"], reverse=True)
    elif sort_by == "most_questions":
        students.sort(key=lambda x: x["total_questions"], reverse=True)
    elif sort_by == "most_sessions":
        students.sort(key=lambda x: x["total_sessions"], reverse=True)
    elif sort_by == "name":
        students.sort(key=lambda x: (x["full_name"] or x["username"]).lower())
    else:  # default by user_id
        students.sort(key=lambda x: x["user_id"])

    return students


def get_student_analytics(user_id):
    """Retrieve complete analytics and topic mastery for a given student."""
    return get_student_detailed_analytics(user_id)


def get_questions_oversight(search=None, subject=None, student_id=None):
    """Retrieve global questions repository oversight for administrator."""
    return get_all_questions_for_admin(search=search, subject=subject, student_id=student_id)
