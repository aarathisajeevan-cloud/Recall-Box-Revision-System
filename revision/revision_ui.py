
import os
import tempfile
os.environ.setdefault("MPLCONFIGDIR", os.path.join(tempfile.gettempdir(), "recallbox_mpl"))

import customtkinter as ctk
from tkinter import messagebox
import matplotlib
matplotlib.use("TkAgg")
from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from api_client import (
    start_revision_session, get_questions, save_answer_attempt,
    complete_revision_session, get_topic_details, get_revision_history,
    get_revision_session_details, get_revision_subjects,
    get_revision_topics, get_topic_performance, get_smart_revision_topics,
    get_revision_schedule, get_analytics_dashboard, get_revision_notifications
)
from my_subjects_ui import show_my_subjects
import time

CURRENT_USER_ID = 1


# ---------------- REVISION FUNCTIONS ----------------

def handle_start_revision():

    user_id = CURRENT_USER_ID
    topic_id = 1

    result = start_revision_session(user_id, topic_id, "TOPIC_PRACTICE")

    if "error" in result:
        messagebox.showerror(
            "Error",
            str(result["error"])
        )

    else:
        session_id = result["session"]["session_id"]

        messagebox.showinfo(
            "Success",
            f"Revision session started!\nSession ID: {session_id}"
        )

# revsion mode popup

def show_revision_mode_popup():

    popup = ctk.CTkToplevel(app)
    popup.title("Choose Revision Mode")
    popup.geometry("400x350")
    popup.resizable(False, False)
    popup.grab_set()

    ctk.CTkLabel(
        popup,
        text="Choose Your Revision Mode",
        font=("Arial", 22, "bold"),
        text_color=TEXT
    ).pack(pady=(25, 10))

    ctk.CTkLabel(
        popup,
        text="How would you like to revise today?",
        font=("Arial", 13),
        text_color=MUTED
    ).pack(pady=5)

    ctk.CTkButton(
        popup,
        text="Smart Revision",
        height=45,
        fg_color=PURPLE,
        command=lambda: select_revision_mode("SCHEDULED", popup)
    ).pack(fill="x", padx=35, pady=10)

    ctk.CTkButton(
        popup,
        text="Topic Practice",
        height=45,
        fg_color=PURPLE,
        command=lambda: select_revision_mode("TOPIC_PRACTICE", popup)
    ).pack(fill="x", padx=35, pady=10)

    ctk.CTkButton(
        popup,
        text="Mixed Revision",
        height=45,
        fg_color=PURPLE,
        command=lambda: select_revision_mode("MIXED", popup)
    ).pack(fill="x", padx=35, pady=10)

#select revision mode

# Select Revision Mode
def select_revision_mode(mode, popup):

    popup.destroy()

    if mode == "TOPIC_PRACTICE":

        from my_subjects_ui import show_subjects_for_practice

        show_subjects_for_practice(
            main,
            start_topic_practice
        )

    elif mode == "SCHEDULED":

        start_smart_revision()

    elif mode == "MIXED":

        from my_subjects_ui import show_subjects_for_mixed

        show_subjects_for_mixed(
            main,
            start_mixed_revision
        )

def show_smart_revision_preview(selected_topic, questions):

    # Clear main content area
    for widget in main.winfo_children():
        widget.destroy()

    # ==============================
    # PERFORMANCE CALCULATIONS
    # ==============================

    accuracy = float(selected_topic["accuracy"])
    priority = selected_topic["priority"]
    question_count = len(questions)
    estimated_minutes = question_count

    if accuracy < 50:
        performance_level = "WEAK"
        performance_color = "#E74C3C"
        performance_message = "Needs Improvement"

        selection_reason = (
            f"Your accuracy is {accuracy:.2f}%, below 50%. "
            "This topic was selected to strengthen your understanding."
        )

    elif accuracy < 75:
        performance_level = "AVERAGE"
        performance_color = "#F39C12"
        performance_message = "Keep Practicing"

        selection_reason = (
            "Your understanding can be improved. "
            "This topic was selected to strengthen your knowledge."
        )

    else:
        performance_level = "STRONG"
        performance_color = "#27AE60"
        performance_message = "Good Performance"

        selection_reason = (
            "This topic was selected to reinforce and maintain "
            "your existing knowledge."
        )

    if priority == "HIGH":
        priority_color = "#E74C3C"
    elif priority == "MEDIUM":
        priority_color = "#F39C12"
    else:
        priority_color = "#27AE60"

    # ==============================
    # HEADER
    # ==============================

    header_frame = ctk.CTkFrame(
        main,
        fg_color="transparent"
    )

    header_frame.pack(
        fill="x",
        padx=25,
        pady=(8, 3)
    )

    ctk.CTkLabel(
        header_frame,
        text="Smart Revision",
        font=("Arial", 25, "bold"),
        text_color=TEXT
    ).pack(anchor="w")

    ctk.CTkLabel(
        header_frame,
        text="Your personalized learning session is ready!",
        font=("Arial", 13),
        text_color=MUTED
    ).pack(anchor="w", pady=(2, 0))

    # ==============================
    # SUBJECT AND TOPIC
    # ==============================

    topic_card = ctk.CTkFrame(
        main,
        fg_color=WHITE,
        corner_radius=16
    )

    topic_card.pack(
        fill="x",
        padx=25,
        pady=5
    )

    topic_content = ctk.CTkFrame(
        topic_card,
        fg_color="transparent"
    )

    topic_content.pack(
        fill="x",
        padx=20,
        pady=8
    )

    ctk.CTkLabel(
        topic_content,
        text="📚 SUBJECT",
        font=("Arial", 10, "bold"),
        text_color=MUTED
    ).pack(anchor="w")

    ctk.CTkLabel(
        topic_content,
        text=selected_topic["subject_name"],
        font=("Arial", 18, "bold"),
        text_color=TEXT
    ).pack(anchor="w", pady=(1, 5))

    ctk.CTkLabel(
        topic_content,
        text="📖 TOPIC",
        font=("Arial", 10, "bold"),
        text_color=MUTED
    ).pack(anchor="w")

    ctk.CTkLabel(
        topic_content,
        text=selected_topic["topic_name"],
        font=("Arial", 17, "bold"),
        text_color=PURPLE
    ).pack(anchor="w", pady=(1, 0))

    # ==============================
    # PERFORMANCE CARDS
    # ==============================

    stats_frame = ctk.CTkFrame(
        main,
        fg_color="transparent"
    )

    stats_frame.pack(
        fill="x",
        padx=25,
        pady=5
    )

    stats_frame.grid_columnconfigure(
        (0, 1, 2),
        weight=1
    )

    # Accuracy
    accuracy_card = ctk.CTkFrame(
        stats_frame,
        fg_color=WHITE,
        corner_radius=14
    )

    accuracy_card.grid(
        row=0,
        column=0,
        padx=4,
        sticky="nsew"
    )

    ctk.CTkLabel(
        accuracy_card,
        text="📊 ACCURACY",
        font=("Arial", 10, "bold"),
        text_color=MUTED
    ).pack(pady=(8, 2))

    ctk.CTkLabel(
        accuracy_card,
        text=f"{accuracy:.2f}%",
        font=("Arial", 21, "bold"),
        text_color=performance_color
    ).pack(pady=1)

    ctk.CTkLabel(
        accuracy_card,
        text=performance_message,
        font=("Arial", 10),
        text_color=performance_color
    ).pack(pady=(0, 8))

    # Performance
    performance_card = ctk.CTkFrame(
        stats_frame,
        fg_color=WHITE,
        corner_radius=14
    )

    performance_card.grid(
        row=0,
        column=1,
        padx=4,
        sticky="nsew"
    )

    ctk.CTkLabel(
        performance_card,
        text="🎯 PERFORMANCE",
        font=("Arial", 10, "bold"),
        text_color=MUTED
    ).pack(pady=(8, 2))

    ctk.CTkLabel(
        performance_card,
        text=performance_level,
        font=("Arial", 21, "bold"),
        text_color=performance_color
    ).pack(pady=1)

    ctk.CTkLabel(
        performance_card,
        text="Learning Status",
        font=("Arial", 10),
        text_color=MUTED
    ).pack(pady=(0, 8))

    # Priority
    priority_card = ctk.CTkFrame(
        stats_frame,
        fg_color=WHITE,
        corner_radius=14
    )

    priority_card.grid(
        row=0,
        column=2,
        padx=4,
        sticky="nsew"
    )

    ctk.CTkLabel(
        priority_card,
        text="🔥 PRIORITY",
        font=("Arial", 10, "bold"),
        text_color=MUTED
    ).pack(pady=(8, 2))

    ctk.CTkLabel(
        priority_card,
        text=priority,
        font=("Arial", 21, "bold"),
        text_color=priority_color
    ).pack(pady=1)

    ctk.CTkLabel(
        priority_card,
        text="Revision Priority",
        font=("Arial", 10),
        text_color=MUTED
    ).pack(pady=(0, 8))

    # ==============================
    # PERFORMANCE PROGRESS
    # ==============================

    progress_card = ctk.CTkFrame(
        main,
        fg_color=WHITE,
        corner_radius=14
    )

    progress_card.pack(
        fill="x",
        padx=25,
        pady=5
    )

    ctk.CTkLabel(
        progress_card,
        text="Your Performance",
        font=("Arial", 15, "bold"),
        text_color=TEXT
    ).pack(
        anchor="w",
        padx=15,
        pady=(8, 2)
    )

    ctk.CTkLabel(
        progress_card,
        text=f"Current Accuracy: {accuracy:.2f}%",
        font=("Arial", 11),
        text_color=MUTED
    ).pack(
        anchor="w",
        padx=15,
        pady=(0, 5)
    )

    progress_bar = ctk.CTkProgressBar(
        progress_card,
        height=12,
        corner_radius=8,
        progress_color=performance_color
    )

    progress_bar.pack(
        fill="x",
        padx=15,
        pady=(0, 4)
    )

    progress_bar.set(
        max(0, min(accuracy / 100, 1))
    )

    ctk.CTkLabel(
        progress_card,
        text="Target Accuracy: 75%",
        font=("Arial", 10, "bold"),
        text_color=PURPLE
    ).pack(
        anchor="e",
        padx=15,
        pady=(2, 8)
    )

    # ==============================
    # WHY THIS TOPIC?
    # ==============================

    reason_card = ctk.CTkFrame(
        main,
        fg_color=LIGHT_PURPLE,
        corner_radius=14
    )

    reason_card.pack(
        fill="x",
        padx=25,
        pady=5
    )

    ctk.CTkLabel(
        reason_card,
        text="💡 Why this topic?",
        font=("Arial", 14, "bold"),
        text_color=TEXT
    ).pack(
        anchor="w",
        padx=15,
        pady=(8, 3)
    )

    ctk.CTkLabel(
        reason_card,
        text=selection_reason,
        font=("Arial", 11),
        text_color=TEXT,
        wraplength=950,
        justify="left"
    ).pack(
        anchor="w",
        padx=15,
        pady=(0, 8)
    )

    # ==============================
    # SESSION INFORMATION
    # ==============================

    session_frame = ctk.CTkFrame(
        main,
        fg_color="transparent"
    )

    session_frame.pack(
        fill="x",
        padx=25,
        pady=5
    )

    session_frame.grid_columnconfigure(
        (0, 1),
        weight=1
    )

    # Questions
    questions_card = ctk.CTkFrame(
        session_frame,
        fg_color=WHITE,
        corner_radius=14
    )

    questions_card.grid(
        row=0,
        column=0,
        padx=4,
        sticky="nsew"
    )

    ctk.CTkLabel(
        questions_card,
        text="📝 QUESTIONS",
        font=("Arial", 10, "bold"),
        text_color=MUTED
    ).pack(pady=(8, 2))

    ctk.CTkLabel(
        questions_card,
        text=str(question_count),
        font=("Arial", 21, "bold"),
        text_color=PURPLE
    ).pack(pady=(0, 8))

    # Estimated time
    time_card = ctk.CTkFrame(
        session_frame,
        fg_color=WHITE,
        corner_radius=14
    )

    time_card.grid(
        row=0,
        column=1,
        padx=4,
        sticky="nsew"
    )

    ctk.CTkLabel(
        time_card,
        text="⏱️ ESTIMATED TIME",
        font=("Arial", 10, "bold"),
        text_color=MUTED
    ).pack(pady=(8, 2))

    ctk.CTkLabel(
        time_card,
        text=f"~{estimated_minutes} minutes",
        font=("Arial", 21, "bold"),
        text_color=PURPLE
    ).pack(pady=(0, 8))

    # ==============================
    # ACTION BUTTONS
    # ==============================

    button_frame = ctk.CTkFrame(
        main,
        fg_color="transparent"
    )

    button_frame.pack(
        pady=(8, 10)
    )

    # Start Revision
    ctk.CTkButton(
        button_frame,
        text="▶  Start Revision",
        width=200,
        height=42,
        corner_radius=12,
        font=("Arial", 14, "bold"),
        fg_color=PURPLE,
        hover_color="#5745C5",
        command=lambda: start_smart_revision_session(
            selected_topic,
            questions
        )
    ).pack(
        side="left",
        padx=8
    )

    # Dashboard
    ctk.CTkButton(
        button_frame,
        text="←  Back to Dashboard",
        width=200,
        height=42,
        corner_radius=12,
        font=("Arial", 13, "bold"),
        fg_color="#E5E5E5",
        text_color=TEXT,
        hover_color="#D5D5D5",
        command=lambda: show_page("Dashboard")
    ).pack(
        side="left",
        padx=8
    )
