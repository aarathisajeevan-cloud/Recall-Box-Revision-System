"""
Question Management Module for RecallBox.

Provides a compact question list, manual MCQ/True or False entry, and PDF-based generation.
"""

import customtkinter as ctk
import logging
from tkinter import messagebox
from revision_api.database import (
    get_questions,
    get_question_by_id,
    add_question,
    update_question,
    delete_question
)
from modules.question_generator import QuestionGeneratorView

logger = logging.getLogger(__name__)

# Visual Theme Constants (Exact Palette Preserved)
PURPLE = "#6957D8"
DARK_PURPLE = "#5544B8"
LIGHT_PURPLE = "#EEEAFE"
BG = "#F7F7FC"
TEXT = "#25243A"
MUTED = "#85849A"
WHITE = "#FFFFFF"
BORDER = "#E5E1F5"
SUCCESS = "#2EAD63"
DANGER = "#E5484D"
WARNING = "#D99A20"

# Soft Badge Backgrounds
BADGE_EASY_BG = "#EAF8F0"
BADGE_EASY_FG = "#2EAD63"
BADGE_MED_BG = "#EEEAFE"
BADGE_MED_FG = "#6957D8"
BADGE_HARD_BG = "#FEECEE"
BADGE_HARD_FG = "#E5484D"


