import customtkinter as ctk
from tkinter import messagebox, filedialog
import os

from pdf_question_extractor import extract_pdf_text, parse_questions
from api_client import (
    get_bank_questions, save_questions, get_revision_subjects,
    get_revision_topics, add_revision_topic, create_question_bank,
    get_question_banks, update_question, delete_revision_topic,
    delete_question_bank, delete_question
)


# ---------------- CONFIGURATION ----------------

BG = "#F7F7FC"
PURPLE = "#6957D8"
LIGHT_PURPLE = "#EEEAFE"
TEXT = "#25243A"
MUTED = "#85849A"
WHITE = "#FFFFFF"


# ---------------- TEMPORARY SUBJECT STORAGE ----------------

subjects = []
selected_subject = None

next_subject_id = 1
next_topic_id = 1


# ---------------- MAIN MY SUBJECTS PAGE ----------------

def show_my_subjects(parent):

    global main, subjects

    main = parent

    user_id = 1

    subjects_result = get_revision_subjects(user_id)

    if "error" in subjects_result:
        messagebox.showerror(
            "Loading Error",
            str(subjects_result["error"])
        )
        return

    subjects = []

    for subject_name in subjects_result["subjects"]:

        topics_result = get_revision_topics(
            user_id,
            subject_name
        )

        if "error" in topics_result:
            messagebox.showerror(
                "Loading Error",
                str(topics_result["error"])
            )
            return

        subject_topics = []

        for topic in topics_result["topics"]:

            subject_topics.append({
                "id": topic["revision_topic_id"],
                "name": topic["topic_name"],
                "pdf": None,
                "questions": []
            })

        subjects.append({
            "name": subject_name,
            "topics": subject_topics
        })

    clear_main()
    show_subjects_page()


def clear_main():

    for widget in main.winfo_children():
        widget.destroy()


# ---------------- DISPLAY SUBJECTS ----------------

def show_subjects_page():

    clear_main()

    heading = ctk.CTkLabel(
        main,
        text="My Subjects",
        font=("Arial", 30, "bold"),
        text_color=TEXT
    )
    heading.pack(anchor="w", pady=(15, 5))

    subtitle = ctk.CTkLabel(
        main,
        text="Organize your subjects and manage your learning topics.",
        font=("Arial", 14),
        text_color=MUTED
    )
    subtitle.pack(anchor="w", pady=(0, 25))

    ctk.CTkButton(
        main,
        text="+ Add Subject",
        width=160,
        height=40,
        fg_color=PURPLE,
        hover_color="#5544B8",
        command=add_subject
    ).pack(anchor="e", pady=(0, 20))

    subject_container = ctk.CTkScrollableFrame(
        main,
        fg_color="transparent"
    )
    subject_container.pack(fill="both", expand=True)

    if not subjects:

        ctk.CTkLabel(
            subject_container,
            text="No subjects added yet.\nClick '+ Add Subject' to get started.",
            font=("Arial", 17),
            text_color=MUTED
        ).pack(pady=100)

    else:

        for subject in subjects:

            subject_card = ctk.CTkFrame(
                subject_container,
                fg_color=WHITE,
                corner_radius=15,
                height=110
            )
            subject_card.pack(fill="x", pady=8)
            subject_card.pack_propagate(False)

            ctk.CTkLabel(
                subject_card,
                text=subject["name"],
                font=("Arial", 19, "bold"),
                text_color=TEXT
            ).pack(side="left", padx=25)

            ctk.CTkButton(
                subject_card,
                text="Open Subject →",
                width=140,
                fg_color=LIGHT_PURPLE,
                hover_color="#DCD4FF",
                text_color=PURPLE,
                command=lambda s=subject: show_subject_details(s)
            ).pack(side="right", padx=20)


# ---------------- ADD SUBJECT ----------------

def add_subject():

    dialog = ctk.CTkToplevel(main)
    dialog.title("Add Subject")
    dialog.geometry("400x230")
    dialog.resizable(False, False)
    dialog.grab_set()

    ctk.CTkLabel(
        dialog,
        text="Create New Subject",
        font=("Arial", 21, "bold"),
        text_color=TEXT
    ).pack(pady=(25, 15))

    subject_entry = ctk.CTkEntry(
        dialog,
        placeholder_text="Enter subject name",
        width=300,
        height=40
    )
    subject_entry.pack(pady=10)

    def save_subject():

        subject_name = subject_entry.get().strip()

        if not subject_name:
            messagebox.showwarning(
                "Input Required",
                "Please enter a subject name.",
                parent=dialog
            )
            return

        if any(s["name"].lower() == subject_name.lower()
               for s in subjects):
            messagebox.showwarning(
                "Duplicate Subject",
                "This subject already exists.",
                parent=dialog
            )
            return

        subjects.append({
            "name": subject_name,
            "topics": []
        })

        dialog.destroy()
        show_subjects_page()

    ctk.CTkButton(
        dialog,
        text="Save Subject",
        width=150,
        fg_color=PURPLE,
        hover_color="#5544B8",
        command=save_subject
    ).pack(pady=15)