def start_smart_revision_session(selected_topic, questions):

    user_id = 1

    # Start revision session
    result = start_revision_session(
        user_id,
        selected_topic["topic_id"],
        "SCHEDULED"
    )

    if "error" in result:
        messagebox.showerror(
            "Error",
            str(result["error"])
        )
        return

    session_id = result["session"]["session_id"]

    # Open revision questions
    show_question_screen(
        questions,
        session_id,
        "SCHEDULED",
        selected_topic["topic_id"]
    )

# ---------------- SMART REVISION ----------------

def start_smart_revision():
    user_id = 1

    # Fetch topics ranked by the Smart Revision algorithm
    result = get_smart_revision_topics(user_id)

    if "error" in result:
        messagebox.showerror(
            "Error",
            f"Failed to fetch Smart Revision topics:\n{result['error']}"
        )
        return

    topics = result.get("topics", [])

    if not topics:
        messagebox.showinfo(
            "Smart Revision",
            "No topics available for revision."
        )
        return

    # Find the highest-priority topic with available questions
    for topic in topics:

        if topic.get("available_questions", 0) <= 0:
            continue

        topic_id = topic.get("topic_id")

        # Fetch questions for this topic
        question_result = get_questions(topic_id, user_id)

        if "error" in question_result:
            continue

        questions = question_result.get("questions", [])

        if not questions:
            continue

        # Prepare topic information for the preview screen
        selected_topic = {
            "topic_id": topic["topic_id"],
            "topic_name": topic["topic_name"],
            "subject_name": topic["subject_name"],
            "accuracy": topic["overall_accuracy"],
            "priority": topic["revision_priority"]
        }

        # Display the Smart Revision preview
        show_smart_revision_preview(
            selected_topic,
            questions
        )

        return

    # No questions available in any topic
    messagebox.showinfo(
        "Smart Revision",
        "No questions are currently available for revision."
    )


    
# Start Mixed Revision (Multiple topics in one subject)
def start_mixed_revision(subject_name, topic_ids):

    user_id = CURRENT_USER_ID
    mode = "MIXED"

    question_result = get_questions(user_id=user_id, topic_ids=topic_ids)

    if "error" in question_result:
        messagebox.showerror("Error", str(question_result["error"]))
        return

    questions = question_result.get("questions", [])

    if not questions:
        messagebox.showinfo(
            "No Questions",
            "No questions are available across the selected topics. Upload a question bank first."
        )
        return

    result = start_revision_session(
        user_id,
        None,
        mode,
        topic_ids=topic_ids,
        subject_name=subject_name
    )

    if "error" in result:
        messagebox.showerror("Error", str(result["error"]))
        return

    session_id = result["session"]["session_id"]

    show_question_screen(
        questions,
        session_id,
        mode,
        None,
        subject_name=subject_name,
        topic_ids=topic_ids
    )


# Start Smart Revision and Topic Revision
def start_selected_revision(topic_id, mode):

    user_id = 1

    # Create revision session
    result = start_revision_session(
        user_id,
        topic_id,
        mode
    )

    if "error" in result:
        messagebox.showerror("Error", str(result["error"]))
        return

    session_id = result["session"]["session_id"]

    # Get questions for selected topic
    question_result = get_questions(topic_id, user_id)

    if "error" in question_result:
        messagebox.showerror("Error", str(question_result["error"]))
        return

    questions = question_result.get("questions", [])

    if not questions:
        messagebox.showinfo(
            "No Questions",
            "No questions available for this topic."
        )
        return

    # Display questions
    show_question_screen(questions, session_id, mode, topic_id)

    
# Start Topic Practice
def start_topic_practice(topic_id):

    user_id = 1
    mode = "TOPIC_PRACTICE"

    # Create revision session
    result = start_revision_session(
        user_id,
        topic_id,
        mode
    )

    if "error" in result:
        messagebox.showerror("Error", str(result["error"]))
        return

    session_id = result["session"]["session_id"]

    # Retrieve questions for selected topic
    question_result = get_questions(topic_id, user_id)

    if "error" in question_result:
        messagebox.showerror(
            "Error",
            str(question_result["error"])
        )
        return

    questions = question_result.get("questions", [])

    if not questions:
        messagebox.showinfo(
            "No Questions",
            "No questions available for this topic."
        )
        return

    # Open question screen
    show_question_screen(
    questions,
    session_id,
    "TOPIC_PRACTICE",
    topic_id
)