class QuestionManagementUI:
    def __init__(self, parent, user_id, initial_view="my_questions", initial_toast=None):
        self.parent = parent
        self.user_id = user_id

        # Search and filter state
        self.current_search = ""
        self.current_subject = "All Subjects"
        self.current_topic = "All Topics"
        self.current_type = "All Types"
        self.current_difficulty = "All Levels"
        self.current_sort = "recent"
        self._active_toast = None

        if initial_view == "dashboard":
            self.show_dashboard(initial_toast)
        else:
            self.show_view_all_questions(initial_toast)

    def clear(self):
        for widget in self.parent.winfo_children():
            widget.destroy()

    # =========================================================================
    # IN-WINDOW TOAST NOTIFICATIONS (NO BLOCKING POPUPS)
    # =========================================================================
    def show_toast(self, message, kind="success"):
        """Render a non-blocking floating notification banner inside the window."""
        if hasattr(self, "_active_toast") and self._active_toast:
            try:
                self._active_toast.destroy()
            except Exception:
                pass

        color_map = {
            "success": (BADGE_EASY_BG, SUCCESS, "✓"),
            "error": (BADGE_HARD_BG, DANGER, "✕"),
            "warning": ("#FFF8E6", "#B7791F", "⚠"),
            "info": (LIGHT_PURPLE, PURPLE, "ℹ")
        }
        bg_col, text_col, icon = color_map.get(kind, (LIGHT_PURPLE, PURPLE, "ℹ"))

        banner = ctk.CTkFrame(self.parent, fg_color=bg_col, corner_radius=12, border_width=1, border_color=BORDER)
        banner.pack(fill="x", padx=10, pady=(6, 12), before=self.parent.winfo_children()[0] if self.parent.winfo_children() else None)
        self._active_toast = banner

        inner = ctk.CTkFrame(banner, fg_color="transparent")
        inner.pack(fill="x", padx=16, pady=10)

        ctk.CTkLabel(
            inner,
            text=f"{icon}  {message}",
            font=("Arial", 13, "bold"),
            text_color=text_col,
            wraplength=760,
            justify="left"
        ).pack(side="left")

        ctk.CTkButton(
            inner,
            text="✕",
            width=26,
            height=26,
            corner_radius=13,
            fg_color="transparent",
            text_color=text_col,
            hover_color="#E0DCF8",
            font=("Arial", 12, "bold"),
            command=banner.destroy
        ).pack(side="right")

    # =========================================================================
    # A. "MY QUESTIONS" - REPOSITORY VIEW (PRIMARY VIEW)
    # =========================================================================
    def show_view_all_questions(self, toast_message=None):
        self.clear()
        top_bar = ctk.CTkFrame(self.parent, fg_color="transparent")
        top_bar.pack(fill="x", pady=(10, 8))
        ctk.CTkLabel(top_bar, text="My Questions", font=("Arial", 26, "bold"),
                     text_color=TEXT).pack(side="left")
        actions = ctk.CTkFrame(top_bar, fg_color="transparent")
        actions.pack(side="right")
        ctk.CTkButton(actions, text="Generate from PDF", fg_color=PURPLE,
                      hover_color=DARK_PURPLE, height=36,
                      command=self.show_pdf_generator).pack(side="left", padx=4)
        ctk.CTkButton(actions, text="Add Question", fg_color=LIGHT_PURPLE,
                      text_color=PURPLE, hover_color="#DCD4FF", height=36,
                      command=self.show_add_question).pack(side="left", padx=4)
        if toast_message:
            self.show_toast(toast_message, kind="success")
        self._render_minimal_question_list()

    def _render_minimal_question_list(self):
        self.current_subject = "All Subjects"
        self.current_topic = "All Topics"
        self.current_difficulty = "All Levels"
        self.current_sort = "recent"
        filter_card = ctk.CTkFrame(self.parent, fg_color=WHITE, corner_radius=12,
                                   border_width=1, border_color=BORDER)
        filter_card.pack(fill="x", pady=(10, 12))
        row = ctk.CTkFrame(filter_card, fg_color="transparent")
        row.pack(fill="x", padx=14, pady=12)
        self.search_entry = ctk.CTkEntry(row, placeholder_text="Search questions or answers…", height=38)
        self.search_entry.pack(side="left", fill="x", expand=True, padx=(0, 8))
        if self.current_search:
            self.search_entry.insert(0, self.current_search)
        ctk.CTkButton(row, text="Search", width=78, height=38, fg_color=PURPLE,
                      hover_color=DARK_PURPLE, command=self._apply_search).pack(side="left", padx=4)
        ctk.CTkButton(row, text="Reset", width=68, height=38, fg_color=LIGHT_PURPLE,
                      text_color=PURPLE, hover_color="#DCD4FF", command=self._clear_filters).pack(side="left", padx=4)
        self.filter_type_var = ctk.StringVar(value=self.current_type)
        ctk.CTkOptionMenu(row, values=["All Types", "MCQ", "True/False"], variable=self.filter_type_var,
                          width=130, height=36, fg_color=LIGHT_PURPLE, text_color=PURPLE,
                          button_color="#DCD4FF", command=self._on_filter_changed).pack(side="left", padx=(8, 0))
        self.questions_scroll = ctk.CTkScrollableFrame(self.parent, fg_color="transparent")
        self.questions_scroll.pack(fill="both", expand=True)
        self._load_questions_list()

    def _apply_search(self):
        self.current_search = self.search_entry.get().strip()
        self._load_questions_list()

    def _on_filter_changed(self, choice):
        self.current_type = self.filter_type_var.get()
        self._load_questions_list()

    def _on_sort_changed(self, choice):
        if choice == "Alphabetical (A-Z)":
            self.current_sort = "alphabetical"
        elif choice == "Marks (High-Low)":
            self.current_sort = "marks_high"
        else:
            self.current_sort = "recent"
        self._load_questions_list()

    def _clear_filters(self):
        self.current_search = ""
        self.current_subject = "All Subjects"
        self.current_topic = "All Topics"
        self.current_type = "All Types"
        self.current_difficulty = "All Levels"
        self.current_sort = "recent"
        self.show_view_all_questions()

    def _load_questions_list(self):
        for w in self.questions_scroll.winfo_children():
            w.destroy()

        diff_filter = None if self.current_difficulty == "All Levels" else self.current_difficulty

        questions = get_questions(
            user_id=self.user_id,
            search=self.current_search,
            subject=self.current_subject,
            topic=self.current_topic,
            question_type=self.current_type,
            difficulty=diff_filter,
            sort_by=self.current_sort
        )

        if not questions:
            empty_box = ctk.CTkFrame(self.questions_scroll, fg_color=WHITE, corner_radius=16, border_width=1, border_color=BORDER)
            empty_box.pack(fill="x", pady=20)

            ctk.CTkLabel(
                empty_box,
                text="No questions found matching your filter criteria.",
                font=("Arial", 16, "bold"),
                text_color=TEXT
            ).pack(pady=(35, 6))

            ctk.CTkLabel(
                empty_box,
                text="Use the buttons above to generate or add a question.",
                font=("Arial", 13),
                text_color=MUTED
            ).pack(pady=(0, 20))
            return

        for q in questions:
            self._render_single_question_card(q)

    def _render_single_question_card(self, q):
        card = ctk.CTkFrame(self.questions_scroll, fg_color=WHITE, corner_radius=12,
                            border_width=1, border_color=BORDER)
        card.pack(fill="x", padx=4, pady=6)
        actions = ctk.CTkFrame(card, fg_color="transparent")
        actions.pack(side="right", padx=12, pady=12)
        ctk.CTkButton(actions, text="Edit", width=68, height=30, fg_color=LIGHT_PURPLE,
                      text_color=PURPLE, hover_color="#DCD4FF",
                      command=lambda qid=q["question_id"]: self.show_edit_question(qid)).pack(side="left", padx=4)

        def confirm_delete():
            if messagebox.askyesno("Delete question", "Delete this question permanently?"):
                self.execute_delete_question(q["question_id"])

        ctk.CTkButton(actions, text="Delete", width=68, height=30, fg_color="#FEECEE",
                      text_color=DANGER, hover_color="#FDD8DC", command=confirm_delete).pack(side="left", padx=4)
        content = ctk.CTkFrame(card, fg_color="transparent")
        content.pack(side="left", fill="both", expand=True, padx=16, pady=12)
        ctk.CTkLabel(content, text=q.get("question_text", ""), font=("Arial", 14, "bold"),
                     text_color=TEXT, wraplength=760, justify="left").pack(anchor="w")
        options = q.get("options") or []
        raw_type = str(q.get("question_type", "")).lower()
        answer = str(q.get("answer", "")).strip()
        if raw_type in ("mcq", "multiple choice"):
            correct = next((option for option in options if option.get("is_correct")), None)
            if not correct:
                correct = next((option for option in options
                                if str(option.get("option_letter", "")).upper() == answer.upper()), None)
            if correct:
                answer = f"{correct.get('option_letter', '')}. {correct.get('option_text', '')}".strip(". ")
        ctk.CTkLabel(content, text=f"Answer: {answer}", font=("Arial", 12), text_color=MUTED,
                     wraplength=760, justify="left").pack(anchor="w", pady=(6, 0))

    def execute_delete_question(self, question_id):
        """Delete question directly from database with in-window confirmation (zero popups)."""
        try:
            delete_question(question_id, self.user_id)
            self._load_questions_list()
            self.show_toast(f"Question #{question_id} deleted successfully.", kind="info")
        except Exception as e:
            self.show_toast(f"Failed to delete question: {str(e)}", kind="error")

    # =========================================================================
    # B. ADD NEW QUESTION (INLINE VALIDATION, ZERO POPUPS)
    # =========================================================================
    def show_add_question(self):
        self.clear()
        top = ctk.CTkFrame(self.parent, fg_color="transparent")
        top.pack(fill="x", pady=(10, 10))
        ctk.CTkButton(top, text="← Back", fg_color="transparent", text_color=PURPLE,
                      hover_color=LIGHT_PURPLE, command=self.show_view_all_questions).pack(side="left")
        ctk.CTkLabel(self.parent, text="Add Question", font=("Arial", 24, "bold"),
                     text_color=TEXT).pack(anchor="w", pady=(4, 10))
        form = ctk.CTkScrollableFrame(self.parent, fg_color=WHITE, corner_radius=12)
        form.pack(fill="both", expand=True)
        ctk.CTkLabel(form, text="Question type", font=("Arial", 13, "bold"), text_color=TEXT).pack(anchor="w", padx=18, pady=(16, 4))
        self.add_type_var = ctk.StringVar(value="MCQ")
        ctk.CTkOptionMenu(form, values=["MCQ", "True/False"],
                          variable=self.add_type_var, fg_color=PURPLE,
                          button_color=DARK_PURPLE, command=self._on_question_type_changed).pack(anchor="w", padx=18, pady=4)
        ctk.CTkLabel(form, text="Question", font=("Arial", 13, "bold"), text_color=TEXT).pack(anchor="w", padx=18, pady=(12, 4))
        self.add_text_box = ctk.CTkTextbox(form, height=90)
        self.add_text_box.pack(fill="x", padx=18, pady=4)
        self.options_container = ctk.CTkFrame(form, fg_color="transparent")
        self.options_container.pack(fill="x", padx=18, pady=4)
        self.correct_option_var = ctk.StringVar(value="A")
        self.render_options_fields()
        self.add_feedback_label = ctk.CTkLabel(form, text="", text_color=DANGER)
        self.add_feedback_label.pack(anchor="w", padx=18, pady=8)
        buttons = ctk.CTkFrame(form, fg_color="transparent")
        buttons.pack(fill="x", padx=18, pady=(4, 18))
        ctk.CTkButton(buttons, text="Save Question", fg_color=PURPLE, hover_color=DARK_PURPLE,
                      command=self.handle_save_minimal_question).pack(side="left", padx=(0, 8))
        ctk.CTkButton(buttons, text="Cancel", fg_color=LIGHT_PURPLE, text_color=PURPLE,
                      hover_color="#DCD4FF", command=self.show_view_all_questions).pack(side="left")

    def handle_save_minimal_question(self):
        question_text = self.add_text_box.get("1.0", "end").strip()
        if not question_text:
            self.add_feedback_label.configure(text="Enter a question first.")
            return
        options = []
        if self.add_type_var.get() == "MCQ":
            answer = self.correct_option_var.get()
            for letter, entry in self.mcq_entries.items():
                option_text = entry.get().strip()
                if not option_text:
                    self.add_feedback_label.configure(text=f"Option {letter} is required.")
                    return
                options.append({"letter": letter, "text": option_text, "is_correct": letter == answer})
            question_type = "MCQ"
        else:
            answer = self.tf_var.get()
            question_type = "True/False"
            options = [
                {"letter": "A", "text": "True", "is_correct": answer == "True"},
                {"letter": "B", "text": "False", "is_correct": answer == "False"},
            ]
        try:
            add_question(self.user_id, question_text, question_type, "General", "General",
                         "Medium", 1, answer, options=options)
            self.show_view_all_questions(toast_message="Question saved.")
        except Exception:
            logger.exception("Could not save manually entered question")
            self.add_feedback_label.configure(text="Could not save this question. Please try again.")

    def _on_question_type_changed(self, choice):
        self.render_options_fields()

    def render_options_fields(self):
        for w in self.options_container.winfo_children():
            w.destroy()

        q_type = self.add_type_var.get()

        if q_type == "MCQ":
            ctk.CTkLabel(
                self.options_container,
                text="Options & Correct Answer *",
                font=("Arial", 13, "bold"),
                text_color=TEXT
            ).pack(anchor="w", pady=(10, 5))

            self.mcq_entries = {}
            for letter in ["A", "B", "C", "D"]:
                row = ctk.CTkFrame(self.options_container, fg_color="transparent")
                row.pack(fill="x", pady=4)

                ctk.CTkLabel(
                    row,
                    text=f"Option {letter}:",
                    width=80,
                    anchor="w",
                    font=("Arial", 12, "bold"),
                    text_color=TEXT
                ).pack(side="left")

                entry = ctk.CTkEntry(row, placeholder_text=f"Enter text for Option {letter}", height=36)
                entry.pack(side="left", fill="x", expand=True, padx=(0, 10))
                self.mcq_entries[letter] = entry

            corr_row = ctk.CTkFrame(self.options_container, fg_color="transparent")
            corr_row.pack(fill="x", pady=(10, 5))

            ctk.CTkLabel(
                corr_row,
                text="Select Correct Option:",
                font=("Arial", 13, "bold"),
                text_color=SUCCESS
            ).pack(side="left", padx=(0, 15))

            for letter in ["A", "B", "C", "D"]:
                ctk.CTkRadioButton(
                    corr_row,
                    text=f"Option {letter}",
                    variable=self.correct_option_var,
                    value=letter,
                    fg_color=PURPLE
                ).pack(side="left", padx=10)

        elif q_type == "True/False":
            ctk.CTkLabel(
                self.options_container,
                text="Correct Answer *",
                font=("Arial", 13, "bold"),
                text_color=TEXT
            ).pack(anchor="w", pady=(10, 5))

            self.tf_var = ctk.StringVar(value="True")
            tf_row = ctk.CTkFrame(self.options_container, fg_color="transparent")
            tf_row.pack(fill="x", pady=5)

            ctk.CTkRadioButton(tf_row, text="True", variable=self.tf_var, value="True", fg_color=PURPLE).pack(side="left", padx=(0, 20))
            ctk.CTkRadioButton(tf_row, text="False", variable=self.tf_var, value="False", fg_color=PURPLE).pack(side="left")

        else:
            ctk.CTkLabel(
                self.options_container,
                text="Model / Reference Answer *",
                font=("Arial", 13, "bold"),
                text_color=TEXT
            ).pack(anchor="w", pady=(10, 5))

            self.text_answer_box = ctk.CTkTextbox(self.options_container, height=70)
            self.text_answer_box.pack(fill="x", pady=5)

    def show_edit_question(self, question_id):
        q = get_question_by_id(question_id, self.user_id)
        if not q:
            self.show_toast("Question not found.", kind="error")
            return

        return self._show_minimal_edit_dialog(question_id, q)

    def _show_minimal_edit_dialog(self, question_id, q):
        dialog = ctk.CTkToplevel(self.parent)
        dialog.title("Edit Question")
        dialog.geometry("620x620")
        dialog.transient(self.parent)
        dialog.grab_set()
        form = ctk.CTkScrollableFrame(dialog, fg_color="transparent")
        form.pack(fill="both", expand=True, padx=18, pady=18)
        ctk.CTkLabel(form, text="Edit question", font=("Arial", 22, "bold"), text_color=TEXT).pack(anchor="w", pady=(0, 12))
        ctk.CTkLabel(form, text="Question", font=("Arial", 13, "bold"), text_color=TEXT).pack(anchor="w")
        stem = ctk.CTkTextbox(form, height=100)
        stem.pack(fill="x", pady=(4, 12))
        stem.insert("1.0", q.get("question_text", ""))

        raw_type = str(q.get("question_type", "")).lower()
        saved_options = q.get("options") or []
        option_entries = {}
        answer_var = ctk.StringVar(value=str(q.get("answer", "A")))
        if raw_type in ("mcq", "multiple choice"):
            ctk.CTkLabel(form, text="Answer choices", font=("Arial", 13, "bold"), text_color=TEXT).pack(anchor="w")
            saved = {str(o.get("option_letter", "")): o.get("option_text", "") for o in saved_options}
            correct = next((o.get("option_letter") for o in saved_options if o.get("is_correct")), None)
            answer_var.set(str(correct or q.get("answer", "A")).upper()[:1])
            for letter in ("A", "B", "C", "D"):
                row = ctk.CTkFrame(form, fg_color="transparent")
                row.pack(fill="x", pady=3)
                ctk.CTkLabel(row, text=letter, width=24, text_color=MUTED).pack(side="left")
                entry = ctk.CTkEntry(row, height=36)
                entry.pack(side="left", fill="x", expand=True, padx=(0, 10))
                entry.insert(0, saved.get(letter, ""))
                option_entries[letter] = entry
                ctk.CTkRadioButton(row, text="Correct", variable=answer_var, value=letter,
                                   fg_color=PURPLE).pack(side="right")
        elif raw_type in ("true/false", "true_false", "true / false"):
            answer_var.set("False" if str(q.get("answer", "")).lower() == "false" else "True")
            ctk.CTkLabel(form, text="Answer", font=("Arial", 13, "bold"), text_color=TEXT).pack(anchor="w", pady=(8, 4))
            choice_row = ctk.CTkFrame(form, fg_color="transparent")
            choice_row.pack(anchor="w")
            ctk.CTkRadioButton(choice_row, text="True", variable=answer_var, value="True", fg_color=PURPLE).pack(side="left", padx=(0, 18))
            ctk.CTkRadioButton(choice_row, text="False", variable=answer_var, value="False", fg_color=PURPLE).pack(side="left")
        else:
            ctk.CTkLabel(form, text="Answer", font=("Arial", 13, "bold"), text_color=TEXT).pack(anchor="w")
            answer_entry = ctk.CTkEntry(form, height=38)
            answer_entry.pack(fill="x", pady=(4, 12))
            answer_entry.insert(0, str(q.get("answer", "")))

        feedback = ctk.CTkLabel(form, text="", text_color=DANGER, wraplength=500)
        feedback.pack(anchor="w", pady=8)

        def save_changes():
            question_text = stem.get("1.0", "end").strip()
            if not question_text:
                feedback.configure(text="Question text is required.")
                return
            options = None
            answer = answer_var.get()
            if raw_type in ("mcq", "multiple choice"):
                options = []
                for letter, entry in option_entries.items():
                    option_text = entry.get().strip()
                    if not option_text:
                        feedback.configure(text=f"Option {letter} cannot be empty.")
                        return
                    options.append({"letter": letter, "text": option_text, "is_correct": letter == answer})
            elif raw_type in ("true/false", "true_false", "true / false"):
                options = [
                    {"letter": "A", "text": "True", "is_correct": answer == "True"},
                    {"letter": "B", "text": "False", "is_correct": answer == "False"},
                ]
            else:
                answer = answer_entry.get().strip()
                if not answer:
                    feedback.configure(text="Answer is required.")
                    return
            try:
                updated = update_question(question_id, self.user_id, question_text, q["question_type"],
                                          q.get("subject", "General"), q.get("topic", "General"),
                                          q.get("difficulty", "Medium"), q.get("marks", 1.0), answer,
                                          q.get("explanation", ""), options)
                if updated:
                    dialog.destroy()
                    self.show_view_all_questions(toast_message="Question updated.")
                else:
                    feedback.configure(text="Question could not be found for this account.")
            except Exception:
                logger.exception("Could not update question %s", question_id)
                feedback.configure(text="Could not update this question. Please try again.")

        actions = ctk.CTkFrame(form, fg_color="transparent")
        actions.pack(fill="x", pady=10)
        ctk.CTkButton(actions, text="Save", fg_color=PURPLE, hover_color=DARK_PURPLE,
                      command=save_changes).pack(side="left", padx=(0, 8))
        ctk.CTkButton(actions, text="Cancel", fg_color=LIGHT_PURPLE, text_color=PURPLE,
                      hover_color="#DCD4FF", command=dialog.destroy).pack(side="left")
        return


    # =========================================================================
    # D. VIEW QUESTION DETAILS MODAL (NON-INVASIVE, NO GRAB POPUP)
    # =========================================================================
    def show_pdf_generator(self):
        self.clear()
        QuestionGeneratorView(
            parent=self.parent,
            user_id=self.user_id,
            on_questions_saved_callback=self.on_questions_saved_from_generator,
            on_cancel_callback=self.show_view_all_questions
        )

    def on_questions_saved_from_generator(self, count):
        """Callback triggered when questions are saved from PDF Question Generator."""
        msg = f"Successfully saved {count} question{'s' if count != 1 else ''} to My Questions!"
        self.show_view_all_questions(toast_message=msg)

    # =========================================================================
    # F. QUESTION DASHBOARD
    # =========================================================================
    def show_dashboard(self, toast_message=None):
        """Keep legacy navigation targets routed to the simplified question list."""
        self.show_view_all_questions(toast_message=toast_message)