# ---------------- SUBJECT DETAILS ----------------

# ---------------- SUBJECT DETAILS ----------------

def show_subject_details(subject):

    clear_main()

    # Back button
    ctk.CTkButton(
        main,
        text="← Back to Subjects",
        fg_color="transparent",
        text_color=PURPLE,
        hover_color=LIGHT_PURPLE,
        command=show_subjects_page
    ).pack(anchor="w", pady=(10, 15))

    # Subject title
    ctk.CTkLabel(
        main,
        text=subject["name"],
        font=("Arial", 28, "bold"),
        text_color=TEXT
    ).pack(anchor="w", pady=5)

    ctk.CTkLabel(
        main,
        text="Manage topics under this subject.",
        font=("Arial", 14),
        text_color=MUTED
    ).pack(anchor="w", pady=(0, 20))

    # Add Topic button
    ctk.CTkButton(
        main,
        text="+ Add Topic",
        fg_color=PURPLE,
        hover_color="#5544B8",
        command=lambda: add_topic(subject)
    ).pack(anchor="e", pady=10)

    # Display Topics
    topics_container = ctk.CTkScrollableFrame(
        main,
        fg_color="transparent"
    )
    topics_container.pack(fill="both", expand=True)

    if not subject["topics"]:

        ctk.CTkLabel(
            topics_container,
            text="No topics added yet. Click '+ Add Topic' to get started.",
            font=("Arial", 15),
            text_color=MUTED
        ).pack(pady=50)

    else:

        for topic in subject["topics"]:

            topic_card = ctk.CTkFrame(
                topics_container,
                fg_color=WHITE,
                corner_radius=12,
                height=80
            )

            topic_card.pack(fill="x", pady=7)
            topic_card.pack_propagate(False)

            ctk.CTkLabel(
                topic_card,
                text=topic["name"],
                font=("Arial", 17, "bold"),
                text_color=TEXT
            ).pack(side="left", padx=20)

            ctk.CTkButton(
                topic_card,
                text="Delete",
                width=80,
                fg_color="#FDECEC",
                hover_color="#FAD2D2",
                text_color="#E74C3C",
                command=lambda t=topic, s=subject: confirm_delete_topic(t, s)
            ).pack(side="right", padx=(5, 20))

            ctk.CTkButton(
                topic_card,
                text="Open Topic →",
                fg_color=LIGHT_PURPLE,
                hover_color="#DCD4FF",
                text_color=PURPLE,
                command=lambda t=topic, s=subject: show_topic_details(t, s)
            ).pack(side="right", padx=5)


def confirm_delete_topic(topic, subject):

    confirm = messagebox.askyesno(
        "Delete Topic",
        f"Delete topic '{topic['name']}'? This cannot be undone."
    )
    if not confirm:
        return

    result = delete_revision_topic(topic["id"])
    if "error" in result:
        messagebox.showerror("Delete Failed", str(result["error"]))
        return

    subject["topics"] = [t for t in subject["topics"] if t["id"] != topic["id"]]
    show_subject_details(subject)
# ---------------- ADD TOPIC ----------------

def add_topic(subject):

    dialog = ctk.CTkToplevel(main)
    dialog.title("Add Topic")
    dialog.geometry("400x230")
    dialog.resizable(False, False)
    dialog.grab_set()

    ctk.CTkLabel(
        dialog,
        text="Create New Topic",
        font=("Arial", 21, "bold"),
        text_color=TEXT
    ).pack(pady=(25, 15))

    topic_entry = ctk.CTkEntry(
        dialog,
        placeholder_text="Enter topic name",
        width=300,
        height=40
    )
    topic_entry.pack(pady=10)

    def save_topic():

        topic_name = topic_entry.get().strip()

        if not topic_name:
            messagebox.showwarning(
                "Input Required",
                "Please enter a topic name.",
                parent=dialog
            )
            return

        result = add_revision_topic(
            user_id=1,
            subject_name=subject["name"],
            topic_name=topic_name
        )

        if "error" in result:
            messagebox.showerror(
                "Save Failed",
                str(result["error"]),
                parent=dialog
            )
            return

        saved_topic = result["topic"]

        subject["topics"].append({
            "id": saved_topic["revision_topic_id"],
            "name": saved_topic["topic_name"],
            "pdf": None,
            "questions": []
        })

        dialog.destroy()

        show_subject_details(subject)

    ctk.CTkButton(
        dialog,
        text="Save Topic",
        width=150,
        fg_color=PURPLE,
        hover_color="#5544B8",
        command=save_topic
    ).pack(pady=15)

# ---------------- TOPIC DETAILS ----------------

# ---------------- TOPIC DETAILS ----------------