# Fetch questions and show question screen
def show_question_screen(questions, session_id, mode, topic_id, subject_name=None, topic_ids=None):

    if not questions:
        messagebox.showinfo(
            "No Questions",
            "No questions are available for this revision."
        )
        show_page("Start Revision")
        return

    current_index = 0
    score = 0
    total_questions = len(questions)

    question_start_time = time.time()
    user_id = 1  # Temporary test user ID

    selected_answer = ctk.StringVar(value="")

    def clear_main():
        for widget in main.winfo_children():
            widget.destroy()

    # DISPLAY QUESTION
    def display_question():

        nonlocal question_start_time

        clear_main()

        question = questions[current_index]

        # ---------------- QUESTION PRIORITY ----------------

        priority = question.get("priority", "NORMAL")
        priority_score = question.get("priority_score", 0)
        priority_reason = question.get("priority_reason", "")

        if current_index == 0 and priority == "HIGH":
            priority_label = "🔥 MOST NEEDS PRACTICE"
            priority_color = "#E5484D"

        elif priority == "HIGH":
            priority_label = "🔴 HIGH PRIORITY"
            priority_color = "#E5484D"

        elif priority == "MEDIUM":
            priority_label = "🟠 NEEDS PRACTICE"
            priority_color = "#F39C12"

        elif priority == "LOW":
            priority_label = "🟢 MASTERED"
            priority_color = "#2EAD63"

        else:
            priority_label = "⚪ NEW QUESTION"
            priority_color = "#85849A"

        selected_answer.set("")
        question_start_time = time.time()

        scroll_area = ctk.CTkScrollableFrame(main, fg_color="transparent")
        scroll_area.pack(fill="both", expand=True)

        mode_title = mode.replace('_', ' ').title()
        if mode == "MIXED" and subject_name:
            mode_title = f"Mixed Revision • {subject_name}"

        ctk.CTkLabel(
            scroll_area,
            text=mode_title,
            font=("Arial", 16, "bold"),
            text_color=PURPLE
        ).pack(pady=(12, 4))

        ctk.CTkLabel(
            scroll_area,
            text=f"Question {current_index + 1} of {total_questions}",
            font=("Arial", 20, "bold"),
            text_color=TEXT
        ).pack(pady=(4, 6))

        if mode == "MIXED" and question.get("topic_name"):
            ctk.CTkLabel(
                scroll_area,
                text=f"Topic: {question['topic_name']}",
                font=("Arial", 12, "bold"),
                text_color=PURPLE,
                fg_color=LIGHT_PURPLE,
                corner_radius=8
            ).pack(pady=(0, 6), ipadx=10, ipady=4)

        # ---------------- PRIORITY BADGE ----------------

        ctk.CTkLabel(
            scroll_area,
            text=priority_label,
            text_color=priority_color,
            font=("Arial", 14, "bold")
        ).pack(pady=(6, 4))

        ctk.CTkLabel(
            scroll_area,
            text=priority_reason,
            text_color="#85849A",
            font=("Arial", 12),
            wraplength=700
        ).pack(pady=(0, 8))

        ctk.CTkLabel(
            scroll_area,
            text=f"Priority Score: {priority_score}/100",
            text_color=priority_color,
            font=("Arial", 11, "bold")
        ).pack(pady=(0, 12))

        q_card = ctk.CTkFrame(scroll_area, fg_color=WHITE, corner_radius=15)
        q_card.pack(fill="x", padx=40, pady=8)

        ctk.CTkLabel(
            q_card,
            text=question["question_text"],
            font=("Arial", 18, "bold"),
            text_color=TEXT,
            wraplength=750,
            justify="left"
        ).pack(anchor="w", padx=25, pady=(20, 15))

        options = question.get("options_json") or {}

        for letter, option_text in options.items():

            ctk.CTkRadioButton(
                q_card,
                text=f"{letter}. {option_text}",
                variable=selected_answer,
                value=letter,
                font=("Arial", 15),
                text_color=TEXT
            ).pack(anchor="w", padx=35, pady=8)

        ctk.CTkButton(
            scroll_area,
            text="Submit Answer",
            fg_color=PURPLE,
            hover_color="#5745C5",
            height=42,
            width=180,
            font=("Arial", 14, "bold"),
            command=submit_answer
        ).pack(pady=20)

    # SUBMIT ANSWER
    def submit_answer():

        nonlocal score

        answer = selected_answer.get()

        if not answer:
            messagebox.showwarning(
                "Select Answer",
                "Please select an answer first."
            )
            return

        question = questions[current_index]

        time_taken = round(
            time.time() - question_start_time, 2
        )

        # Save answer through Django
        result = save_answer_attempt(
            user_id,
            session_id,
            question["question_id"],
            answer,
            time_taken
        )

        # Handle API errors
        if "error" in result:
            messagebox.showerror(
                "Save Error",
                f"Could not save your answer:\n{result['error']}"
            )
            return

        # Get correctness from Django
        is_correct = result["is_correct"]

        if is_correct:
            score += 1
            feedback = "Correct Answer!"
            feedback_color = "#2EAD63"

        else:
            feedback = "Incorrect Answer!"
            feedback_color = "#E5484D"

        correct_answer = question["correct_answer"].strip()

        clear_main()

        # Feedback
        ctk.CTkLabel(
            main,
            text=feedback,
            font=("Arial", 24, "bold"),
            text_color=feedback_color
        ).pack(pady=25)

        # Correct answer
        ctk.CTkLabel(
            main,
            text=f"Correct Answer: {correct_answer}",
            font=("Arial", 16, "bold"),
            text_color=TEXT
        ).pack(pady=10)

        # Explanation
        ctk.CTkLabel(
            main,
            text=question.get("explanation") or
                 "No explanation available.",
            font=("Arial", 15),
            text_color=TEXT,
            wraplength=750
        ).pack(pady=20)

        # Next question
        ctk.CTkButton(
            main,
            text="Next Question",
            fg_color=PURPLE,
            hover_color="#5745C5",
            height=40,
            command=next_question
        ).pack(pady=25)

    # NEXT QUESTION
    def next_question():

        nonlocal current_index

        current_index += 1

        if current_index < total_questions:

            # Refresh question priorities from Django
            updated_data = get_questions(topic_id, user_id, topic_ids=topic_ids)

            if "error" not in updated_data:

                updated_questions = updated_data.get("questions", [])

                # Update existing question data
                for old_question in questions:

                    for updated_question in updated_questions:

                        if old_question["question_id"] == updated_question["question_id"]:

                            old_question.update(updated_question)
                            break

            display_question()

        else:
            show_revision_result()



    # FINAL RESULT
    def show_revision_result():
        completion_result = complete_revision_session(session_id)

        if "error" in completion_result:
            messagebox.showerror(
                "Error",
                str(completion_result["error"])
            )
            return

        total_duration = completion_result.get("duration", "Not available")
        total_seconds = completion_result.get("total_seconds", 0)

        average_time = (total_seconds / total_questions) if total_questions > 0 else 0
        if mode == "MIXED":
            topic_names = sorted({
                q.get("topic_name") for q in questions if q.get("topic_name")
            })
            topic_label_value = (
                f"{subject_name} ({', '.join(topic_names)})"
                if subject_name and topic_names
                else (subject_name or f"{len(topic_ids or [])} topics")
            )
        else:
            topic_details = get_topic_details(topic_id)
            topic_label_value = (
                topic_details["topic_name"]
                if topic_details else "Unknown Topic"
            )

        refresh_notification_badge()

        clear_main()

        accuracy = (score / total_questions) * 100 if total_questions > 0 else 0

        result_scroll = ctk.CTkScrollableFrame(main, fg_color="transparent")
        result_scroll.pack(fill="both", expand=True)

        ctk.CTkLabel(
            result_scroll,
            text="Revision Completed!",
            font=("Arial", 28, "bold"),
            text_color=PURPLE
        ).pack(pady=(20, 10))

        ctk.CTkLabel(
            result_scroll,
            text=f"Session ID: {session_id}",
            font=("Arial", 15),
            text_color=MUTED
        ).pack(pady=4)
        ctk.CTkLabel(
            result_scroll,
            text=f"Revision Mode: {mode.replace('_', ' ').title()}",
            font=("Arial", 16),
            text_color=TEXT
        ).pack(pady=4)
        ctk.CTkLabel(
            result_scroll,
            text=f"{'Subject & Topics' if mode == 'MIXED' else 'Topic'}: {topic_label_value}",
            font=("Arial", 16, "bold"),
            text_color=TEXT,
            wraplength=750
        ).pack(pady=4)

        ctk.CTkLabel(
            result_scroll,
            text=f"Total Questions: {total_questions}",
            font=("Arial", 17),
            text_color=TEXT
        ).pack(pady=6)

        ctk.CTkLabel(
            result_scroll,
            text=f"Correct Answers: {score}",
            font=("Arial", 17, "bold"),
            text_color="#2EAD63"
        ).pack(pady=4)

        ctk.CTkLabel(
            result_scroll,
            text=f"Incorrect Answers: {total_questions - score}",
            font=("Arial", 17, "bold"),
            text_color="#E5484D"
        ).pack(pady=4)

        ctk.CTkLabel(
            result_scroll,
            text=f"Accuracy: {accuracy:.1f}%",
            font=("Arial", 22, "bold"),
            text_color=PURPLE
        ).pack(pady=14)
        # Total Time Taken
        ctk.CTkLabel(
            result_scroll,
            text=f"Total Time Taken: {total_duration}",
            font=("Arial", 17, "bold"),
            text_color=TEXT
        ).pack(pady=4)
        ctk.CTkLabel(
            result_scroll,
            text=f"Average Time per Question: {average_time:.1f} sec",
            font=("Arial", 16),
            text_color=TEXT
        ).pack(pady=4)

        scheduling = completion_result.get("scheduling")
        if scheduling:
            sched_card = ctk.CTkFrame(result_scroll, fg_color=LIGHT_PURPLE, corner_radius=12)
            sched_card.pack(pady=12, padx=60, fill="x")
            if scheduling.get("topics_updated"):
                lines = ["Schedules updated for mixed topics:"]
                for item in scheduling["topics_updated"]:
                    lines.append(
                        f"• {item['topic_name']}: {item['accuracy']}% accuracy → "
                        f"Next in {item['revision_interval_days']} day{'s' if item['revision_interval_days'] != 1 else ''}"
                    )
                sched_text = "\n".join(lines)
            else:
                next_date_str = str(scheduling.get("next_revision_at", ""))[:10]
                interval_days = scheduling.get("revision_interval_days", 0)
                sched_text = (
                    f"Next Revision Scheduled: {next_date_str} "
                    f"(Interval: {interval_days} day{'s' if interval_days != 1 else ''})"
                )
            ctk.CTkLabel(
                sched_card,
                text=sched_text,
                font=("Arial", 14, "bold"),
                text_color=PURPLE,
                justify="left"
            ).pack(pady=12, padx=16)

        # Back to Dashboard
        ctk.CTkButton(
            result_scroll,
            text="Back to Dashboard",
            fg_color=PURPLE,
            hover_color="#5745C5",
            height=45,
            width=200,
            font=("Arial", 14, "bold"),
            command=lambda: show_page("Dashboard")
        ).pack(pady=20)

    display_question()

# ---------------- CONFIGURATION ----------------

ctk.set_appearance_mode("light")
ctk.set_default_color_theme("blue")

app = ctk.CTk()
app.title("RecallBox | Smart Revision System")
app.geometry("1200x750")
app.minsize(1000, 650)


# Colours
BG = "#F7F7FC"
SIDEBAR = "#FFFFFF"
PURPLE = "#6957D8"
LIGHT_PURPLE = "#EEEAFE"
TEXT = "#25243A"
MUTED = "#85849A"
WHITE = "#FFFFFF"

app.configure(fg_color=BG)


# ---------------- SIDEBAR ----------------

sidebar = ctk.CTkFrame(
    app,
    width=230,
    corner_radius=0,
    fg_color=SIDEBAR
)

sidebar.pack(side="left", fill="y")
sidebar.pack_propagate(False)


logo = ctk.CTkLabel(
    sidebar,
    text="✦ RecallBox",
    font=("Arial", 25, "bold"),
    text_color=PURPLE
)

logo.pack(pady=(35, 45))


menu_items = [
    "Dashboard",
    "Start Revision",
    "My Subjects",
    "Revision Schedule",
    "Notifications",
    "Revision History",
    "Analytics"
]


# Store sidebar buttons
sidebar_buttons = {}


for item in menu_items:

    active = item == "Dashboard"

    button = ctk.CTkButton(
        sidebar,
        text="   " + item,
        height=45,
        corner_radius=10,
        anchor="w",
        fg_color=LIGHT_PURPLE if active else SIDEBAR,
        hover_color=LIGHT_PURPLE,
        text_color=PURPLE if active else MUTED,
        font=("Arial", 14, "bold" if active else "normal"),
        command=lambda name=item: show_page(name)
    )

    button.pack(fill="x", padx=18, pady=5)

    sidebar_buttons[item] = button


# ---------------- MAIN CONTENT ----------------

main = ctk.CTkFrame(
    app,
    fg_color=BG,
    corner_radius=0
)

main.pack(
    side="left",
    fill="both",
    expand=True,
    padx=30,
    pady=25
)


def clear_main():

    for widget in main.winfo_children():
        widget.destroy()


# ---------------- SIDEBAR NAVIGATION ----------------

def update_sidebar(selected_page):

    for item, button in sidebar_buttons.items():

        if item == selected_page:

            button.configure(
                fg_color=LIGHT_PURPLE,
                text_color=PURPLE,
                font=("Arial", 14, "bold")
            )

        else:

            button.configure(
                fg_color=SIDEBAR,
                text_color=MUTED,
                font=("Arial", 14, "normal")
            )


