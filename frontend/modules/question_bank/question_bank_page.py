"""Integrated Question Bank page (Case A generator, manual authoring, and common repository)."""

import customtkinter as ctk

from components.question_dialogs import (
    open_confirm_dialog,
    open_question_edit_dialog,
    options_to_dict,
    resolve_answer_display,
)
from services.async_ui import run_async

from .question_generator_view import QuestionGeneratorView


PURPLE = "#6955D9"
DARK_PURPLE = "#5743C1"
LIGHT_PURPLE = "#EEEAFE"
BG = "#F7F6FC"
TEXT = "#25243A"
MUTED = "#77718F"
WHITE = "#FFFFFF"
BORDER = "#E5E1F5"
SUCCESS = "#218653"
SUCCESS_BG = "#EAF8F0"
DANGER = "#D93848"
DANGER_BG = "#FEECEE"
WARNING = "#D97706"


class QuestionBankPage(ctk.CTkFrame):
    """Common Question Repository management view embedded in RecallBoxApp."""

    def __init__(self, parent, api_client=None, on_auth_expired=None):
        super().__init__(parent, fg_color=BG, corner_radius=0)
        self.api_client = api_client
        self.on_auth_expired = on_auth_expired

        self.current_search = ""
        self.current_subject = "All Subjects"
        self.current_type = "All Types"
        self.current_difficulty = "All Levels"
        self.current_source = "All Sources"
        self.current_sort = "recent"
        self.only_unassigned = False

        self._active_toast = None
        self.active_dialog = None
        self.generator_view = None

        self.container = ctk.CTkFrame(self, fg_color=BG, corner_radius=0)
        self.container.pack(fill="both", expand=True, padx=24, pady=18)

        self.show_my_questions()

    def clear(self):
        for w in self.container.winfo_children():
            w.destroy()

    def show_toast(self, message, kind="success"):
        if not self.winfo_exists():
            return
        if self._active_toast is not None:
            try:
                self._active_toast.destroy()
            except Exception:
                pass
            self._active_toast = None

        color_map = {
            "success": (SUCCESS_BG, SUCCESS, "✓"),
            "error": (DANGER_BG, DANGER, "✕"),
            "warning": ("#FFF8E6", WARNING, "⚠"),
            "info": (LIGHT_PURPLE, PURPLE, "ℹ"),
        }
        bg_col, text_col, icon = color_map.get(kind, (LIGHT_PURPLE, PURPLE, "ℹ"))

        children = self.container.winfo_children()
        banner = ctk.CTkFrame(self.container, fg_color=bg_col, corner_radius=12, border_width=1, border_color=BORDER)
        if children:
            banner.pack(fill="x", pady=(0, 10), before=children[0])
        else:
            banner.pack(fill="x", pady=(0, 10))
        self._active_toast = banner

        inner = ctk.CTkFrame(banner, fg_color="transparent")
        inner.pack(fill="x", padx=16, pady=8)
        ctk.CTkLabel(
            inner,
            text=f"{icon}  {message}",
            font=("Arial", 12, "bold"),
            text_color=text_col,
            wraplength=760,
            justify="left",
        ).pack(side="left")
        ctk.CTkButton(
            inner,
            text="✕",
            width=26,
            height=24,
            fg_color="transparent",
            text_color=text_col,
            hover_color="#E0DCF8",
            command=banner.destroy,
        ).pack(side="right")

    # ==================================================================
    # MY QUESTIONS (COMMON REPOSITORY VIEW)
    # ==================================================================

    def show_my_questions(self, toast_message=None):
        self.clear()
        self.generator_view = None

        top_bar = ctk.CTkFrame(self.container, fg_color="transparent")
        top_bar.pack(fill="x", pady=(2, 8))

        title_col = ctk.CTkFrame(top_bar, fg_color="transparent")
        title_col.pack(side="left")
        ctk.CTkLabel(title_col, text="Question Bank", font=("Arial", 27, "bold"), text_color="#302A45").pack(anchor="w")
        ctk.CTkLabel(
            title_col,
            text="Manage generated, extracted, and manual questions in one common repository.",
            font=("Arial", 13),
            text_color=MUTED,
        ).pack(anchor="w")

        actions = ctk.CTkFrame(top_bar, fg_color="transparent")
        actions.pack(side="right", pady=6)
        ctk.CTkButton(
            actions,
            text="Generate from Notes PDF",
            fg_color=PURPLE,
            hover_color=DARK_PURPLE,
            height=38,
            font=("Arial", 13, "bold"),
            command=self.show_pdf_generator,
        ).pack(side="left", padx=(0, 8))
        ctk.CTkButton(
            actions,
            text="+ Add Question",
            fg_color=LIGHT_PURPLE,
            text_color=PURPLE,
            hover_color="#DCD4FF",
            height=38,
            font=("Arial", 13, "bold"),
            command=self.show_add_question,
        ).pack(side="left")

        if toast_message:
            self.show_toast(toast_message, kind="success")

        # Stats strip
        self.stats_strip = ctk.CTkFrame(self.container, fg_color="transparent")
        self.stats_strip.pack(fill="x", pady=(4, 10))
        self.stats_labels = {}
        for key, title in (
            ("total", "Total Questions"),
            ("mcq", "MCQ"),
            ("true_false", "True / False"),
            ("notes_generated", "From Notes PDF"),
            ("qb_extracted", "From QB PDF"),
        ):
            card = ctk.CTkFrame(self.stats_strip, fg_color=WHITE, corner_radius=12, border_width=1, border_color=BORDER)
            card.pack(side="left", fill="x", expand=True, padx=4)
            ctk.CTkLabel(card, text=title, font=("Arial", 11, "bold"), text_color=MUTED).pack(anchor="w", padx=12, pady=(8, 0))
            val_lbl = ctk.CTkLabel(card, text="0", font=("Arial", 20, "bold"), text_color=PURPLE)
            val_lbl.pack(anchor="w", padx=12, pady=(0, 8))
            self.stats_labels[key] = val_lbl

        # Search, Filter & Sort bar
        filter_card = ctk.CTkFrame(self.container, fg_color=WHITE, corner_radius=12, border_width=1, border_color=BORDER)
        filter_card.pack(fill="x", pady=(0, 10))

        row1 = ctk.CTkFrame(filter_card, fg_color="transparent")
        row1.pack(fill="x", padx=14, pady=(12, 6))

        self.search_entry = ctk.CTkEntry(row1, placeholder_text="Search questions, answers, subjects, or topics...", height=36)
        self.search_entry.pack(side="left", fill="x", expand=True, padx=(0, 8))
        if self.current_search:
            self.search_entry.insert(0, self.current_search)
        self.search_entry.bind("<Return>", lambda _e: self._apply_filters())

        ctk.CTkButton(row1, text="Search", width=78, height=36, fg_color=PURPLE, hover_color=DARK_PURPLE, command=self._apply_filters).pack(
            side="left", padx=(0, 6)
        )
        ctk.CTkButton(
            row1, text="Reset", width=68, height=36, fg_color=LIGHT_PURPLE, text_color=PURPLE, hover_color="#DCD4FF", command=self._reset_filters
        ).pack(side="left")

        row2 = ctk.CTkFrame(filter_card, fg_color="transparent")
        row2.pack(fill="x", padx=14, pady=(2, 12))

        self.subject_var = ctk.StringVar(value=self.current_subject)
        self.subject_menu = ctk.CTkOptionMenu(
            row2,
            values=["All Subjects"],
            variable=self.subject_var,
            width=145,
            height=32,
            fg_color=LIGHT_PURPLE,
            text_color=PURPLE,
            button_color="#DCD4FF",
            command=lambda _c: self._apply_filters(),
        )
        self.subject_menu.pack(side="left", padx=(0, 8))

        self.type_var = ctk.StringVar(value=self.current_type)
        ctk.CTkOptionMenu(
            row2,
            values=["All Types", "MCQ", "True/False"],
            variable=self.type_var,
            width=120,
            height=32,
            fg_color=LIGHT_PURPLE,
            text_color=PURPLE,
            button_color="#DCD4FF",
            command=lambda _c: self._apply_filters(),
        ).pack(side="left", padx=(0, 8))

        self.diff_var = ctk.StringVar(value=self.current_difficulty)
        ctk.CTkOptionMenu(
            row2,
            values=["All Levels", "Easy", "Medium", "Hard"],
            variable=self.diff_var,
            width=120,
            height=32,
            fg_color=LIGHT_PURPLE,
            text_color=PURPLE,
            button_color="#DCD4FF",
            command=lambda _c: self._apply_filters(),
        ).pack(side="left", padx=(0, 8))

        self.source_var = ctk.StringVar(value=self.current_source)
        ctk.CTkOptionMenu(
            row2,
            values=["All Sources", "NOTES_GENERATED", "QB_EXTRACTED", "MANUAL"],
            variable=self.source_var,
            width=155,
            height=32,
            fg_color=LIGHT_PURPLE,
            text_color=PURPLE,
            button_color="#DCD4FF",
            command=lambda _c: self._apply_filters(),
        ).pack(side="left", padx=(0, 8))

        sort_display = {"recent": "Most Recent", "alphabetical": "Alphabetical (A-Z)", "marks_high": "Marks (High-Low)"}
        self.sort_var = ctk.StringVar(value=sort_display.get(self.current_sort, "Most Recent"))
        ctk.CTkOptionMenu(
            row2,
            values=["Most Recent", "Alphabetical (A-Z)", "Marks (High-Low)"],
            variable=self.sort_var,
            width=165,
            height=32,
            fg_color=LIGHT_PURPLE,
            text_color=PURPLE,
            button_color="#DCD4FF",
            command=lambda _c: self._apply_filters(),
        ).pack(side="left", padx=(0, 8))

        self.unassigned_var = ctk.BooleanVar(value=self.only_unassigned)
        ctk.CTkCheckBox(
            row2,
            text="Deleted/Unassigned Topic Only",
            variable=self.unassigned_var,
            fg_color=PURPLE,
            font=("Arial", 11),
            command=self._apply_filters,
        ).pack(side="left")

        self.questions_scroll = ctk.CTkScrollableFrame(self.container, fg_color="transparent")
        self.questions_scroll.pack(fill="both", expand=True)

        self.load_questions()

    def _apply_filters(self):
        self.current_search = self.search_entry.get().strip()
        self.current_subject = self.subject_var.get()
        self.current_type = self.type_var.get()
        self.current_difficulty = self.diff_var.get()
        self.current_source = self.source_var.get()
        self.only_unassigned = bool(self.unassigned_var.get())
        sort_choice = self.sort_var.get()
        if sort_choice == "Alphabetical (A-Z)":
            self.current_sort = "alphabetical"
        elif sort_choice == "Marks (High-Low)":
            self.current_sort = "marks_high"
        else:
            self.current_sort = "recent"
        self.load_questions()

    def _reset_filters(self):
        self.current_search = ""
        self.current_subject = "All Subjects"
        self.current_type = "All Types"
        self.current_difficulty = "All Levels"
        self.current_source = "All Sources"
        self.current_sort = "recent"
        self.only_unassigned = False
        self.show_my_questions()

    def load_questions(self):
        if self.api_client is None:
            return
        for w in self.questions_scroll.winfo_children():
            w.destroy()
        ctk.CTkLabel(self.questions_scroll, text="Loading questions...", font=("Arial", 13), text_color=MUTED).pack(
            pady=30
        )

        def _fetch():
            q_res = self.api_client.get_questions(
                search=self.current_search,
                subject=self.current_subject,
                question_type=self.current_type,
                difficulty=self.current_difficulty,
                source_type=self.current_source,
                unassigned=self.only_unassigned,
                sort_by=self.current_sort,
            )
            s_res = self.api_client.get_subjects()
            return q_res, s_res

        run_async(self, _fetch, self._on_questions_loaded)

    def _on_questions_loaded(self, results):
        if not self.winfo_exists() or not self.questions_scroll.winfo_exists():
            return
        q_res, s_res = results

        for w in self.questions_scroll.winfo_children():
            w.destroy()

        if not q_res.get("ok"):
            if q_res.get("auth_error") and self.on_auth_expired:
                self.on_auth_expired()
                return
            self.show_toast(q_res.get("error") or "Failed to load questions.", kind="error")
            return

        # Populate subject filter dropdown cleanly
        subject_names = ["All Subjects"]
        if s_res.get("ok"):
            for name in s_res["data"].get("subjects") or []:
                if name not in subject_names:
                    subject_names.append(name)
        questions = q_res["data"].get("questions") or []
        for q in questions:
            sn = q.get("subject_name")
            if sn and sn not in subject_names:
                subject_names.append(sn)
        self.subject_menu.configure(values=subject_names)

        # Update stats cards
        stats = q_res["data"].get("stats") or {}
        for key, lbl in self.stats_labels.items():
            lbl.configure(text=str(stats.get(key, 0)))

        if not questions:
            empty = ctk.CTkFrame(self.questions_scroll, fg_color=WHITE, corner_radius=14, border_width=1, border_color=BORDER)
            empty.pack(fill="x", pady=16)
            ctk.CTkLabel(
                empty,
                text="No questions found matching your filters.",
                font=("Arial", 15, "bold"),
                text_color=TEXT,
            ).pack(pady=(28, 4))
            ctk.CTkLabel(
                empty,
                text="Use 'Generate from Notes PDF', '+ Add Question', or upload a Question Bank PDF under Subjects.",
                font=("Arial", 12),
                text_color=MUTED,
            ).pack(pady=(0, 24))
            return

        for q in questions:
            self._render_question_card(q)

    def _render_question_card(self, q):
        card = ctk.CTkFrame(self.questions_scroll, fg_color=WHITE, corner_radius=12, border_width=1, border_color=BORDER)
        card.pack(fill="x", padx=2, pady=5)

        top = ctk.CTkFrame(card, fg_color="transparent")
        top.pack(fill="x", padx=16, pady=(12, 4))

        source_labels = {
            "NOTES_GENERATED": "Notes PDF",
            "QB_EXTRACTED": "QB PDF",
            "MANUAL": "Manual",
        }
        subj = q.get("subject_name") or "General"
        topic = q.get("topic_name") or "General"
        topic_tag = f"{subj} • {topic}" + (" (Topic Deleted)" if q.get("topic_deleted") else "")
        src_tag = source_labels.get(q.get("source_type"), "Manual")
        meta_text = f"{topic_tag}  |  {q.get('question_type', 'MCQ')}  |  {q.get('difficulty', 'Medium')}  |  {q.get('marks', 1.0)} pts  |  {src_tag}"

        ctk.CTkLabel(
            top,
            text=meta_text,
            font=("Arial", 11, "bold"),
            text_color=WARNING if q.get("topic_deleted") else PURPLE,
        ).pack(side="left")

        ctk.CTkButton(
            top,
            text="Delete",
            width=66,
            height=28,
            fg_color=DANGER_BG,
            text_color=DANGER,
            hover_color="#FDD8DC",
            command=lambda qid=q["question_id"]: self._confirm_delete_question(qid),
        ).pack(side="right", padx=(6, 0))

        ctk.CTkButton(
            top,
            text="Edit",
            width=64,
            height=28,
            fg_color=LIGHT_PURPLE,
            text_color=PURPLE,
            hover_color="#DCD4FF",
            command=lambda item=q: self._open_edit_question(item),
        ).pack(side="right")

        content = ctk.CTkFrame(card, fg_color="transparent")
        content.pack(fill="x", padx=16, pady=(2, 12))

        ctk.CTkLabel(
            content,
            text=q.get("question_text", ""),
            font=("Arial", 14, "bold"),
            text_color=TEXT,
            wraplength=760,
            justify="left",
        ).pack(anchor="w")

        opts = options_to_dict(q.get("options_json"), q.get("question_type", "MCQ"))
        if opts and q.get("question_type") == "MCQ":
            for letter, opt_text in opts.items():
                ctk.CTkLabel(content, text=f"{letter}. {opt_text}", font=("Arial", 12), text_color=MUTED).pack(
                    anchor="w", padx=10, pady=1
                )

        ctk.CTkLabel(
            content,
            text=f"Answer: {resolve_answer_display(q)}",
            font=("Arial", 12, "bold"),
            text_color=SUCCESS,
            wraplength=760,
            justify="left",
        ).pack(anchor="w", pady=(5, 0))

    def _open_edit_question(self, question):
        def _on_save(payload):
            run_async(
                self,
                lambda: self.api_client.update_question(question["question_id"], payload),
                lambda res: self._on_question_mutated(res, "Question updated successfully."),
            )

        self.active_dialog = open_question_edit_dialog(self, question, allow_topic_edit=True, on_save=_on_save)

    def _confirm_delete_question(self, question_id):
        def _do_delete():
            run_async(
                self,
                lambda: self.api_client.delete_question(question_id),
                lambda res: self._on_question_mutated(res, f"Question #{question_id} deleted."),
            )

        self.active_dialog = open_confirm_dialog(
            self,
            "Delete Question",
            "Delete this question permanently from the common repository?",
            confirm_text="Delete",
            danger=True,
            on_confirm=_do_delete,
        )

    def _on_question_mutated(self, res, success_msg):
        if not self.winfo_exists():
            return
        if not res.get("ok"):
            if res.get("auth_error") and self.on_auth_expired:
                self.on_auth_expired()
                return
            self.show_toast(res.get("error") or "Operation failed.", kind="error")
            return
        self.show_my_questions(toast_message=success_msg)

    # ==================================================================
    # MANUAL QUESTION ENTRY
    # ==================================================================

    def show_add_question(self):
        self.clear()

        top = ctk.CTkFrame(self.container, fg_color="transparent")
        top.pack(fill="x", pady=(4, 8))
        ctk.CTkButton(
            top,
            text="← Back to My Questions",
            fg_color="transparent",
            text_color=PURPLE,
            hover_color=LIGHT_PURPLE,
            font=("Arial", 13, "bold"),
            command=self.show_my_questions,
        ).pack(side="left")

        ctk.CTkLabel(self.container, text="Add Question Manually", font=("Arial", 24, "bold"), text_color=TEXT).pack(
            anchor="w", pady=(2, 10)
        )

        form = ctk.CTkScrollableFrame(self.container, fg_color=WHITE, corner_radius=14, border_width=1, border_color=BORDER)
        form.pack(fill="both", expand=True)

        meta = ctk.CTkFrame(form, fg_color="transparent")
        meta.pack(fill="x", padx=20, pady=(16, 6))
        meta.grid_columnconfigure((0, 1), weight=1)

        s_col = ctk.CTkFrame(meta, fg_color="transparent")
        s_col.grid(row=0, column=0, sticky="ew", padx=(0, 8))
        ctk.CTkLabel(s_col, text="Subject *", font=("Arial", 12, "bold"), text_color=TEXT).pack(anchor="w")
        self.add_subject_entry = ctk.CTkEntry(s_col, placeholder_text="e.g. Python", height=36)
        self.add_subject_entry.pack(fill="x", pady=4)

        t_col = ctk.CTkFrame(meta, fg_color="transparent")
        t_col.grid(row=0, column=1, sticky="ew", padx=(8, 0))
        ctk.CTkLabel(t_col, text="Topic *", font=("Arial", 12, "bold"), text_color=TEXT).pack(anchor="w")
        self.add_topic_entry = ctk.CTkEntry(t_col, placeholder_text="e.g. Functions", height=36)
        self.add_topic_entry.pack(fill="x", pady=4)

        settings_row = ctk.CTkFrame(form, fg_color="transparent")
        settings_row.pack(fill="x", padx=20, pady=8)

        ctk.CTkLabel(settings_row, text="Type:", font=("Arial", 12, "bold"), text_color=TEXT).pack(side="left", padx=(0, 8))
        self.add_type_var = ctk.StringVar(value="MCQ")
        ctk.CTkOptionMenu(
            settings_row,
            values=["MCQ", "True/False"],
            variable=self.add_type_var,
            fg_color=PURPLE,
            button_color=DARK_PURPLE,
            command=lambda _c: self.render_add_options_fields(),
        ).pack(side="left", padx=(0, 16))

        ctk.CTkLabel(settings_row, text="Difficulty:", font=("Arial", 12, "bold"), text_color=TEXT).pack(side="left", padx=(0, 8))
        self.add_diff_var = ctk.StringVar(value="Medium")
        ctk.CTkOptionMenu(
            settings_row,
            values=["Easy", "Medium", "Hard"],
            variable=self.add_diff_var,
            fg_color=LIGHT_PURPLE,
            text_color=PURPLE,
            button_color="#DCD4FF",
        ).pack(side="left", padx=(0, 16))

        ctk.CTkLabel(settings_row, text="Marks:", font=("Arial", 12, "bold"), text_color=TEXT).pack(side="left", padx=(0, 8))
        self.add_marks_entry = ctk.CTkEntry(settings_row, width=70, height=32)
        self.add_marks_entry.pack(side="left")
        self.add_marks_entry.insert(0, "1.0")

        ctk.CTkLabel(form, text="Question *", font=("Arial", 12, "bold"), text_color=TEXT).pack(anchor="w", padx=20, pady=(10, 4))
        self.add_text_box = ctk.CTkTextbox(form, height=85, border_width=1, border_color=BORDER)
        self.add_text_box.pack(fill="x", padx=20, pady=4)

        self.options_container = ctk.CTkFrame(form, fg_color="transparent")
        self.options_container.pack(fill="x", padx=20, pady=4)
        self.correct_option_var = ctk.StringVar(value="A")
        self.tf_var = ctk.StringVar(value="True")
        self.render_add_options_fields()

        ctk.CTkLabel(form, text="Explanation (optional)", font=("Arial", 12, "bold"), text_color=TEXT).pack(
            anchor="w", padx=20, pady=(8, 4)
        )
        self.add_expl_box = ctk.CTkTextbox(form, height=65, border_width=1, border_color=BORDER)
        self.add_expl_box.pack(fill="x", padx=20, pady=4)

        self.add_feedback_label = ctk.CTkLabel(form, text="", text_color=DANGER, font=("Arial", 12))
        self.add_feedback_label.pack(anchor="w", padx=20, pady=6)

        buttons = ctk.CTkFrame(form, fg_color="transparent")
        buttons.pack(fill="x", padx=20, pady=(4, 20))
        self.add_save_btn = ctk.CTkButton(
            buttons, text="Save Question", fg_color=PURPLE, hover_color=DARK_PURPLE, command=self.handle_save_manual_question
        )
        self.add_save_btn.pack(side="left", padx=(0, 8))
        ctk.CTkButton(
            buttons, text="Cancel", fg_color=LIGHT_PURPLE, text_color=PURPLE, hover_color="#DCD4FF", command=self.show_my_questions
        ).pack(side="left")

    def render_add_options_fields(self):
        for w in self.options_container.winfo_children():
            w.destroy()

        if self.add_type_var.get() == "MCQ":
            ctk.CTkLabel(
                self.options_container,
                text="Options & Correct Answer *",
                font=("Arial", 12, "bold"),
                text_color=TEXT,
            ).pack(anchor="w", pady=(6, 4))

            self.mcq_entries = {}
            for letter in ("A", "B", "C", "D"):
                row = ctk.CTkFrame(self.options_container, fg_color="transparent")
                row.pack(fill="x", pady=3)
                ctk.CTkLabel(row, text=f"Option {letter}:", width=75, anchor="w", font=("Arial", 12, "bold"), text_color=TEXT).pack(
                    side="left"
                )
                entry = ctk.CTkEntry(row, placeholder_text=f"Enter option {letter}", height=34)
                entry.pack(side="left", fill="x", expand=True)
                self.mcq_entries[letter] = entry

            corr_row = ctk.CTkFrame(self.options_container, fg_color="transparent")
            corr_row.pack(fill="x", pady=(8, 4))
            ctk.CTkLabel(corr_row, text="Correct Option:", font=("Arial", 12, "bold"), text_color=SUCCESS).pack(
                side="left", padx=(0, 12)
            )
            for letter in ("A", "B", "C", "D"):
                ctk.CTkRadioButton(corr_row, text=letter, variable=self.correct_option_var, value=letter, fg_color=PURPLE).pack(
                    side="left", padx=8
                )
        else:
            ctk.CTkLabel(self.options_container, text="Correct Answer *", font=("Arial", 12, "bold"), text_color=TEXT).pack(
                anchor="w", pady=(6, 4)
            )
            tf_row = ctk.CTkFrame(self.options_container, fg_color="transparent")
            tf_row.pack(anchor="w", pady=4)
            ctk.CTkRadioButton(tf_row, text="True", variable=self.tf_var, value="True", fg_color=PURPLE).pack(
                side="left", padx=(0, 18)
            )
            ctk.CTkRadioButton(tf_row, text="False", variable=self.tf_var, value="False", fg_color=PURPLE).pack(side="left")

    def handle_save_manual_question(self):
        subject = self.add_subject_entry.get().strip() or "General"
        topic = self.add_topic_entry.get().strip() or "General"
        question_text = self.add_text_box.get("1.0", "end").strip()
        explanation = self.add_expl_box.get("1.0", "end").strip()

        if not question_text:
            self.add_feedback_label.configure(text="Enter a question first.")
            return

        try:
            marks = max(0.5, float(self.add_marks_entry.get().strip() or 1.0))
        except ValueError:
            self.add_feedback_label.configure(text="Marks must be a valid number.")
            return

        if self.add_type_var.get() == "MCQ":
            options_json = {}
            for letter, entry in self.mcq_entries.items():
                txt = entry.get().strip()
                if txt:
                    options_json[letter] = txt
            if len(options_json) < 2:
                self.add_feedback_label.configure(text="Enter at least 2 MCQ options.")
                return
            answer = self.correct_option_var.get()
            if answer not in options_json:
                self.add_feedback_label.configure(text=f"Selected correct option {answer} cannot be empty.")
                return
            q_type = "MCQ"
        else:
            q_type = "TRUE_FALSE"
            options_json = {"A": "True", "B": "False"}
            answer = self.tf_var.get()

        payload = {
            "subject": subject,
            "topic": topic,
            "question_text": question_text,
            "question_type": q_type,
            "options_json": options_json,
            "correct_answer": answer,
            "difficulty": self.add_diff_var.get(),
            "marks": marks,
            "explanation": explanation,
        }

        self.add_save_btn.configure(state="disabled", text="Saving...")
        self.add_feedback_label.configure(text="Saving question...", text_color=PURPLE)

        run_async(self, lambda: self.api_client.create_question(payload), self._on_manual_saved)

    def _on_manual_saved(self, res):
        if not self.winfo_exists():
            return
        if not res.get("ok"):
            if hasattr(self, "add_save_btn") and self.add_save_btn.winfo_exists():
                self.add_save_btn.configure(state="normal", text="Save Question")
            if res.get("auth_error") and self.on_auth_expired:
                self.on_auth_expired()
                return
            if hasattr(self, "add_feedback_label") and self.add_feedback_label.winfo_exists():
                self.add_feedback_label.configure(
                    text=res.get("error") or "Could not save question.",
                    text_color=DANGER,
                )
            return

        self.show_my_questions(toast_message="Question saved to common repository.")

    # ==================================================================
    # CASE A LAUNCHER
    # ==================================================================

    def show_pdf_generator(self):
        self.clear()
        self.generator_view = QuestionGeneratorView(
            parent=self.container,
            api_client=self.api_client,
            on_questions_saved_callback=lambda count: self.show_my_questions(
                toast_message=f"Saved {count} generated question{'s' if count != 1 else ''} to Question Bank!"
            ),
            on_cancel_callback=self.show_my_questions,
            on_auth_expired=self.on_auth_expired,
        )