def show_topic_details(topic, subject):

    clear_main()

    # Back button
    ctk.CTkButton(
        main,
        text="← Back to Subject",
        fg_color="transparent",
        text_color=PURPLE,
        hover_color=LIGHT_PURPLE,
        command=lambda: show_subject_details(subject)
    ).pack(anchor="w", pady=(10, 15))

    # Topic title
    ctk.CTkLabel(
        main,
        text=topic["name"],
        font=("Arial", 28, "bold"),
        text_color=TEXT
    ).pack(anchor="w", pady=5)

    ctk.CTkLabel(
        main,
        text="Manage question banks for this topic.",
        font=("Arial", 14),
        text_color=MUTED
    ).pack(anchor="w", pady=(0, 20))

    # Upload new question bank
    ctk.CTkButton(
        main,
        text="📄 Upload New Question Bank",
        width=250,
        height=45,
        fg_color=PURPLE,
        hover_color="#5544B8",
        command=lambda: upload_question_bank(topic, subject)
    ).pack(anchor="e", pady=10)

    # Question Banks heading
    ctk.CTkLabel(
        main,
        text="Previously Uploaded Question Banks",
        font=("Arial", 20, "bold"),
        text_color=TEXT
    ).pack(anchor="w", pady=(20, 10))

    # Retrieve banks from database
    result = get_question_banks(topic["id"])

    if "error" in result:

        ctk.CTkLabel(
            main,
            text=f"Unable to load question banks: {result['error']}",
            font=("Arial", 13),
            text_color="red"
        ).pack(pady=20)

        return

    banks = result.get("banks", [])

    banks_container = ctk.CTkScrollableFrame(
        main,
        fg_color="transparent"
    )
    banks_container.pack(fill="both", expand=True)

    if not banks:

        ctk.CTkLabel(
            banks_container,
            text="No question banks uploaded yet.\nClick 'Upload New Question Bank' to extract MCQs from a PDF.",
            font=("Arial", 14),
            text_color=MUTED
        ).pack(pady=30)

    else:

        for bank in banks:

            bank_card = ctk.CTkFrame(
                banks_container,
                fg_color=WHITE,
                corner_radius=12,
                height=90
            )

            bank_card.pack(fill="x", pady=7)
            bank_card.pack_propagate(False)

            ctk.CTkLabel(
                bank_card,
                text=bank["bank_name"],
                font=("Arial", 16, "bold"),
                text_color=TEXT
            ).pack(side="left", padx=20)

            ctk.CTkButton(
                bank_card,
                text="Delete",
                width=80,
                fg_color="#FDECEC",
                hover_color="#FAD2D2",
                text_color="#E74C3C",
                command=lambda b=bank: confirm_delete_bank(b, topic, subject)
            ).pack(side="right", padx=(5, 20))

            ctk.CTkButton(
                bank_card,
                text="View Questions →",
                fg_color=LIGHT_PURPLE,
                hover_color="#DCD4FF",
                text_color=PURPLE,
                command=lambda b=bank: view_question_bank(
                    b, topic, subject
                )
            ).pack(side="right", padx=5)


def confirm_delete_bank(bank, topic, subject):

    confirm = messagebox.askyesno(
        "Delete Question Bank",
        f"Delete question bank '{bank['bank_name']}' and all its questions?"
    )
    if not confirm:
        return

    result = delete_question_bank(bank["bank_id"])
    if "error" in result:
        messagebox.showerror("Delete Failed", str(result["error"]))
        return

    show_topic_details(topic, subject)

def view_question_bank(bank, topic, subject):

    result = get_bank_questions(bank["bank_id"])

    if "error" in result:
        messagebox.showerror(
            "Loading Error",
            str(result["error"])
        )
        return

    clear_main()

    # Back button
    ctk.CTkButton(
        main,
        text="← Back to Topic",
        fg_color="transparent",
        text_color=PURPLE,
        hover_color=LIGHT_PURPLE,
        command=lambda: show_topic_details(topic, subject)
    ).pack(anchor="w", pady=10)

    # Bank title
    ctk.CTkLabel(
        main,
        text=result["bank_name"],
        font=("Arial", 26, "bold"),
        text_color=TEXT
    ).pack(anchor="w", pady=10)

    questions = result.get("questions", [])

    ctk.CTkLabel(
        main,
        text=f"Total Questions: {len(questions)}",
        font=("Arial", 15, "bold"),
        text_color=PURPLE
    ).pack(anchor="w", pady=10)

    # Scrollable area
    question_frame = ctk.CTkScrollableFrame(
        main,
        fg_color=BG
    )

    question_frame.pack(fill="both", expand=True, pady=10)

    for index, question in enumerate(questions, start=1):

        card = ctk.CTkFrame(
            question_frame,
            fg_color=WHITE,
            corner_radius=12
        )

        card.pack(fill="x", padx=10, pady=8)

        btn_row = ctk.CTkFrame(card, fg_color="transparent")
        btn_row.pack(anchor="e", padx=15, pady=(8, 0))

        ctk.CTkButton(
            btn_row,
            text="Edit Question",
            width=110,
            height=30,
            fg_color=PURPLE,
            hover_color="#5745C5",
            command=lambda q=question: edit_question(
                q, topic, subject, saved=True, bank=bank
            )
        ).pack(side="left", padx=(0, 6))

        ctk.CTkButton(
            btn_row,
            text="Delete",
            width=75,
            height=30,
            fg_color="#FDECEC",
            hover_color="#FAD2D2",
            text_color="#E74C3C",
            command=lambda q=question: confirm_delete_saved_question(
                q, bank, topic, subject
            )
        ).pack(side="left")

        ctk.CTkLabel(
            card,
            text=f"Question {index}: {question['question_text']}",
            font=("Arial", 15, "bold"),
            text_color=TEXT,
            wraplength=800,
            justify="left"
        ).pack(anchor="w", padx=15, pady=10)

        options = question.get("options_json") or {}

        for option, value in options.items():

            ctk.CTkLabel(
                card,
                text=f"{option}. {value}",
                font=("Arial", 13),
                text_color=MUTED
            ).pack(anchor="w", padx=30, pady=3)

        ctk.CTkLabel(
            card,
            text=f"Answer: {question['correct_answer']}",
            font=("Arial", 13, "bold"),
            text_color=PURPLE
        ).pack(anchor="w", padx=15, pady=5)

        ctk.CTkLabel(
            card,
            text=f"Explanation: {question.get('explanation') or 'Not available'}",
            font=("Arial", 12),
            text_color=MUTED,
            wraplength=800
        ).pack(anchor="w", padx=15, pady=(0, 12))