def refresh_notification_badge():

    notif_btn = sidebar_buttons.get("Notifications")
    if not notif_btn:
        return

    res = get_revision_notifications(CURRENT_USER_ID)
    if "error" in res:
        notif_btn.configure(text="   Notifications")
        return

    counts = res.get("counts", {})
    urgent = counts.get("urgent_count", 0)
    total = counts.get("total_alerts", 0)

    if urgent > 0:
        notif_btn.configure(text=f"   Notifications ({urgent}!)")
    elif total > 0:
        notif_btn.configure(text=f"   Notifications ({total})")
    else:
        notif_btn.configure(text="   Notifications")

# ---------------- REVISION HISTORY ----------------
# ---------------- REVISION SESSION DETAILS ----------------

def show_session_details(session_id):

    clear_main()

    ctk.CTkLabel(
        main,
        text=f"Session #{session_id} Details",
        font=("Arial", 30, "bold"),
        text_color=TEXT
    ).pack(anchor="w", pady=(15, 5))

    ctk.CTkLabel(
        main,
        text="Review your answers and performance.",
        font=("Arial", 14),
        text_color=MUTED
    ).pack(anchor="w", pady=(0, 20))

    result = get_revision_session_details(session_id)

    if "error" in result:
        messagebox.showerror("Error", str(result["error"]))
        return

    questions = result.get("questions", [])
    total_questions = len(questions)

    correct_count = sum(
        1 for q in questions if q["is_correct"]
    )

    incorrect_count = total_questions - correct_count

    accuracy = (
        (correct_count / total_questions) * 100
        if total_questions > 0 else 0
    )
    total_time = sum(
    float(q["time_taken"] or 0) for q in questions
)

    average_time = (
        total_time / total_questions
        if total_questions > 0 else 0
    )

    if not questions:
        ctk.CTkLabel(
            main,
            text="No question attempts found for this session.",
            font=("Arial", 16),
            text_color=MUTED
        ).pack(pady=30)

    else:

    # Performance Summary
        summary_frame = ctk.CTkFrame(
            main,
            fg_color="transparent"
        )
        summary_frame.pack(fill="x", pady=10)

        stats = [
    ("Total Questions", total_questions),
    ("Correct Answers", correct_count),
    ("Incorrect Answers", incorrect_count),
    ("Accuracy", f"{accuracy:.1f}%"),
    ("Total Time", f"{total_time:.1f} sec"),
    ("Avg. Time / Question", f"{average_time:.1f} sec")
]

        for title, value in stats:

            card = ctk.CTkFrame(
                summary_frame,
                fg_color=WHITE,
                corner_radius=12
            )
            card.pack(
                side="left",
                expand=True,
                fill="both",
                padx=6,
                pady=5
            )

            ctk.CTkLabel(
                card,
                text=title,
                font=("Arial", 13),
                text_color=MUTED
            ).pack(pady=(15, 5))

            ctk.CTkLabel(
                card,
                text=str(value),
                font=("Arial", 24, "bold"),
                text_color=PURPLE
            ).pack(pady=(0, 15))

        # Question Details
        question_frame = ctk.CTkScrollableFrame(
            main,
            fg_color="transparent"
        )
        question_frame.pack(fill="both", expand=True, pady=10)

        for index, question in enumerate(questions, start=1):

            card = ctk.CTkFrame(
                question_frame,
                fg_color=WHITE,
                corner_radius=15
            )
            card.pack(fill="x", pady=8, padx=5)

            status_text = (
                "Correct Answer"
                if question["is_correct"]
                else "Incorrect Answer"
            )

            status_color = (
                "#2E9D50"
                if question["is_correct"]
                else "#E04444"
            )

            ctk.CTkLabel(
                card,
                text=f"Question {index}",
                font=("Arial", 19, "bold"),
                text_color=PURPLE
            ).pack(anchor="w", padx=20, pady=(15, 5))

            ctk.CTkLabel(
                card,
                text=question["question_text"],
                font=("Arial", 15),
                text_color=TEXT,
                wraplength=900,
                justify="left"
            ).pack(anchor="w", padx=20, pady=8)

            answer_details = (
                f"Your Answer: {question['selected_answer']}\n"
                f"Correct Answer: {question['correct_answer']}\n"
                f"Time Taken: {question['time_taken']} seconds"
            )

            ctk.CTkLabel(
                card,
                text=answer_details,
                font=("Arial", 14),
                text_color=TEXT,
                justify="left"
            ).pack(anchor="w", padx=20, pady=5)

            ctk.CTkLabel(
                card,
                text=status_text,
                font=("Arial", 15, "bold"),
                text_color=status_color
            ).pack(anchor="w", padx=20, pady=5)

            ctk.CTkLabel(
                card,
                text=f"Explanation: {question['explanation'] or 'No explanation available.'}",
                font=("Arial", 14),
                text_color=MUTED,
                wraplength=900,
                justify="left"
            ).pack(anchor="w", padx=20, pady=(5, 15))

    ctk.CTkButton(
        main,
        text="Back to Revision History",
        fg_color=PURPLE,
        hover_color="#5544C7",
        command=show_revision_history
    ).pack(anchor="w", pady=15)
# ---------------- REVISION HISTORY ----------------

# ---------------- REVISION HISTORY ----------------

def show_revision_history():

    clear_main()

    ctk.CTkLabel(
        main,
        text="Revision History",
        font=("Arial", 30, "bold"),
        text_color=TEXT
    ).pack(anchor="w", pady=(15, 5))

    ctk.CTkLabel(
        main,
        text="Track your previous revision sessions.",
        font=("Arial", 14),
        text_color=MUTED
    ).pack(anchor="w", pady=(0, 20))

    result = get_revision_history(1)

    if "error" in result:
        messagebox.showerror("Error", str(result["error"]))
        return

    history = result.get("history", [])

    # Search and filter section
    filter_frame = ctk.CTkFrame(
        main,
        fg_color="transparent"
    )
    filter_frame.pack(fill="x", pady=10)

    search_entry = ctk.CTkEntry(
        filter_frame,
        placeholder_text="Search by topic name...",
        width=300,
        height=40
    )
    search_entry.pack(side="left", padx=(0, 15))

    mode_filter = ctk.CTkOptionMenu(
        filter_frame,
        values=[
            "All Modes",
            "Topic Practice",
            "Smart Revision",
            "Mixed Revision"
        ],
        width=180,
        height=40
    )
    mode_filter.pack(side="left")

    history_frame = ctk.CTkScrollableFrame(
        main,
        fg_color="transparent"
    )
    history_frame.pack(fill="both", expand=True)

    def display_history():

        # Clear previous cards
        for widget in history_frame.winfo_children():
            widget.destroy()

        search_text = search_entry.get().lower().strip()
        selected_mode = mode_filter.get()

        filtered_history = []

        for session in history:

            topic = session["topic_name"].lower()

            mode = session["revision_mode"]

            display_mode = mode.replace(
                "_", " "
            ).title()

            # Search by topic
            if search_text and search_text not in topic:
                continue

            # Filter by mode
            if selected_mode != "All Modes":

                if display_mode != selected_mode:
                    continue

            filtered_history.append(session)

        if not filtered_history:

            ctk.CTkLabel(
                history_frame,
                text="No matching revision sessions found.",
                font=("Arial", 17),
                text_color=MUTED
            ).pack(pady=40)

            return

        for session in filtered_history:

            card = ctk.CTkFrame(
                history_frame,
                fg_color=WHITE,
                corner_radius=15
            )
            card.pack(fill="x", pady=8, padx=5)

            date = str(session["date"]).replace(
                "T", " "
            )[:19]

            total_seconds = session["total_seconds"]

            minutes = total_seconds // 60
            seconds = total_seconds % 60

            details = (
                f"Date: {date}\n"
                f"Mode: {session['revision_mode'].replace('_', ' ').title()}\n"
                f"Topic: {session['topic_name']}\n"
                f"Status: {session['status']}\n"
                f"Total Questions: {session['total_questions']}\n"
                f"Correct: {session['correct_answers']}   "
                f"Incorrect: {session['incorrect_answers']}\n"
                f"Accuracy: {session['accuracy']}%\n"
                f"Time Taken: {minutes} min {seconds} sec"
            )

            ctk.CTkLabel(
                card,
                text=f"Session #{session['session_id']}",
                font=("Arial", 19, "bold"),
                text_color=PURPLE
            ).pack(anchor="w", padx=20, pady=(15, 5))

            ctk.CTkLabel(
                card,
                text=details,
                font=("Arial", 14),
                text_color=TEXT,
                justify="left"
            ).pack(anchor="w", padx=20, pady=(5, 15))
            ctk.CTkButton(
            card,
            text="View Details",
            fg_color=PURPLE,
            hover_color="#5544C7",
            command=lambda sid=session["session_id"]: show_session_details(sid)
            ).pack(anchor="e", padx=20, pady=(0, 15))

    # Update results automatically
    search_entry.bind(
        "<KeyRelease>",
        lambda event: display_history()
    )

    mode_filter.configure(
        command=lambda choice: display_history()
    )

    display_history()

# ---------------- REVISION SCHEDULE PAGE ----------------

# ---------------- REVISION SCHEDULE PAGE ----------------

def quick_start_topic_revision(topic_id, available_questions=None):

    if available_questions is not None and available_questions <= 0:
        messagebox.showinfo(
            "No Questions Available",
            "This topic has no questions yet. Upload a PDF question bank in 'My Subjects' first."
        )
        return

    start_selected_revision(topic_id, "SCHEDULED")


def show_revision_schedule():

    user_id = CURRENT_USER_ID

    # Fetch schedule data
    result = get_revision_schedule(user_id)

    if "error" in result:
        messagebox.showerror("Error", str(result["error"]))
        return

    refresh_notification_badge()

    # ---------------- PAGE HEADER ----------------

    header_frame = ctk.CTkFrame(
        main,
        fg_color="transparent"
    )
    header_frame.pack(fill="x", pady=(0, 15))

    subtitle = ctk.CTkLabel(
        header_frame,
        text="Track your due, upcoming, and unscheduled revision topics.",
        font=("Arial", 14),
        text_color=MUTED
    )
    subtitle.pack(side="left")

    # Refresh button
    refresh_button = ctk.CTkButton(
        header_frame,
        text="⟳ Refresh",
        width=110,
        height=35,
        fg_color=PURPLE,
        hover_color="#5544C0",
        command=lambda: show_page("Revision Schedule")
    )
    refresh_button.pack(side="right")

    # ---------------- SUMMARY CARDS ----------------

    summary_frame = ctk.CTkFrame(
        main,
        fg_color="transparent"
    )
    summary_frame.pack(fill="x", pady=10)

    due_count = result.get("due_count", 0)
    upcoming_count = result.get("upcoming_count", 0)
    unscheduled_count = result.get("unscheduled_count", 0)

    # Due card
    due_card = ctk.CTkFrame(
        summary_frame,
        fg_color=WHITE,
        corner_radius=15
    )
    due_card.pack(side="left", fill="x", expand=True, padx=(0, 8))

    ctk.CTkLabel(
        due_card,
        text=str(due_count),
        font=("Arial", 30, "bold"),
        text_color="#E74C3C"
    ).pack(pady=(15, 0))

    ctk.CTkLabel(
        due_card,
        text="Due for Revision",
        font=("Arial", 14),
        text_color=MUTED
    ).pack(pady=(0, 15))

    # Upcoming card
    upcoming_card = ctk.CTkFrame(
        summary_frame,
        fg_color=WHITE,
        corner_radius=15
    )
    upcoming_card.pack(side="left", fill="x", expand=True, padx=8)

    ctk.CTkLabel(
        upcoming_card,
        text=str(upcoming_count),
        font=("Arial", 30, "bold"),
        text_color="#27AE60"
    ).pack(pady=(15, 0))

    ctk.CTkLabel(
        upcoming_card,
        text="Upcoming Revisions",
        font=("Arial", 14),
        text_color=MUTED
    ).pack(pady=(0, 15))

    # Not Scheduled Card
    unscheduled_card = ctk.CTkFrame(
        summary_frame,
        fg_color=WHITE,
        corner_radius=15
    )
    unscheduled_card.pack(side="left", fill="x", expand=True, padx=(8, 0))

    ctk.CTkLabel(
        unscheduled_card,
        text=str(unscheduled_count),
        font=("Arial", 30, "bold"),
        text_color=MUTED
    ).pack(pady=(15, 0))

    ctk.CTkLabel(
        unscheduled_card,
        text="Not Scheduled",
        font=("Arial", 14),
        text_color=MUTED
    ).pack(pady=(0, 15))

    # ---------------- TOPIC AREA ----------------

    topic_frame = ctk.CTkScrollableFrame(
        main,
        fg_color="transparent"
    )
    topic_frame.pack(fill="both", expand=True, pady=10)

    today = time.strftime("%Y-%m-%d")
    total_topics = due_count + upcoming_count + unscheduled_count

    # ---------------- DISPLAY TOPICS ----------------

    def display_topics(title, topics, empty_message):

        section_title = ctk.CTkLabel(
            topic_frame,
            text=f"{title} ({len(topics)})",
            font=("Arial", 20, "bold"),
            text_color=TEXT
        )
        section_title.pack(anchor="w", pady=(15, 10))

        # Empty state
        if not topics:

            empty_card = ctk.CTkFrame(
                topic_frame,
                fg_color=WHITE,
                corner_radius=12
            )
            empty_card.pack(fill="x", pady=5, padx=5)

            ctk.CTkLabel(
                empty_card,
                text=empty_message,
                font=("Arial", 14),
                text_color=MUTED,
                wraplength=750
            ).pack(pady=20, padx=20)

            return

        for topic in topics:

            raw_next = topic.get("next_revision_at")
            raw_last = topic.get("last_revised_at")

            next_date = str(raw_next)[:10] if raw_next else "Not scheduled"
            last_date = str(raw_last)[:10] if raw_last else "Never revised"

            interval = topic.get("revision_interval_days", 0)
            available_q = topic.get("available_questions", None)

            # Prefer backend-computed status for timezone consistency
            backend_status = topic.get("status")
            if backend_status:
                status = backend_status
            elif not raw_next:
                status = "NOT SCHEDULED"
            elif next_date < today:
                status = "OVERDUE"
            elif next_date == today:
                status = "DUE TODAY"
            else:
                status = "UPCOMING"

            if status == "OVERDUE":
                days_over = topic.get("days_overdue", 0)
                badge_text = f"OVERDUE ({days_over}d)" if days_over > 0 else "OVERDUE"
                status_color = "#E74C3C"
            elif status == "DUE TODAY":
                badge_text = "DUE TODAY"
                status_color = "#F39C12"
            elif status == "UPCOMING":
                days_until = topic.get("days_until_due", 0)
                badge_text = f"UPCOMING (in {days_until}d)" if days_until > 0 else "UPCOMING"
                status_color = "#27AE60"
            else:
                badge_text = "NOT SCHEDULED"
                status_color = MUTED

            # Topic card
            card = ctk.CTkFrame(
                topic_frame,
                fg_color=WHITE,
                corner_radius=15
            )
            card.pack(fill="x", pady=8, padx=5)

            # Topic name and status
            top_frame = ctk.CTkFrame(
                card,
                fg_color="transparent"
            )
            top_frame.pack(fill="x", padx=18, pady=(15, 6))

            ctk.CTkLabel(
                top_frame,
                text=topic.get("topic_name", "Unknown Topic"),
                font=("Arial", 18, "bold"),
                text_color=TEXT
            ).pack(side="left")

            ctk.CTkLabel(
                top_frame,
                text=badge_text,
                font=("Arial", 11, "bold"),
                text_color=WHITE,
                fg_color=status_color,
                corner_radius=8
            ).pack(side="right", padx=5, ipadx=10, ipady=5)

            # Subject & question count
            sub_info = f"Subject: {topic.get('subject_name', 'Unknown')}"
            if available_q is not None:
                sub_info += f"  •  {available_q} question{'s' if available_q != 1 else ''}"

            ctk.CTkLabel(
                card,
                text=sub_info,
                font=("Arial", 13),
                text_color=MUTED
            ).pack(anchor="w", padx=18, pady=2)

            # Revision details
            details = ctk.CTkFrame(
                card,
                fg_color=LIGHT_PURPLE,
                corner_radius=10
            )
            details.pack(fill="x", padx=18, pady=(8, 12))

            info_col = ctk.CTkFrame(details, fg_color="transparent")
            info_col.pack(side="left", fill="x", expand=True, padx=12, pady=8)

            ctk.CTkLabel(
                info_col,
                text=f"Last Revised: {last_date}",
                font=("Arial", 13),
                text_color=TEXT
            ).pack(anchor="w", pady=2)

            ctk.CTkLabel(
                info_col,
                text=f"Next Revision: {next_date}",
                font=("Arial", 13, "bold"),
                text_color=PURPLE
            ).pack(anchor="w", pady=2)

            ctk.CTkLabel(
                info_col,
                text=f"Revision Interval: {interval} day{'s' if interval != 1 else ''}",
                font=("Arial", 13),
                text_color=TEXT
            ).pack(anchor="w", pady=2)

            ctk.CTkButton(
                details,
                text="Revise Now →",
                width=130,
                height=36,
                corner_radius=10,
                fg_color=PURPLE,
                hover_color="#5544B8",
                font=("Arial", 13, "bold"),
                command=lambda tid=topic["topic_id"], aq=available_q: quick_start_topic_revision(tid, aq)
            ).pack(side="right", padx=15)

    # ---------------- DISPLAY SECTIONS ----------------

    if total_topics == 0:
        empty_all = ctk.CTkFrame(topic_frame, fg_color=WHITE, corner_radius=14)
        empty_all.pack(fill="x", pady=25, padx=5)
        ctk.CTkLabel(
            empty_all,
            text="No topics added yet. Visit 'My Subjects' to create subjects, add topics, and upload question banks.",
            font=("Arial", 15),
            text_color=MUTED,
            wraplength=700
        ).pack(pady=(25, 12), padx=20)
        ctk.CTkButton(
            empty_all,
            text="Go to My Subjects →",
            fg_color=PURPLE,
            hover_color="#5544B8",
            height=40,
            command=lambda: show_page("My Subjects")
        ).pack(pady=(0, 25))
        return

    display_topics(
        "Due for Revision",
        result.get("due_topics", []),
        "All caught up! No topics are overdue or due for revision right now."
    )

    display_topics(
        "Upcoming Revisions",
        result.get("upcoming_topics", []),
        "No upcoming revisions scheduled yet. Complete a revision session to schedule your next review."
    )

    display_topics(
        "Not Scheduled Yet",
        result.get("unscheduled_topics", []),
        "Every topic already has an active revision schedule."
    )


# ---------------- NOTIFICATIONS & REMINDERS PAGE ----------------