#preview questions
def confirm_delete_saved_question(question, bank, topic, subject):

    confirm = messagebox.askyesno(
        "Delete Question",
        "Remove this question from the question bank?"
    )
    if not confirm:
        return

    result = delete_question(question["question_id"])
    if "error" in result:
        messagebox.showerror("Delete Failed", str(result["error"]))
        return

    view_question_bank(bank, topic, subject)


def preview_questions(topic, subject):

    clear_main()

    # Back Button
    ctk.CTkButton(
        main,
        text="← Back to Topic",
        fg_color="transparent",
        text_color=PURPLE,
        hover_color=LIGHT_PURPLE,
        command=lambda: show_topic_details(topic, subject)
    ).pack(anchor="w", pady=10)

    # Heading
    ctk.CTkLabel(
        main,
        text="Question Preview & Review",
        font=("Arial", 28, "bold"),
        text_color=TEXT
    ).pack(anchor="w", pady=(5, 5))

    questions = topic.get("questions", [])

    if not questions:
        ctk.CTkLabel(
            main,
            text="No questions available. Please upload a PDF or add a question manually.",
            font=("Arial", 15),
            text_color=MUTED
        ).pack(pady=30)

        ctk.CTkButton(
            main,
            text="+ Add Question Manually",
            height=40,
            fg_color=PURPLE,
            hover_color="#5745C5",
            command=lambda: add_manual_preview_question(topic, subject)
        ).pack()
        return

    missing_answer_count = sum(
        1 for q in questions
        if not (q.get("correct_answer") or "").strip()
        or (q.get("correct_answer") or "").strip().upper()[0] not in (q.get("options") or {})
    )

    toolbar = ctk.CTkFrame(main, fg_color="transparent")
    toolbar.pack(fill="x", pady=8)

    summary_text = f"Total Extracted: {len(questions)}"
    if missing_answer_count > 0:
        summary_text += f"  •  {missing_answer_count} need answer review"

    ctk.CTkLabel(
        toolbar,
        text=summary_text,
        font=("Arial", 15, "bold"),
        text_color="#E67E22" if missing_answer_count > 0 else PURPLE
    ).pack(side="left")

    ctk.CTkButton(
        toolbar,
        text="Confirm & Save",
        height=40,
        fg_color=PURPLE,
        hover_color="#5745C5",
        text_color=WHITE,
        command=lambda: confirm_and_save_questions(topic, subject)
    ).pack(side="right")

    ctk.CTkButton(
        toolbar,
        text="+ Add Question",
        height=40,
        fg_color=LIGHT_PURPLE,
        hover_color="#DCD4FF",
        text_color=PURPLE,
        command=lambda: add_manual_preview_question(topic, subject)
    ).pack(side="right", padx=(0, 10))

    # Scrollable Question Area
    question_frame = ctk.CTkScrollableFrame(
        main,
        fg_color=BG
    )

    question_frame.pack(
        fill="both",
        expand=True,
        pady=10
    )

    for index, question in enumerate(questions, start=1):

        card = ctk.CTkFrame(
            question_frame,
            fg_color=WHITE,
            corner_radius=12
        )

        card.pack(fill="x", padx=10, pady=8)

        top_bar = ctk.CTkFrame(card, fg_color="transparent")
        top_bar.pack(fill="x", padx=15, pady=(10, 0))

        ans = (question.get("correct_answer") or "").strip().upper()
        ans_letter = ans[0] if ans else ""
        needs_review = ans_letter not in (question.get("options") or {})

        if needs_review:
            ctk.CTkLabel(
                top_bar,
                text="MISSING / INVALID ANSWER — EDIT REQUIRED",
                font=("Arial", 11, "bold"),
                text_color=WHITE,
                fg_color="#E74C3C",
                corner_radius=6
            ).pack(side="left", ipadx=8, ipady=3)

        ctk.CTkButton(
            top_bar,
            text="Remove",
            width=80,
            height=30,
            fg_color="#FDECEC",
            hover_color="#FAD2D2",
            text_color="#E74C3C",
            command=lambda idx=index - 1: remove_preview_question(idx, topic, subject)
        ).pack(side="right", padx=(6, 0))

        ctk.CTkButton(
            top_bar,
            text="Edit Question",
            width=110,
            height=30,
            fg_color=PURPLE,
            hover_color="#5745C5",
            command=lambda q=question: edit_question(q, topic, subject)
        ).pack(side="right")

        ctk.CTkLabel(
            card,
            text=f"Question {index}: {question['question_text']}",
            font=("Arial", 15, "bold"),
            text_color=TEXT,
            wraplength=800,
            justify="left"
        ).pack(anchor="w", padx=15, pady=(10, 8))

        for option, value in question["options"].items():

            ctk.CTkLabel(
                card,
                text=f"{option}. {value}",
                font=("Arial", 13),
                text_color=MUTED,
                wraplength=750,
                justify="left"
            ).pack(anchor="w", padx=30, pady=3)

        ctk.CTkLabel(
            card,
            text=f"Answer: {question['correct_answer'] or 'Not detected'}",
            font=("Arial", 13, "bold"),
            text_color="#E74C3C" if needs_review else PURPLE
        ).pack(anchor="w", padx=15, pady=(8, 5))

        ctk.CTkLabel(
            card,
            text=f"Explanation: {question.get('explanation') or 'Not available'}",
            font=("Arial", 12),
            text_color=MUTED,
            wraplength=800,
            justify="left"
        ).pack(anchor="w", padx=15, pady=(0, 15))