def show_notifications_page():

    header_row = ctk.CTkFrame(main, fg_color="transparent")
    header_row.pack(fill="x", pady=(15, 5))

    ctk.CTkLabel(
        header_row,
        text="Notifications & Reminders",
        font=("Arial", 30, "bold"),
        text_color=TEXT
    ).pack(side="left")

    ctk.CTkButton(
        header_row,
        text="⟳ Refresh",
        width=110,
        height=35,
        fg_color=PURPLE,
        hover_color="#5544B8",
        command=lambda: show_page("Notifications")
    ).pack(side="right")

    ctk.CTkLabel(
        main,
        text="Stay on top of overdue, due today, and upcoming scheduled revisions.",
        font=("Arial", 14),
        text_color=MUTED
    ).pack(anchor="w", pady=(0, 18))

    result = get_revision_notifications(CURRENT_USER_ID)
    if "error" in result:
        messagebox.showerror("Error", str(result["error"]))
        return

    refresh_notification_badge()

    counts = result.get("counts", {})
    overdue = result.get("overdue", [])
    due_today = result.get("due_today", [])
    upcoming = result.get("upcoming", [])

    # Summary cards
    summary_row = ctk.CTkFrame(main, fg_color="transparent")
    summary_row.pack(fill="x", pady=(0, 15))

    summary_cards = [
        ("Overdue Topics", counts.get("overdue_count", 0), "#E74C3C", "Immediate attention"),
        ("Due Today", counts.get("due_today_count", 0), "#F39C12", "Scheduled for today"),
        ("Upcoming (7 Days)", counts.get("upcoming_count", 0), "#27AE60", "Coming up soon"),
    ]

    for idx, (label, val, color, hint) in enumerate(summary_cards):
        card = ctk.CTkFrame(summary_row, fg_color=WHITE, corner_radius=14)
        padx = (0, 8) if idx == 0 else ((8, 0) if idx == 2 else 8)
        card.pack(side="left", fill="x", expand=True, padx=padx)

        ctk.CTkLabel(card, text=str(val), font=("Arial", 28, "bold"), text_color=color).pack(pady=(14, 2))
        ctk.CTkLabel(card, text=label, font=("Arial", 14, "bold"), text_color=TEXT).pack()
        ctk.CTkLabel(card, text=hint, font=("Arial", 11), text_color=MUTED).pack(pady=(2, 14))

    scroll = ctk.CTkScrollableFrame(main, fg_color="transparent")
    scroll.pack(fill="both", expand=True)

    if counts.get("total_alerts", 0) == 0:
        empty_card = ctk.CTkFrame(scroll, fg_color=WHITE, corner_radius=15)
        empty_card.pack(fill="x", pady=30, padx=5)
        ctk.CTkLabel(
            empty_card,
            text="You're all caught up!",
            font=("Arial", 20, "bold"),
            text_color="#27AE60"
        ).pack(pady=(30, 8))
        ctk.CTkLabel(
            empty_card,
            text="No overdue, due today, or upcoming revisions in the next 7 days.",
            font=("Arial", 14),
            text_color=MUTED
        ).pack(pady=(0, 20))
        ctk.CTkButton(
            empty_card,
            text="Open Revision Schedule",
            fg_color=LIGHT_PURPLE,
            hover_color="#DCD4FF",
            text_color=PURPLE,
            height=38,
            command=lambda: show_page("Revision Schedule")
        ).pack(pady=(0, 30))
        return

    def render_alert_group(title, items, badge_color, button_text):
        if not items:
            return
        ctk.CTkLabel(
            scroll,
            text=f"{title} ({len(items)})",
            font=("Arial", 19, "bold"),
            text_color=TEXT
        ).pack(anchor="w", pady=(12, 8), padx=4)

        for item in items:
            card = ctk.CTkFrame(scroll, fg_color=WHITE, corner_radius=14)
            card.pack(fill="x", pady=6, padx=4)

            left = ctk.CTkFrame(card, fg_color="transparent")
            left.pack(side="left", fill="both", expand=True, padx=18, pady=14)

            badge_row = ctk.CTkFrame(left, fg_color="transparent")
            badge_row.pack(anchor="w", pady=(0, 6))

            if item["type"] == "OVERDUE":
                badge_lbl = f"OVERDUE • {item['days_overdue']}d"
            elif item["type"] == "DUE_TODAY":
                badge_lbl = "DUE TODAY"
            else:
                badge_lbl = f"IN {item['days_until_due']} DAY{'S' if item['days_until_due'] != 1 else ''}"

            ctk.CTkLabel(
                badge_row,
                text=badge_lbl,
                font=("Arial", 11, "bold"),
                text_color=WHITE,
                fg_color=badge_color,
                corner_radius=6
            ).pack(side="left", ipadx=8, ipady=3)

            ctk.CTkLabel(
                badge_row,
                text=f"  {item['subject_name']}",
                font=("Arial", 13, "bold"),
                text_color=MUTED
            ).pack(side="left", padx=6)

            ctk.CTkLabel(
                left,
                text=item["topic_name"],
                font=("Arial", 17, "bold"),
                text_color=TEXT
            ).pack(anchor="w")

            ctk.CTkLabel(
                left,
                text=item["message"],
                font=("Arial", 13),
                text_color=MUTED,
                wraplength=650,
                justify="left"
            ).pack(anchor="w", pady=(4, 0))

            ctk.CTkButton(
                card,
                text=button_text,
                width=135,
                height=38,
                corner_radius=10,
                fg_color=PURPLE,
                hover_color="#5544B8",
                font=("Arial", 13, "bold"),
                command=lambda tid=item["topic_id"], aq=item.get("available_questions", 0): quick_start_topic_revision(tid, aq)
            ).pack(side="right", padx=18)

    render_alert_group("Overdue Revisions", overdue, "#E74C3C", "Revise Now →")
    render_alert_group("Due Today", due_today, "#F39C12", "Start Revision →")
    render_alert_group("Upcoming Revisions (Next 7 Days)", upcoming, "#27AE60", "Practice Early →")


# ---------------- DASHBOARD PAGE ----------------

def show_dashboard():

    ctk.CTkLabel(
        main,
        text="Dashboard",
        font=("Arial", 30, "bold"),
        text_color=TEXT
    ).pack(anchor="w", pady=(15, 4))

    ctk.CTkLabel(
        main,
        text="Your study overview, urgent reminders, and recent revision activity.",
        font=("Arial", 14),
        text_color=MUTED
    ).pack(anchor="w", pady=(0, 18))

    analytics = get_analytics_dashboard(CURRENT_USER_ID)
    notif_data = get_revision_notifications(CURRENT_USER_ID)
    history_data = get_revision_history(CURRENT_USER_ID)

    refresh_notification_badge()

    summary = analytics.get("summary", {}) if "error" not in analytics else {}
    notif_counts = notif_data.get("counts", {}) if "error" not in notif_data else {}
    urgent_items = []
    if "error" not in notif_data:
        urgent_items = notif_data.get("overdue", []) + notif_data.get("due_today", [])

    recent_history = (
        history_data.get("history", [])[:4]
        if "error" not in history_data else []
    )

    scroll = ctk.CTkScrollableFrame(main, fg_color="transparent")
    scroll.pack(fill="both", expand=True)

    # Hero Welcome + Reminder Banner
    overdue_n = notif_counts.get("overdue_count", 0)
    due_today_n = notif_counts.get("due_today_count", 0)

    if overdue_n > 0 or due_today_n > 0:
        hero_msg = (
            f"You have {overdue_n} overdue and {due_today_n} due-today topic(s) ready for revision."
        )
    else:
        hero_msg = "You're all caught up on scheduled revisions. Keep building momentum!"

    hero = ctk.CTkFrame(scroll, fg_color=PURPLE, corner_radius=18)
    hero.pack(fill="x", pady=(0, 18))

    hero_inner = ctk.CTkFrame(hero, fg_color="transparent")
    hero_inner.pack(fill="x", padx=25, pady=22)

    ctk.CTkLabel(
        hero_inner,
        text="Welcome back to RecallBox",
        font=("Arial", 23, "bold"),
        text_color=WHITE
    ).pack(anchor="w")

    ctk.CTkLabel(
        hero_inner,
        text=hero_msg,
        font=("Arial", 14),
        text_color="#E8E3FF"
    ).pack(anchor="w", pady=(6, 14))

    hero_btns = ctk.CTkFrame(hero_inner, fg_color="transparent")
    hero_btns.pack(anchor="w")

    ctk.CTkButton(
        hero_btns,
        text="▶ Start Revision",
        fg_color=WHITE,
        text_color=PURPLE,
        hover_color="#E8E3FF",
        height=40,
        font=("Arial", 14, "bold"),
        command=show_revision_mode_popup
    ).pack(side="left", padx=(0, 10))

    ctk.CTkButton(
        hero_btns,
        text="View Analytics",
        fg_color="#5544B8",
        text_color=WHITE,
        hover_color="#4636A3",
        height=40,
        font=("Arial", 13, "bold"),
        command=lambda: show_page("Analytics")
    ).pack(side="left")

    # 4 KPI Cards
    kpi_row = ctk.CTkFrame(scroll, fg_color="transparent")
    kpi_row.pack(fill="x", pady=(0, 18))

    kpis = [
        ("Questions Attempted", str(summary.get("total_questions_attempted", 0)), f"{summary.get('total_questions_available', 0)} in bank"),
        ("Overall Accuracy", f"{summary.get('overall_accuracy', 0)}%", f"{summary.get('correct_answers', 0)} correct"),
        ("Topics Due", str(summary.get("due_topics_count", 0)), f"{overdue_n} overdue"),
        ("Sessions Completed", str(summary.get("completed_sessions", 0)), f"{summary.get('total_sessions', 0)} total"),
    ]

    for idx, (title, val, sub) in enumerate(kpis):
        card = ctk.CTkFrame(kpi_row, fg_color=WHITE, corner_radius=14, height=115)
        padx = (0, 6) if idx == 0 else ((6, 0) if idx == 3 else 6)
        card.pack(side="left", fill="both", expand=True, padx=padx)
        card.pack_propagate(False)

        ctk.CTkLabel(card, text=title, font=("Arial", 13), text_color=MUTED).pack(anchor="w", padx=16, pady=(14, 2))
        ctk.CTkLabel(card, text=val, font=("Arial", 26, "bold"), text_color=PURPLE).pack(anchor="w", padx=16)
        ctk.CTkLabel(card, text=sub, font=("Arial", 11), text_color=MUTED).pack(anchor="w", padx=16)

    # Lower 2-Column Section: Reminders + Recent History
    columns = ctk.CTkFrame(scroll, fg_color="transparent")
    columns.pack(fill="both", expand=True)
    columns.grid_columnconfigure((0, 1), weight=1)

    # Left: Due & Overdue Reminders
    rem_panel = ctk.CTkFrame(columns, fg_color=WHITE, corner_radius=15)
    rem_panel.grid(row=0, column=0, sticky="nsew", padx=(0, 8), pady=4)

    rem_hdr = ctk.CTkFrame(rem_panel, fg_color="transparent")
    rem_hdr.pack(fill="x", padx=18, pady=(16, 10))
    ctk.CTkLabel(rem_hdr, text="Revision Reminders", font=("Arial", 18, "bold"), text_color=TEXT).pack(side="left")
    ctk.CTkButton(
        rem_hdr,
        text="See All →",
        width=85,
        height=28,
        fg_color=LIGHT_PURPLE,
        hover_color="#DCD4FF",
        text_color=PURPLE,
        font=("Arial", 12, "bold"),
        command=lambda: show_page("Notifications")
    ).pack(side="right")

    if not urgent_items:
        ctk.CTkLabel(
            rem_panel,
            text="No overdue or due-today topics.\nCheck 'Revision Schedule' for upcoming dates.",
            font=("Arial", 13),
            text_color=MUTED
        ).pack(pady=35, padx=20)
    else:
        for item in urgent_items[:4]:
            row = ctk.CTkFrame(rem_panel, fg_color=BG, corner_radius=10)
            row.pack(fill="x", padx=16, pady=5)

            badge_c = "#E74C3C" if item["type"] == "OVERDUE" else "#F39C12"
            badge_t = f"OVERDUE {item['days_overdue']}d" if item["type"] == "OVERDUE" else "DUE TODAY"

            info = ctk.CTkFrame(row, fg_color="transparent")
            info.pack(side="left", fill="x", expand=True, padx=12, pady=10)
            ctk.CTkLabel(info, text=item["topic_name"], font=("Arial", 14, "bold"), text_color=TEXT).pack(anchor="w")
            ctk.CTkLabel(info, text=f"{item['subject_name']}  •  {badge_t}", font=("Arial", 11, "bold"), text_color=badge_c).pack(anchor="w")

            ctk.CTkButton(
                row,
                text="Revise",
                width=75,
                height=30,
                fg_color=PURPLE,
                hover_color="#5544B8",
                command=lambda tid=item["topic_id"], aq=item.get("available_questions", 0): quick_start_topic_revision(tid, aq)
            ).pack(side="right", padx=12)

    # Right: Recent Revision Sessions
    rec_panel = ctk.CTkFrame(columns, fg_color=WHITE, corner_radius=15)
    rec_panel.grid(row=0, column=1, sticky="nsew", padx=(8, 0), pady=4)

    rec_hdr = ctk.CTkFrame(rec_panel, fg_color="transparent")
    rec_hdr.pack(fill="x", padx=18, pady=(16, 10))
    ctk.CTkLabel(rec_hdr, text="Recent Sessions", font=("Arial", 18, "bold"), text_color=TEXT).pack(side="left")
    ctk.CTkButton(
        rec_hdr,
        text="History →",
        width=85,
        height=28,
        fg_color=LIGHT_PURPLE,
        hover_color="#DCD4FF",
        text_color=PURPLE,
        font=("Arial", 12, "bold"),
        command=lambda: show_page("Revision History")
    ).pack(side="right")

    if not recent_history:
        ctk.CTkLabel(
            rec_panel,
            text="No revision sessions recorded yet.\nStart your first revision session above!",
            font=("Arial", 13),
            text_color=MUTED
        ).pack(pady=35, padx=20)
    else:
        for sess in recent_history:
            row = ctk.CTkFrame(rec_panel, fg_color=BG, corner_radius=10)
            row.pack(fill="x", padx=16, pady=5)

            info = ctk.CTkFrame(row, fg_color="transparent")
            info.pack(side="left", fill="x", expand=True, padx=12, pady=10)
            ctk.CTkLabel(info, text=sess["topic_name"], font=("Arial", 14, "bold"), text_color=TEXT).pack(anchor="w")
            ctk.CTkLabel(
                info,
                text=f"{sess['revision_mode'].replace('_', ' ').title()}  •  {sess['correct_answers']}/{sess['total_questions']} ({sess['accuracy']}%)",
                font=("Arial", 12),
                text_color=MUTED
            ).pack(anchor="w")

            ctk.CTkButton(
                row,
                text="Details",
                width=75,
                height=30,
                fg_color=LIGHT_PURPLE,
                hover_color="#DCD4FF",
                text_color=PURPLE,
                command=lambda sid=sess["session_id"]: show_session_details(sid)
            ).pack(side="right", padx=12)


# ---------------- ANALYTICS DASHBOARD PAGE ----------------

def _perf_color(accuracy):
    if accuracy < 50:
        return "#E74C3C"
    if accuracy < 75:
        return "#F39C12"
    return "#27AE60"


def show_analytics_page():

    header_row = ctk.CTkFrame(main, fg_color="transparent")
    header_row.pack(fill="x", pady=(15, 5))

    ctk.CTkLabel(
        header_row,
        text="Analytics Dashboard",
        font=("Arial", 30, "bold"),
        text_color=TEXT
    ).pack(side="left")

    ctk.CTkButton(
        header_row,
        text="⟳ Refresh",
        width=110,
        height=35,
        fg_color=PURPLE,
        hover_color="#5544B8",
        command=lambda: show_page("Analytics")
    ).pack(side="right")

    ctk.CTkLabel(
        main,
        text="Analyze your accuracy, subject-wise and topic-wise performance, and progress trends.",
        font=("Arial", 14),
        text_color=MUTED
    ).pack(anchor="w", pady=(0, 15))

    data = get_analytics_dashboard(CURRENT_USER_ID)
    if "error" in data:
        messagebox.showerror("Error", str(data["error"]))
        return

    summary = data.get("summary", {})
    subjects_perf = data.get("subject_performance", [])
    topics_perf = data.get("topic_performance", [])
    trends = data.get("performance_trends", [])

    scroll = ctk.CTkScrollableFrame(main, fg_color="transparent")
    scroll.pack(fill="both", expand=True)

    # Top 4 KPI Cards
    kpi_row = ctk.CTkFrame(scroll, fg_color="transparent")
    kpi_row.pack(fill="x", pady=(0, 15))

    total_attempted = summary.get("total_questions_attempted", 0)
    correct_n = summary.get("correct_answers", 0)
    incorrect_n = summary.get("incorrect_answers", 0)
    overall_acc = summary.get("overall_accuracy", 0.0)
    avg_time = summary.get("average_time", 0.0)

    kpis = [
        ("Questions Attempted", str(total_attempted), f"{summary.get('unique_questions_attempted', 0)} unique questions", PURPLE),
        ("Overall Accuracy", f"{overall_acc}%", f"Across {summary.get('total_sessions', 0)} sessions", _perf_color(overall_acc) if total_attempted > 0 else PURPLE),
        ("Correct / Incorrect", f"{correct_n} / {incorrect_n}", "Total answered breakdown", "#27AE60"),
        ("Avg. Answer Time", f"{avg_time}s", f"Total questions in bank: {summary.get('total_questions_available', 0)}", PURPLE),
    ]

    for idx, (label, val, sub, color) in enumerate(kpis):
        card = ctk.CTkFrame(kpi_row, fg_color=WHITE, corner_radius=14, height=115)
        padx = (0, 6) if idx == 0 else ((6, 0) if idx == 3 else 6)
        card.pack(side="left", fill="both", expand=True, padx=padx)
        card.pack_propagate(False)

        ctk.CTkLabel(card, text=label, font=("Arial", 13), text_color=MUTED).pack(anchor="w", padx=16, pady=(14, 2))
        ctk.CTkLabel(card, text=val, font=("Arial", 25, "bold"), text_color=color).pack(anchor="w", padx=16)
        ctk.CTkLabel(card, text=sub, font=("Arial", 11), text_color=MUTED).pack(anchor="w", padx=16)

    if total_attempted == 0:
        empty_card = ctk.CTkFrame(scroll, fg_color=WHITE, corner_radius=15)
        empty_card.pack(fill="x", pady=20, padx=4)
        ctk.CTkLabel(
            empty_card,
            text="No answer attempts recorded yet.",
            font=("Arial", 18, "bold"),
            text_color=TEXT
        ).pack(pady=(28, 6))
        ctk.CTkLabel(
            empty_card,
            text="Complete a revision session to unlock charts, subject breakdowns, and performance trends.",
            font=("Arial", 14),
            text_color=MUTED
        ).pack(pady=(0, 18))
        ctk.CTkButton(
            empty_card,
            text="▶ Start Revision",
            fg_color=PURPLE,
            hover_color="#5544B8",
            height=40,
            command=show_revision_mode_popup
        ).pack(pady=(0, 28))
        return

    # Charts Row 1: Performance Trend (Left) + Correct vs Incorrect Donut (Right)
    charts_row = ctk.CTkFrame(scroll, fg_color="transparent")
    charts_row.pack(fill="x", pady=(0, 15))
    charts_row.grid_columnconfigure(0, weight=3)
    charts_row.grid_columnconfigure(1, weight=2)

    # Trend Chart Card
    trend_card = ctk.CTkFrame(charts_row, fg_color=WHITE, corner_radius=15)
    trend_card.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
    ctk.CTkLabel(
        trend_card,
        text="Performance Trend (Accuracy Over Sessions)",
        font=("Arial", 16, "bold"),
        text_color=TEXT
    ).pack(anchor="w", padx=18, pady=(14, 4))

    if trends:
        fig1 = Figure(figsize=(5.6, 2.8), dpi=96, facecolor=WHITE)
        ax1 = fig1.add_subplot(111)
        ax1.set_facecolor(WHITE)

        x_labels = [f"S{t['session_id']}\n{t['short_date']}" for t in trends[-10:]]
        y_vals = [t["accuracy"] for t in trends[-10:]]
        x_idx = list(range(len(x_labels)))

        ax1.plot(x_idx, y_vals, marker="o", color=PURPLE, linewidth=2.4, markersize=6)
        ax1.fill_between(x_idx, y_vals, color=LIGHT_PURPLE, alpha=0.7)
        ax1.axhline(75, color="#27AE60", linestyle="--", linewidth=1, alpha=0.7, label="Target (75%)")
        ax1.set_ylim(0, 108)
        ax1.set_xticks(x_idx)
        ax1.set_xticklabels(x_labels, fontsize=8, color=MUTED)
        ax1.tick_params(axis="y", labelsize=8, colors=MUTED)
        ax1.set_ylabel("Accuracy %", fontsize=9, color=MUTED)
        ax1.spines["top"].set_visible(False)
        ax1.spines["right"].set_visible(False)
        ax1.spines["left"].set_color("#E2E0F0")
        ax1.spines["bottom"].set_color("#E2E0F0")
        ax1.grid(axis="y", linestyle=":", alpha=0.5)
        ax1.legend(loc="lower right", frameon=False, fontsize=8)
        fig1.tight_layout()

        canvas1 = FigureCanvasTkAgg(fig1, master=trend_card)
        canvas1.draw()
        canvas1.get_tk_widget().pack(fill="both", expand=True, padx=10, pady=(0, 12))
    else:
        ctk.CTkLabel(
            trend_card,
            text="Complete at least one session with attempts to view trends.",
            font=("Arial", 13),
            text_color=MUTED
        ).pack(pady=60)

    # Donut Chart Card: Correct vs Incorrect
    donut_card = ctk.CTkFrame(charts_row, fg_color=WHITE, corner_radius=15)
    donut_card.grid(row=0, column=1, sticky="nsew", padx=(8, 0))
    ctk.CTkLabel(
        donut_card,
        text="Correct vs Incorrect Answers",
        font=("Arial", 16, "bold"),
        text_color=TEXT
    ).pack(anchor="w", padx=18, pady=(14, 4))

    fig2 = Figure(figsize=(3.8, 2.8), dpi=96, facecolor=WHITE)
    ax2 = fig2.add_subplot(111)
    ax2.set_facecolor(WHITE)

    sizes = [correct_n, incorrect_n]
    colors = ["#27AE60", "#E74C3C"]
    labels = [f"Correct ({correct_n})", f"Incorrect ({incorrect_n})"]
    ax2.pie(
        sizes,
        labels=labels,
        colors=colors,
        startangle=90,
        wedgeprops={"width": 0.42, "edgecolor": WHITE, "linewidth": 2},
        textprops={"fontsize": 9, "color": TEXT}
    )
    ax2.text(0, 0, f"{overall_acc}%", ha="center", va="center", fontsize=14, fontweight="bold", color=PURPLE)
    fig2.tight_layout()

    canvas2 = FigureCanvasTkAgg(fig2, master=donut_card)
    canvas2.draw()
    canvas2.get_tk_widget().pack(fill="both", expand=True, padx=10, pady=(0, 12))

    # Subject-wise Bar Chart & Cards
    attempted_subjects = [s for s in subjects_perf if s["total_attempts"] > 0]
    if attempted_subjects:
        subj_chart_card = ctk.CTkFrame(scroll, fg_color=WHITE, corner_radius=15)
        subj_chart_card.pack(fill="x", pady=(0, 15))
        ctk.CTkLabel(
            subj_chart_card,
            text="Subject-Wise Accuracy Comparison",
            font=("Arial", 16, "bold"),
            text_color=TEXT
        ).pack(anchor="w", padx=18, pady=(14, 4))

        fig3 = Figure(figsize=(8.5, 2.5), dpi=96, facecolor=WHITE)
        ax3 = fig3.add_subplot(111)
        ax3.set_facecolor(WHITE)

        s_names = [s["subject_name"] for s in attempted_subjects]
        s_accs = [s["accuracy"] for s in attempted_subjects]
        s_colors = [_perf_color(a) for a in s_accs]

        bars = ax3.barh(s_names, s_accs, color=s_colors, height=0.55)
        ax3.set_xlim(0, 110)
        ax3.set_xlabel("Accuracy (%)", fontsize=9, color=MUTED)
        ax3.tick_params(axis="both", labelsize=9, colors=TEXT)
        ax3.spines["top"].set_visible(False)
        ax3.spines["right"].set_visible(False)
        ax3.spines["left"].set_color("#E2E0F0")
        ax3.spines["bottom"].set_color("#E2E0F0")
        for bar, acc in zip(bars, s_accs):
            ax3.text(acc + 1.5, bar.get_y() + bar.get_height() / 2, f"{acc}%", va="center", fontsize=9, color=TEXT, fontweight="bold")
        fig3.tight_layout()

        canvas3 = FigureCanvasTkAgg(fig3, master=subj_chart_card)
        canvas3.draw()
        canvas3.get_tk_widget().pack(fill="x", padx=10, pady=(0, 12))

    # Subject-wise Performance Details
    ctk.CTkLabel(
        scroll,
        text="Subject-Wise Performance",
        font=("Arial", 20, "bold"),
        text_color=TEXT
    ).pack(anchor="w", pady=(8, 8))

    for subj in subjects_perf:
        s_card = ctk.CTkFrame(scroll, fg_color=WHITE, corner_radius=14)
        s_card.pack(fill="x", pady=5)

        s_top = ctk.CTkFrame(s_card, fg_color="transparent")
        s_top.pack(fill="x", padx=18, pady=(12, 4))

        ctk.CTkLabel(s_top, text=subj["subject_name"], font=("Arial", 16, "bold"), text_color=TEXT).pack(side="left")
        s_acc = subj["accuracy"]
        s_col = _perf_color(s_acc) if subj["total_attempts"] > 0 else MUTED
        ctk.CTkLabel(s_top, text=f"{s_acc}% Accuracy", font=("Arial", 14, "bold"), text_color=s_col).pack(side="right")

        ctk.CTkLabel(
            s_card,
            text=(
                f"Topics: {subj['topic_count']}  •  Attempts: {subj['total_attempts']}  •  "
                f"Correct: {subj['correct_answers']}  •  Incorrect: {subj['incorrect_answers']}  •  "
                f"Avg Time: {subj['average_time']}s"
            ),
            font=("Arial", 12),
            text_color=MUTED
        ).pack(anchor="w", padx=18, pady=(0, 8))

        bar = ctk.CTkProgressBar(s_card, height=10, corner_radius=6, progress_color=s_col)
        bar.pack(fill="x", padx=18, pady=(0, 12))
        bar.set(max(0.0, min(s_acc / 100.0, 1.0)))

    # Topic-wise Performance Details
    ctk.CTkLabel(
        scroll,
        text="Topic-Wise Performance",
        font=("Arial", 20, "bold"),
        text_color=TEXT
    ).pack(anchor="w", pady=(16, 8))

    for topic in topics_perf:
        t_card = ctk.CTkFrame(scroll, fg_color=WHITE, corner_radius=14)
        t_card.pack(fill="x", pady=5)

        t_top = ctk.CTkFrame(t_card, fg_color="transparent")
        t_top.pack(fill="x", padx=18, pady=(12, 4))

        ctk.CTkLabel(
            t_top,
            text=f"{topic['topic_name']}  ({topic['subject_name']})",
            font=("Arial", 15, "bold"),
            text_color=TEXT
        ).pack(side="left")

        prio = topic["revision_priority"]
        prio_col = "#E74C3C" if prio == "HIGH" else ("#F39C12" if prio == "MEDIUM" else "#27AE60")
        ctk.CTkLabel(
            t_top,
            text=f"{prio} PRIORITY",
            font=("Arial", 10, "bold"),
            text_color=WHITE,
            fg_color=prio_col,
            corner_radius=6
        ).pack(side="right", ipadx=8, ipady=3)

        t_acc = topic["accuracy"]
        t_col = _perf_color(t_acc) if topic["total_attempts"] > 0 else MUTED

        mid = ctk.CTkFrame(t_card, fg_color="transparent")
        mid.pack(fill="x", padx=18, pady=(2, 8))
        ctk.CTkLabel(
            mid,
            text=(
                f"Attempts: {topic['total_attempts']}  •  Correct: {topic['correct_answers']}  •  "
                f"Incorrect: {topic['incorrect_answers']}  •  Accuracy: {t_acc}%  •  "
                f"Avg Time: {topic['average_time']}s"
            ),
            font=("Arial", 12),
            text_color=MUTED
        ).pack(side="left")

        ctk.CTkButton(
            mid,
            text="Practice →",
            width=95,
            height=28,
            fg_color=LIGHT_PURPLE,
            hover_color="#DCD4FF",
            text_color=PURPLE,
            font=("Arial", 12, "bold"),
            command=lambda tid=topic["topic_id"], aq=topic["available_questions"]: quick_start_topic_revision(tid, aq)
        ).pack(side="right")

        t_bar = ctk.CTkProgressBar(t_card, height=8, corner_radius=5, progress_color=t_col)
        t_bar.pack(fill="x", padx=18, pady=(0, 12))
        t_bar.set(max(0.0, min(t_acc / 100.0, 1.0)))