def remove_preview_question(idx, topic, subject):

    questions = topic.get("questions", [])
    if 0 <= idx < len(questions):
        questions.pop(idx)
    preview_questions(topic, subject)


def add_manual_preview_question(topic, subject):

    new_q = {
        "question_number": len(topic.get("questions", [])) + 1,
        "question_text": "",
        "options": {"A": "", "B": "", "C": "", "D": ""},
        "correct_answer": "A",
        "explanation": ""
    }
    topic.setdefault("questions", []).append(new_q)
    edit_question(new_q, topic, subject)

#confirm and save questions

def confirm_and_save_questions(topic, subject=None):

    if not topic.get("id"):
        messagebox.showerror(
            "Error",
            "Invalid topic ID."
        )
        return

    questions = topic.get("questions", [])

    if not questions:
        messagebox.showerror(
            "Error",
            "No questions available to save."
        )
        return

    # Ask for Question Bank name
    dialog = ctk.CTkInputDialog(
        text="Enter Question Bank name:",
        title="Create Question Bank"
    )

    bank_name = dialog.get_input()

    if not bank_name or not bank_name.strip():
        messagebox.showwarning(
            "Warning",
            "Question Bank name is required."
        )
        return

    bank_name = bank_name.strip()

    formatted_questions = []

    for question in questions:

        answer = question["correct_answer"].strip().upper()
        answer = answer[0] if answer else ""

        if answer not in question["options"]:
            messagebox.showerror(
                "Invalid Question",
                f"Invalid correct answer for Question "
                f"{question['question_number']}."
            )
            return

        if not question["question_text"].strip():
            messagebox.showerror(
                "Invalid Question",
                "Question text cannot be empty."
            )
            return

        formatted_questions.append({
            "topic_id": topic["id"],
            "question_text": question["question_text"],
            "question_type": "MCQ",
            "options_json": question["options"],
            "correct_answer": answer,
            "explanation": question["explanation"],
            "difficulty": "Easy",
            "is_active": True
        })

    confirm = messagebox.askyesno(
        "Confirm & Save",
        f"Create bank '{bank_name}' and save "
        f"{len(formatted_questions)} questions?"
    )

    if not confirm:
        return

    # Create Question Bank
    bank_result = create_question_bank(
        topic["id"],
        bank_name
    )

    if "error" in bank_result:
        messagebox.showerror(
            "Bank Creation Failed",
            str(bank_result["error"])
        )
        return

    bank_id = bank_result["bank"]["bank_id"]

    # Save questions under the new bank
    result = save_questions(
        formatted_questions,
        bank_id
    )

    if "error" in result:
        messagebox.showerror(
            "Save Failed",
            str(result["error"])
        )
        return

    messagebox.showinfo(
        "Success",
        f"Question Bank: {bank_name}\n"
        f"Questions Saved: {result['total_questions']}"
    )

    topic["questions"] = []
    topic["pdf"] = None

    if subject is not None:
        show_topic_details(topic, subject)

#edit question

def edit_question(question, topic, subject, saved=False, bank=None):

    clear_main()

    # Back Button
    ctk.CTkButton(
        main,
        text="← Back to Preview",
        fg_color="transparent",
        text_color=PURPLE,
        hover_color=LIGHT_PURPLE,
        command=lambda: (view_question_bank(bank, topic, subject)
        if saved else preview_questions(topic, subject))).pack(anchor="w", pady=5)

    # Heading
    ctk.CTkLabel(
        main,
        text="Edit Question",
        font=("Arial", 28, "bold"),
        text_color=TEXT
    ).pack(anchor="w", pady=10)

    # Scrollable Form
    form = ctk.CTkScrollableFrame(
        main,
        fg_color=BG
    )
    form.pack(fill="both", expand=True, pady=5)

    # Question Text
    ctk.CTkLabel(
        form,
        text="Question",
        text_color=TEXT
    ).pack(anchor="w")

    question_entry = ctk.CTkTextbox(form, height=80)
    question_entry.pack(fill="x", pady=5)
    question_entry.insert("1.0", question["question_text"])

    # Options
    if saved:
        options = question.get("options_json") or {}
    else:
        options = question.get("options") or {}
    option_entries = {}

    for option, value in options.items():

        ctk.CTkLabel(
            form,
            text=f"Option {option}",
            text_color=TEXT
        ).pack(anchor="w")

        entry = ctk.CTkEntry(form, height=35)
        entry.pack(fill="x", pady=5)
        entry.insert(0, value)

        option_entries[option] = entry

    # Correct Answer
    ctk.CTkLabel(
        form,
        text="Correct Answer (A/B/C/D)",
        text_color=TEXT
    ).pack(anchor="w", pady=(10, 0))

    answer_entry = ctk.CTkEntry(form)
    answer_entry.pack(fill="x", pady=5)
    answer_entry.insert(0, question.get("correct_answer") or "")

    # Explanation
    ctk.CTkLabel(
        form,
        text="Explanation",
        text_color=TEXT
    ).pack(anchor="w")

    explanation_entry = ctk.CTkTextbox(form, height=80)
    explanation_entry.pack(fill="x", pady=5)
    explanation_entry.insert("1.0", question.get("explanation") or "")

    # Save Function
    def save_changes():

        new_answer = answer_entry.get().strip().upper()

        if new_answer:
            new_answer = new_answer[0]

        if new_answer not in option_entries:
            messagebox.showerror(
                "Invalid Answer",
                "Enter a valid option: A, B, C or D."
            )
            return

        new_question = question_entry.get("1.0", "end").strip()

        if not new_question:
            messagebox.showerror(
                "Error",
                "Question text cannot be empty."
            )
            return

        new_options = {
            option: entry.get().strip()
            for option, entry in option_entries.items()
        }

        if any(not value for value in new_options.values()):
            messagebox.showerror(
                "Error",
                "All options must be filled."
            )
            return

        new_explanation = explanation_entry.get("1.0", "end").strip()

        if saved:

            update_data = {
                "question_text": new_question,
                "options_json": new_options,
                "correct_answer": new_answer,
                "explanation": new_explanation
            }

            result = update_question(
                question["question_id"],
                update_data
            )

            if "error" in result:
                messagebox.showerror(
                    "Update Failed",
                    str(result["error"])
                )
                return

            messagebox.showinfo(
                "Success",
                "Question updated in database!"
            )

            view_question_bank(bank, topic, subject)

        else:

            question["question_text"] = new_question
            question["options"] = new_options
            question["correct_answer"] = new_answer
            question["explanation"] = new_explanation

            messagebox.showinfo(
                "Success",
                "Question updated successfully!"
            )

            preview_questions(topic, subject)

    # Save Changes Button
    ctk.CTkButton(
        form,
        text="Save Changes",
        width=180,
        height=40,
        fg_color=PURPLE,
        hover_color="#5745C5",
        command=save_changes
    ).pack(pady=20)
# ---------------- PDF UPLOAD ----------------

def upload_question_bank(topic, subject):

    pdf_path = filedialog.askopenfilename(
        title="Select Question Bank PDF",
        filetypes=[("PDF Files", "*.pdf")]
    )

    if not pdf_path:
        return

    result = extract_pdf_text(pdf_path)

    if not result["success"]:
        messagebox.showerror(
            "Extraction Error",
            result["error"]
        )
        return

    questions = parse_questions(result["text"])

    if not questions:
        messagebox.showwarning(
            "No Questions Found",
            "No questions were detected in this PDF."
        )
        return

    topic["pdf"] = pdf_path
    topic["questions"] = questions

    messagebox.showinfo(
        "Success",
        f"PDF uploaded successfully!\n"
        f"Questions extracted: {len(questions)}"
    )

    preview_questions(topic, subject)