# ---------------- PAGE NAVIGATION ----------------

def show_page(page_name):

    # Update selected sidebar button
    update_sidebar(page_name)

    clear_main()

    if page_name == "Dashboard":

        show_dashboard()

    elif page_name == "My Subjects":

        show_my_subjects(main)

    elif page_name == "Revision History":

        show_revision_history()

    elif page_name == "Revision Schedule":

        heading = ctk.CTkLabel(
            main,
            text="Revision Schedule",
            font=("Arial", 30, "bold"),
            text_color=TEXT
        )
        heading.pack(anchor="w", pady=(15, 5))

        show_revision_schedule()

    elif page_name == "Notifications":

        show_notifications_page()

    elif page_name == "Analytics":

        show_analytics_page()

    elif page_name == "Start Revision":

        heading = ctk.CTkLabel(
            main,
            text=page_name,
            font=("Arial", 30, "bold"),
            text_color=TEXT
        )

        heading.pack(anchor="w", pady=(15, 5))

        subtitle = ctk.CTkLabel(
            main,
            text="Manage your learning and improve your memory.",
            font=("Arial", 14),
            text_color=MUTED
        )

        subtitle.pack(anchor="w", pady=(0, 25))

        show_revision_home()


# ---------------- START REVISION HOME ----------------

def show_revision_home():

    analytics = get_analytics_dashboard(CURRENT_USER_ID)
    summary = analytics.get("summary", {}) if "error" not in analytics else {}

    notif_data = get_revision_notifications(CURRENT_USER_ID)
    notif_counts = notif_data.get("counts", {}) if "error" not in notif_data else {}
    urgent_count = notif_counts.get("urgent_count", 0)

    # Welcome Card
    welcome = ctk.CTkFrame(
        main,
        fg_color=PURPLE,
        corner_radius=18,
        height=180
    )

    welcome.pack(fill="x", pady=(0, 20))
    welcome.pack_propagate(False)

    ctk.CTkLabel(
        welcome,
        text="Ready to strengthen your memory?",
        font=("Arial", 23, "bold"),
        text_color=WHITE
    ).pack(anchor="w", padx=25, pady=(20, 8))

    ctk.CTkLabel(
        welcome,
        text="Small revisions today lead to better learning tomorrow.",
        font=("Arial", 14),
        text_color="#E8E3FF"
    ).pack(anchor="w", padx=25)

    # Start Revision Button
    ctk.CTkButton(
        welcome,
        text="Start Revision",
        fg_color="#FFFFFF",
        text_color=PURPLE,
        hover_color="#E8E3FF",
        command=show_revision_mode_popup
    ).pack(anchor="w", padx=25, pady=12)

    if urgent_count > 0:
        alert_bar = ctk.CTkFrame(main, fg_color=LIGHT_PURPLE, corner_radius=12)
        alert_bar.pack(fill="x", pady=(0, 18))

        ctk.CTkLabel(
            alert_bar,
            text=f"Reminder: {urgent_count} topic{'s are' if urgent_count != 1 else ' is'} due or overdue for revision.",
            font=("Arial", 13, "bold"),
            text_color=PURPLE
        ).pack(side="left", padx=18, pady=12)

        ctk.CTkButton(
            alert_bar,
            text="View Reminders →",
            width=140,
            height=32,
            fg_color=PURPLE,
            hover_color="#5544B8",
            command=lambda: show_page("Notifications")
        ).pack(side="right", padx=16, pady=8)

    # Statistics (live from backend)
    stats = ctk.CTkFrame(
        main,
        fg_color="transparent"
    )

    stats.pack(fill="x", pady=5)

    total_q = summary.get("total_questions_available", 0)
    accuracy_val = summary.get("overall_accuracy", 0.0)
    due_val = summary.get("due_topics_count", 0)
    total_attempts = summary.get("total_questions_attempted", 0)

    cards = [
        ("Questions", str(total_q), f"{total_attempts} attempts recorded"),
        ("Accuracy", f"{accuracy_val}%", "Overall performance"),
        ("Topics Due", f"{due_val:02d}", "Need revision"),
    ]

    for title, value, description in cards:

        card = ctk.CTkFrame(
            stats,
            fg_color=WHITE,
            corner_radius=15,
            height=125
        )

        card.pack(
            side="left",
            fill="both",
            expand=True,
            padx=7
        )

        card.pack_propagate(False)

        ctk.CTkLabel(
            card,
            text=title,
            font=("Arial", 14),
            text_color=MUTED
        ).pack(anchor="w", padx=18, pady=(15, 3))

        ctk.CTkLabel(
            card,
            text=value,
            font=("Arial", 27, "bold"),
            text_color=PURPLE
        ).pack(anchor="w", padx=18)

        ctk.CTkLabel(
            card,
            text=description,
            font=("Arial", 11),
            text_color=MUTED
        ).pack(anchor="w", padx=18)


# ---------------- START APPLICATION ----------------

show_page("Dashboard")

app.mainloop()