def show_subjects_for_practice(parent, callback):

    global main, subjects
    main = parent

    # Load subjects from database
    user_id = 1

    subjects_result = get_revision_subjects(user_id)

    if "error" in subjects_result:
        messagebox.showerror(
            "Loading Error",
            str(subjects_result["error"])
        )
        return

    subjects = []

    for subject_name in subjects_result["subjects"]:

        topics_result = get_revision_topics(
            user_id,
            subject_name
        )

        if "error" in topics_result:
            messagebox.showerror(
                "Loading Error",
                str(topics_result["error"])
            )
            return

        subject_topics = []

        for topic in topics_result["topics"]:

            subject_topics.append({
                "id": topic["revision_topic_id"],
                "name": topic["topic_name"],
                "pdf": None,
                "questions": []
            })

        subjects.append({
            "name": subject_name,
            "topics": subject_topics
        })

    clear_main()

    ctk.CTkLabel(
        main,
        text="Choose a Subject",
        font=("Arial", 28, "bold"),
        text_color=TEXT
    ).pack(anchor="w", pady=15)

    if not subjects:
        ctk.CTkLabel(
            main,
            text="No subjects available. Please add a subject first.",
            font=("Arial", 16),
            text_color=MUTED
        ).pack(pady=50)
        return

    list_frame = ctk.CTkScrollableFrame(main, fg_color="transparent")
    list_frame.pack(fill="both", expand=True)

    for subject in subjects:

        ctk.CTkButton(
            list_frame,
            text=subject["name"],
            height=50,
            fg_color=LIGHT_PURPLE,
            hover_color="#DCD4FF",
            text_color=PURPLE,
            command=lambda s=subject: show_topics_for_practice(
                s, callback
            )
        ).pack(fill="x", pady=8)


def show_topics_for_practice(subject, callback):

    clear_main()

    ctk.CTkButton(
        main,
        text="← Back to Subjects",
        fg_color="transparent",
        text_color=PURPLE,
        hover_color=LIGHT_PURPLE,
        command=lambda: show_subjects_for_practice(
            main, callback
        )
    ).pack(anchor="w", pady=10)

    ctk.CTkLabel(
        main,
        text=subject["name"] + " - Choose a Topic",
        font=("Arial", 26, "bold"),
        text_color=TEXT
    ).pack(anchor="w", pady=15)

    if not subject["topics"]:
        ctk.CTkLabel(
            main,
            text="No topics available in this subject.",
            font=("Arial", 16),
            text_color=MUTED
        ).pack(pady=50)
        return

    list_frame = ctk.CTkScrollableFrame(main, fg_color="transparent")
    list_frame.pack(fill="both", expand=True)

    for topic in subject["topics"]:

        ctk.CTkButton(
            list_frame,
            text=topic["name"],
            height=50,
            fg_color=LIGHT_PURPLE,
            hover_color="#DCD4FF",
            text_color=PURPLE,
            command=lambda t=topic: callback(t["id"])
        ).pack(fill="x", pady=8)


def show_subjects_for_mixed(parent, callback):

    global main, subjects
    main = parent

    user_id = 1

    subjects_result = get_revision_subjects(user_id)

    if "error" in subjects_result:
        messagebox.showerror(
            "Loading Error",
            str(subjects_result["error"])
        )
        return

    subjects = []

    for subject_name in subjects_result["subjects"]:

        topics_result = get_revision_topics(
            user_id,
            subject_name
        )

        if "error" in topics_result:
            messagebox.showerror(
                "Loading Error",
                str(topics_result["error"])
            )
            return

        subject_topics = []

        for topic in topics_result["topics"]:

            subject_topics.append({
                "id": topic["revision_topic_id"],
                "name": topic["topic_name"],
                "pdf": None,
                "questions": []
            })

        subjects.append({
            "name": subject_name,
            "topics": subject_topics
        })

    clear_main()

    ctk.CTkLabel(
        main,
        text="Mixed Revision — Choose a Subject",
        font=("Arial", 28, "bold"),
        text_color=TEXT
    ).pack(anchor="w", pady=(15, 4))

    ctk.CTkLabel(
        main,
        text="Pick one subject, then select multiple topics inside it to mix together.",
        font=("Arial", 14),
        text_color=MUTED
    ).pack(anchor="w", pady=(0, 18))

    if not subjects:
        ctk.CTkLabel(
            main,
            text="No subjects available. Please add a subject first.",
            font=("Arial", 16),
            text_color=MUTED
        ).pack(pady=50)
        return

    list_frame = ctk.CTkScrollableFrame(main, fg_color="transparent")
    list_frame.pack(fill="both", expand=True)

    for subject in subjects:

        topic_count = len(subject["topics"])
        card = ctk.CTkFrame(
            list_frame,
            fg_color=WHITE,
            corner_radius=14,
            height=85
        )
        card.pack(fill="x", pady=7)
        card.pack_propagate(False)

        info = ctk.CTkFrame(card, fg_color="transparent")
        info.pack(side="left", padx=20)
        ctk.CTkLabel(
            info,
            text=subject["name"],
            font=("Arial", 18, "bold"),
            text_color=TEXT
        ).pack(anchor="w")
        ctk.CTkLabel(
            info,
            text=f"{topic_count} topic{'s' if topic_count != 1 else ''}",
            font=("Arial", 12),
            text_color=MUTED
        ).pack(anchor="w")

        ctk.CTkButton(
            card,
            text="Select Topics →",
            width=150,
            height=38,
            fg_color=LIGHT_PURPLE,
            hover_color="#DCD4FF",
            text_color=PURPLE,
            font=("Arial", 13, "bold"),
            command=lambda s=subject: show_topics_for_mixed(s, callback)
        ).pack(side="right", padx=20)


def show_topics_for_mixed(subject, callback):

    clear_main()

    ctk.CTkButton(
        main,
        text="← Back to Subjects",
        fg_color="transparent",
        text_color=PURPLE,
        hover_color=LIGHT_PURPLE,
        command=lambda: show_subjects_for_mixed(main, callback)
    ).pack(anchor="w", pady=(10, 8))

    ctk.CTkLabel(
        main,
        text=f"{subject['name']} — Select Topics to Mix",
        font=("Arial", 26, "bold"),
        text_color=TEXT
    ).pack(anchor="w", pady=(4, 4))

    ctk.CTkLabel(
        main,
        text="Choose 2 or more topics from this subject to mix questions into one revision session.",
        font=("Arial", 14),
        text_color=MUTED
    ).pack(anchor="w", pady=(0, 14))

    if not subject["topics"]:
        ctk.CTkLabel(
            main,
            text="No topics available in this subject.",
            font=("Arial", 16),
            text_color=MUTED
        ).pack(pady=50)
        return

    topic_vars = {}

    toolbar = ctk.CTkFrame(main, fg_color="transparent")
    toolbar.pack(fill="x", pady=(0, 10))

    selection_label = ctk.CTkLabel(
        toolbar,
        text="Selected: 0 topic(s)",
        font=("Arial", 14, "bold"),
        text_color=PURPLE
    )
    selection_label.pack(side="left")

    def update_count():
        count = sum(1 for var in topic_vars.values() if var.get())
        selection_label.configure(text=f"Selected: {count} topic(s)")

    def select_all(state):
        for var in topic_vars.values():
            var.set(state)
        update_count()

    ctk.CTkButton(
        toolbar,
        text="Clear",
        width=85,
        height=32,
        fg_color="#E5E5E5",
        hover_color="#D5D5D5",
        text_color=TEXT,
        command=lambda: select_all(False)
    ).pack(side="right", padx=(8, 0))

    ctk.CTkButton(
        toolbar,
        text="Select All",
        width=95,
        height=32,
        fg_color=LIGHT_PURPLE,
        hover_color="#DCD4FF",
        text_color=PURPLE,
        command=lambda: select_all(True)
    ).pack(side="right")

    list_frame = ctk.CTkScrollableFrame(main, fg_color="transparent")
    list_frame.pack(fill="both", expand=True, pady=(0, 12))

    for topic in subject["topics"]:
        var = ctk.BooleanVar(value=len(subject["topics"]) >= 2)
        topic_vars[topic["id"]] = var

        card = ctk.CTkFrame(list_frame, fg_color=WHITE, corner_radius=12, height=62)
        card.pack(fill="x", pady=5)
        card.pack_propagate(False)

        chk = ctk.CTkCheckBox(
            card,
            text=topic["name"],
            variable=var,
            font=("Arial", 15, "bold"),
            text_color=TEXT,
            fg_color=PURPLE,
            hover_color="#5544B8",
            command=update_count
        )
        chk.pack(side="left", padx=20, pady=15)

    update_count()

    def launch_mixed():
        selected_ids = [tid for tid, var in topic_vars.items() if var.get()]
        if len(selected_ids) < 2:
            if len(subject["topics"]) < 2:
                messagebox.showwarning(
                    "Need More Topics",
                    f"'{subject['name']}' currently has only {len(subject['topics'])} topic. "
                    "Add at least 2 topics under this subject for Mixed Revision, or use Topic Practice."
                )
            else:
                messagebox.showwarning(
                    "Select Topics",
                    "Please select at least 2 topics to mix."
                )
            return
        callback(subject["name"], selected_ids)

    ctk.CTkButton(
        main,
        text="▶ Start Mixed Revision",
        height=44,
        width=220,
        fg_color=PURPLE,
        hover_color="#5544B8",
        font=("Arial", 14, "bold"),
        command=launch_mixed
    ).pack(anchor="e", pady=(4, 5))


def check_topic_ids():

    print("\n--- SUBJECT AND TOPIC IDs ---")

    for subject in subjects:

        print("Subject:", subject["name"])

        for topic in subject["topics"]:

            print(
                "Topic:", topic["name"],
                "| Topic ID:", topic["id"]
            )


