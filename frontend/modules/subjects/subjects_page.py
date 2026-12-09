from tkinter import filedialog
import customtkinter as ctk

from components.question_dialogs import (
    open_confirm_dialog,
    open_question_edit_dialog,
    open_text_prompt_dialog,
    options_to_dict,
)
from services.async_ui import run_async


PURPLE = "#6955D9"
DARK_PURPLE = "#5743C0"
LIGHT_PURPLE = "#EEEAFE"
BG = "#F7F6FC"
WHITE = "#FFFFFF"
TEXT_DARK = "#1E293B"
TEXT_BODY = "#39334F"
MUTED = "#77718F"
BORDER = "#BEB1F3"
DANGER = "#D93848"
DANGER_BG = "#FEECEE"
SUCCESS = "#218653"
SUCCESS_BG = "#EAF8F0"
WARNING = "#D97706"


class SubjectsPage(ctk.CTkFrame):

    def __init__(self, parent, api_client=None, on_auth_expired=None):
        super().__init__(parent)

        self.configure(fg_color=WHITE, corner_radius=0)
        self.api_client = api_client
        self.on_auth_expired = on_auth_expired

        self.subjects = []  # list of {"subject_id": int, "name": str, "topic_count": int}
        self.current_subject = None
        self.current_topic = None
        self.preview_questions = []
        self.preview_document_id = None
        self.active_banner = None
        self.active_dialog = None

        # Header area
        top_header = ctk.CTkFrame(self, fg_color="transparent")
        top_header.pack(fill="x", padx=30, pady=(26, 5))

        title_col = ctk.CTkFrame(top_header, fg_color="transparent")
        title_col.pack(side="left", fill="x", expand=True)

        self.heading = ctk.CTkLabel(
            title_col, text="My Subjects", font=("Arial", 28, "bold"), text_color=TEXT_DARK
        )
        self.heading.pack(anchor="w")

        self.description = ctk.CTkLabel(
            title_col,
            text="Manage your subjects, topics, and Question Bank PDFs.",
            font=("Arial", 14),
            text_color=MUTED,
        )
        self.description.pack(anchor="w", pady=(2, 0))

        self.header_actions = ctk.CTkFrame(top_header, fg_color="transparent")
        self.header_actions.pack(side="right", pady=(4, 0))

        # Banner container (non-blocking inline alerts)
        self.banner_holder = ctk.CTkFrame(self, fg_color="transparent")
        self.banner_holder.pack(fill="x", padx=30, pady=(6, 0))

        # Main scrollable content frame
        self.content_frame = ctk.CTkScrollableFrame(self, fg_color="transparent")
        self.content_frame.pack(fill="both", expand=True, padx=30, pady=12)

        if self.api_client is not None:
            self.load_subjects()
        else:
            self._show_standalone_empty()

    # ------------------------------------------------------------------
    # HELPERS
    # ------------------------------------------------------------------

    def _clear_content(self):
        for w in self.content_frame.winfo_children():
            w.destroy()

    def _clear_header_actions(self):
        for w in self.header_actions.winfo_children():
            w.destroy()

    def show_banner(self, message, kind="info"):
        if not self.winfo_exists():
            return
        for w in self.banner_holder.winfo_children():
            w.destroy()

        palette = {
            "success": (SUCCESS_BG, SUCCESS),
            "error": (DANGER_BG, DANGER),
            "warning": ("#FFF8EB", WARNING),
            "info": (LIGHT_PURPLE, PURPLE),
        }
        bg_c, fg_c = palette.get(kind, (LIGHT_PURPLE, PURPLE))
        bar = ctk.CTkFrame(self.banner_holder, fg_color=bg_c, corner_radius=10, border_width=1, border_color="#E5E1F5")
        bar.pack(fill="x", pady=(0, 6))
        ctk.CTkLabel(bar, text=message, font=("Arial", 12, "bold"), text_color=fg_c, wraplength=760, justify="left").pack(
            side="left", padx=14, pady=8
        )
        ctk.CTkButton(
            bar,
            text="✕",
            width=26,
            height=24,
            fg_color="transparent",
            text_color=fg_c,
            hover_color="#E2DCFC",
            command=bar.destroy,
        ).pack(side="right", padx=8)

    def _clear_banner(self):
        if self.winfo_exists():
            for w in self.banner_holder.winfo_children():
                w.destroy()

    def _handle_api_error(self, res, fallback="Operation failed."):
        if res.get("auth_error") and self.on_auth_expired:
            self.on_auth_expired()
            return True
        self.show_banner(res.get("error") or fallback, kind="error")
        return False

    def _show_standalone_empty(self):
        self._clear_content()
        ctk.CTkLabel(
            self.content_frame,
            text="Connect to the RecallBox backend to manage subjects and question banks.",
            font=("Arial", 14),
            text_color=MUTED,
        ).pack(pady=40)

    # ------------------------------------------------------------------
    # SUBJECTS LIST & CRUD
    # ------------------------------------------------------------------

    def load_subjects(self, toast=None):
        if self.api_client is None:
            return
        self.current_subject = None
        self.current_topic = None
        if toast:
            self.show_banner(toast, kind="success")
        else:
            self._clear_banner()

        self._clear_header_actions()
        ctk.CTkButton(
            self.header_actions,
            text="+ Add Subject",
            height=38,
            fg_color=PURPLE,
            hover_color=DARK_PURPLE,
            font=("Arial", 13, "bold"),
            command=self.prompt_add_subject,
        ).pack(side="right")

        self._clear_content()
        ctk.CTkLabel(self.content_frame, text="Loading subjects...", font=("Arial", 14), text_color=MUTED).pack(
            pady=40
        )

        run_async(self, self.api_client.get_subjects, self._on_subjects_loaded)

    def _on_subjects_loaded(self, res):
        if not self.winfo_exists():
            return
        if not res.get("ok"):
            self._clear_content()
            self._handle_api_error(res, "Failed to load subjects.")
            return

        self.subjects = res["data"].get("subject_details") or []
        self.render_subjects()

    def render_subjects(self):
        self._clear_content()
        self.heading.configure(text="My Subjects")
        self.description.configure(text="Manage your subjects, topics, and Question Bank PDFs.")

        if not self.subjects:
            empty = ctk.CTkFrame(self.content_frame, fg_color=BG, corner_radius=14)
            empty.pack(fill="x", pady=20)
            ctk.CTkLabel(
                empty,
                text="No subjects created yet.",
                font=("Arial", 17, "bold"),
                text_color=TEXT_BODY,
            ).pack(pady=(28, 4))
            ctk.CTkLabel(
                empty,
                text="Click '+ Add Subject' to create your first study subject.",
                font=("Arial", 13),
                text_color=MUTED,
            ).pack(pady=(0, 24))
            return

        grid_frame = ctk.CTkFrame(self.content_frame, fg_color="transparent")
        grid_frame.pack(fill="both", expand=True)
        grid_frame.grid_columnconfigure(0, weight=1)
        grid_frame.grid_columnconfigure(1, weight=1)

        for index, subj in enumerate(self.subjects):
            card = ctk.CTkFrame(
                grid_frame,
                fg_color=WHITE,
                corner_radius=15,
                border_width=1,
                border_color=BORDER,
            )
            card.grid(row=index // 2, column=index % 2, padx=10, pady=10, sticky="nsew")

            ctk.CTkLabel(
                card, text=subj["name"], font=("Arial", 19, "bold"), text_color=PURPLE
            ).pack(anchor="w", padx=20, pady=(18, 6))

            t_count = subj.get("topic_count", 0)
            ctk.CTkLabel(
                card,
                text=f"{t_count} Topic{'s' if t_count != 1 else ''}",
                font=("Arial", 14),
                text_color=MUTED,
            ).pack(anchor="w", padx=20, pady=(0, 14))

            btn_bar = ctk.CTkFrame(card, fg_color="transparent")
            btn_bar.pack(fill="x", padx=20, pady=(0, 18))

            ctk.CTkButton(
                btn_bar,
                text="View Topics",
                height=34,
                fg_color=PURPLE,
                hover_color=DARK_PURPLE,
                corner_radius=8,
                command=lambda s=subj: self.open_subject(s),
            ).pack(side="left")

            ctk.CTkButton(
                btn_bar,
                text="Delete",
                width=70,
                height=34,
                fg_color=DANGER_BG,
                hover_color="#FDD8DC",
                text_color=DANGER,
                corner_radius=8,
                command=lambda s=subj: self.confirm_delete_subject(s),
            ).pack(side="right", padx=(6, 0))

            ctk.CTkButton(
                btn_bar,
                text="Edit",
                width=64,
                height=34,
                fg_color=LIGHT_PURPLE,
                hover_color="#DDD5FA",
                text_color=PURPLE,
                corner_radius=8,
                command=lambda s=subj: self.prompt_edit_subject(s),
            ).pack(side="right")

    def prompt_add_subject(self):
        self.active_dialog = open_text_prompt_dialog(
            self,
            "Create Subject",
            "Enter a name for the new subject.",
            confirm_text="Create Subject",
            on_submit=self.create_subject,
        )

    def create_subject(self, name):
        self.show_banner("Creating subject...", kind="info")
        run_async(
            self,
            lambda: self.api_client.add_subject(name),
            lambda res: self._on_subject_mutated(res, f"Subject '{name}' created."),
        )

    def prompt_edit_subject(self, subj):
        self.active_dialog = open_text_prompt_dialog(
            self,
            "Rename Subject",
            f"Update the name for '{subj['name']}'.",
            initial_value=subj["name"],
            confirm_text="Save Name",
            on_submit=lambda new_name: self.rename_subject(subj["subject_id"], new_name),
        )

    def rename_subject(self, subject_id, new_name):
        self.show_banner("Updating subject...", kind="info")
        run_async(
            self,
            lambda: self.api_client.update_subject(subject_id, new_name),
            lambda res: self._on_subject_mutated(res, f"Subject renamed to '{new_name}'."),
        )

    def confirm_delete_subject(self, subj):
        self.active_dialog = open_confirm_dialog(
            self,
            "Delete Subject",
            f"Delete '{subj['name']}' and its topics? Saved questions will remain preserved in your Question Bank.",
            confirm_text="Delete Subject",
            danger=True,
            on_confirm=lambda: self.delete_subject(subj["subject_id"]),
        )

    def delete_subject(self, subject_id):
        self.show_banner("Deleting subject...", kind="info")
        run_async(
            self,
            lambda: self.api_client.delete_subject(subject_id),
            lambda res: self._on_subject_mutated(res, "Subject deleted. Saved questions remain preserved."),
        )

    def _on_subject_mutated(self, res, success_msg):
        if not self.winfo_exists():
            return
        if not res.get("ok"):
            self._handle_api_error(res)
            return
        self.load_subjects(toast=success_msg)

    # ------------------------------------------------------------------
    # TOPICS LIST & CRUD
    # ------------------------------------------------------------------

    def open_subject(self, subj, toast=None):
        self.current_subject = subj
        self.current_topic = None
        if toast:
            self.show_banner(toast, kind="success")
        else:
            self._clear_banner()

        self.heading.configure(text=subj["name"])
        self.description.configure(text="Manage topics and upload Question Bank PDFs for this subject.")

        self._clear_header_actions()
        ctk.CTkButton(
            self.header_actions,
            text="← Back to Subjects",
            fg_color=LIGHT_PURPLE,
            text_color=PURPLE,
            hover_color="#DDD5FA",
            height=36,
            command=self.load_subjects,
        ).pack(side="left", padx=(0, 8))
        ctk.CTkButton(
            self.header_actions,
            text="+ Add Topic",
            fg_color=PURPLE,
            hover_color=DARK_PURPLE,
            height=36,
            font=("Arial", 13, "bold"),
            command=self.prompt_add_topic,
        ).pack(side="left")

        self._clear_content()
        ctk.CTkLabel(self.content_frame, text="Loading topics...", font=("Arial", 14), text_color=MUTED).pack(
            pady=40
        )

        run_async(
            self,
            lambda: self.api_client.get_topics(subject_id=subj["subject_id"]),
            self._on_topics_loaded,
        )

    def _on_topics_loaded(self, res):
        if not self.winfo_exists():
            return
        if not res.get("ok"):
            self._clear_content()
            self._handle_api_error(res, "Failed to load topics.")
            return

        topics = res["data"].get("topics") or []
        self.render_topics(topics)

    def render_topics(self, topics):
        self._clear_content()
        if not topics:
            empty = ctk.CTkFrame(self.content_frame, fg_color=BG, corner_radius=12)
            empty.pack(fill="x", pady=16)
            ctk.CTkLabel(
                empty,
                text="No topics added under this subject yet.",
                font=("Arial", 15, "bold"),
                text_color=TEXT_BODY,
            ).pack(pady=(24, 4))
            ctk.CTkLabel(
                empty,
                text="Click '+ Add Topic' to create a topic and upload a Question Bank PDF.",
                font=("Arial", 13),
                text_color=MUTED,
            ).pack(pady=(0, 22))
            return

        for index, topic in enumerate(topics, start=1):
            row = ctk.CTkFrame(self.content_frame, fg_color=BG, corner_radius=10)
            row.pack(fill="x", pady=6)

            ctk.CTkLabel(
                row,
                text=f"{index}.  {topic['topic_name']}",
                font=("Arial", 16, "bold"),
                text_color="#4B4565",
            ).pack(side="left", padx=20, pady=14)

            ctk.CTkButton(
                row,
                text="Delete",
                width=72,
                height=32,
                fg_color=DANGER_BG,
                hover_color="#FDD8DC",
                text_color=DANGER,
                command=lambda t=topic: self.confirm_delete_topic(t),
            ).pack(side="right", padx=(6, 16))

            ctk.CTkButton(
                row,
                text="Edit",
                width=64,
                height=32,
                fg_color=WHITE,
                hover_color="#EDEAFB",
                text_color=PURPLE,
                border_width=1,
                border_color=BORDER,
                command=lambda t=topic: self.prompt_edit_topic(t),
            ).pack(side="right", padx=4)

            ctk.CTkButton(
                row,
                text="Open Topic →",
                height=32,
                fg_color=LIGHT_PURPLE,
                hover_color="#DDD5FA",
                text_color=PURPLE,
                font=("Arial", 12, "bold"),
                command=lambda t=topic: self.open_topic(t),
            ).pack(side="right", padx=4)

    def prompt_add_topic(self):
        self.active_dialog = open_text_prompt_dialog(
            self,
            "Create Topic",
            f"Add a new topic under '{self.current_subject['name']}'.",
            confirm_text="Create Topic",
            on_submit=self.create_topic,
        )

    def create_topic(self, topic_name):
        self.show_banner("Creating topic...", kind="info")
        run_async(
            self,
            lambda: self.api_client.add_topic(
                self.current_subject["name"],
                topic_name,
                subject_id=self.current_subject["subject_id"],
            ),
            lambda res: self._on_topic_mutated(res, f"Topic '{topic_name}' added."),
        )

    def prompt_edit_topic(self, topic):
        self.active_dialog = open_text_prompt_dialog(
            self,
            "Rename Topic",
            f"Update topic name under '{self.current_subject['name']}'.",
            initial_value=topic["topic_name"],
            confirm_text="Save Topic",
            on_submit=lambda new_name: self.rename_topic(topic["revision_topic_id"], new_name),
        )

    def rename_topic(self, topic_id, new_name):
        self.show_banner("Updating topic...", kind="info")
        run_async(
            self,
            lambda: self.api_client.update_topic(topic_id, topic_name=new_name),
            lambda res: self._on_topic_mutated(res, f"Topic renamed to '{new_name}'."),
        )

    def confirm_delete_topic(self, topic):
        self.active_dialog = open_confirm_dialog(
            self,
            "Delete Topic",
            f"Delete topic '{topic['topic_name']}'? Saved questions will remain preserved in your Question Bank.",
            confirm_text="Delete Topic",
            danger=True,
            on_confirm=lambda: self.delete_topic(topic["revision_topic_id"]),
        )

    def delete_topic(self, topic_id):
        self.show_banner("Deleting topic...", kind="info")
        run_async(
            self,
            lambda: self.api_client.delete_topic(topic_id),
            lambda res: self._on_topic_mutated(res, "Topic deleted. Saved questions remain accessible."),
        )

    def _on_topic_mutated(self, res, success_msg):
        if not self.winfo_exists():
            return
        if not res.get("ok"):
            self._handle_api_error(res)
            return
        self.open_subject(self.current_subject, toast=success_msg)

    # ------------------------------------------------------------------
    # TOPIC DETAIL & CASE B: QUESTION BANK PDF WORKFLOW
    # ------------------------------------------------------------------

    def open_topic(self, topic, toast=None):
        self.current_topic = topic
        if toast:
            self.show_banner(toast, kind="success")
        else:
            self._clear_banner()

        self.heading.configure(text=f"{topic['subject_name']}  •  {topic['topic_name']}")
        self.description.configure(text="Upload a Question Bank PDF (Case B) or inspect saved banks for this topic.")

        self._clear_header_actions()
        ctk.CTkButton(
            self.header_actions,
            text="← Back to Topics",
            fg_color=LIGHT_PURPLE,
            text_color=PURPLE,
            hover_color="#DDD5FA",
            height=36,
            command=lambda: self.open_subject(self.current_subject),
        ).pack(side="left", padx=(0, 8))
        ctk.CTkButton(
            self.header_actions,
            text="Upload Question Bank PDF",
            fg_color=PURPLE,
            hover_color=DARK_PURPLE,
            height=36,
            font=("Arial", 13, "bold"),
            command=self.prompt_upload_qb_pdf,
        ).pack(side="left")

        self._clear_content()
        ctk.CTkLabel(self.content_frame, text="Loading question banks...", font=("Arial", 14), text_color=MUTED).pack(
            pady=40
        )

        run_async(
            self,
            lambda: self.api_client.get_question_banks(topic_id=topic["revision_topic_id"]),
            self._on_banks_loaded,
        )

    def _on_banks_loaded(self, res):
        if not self.winfo_exists():
            return
        if not res.get("ok"):
            self._clear_content()
            self._handle_api_error(res, "Failed to load question banks.")
            return
        banks = res["data"].get("banks") or []
        self.render_topic_banks(banks)

    def render_topic_banks(self, banks):
        self._clear_content()

        ctk.CTkLabel(
            self.content_frame,
            text="Question Banks in This Topic",
            font=("Arial", 18, "bold"),
            text_color=TEXT_BODY,
        ).pack(anchor="w", pady=(6, 10))

        if not banks:
            empty = ctk.CTkFrame(self.content_frame, fg_color=BG, corner_radius=12)
            empty.pack(fill="x", pady=10)
            ctk.CTkLabel(
                empty,
                text="No question banks saved for this topic yet.",
                font=("Arial", 15, "bold"),
                text_color=TEXT_BODY,
            ).pack(pady=(24, 4))
            ctk.CTkLabel(
                empty,
                text="Click 'Upload Question Bank PDF' to extract MCQs from an existing question bank PDF.",
                font=("Arial", 13),
                text_color=MUTED,
            ).pack(pady=(0, 22))
            return

        for bank in banks:
            card = ctk.CTkFrame(
                self.content_frame,
                fg_color=WHITE,
                corner_radius=12,
                border_width=1,
                border_color="#E5E1F5",
            )
            card.pack(fill="x", pady=6)

            info = ctk.CTkFrame(card, fg_color="transparent")
            info.pack(side="left", padx=18, pady=12)
            ctk.CTkLabel(info, text=bank["bank_name"], font=("Arial", 16, "bold"), text_color=TEXT_BODY).pack(
                anchor="w"
            )
            q_cnt = bank.get("question_count", 0)
            ctk.CTkLabel(
                info,
                text=f"{q_cnt} question{'s' if q_cnt != 1 else ''}",
                font=("Arial", 12),
                text_color=MUTED,
            ).pack(anchor="w")

            ctk.CTkButton(
                card,
                text="Delete",
                width=72,
                height=32,
                fg_color=DANGER_BG,
                hover_color="#FDD8DC",
                text_color=DANGER,
                command=lambda b=bank: self.confirm_delete_bank(b),
            ).pack(side="right", padx=(6, 16))

            ctk.CTkButton(
                card,
                text="View Questions →",
                height=32,
                fg_color=LIGHT_PURPLE,
                hover_color="#DDD5FA",
                text_color=PURPLE,
                font=("Arial", 12, "bold"),
                command=lambda b=bank: self.open_bank_questions(b),
            ).pack(side="right", padx=4)

    def confirm_delete_bank(self, bank):
        self.active_dialog = open_confirm_dialog(
            self,
            "Delete Question Bank",
            f"Delete '{bank['bank_name']}'? Saved questions will remain preserved in your Question Bank repository.",
            confirm_text="Delete Bank",
            danger=True,
            on_confirm=lambda: self.delete_bank(bank["bank_id"]),
        )

    def delete_bank(self, bank_id):
        self.show_banner("Deleting question bank...", kind="info")
        run_async(
            self,
            lambda: self.api_client.delete_question_bank(bank_id),
            lambda res: self._on_bank_deleted(res),
        )

    def _on_bank_deleted(self, res):
        if not self.winfo_exists():
            return
        if not res.get("ok"):
            self._handle_api_error(res)
            return
        self.open_topic(self.current_topic, toast="Question bank deleted. Saved questions remain preserved.")

    def open_bank_questions(self, bank, toast=None):
        if toast:
            self.show_banner(toast, kind="success")
        self.heading.configure(text=bank["bank_name"])
        self.description.configure(text=f"{self.current_topic['subject_name']} • {self.current_topic['topic_name']}")

        self._clear_header_actions()
        ctk.CTkButton(
            self.header_actions,
            text="← Back to Topic",
            fg_color=LIGHT_PURPLE,
            text_color=PURPLE,
            hover_color="#DDD5FA",
            height=36,
            command=lambda: self.open_topic(self.current_topic),
        ).pack(side="left")

        self._clear_content()
        ctk.CTkLabel(self.content_frame, text="Loading bank questions...", font=("Arial", 14), text_color=MUTED).pack(
            pady=40
        )

        run_async(
            self,
            lambda: self.api_client.get_bank_questions(bank["bank_id"]),
            lambda res: self._on_bank_questions_loaded(bank, res),
        )

    def _on_bank_questions_loaded(self, bank, res):
        if not self.winfo_exists():
            return
        if not res.get("ok"):
            self._clear_content()
            self._handle_api_error(res)
            return

        questions = res["data"].get("questions") or []
        self._clear_content()
        if not questions:
            ctk.CTkLabel(self.content_frame, text="No active questions in this bank.", font=("Arial", 14), text_color=MUTED).pack(
                pady=30
            )
            return

        for idx, q in enumerate(questions, start=1):
            card = ctk.CTkFrame(
                self.content_frame,
                fg_color=WHITE,
                corner_radius=12,
                border_width=1,
                border_color="#E5E1F5",
            )
            card.pack(fill="x", pady=6)

            top_row = ctk.CTkFrame(card, fg_color="transparent")
            top_row.pack(fill="x", padx=16, pady=(12, 4))
            ctk.CTkLabel(
                top_row,
                text=f"Q{idx} • {q.get('difficulty', 'Medium')}",
                font=("Arial", 12, "bold"),
                text_color=PURPLE,
            ).pack(side="left")

            ctk.CTkButton(
                top_row,
                text="Delete",
                width=68,
                height=28,
                fg_color=DANGER_BG,
                hover_color="#FDD8DC",
                text_color=DANGER,
                command=lambda item=q: self._delete_saved_bank_question(bank, item["question_id"]),
            ).pack(side="right", padx=(6, 0))

            ctk.CTkButton(
                top_row,
                text="Edit",
                width=64,
                height=28,
                fg_color=LIGHT_PURPLE,
                hover_color="#DDD5FA",
                text_color=PURPLE,
                command=lambda item=q: self._edit_saved_bank_question(bank, item),
            ).pack(side="right")

            ctk.CTkLabel(
                card,
                text=q["question_text"],
                font=("Arial", 14, "bold"),
                text_color=TEXT_BODY,
                wraplength=760,
                justify="left",
            ).pack(anchor="w", padx=16, pady=(2, 6))

            opts = options_to_dict(q.get("options_json"), q.get("question_type", "MCQ"))
            for letter, opt_txt in opts.items():
                ctk.CTkLabel(card, text=f"{letter}. {opt_txt}", font=("Arial", 12), text_color=MUTED).pack(
                    anchor="w", padx=28, pady=1
                )

            ctk.CTkLabel(
                card,
                text=f"Answer: {q.get('correct_answer', '')}",
                font=("Arial", 12, "bold"),
                text_color=SUCCESS,
            ).pack(anchor="w", padx=16, pady=(6, 12))

    def _edit_saved_bank_question(self, bank, question):
        def _on_save(payload):
            run_async(
                self,
                lambda: self.api_client.update_question(question["question_id"], payload),
                lambda res: self.open_bank_questions(bank, toast="Question updated.")
                if res.get("ok")
                else self._handle_api_error(res),
            )

        self.active_dialog = open_question_edit_dialog(self, question, on_save=_on_save)

    def _delete_saved_bank_question(self, bank, question_id):
        def _do_delete():
            run_async(
                self,
                lambda: self.api_client.delete_question(question_id),
                lambda res: self.open_bank_questions(bank, toast="Question deleted.")
                if res.get("ok")
                else self._handle_api_error(res),
            )

        self.active_dialog = open_confirm_dialog(
            self,
            "Delete Question",
            "Delete this question permanently from the repository?",
            confirm_text="Delete",
            danger=True,
            on_confirm=_do_delete,
        )

    # ------------------------------------------------------------------
    # CASE B: UPLOAD, PREVIEW, EDIT & SAVE QUESTION BANK PDF
    # ------------------------------------------------------------------

    def prompt_upload_qb_pdf(self):
        pdf_path = filedialog.askopenfilename(
            title="Select Question Bank PDF",
            filetypes=[("PDF Documents", "*.pdf")],
        )
        if pdf_path:
            self.upload_qb_pdf_file(pdf_path)

    def upload_qb_pdf_file(self, pdf_path):
        self.show_banner("Extracting questions from Question Bank PDF...", kind="info")
        topic_id = self.current_topic["revision_topic_id"] if self.current_topic else None
        run_async(
            self,
            lambda: self.api_client.upload_qb_pdf(pdf_path, topic_id=topic_id),
            self._on_qb_pdf_extracted,
        )

    def _on_qb_pdf_extracted(self, res):
        if not self.winfo_exists():
            return
        if not res.get("ok"):
            self._handle_api_error(res, "Could not extract questions from PDF.")
            return

        data = res["data"]
        self.preview_questions = data.get("questions") or []
        doc = data.get("document") or {}
        self.preview_document_id = doc.get("document_id")
        self.show_banner(
            f"Extracted {len(self.preview_questions)} question(s). Review and fix any missing answers before saving.",
            kind="success",
        )
        self.render_qb_preview()

    def render_qb_preview(self):
        self.heading.configure(text="Question Bank PDF Preview")
        self.description.configure(
            text=f"Review extracted questions for {self.current_topic['subject_name']} • {self.current_topic['topic_name']}."
        )

        self._clear_header_actions()
        ctk.CTkButton(
            self.header_actions,
            text="← Back to Topic",
            fg_color=LIGHT_PURPLE,
            text_color=PURPLE,
            hover_color="#DDD5FA",
            height=36,
            command=lambda: self.open_topic(self.current_topic),
        ).pack(side="left", padx=(0, 8))
        ctk.CTkButton(
            self.header_actions,
            text="+ Add Question",
            fg_color=LIGHT_PURPLE,
            text_color=PURPLE,
            hover_color="#DDD5FA",
            height=36,
            command=self._add_manual_qb_preview_question,
        ).pack(side="left", padx=(0, 8))
        ctk.CTkButton(
            self.header_actions,
            text="Confirm & Save Bank",
            fg_color=PURPLE,
            hover_color=DARK_PURPLE,
            height=36,
            font=("Arial", 13, "bold"),
            command=self.prompt_save_qb_preview,
        ).pack(side="left")

        self._clear_content()
        if not self.preview_questions:
            ctk.CTkLabel(
                self.content_frame,
                text="No questions in preview. Add one manually or upload another PDF.",
                font=("Arial", 14),
                text_color=MUTED,
            ).pack(pady=35)
            return

        missing_count = sum(
            1
            for q in self.preview_questions
            if not (q.get("correct_answer") or "").strip()
            or (q.get("correct_answer") or "").strip().upper()[:1] not in (q.get("options") or q.get("options_json") or {})
        )
        summary = f"Total Extracted: {len(self.preview_questions)}"
        if missing_count:
            summary += f"  •  {missing_count} need answer review"
        ctk.CTkLabel(
            self.content_frame,
            text=summary,
            font=("Arial", 14, "bold"),
            text_color=WARNING if missing_count else PURPLE,
        ).pack(anchor="w", pady=(4, 10))

        for idx, q in enumerate(self.preview_questions):
            card = ctk.CTkFrame(
                self.content_frame,
                fg_color=WHITE,
                corner_radius=12,
                border_width=1,
                border_color="#E5E1F5",
            )
            card.pack(fill="x", pady=6)

            top_bar = ctk.CTkFrame(card, fg_color="transparent")
            top_bar.pack(fill="x", padx=16, pady=(12, 4))

            opts = options_to_dict(q.get("options") or q.get("options_json"), q.get("question_type", "MCQ"))
            ans = (q.get("correct_answer") or "").strip().upper()[:1]
            needs_review = not ans or ans not in opts

            if needs_review:
                ctk.CTkLabel(
                    top_bar,
                    text="MISSING / INVALID ANSWER — EDIT REQUIRED",
                    font=("Arial", 11, "bold"),
                    text_color=WHITE,
                    fg_color=DANGER,
                    corner_radius=6,
                ).pack(side="left", ipadx=8, ipady=2)

            ctk.CTkButton(
                top_bar,
                text="Remove",
                width=72,
                height=28,
                fg_color=DANGER_BG,
                hover_color="#FDD8DC",
                text_color=DANGER,
                command=lambda i=idx: self._remove_qb_preview_question(i),
            ).pack(side="right", padx=(6, 0))

            ctk.CTkButton(
                top_bar,
                text="Edit Question",
                width=104,
                height=28,
                fg_color=PURPLE,
                hover_color=DARK_PURPLE,
                command=lambda i=idx: self._edit_qb_preview_question(i),
            ).pack(side="right")

            ctk.CTkLabel(
                card,
                text=f"Question {idx + 1}: {q.get('question_text', '')}",
                font=("Arial", 14, "bold"),
                text_color=TEXT_BODY,
                wraplength=760,
                justify="left",
            ).pack(anchor="w", padx=16, pady=(4, 6))

            for letter, val in opts.items():
                ctk.CTkLabel(card, text=f"{letter}. {val}", font=("Arial", 12), text_color=MUTED).pack(
                    anchor="w", padx=28, pady=1
                )

            ctk.CTkLabel(
                card,
                text=f"Answer: {q.get('correct_answer') or 'Not detected'}",
                font=("Arial", 12, "bold"),
                text_color=DANGER if needs_review else SUCCESS,
            ).pack(anchor="w", padx=16, pady=(6, 12))

    def _edit_qb_preview_question(self, idx):
        q = self.preview_questions[idx]

        def _on_save(payload):
            q["question_text"] = payload["question_text"]
            q["question_type"] = payload["question_type"]
            q["options"] = payload["options_json"]
            q["options_json"] = payload["options_json"]
            q["correct_answer"] = payload["correct_answer"]
            q["difficulty"] = payload["difficulty"]
            q["marks"] = payload["marks"]
            q["explanation"] = payload["explanation"]
            q["needs_review"] = False
            self.render_qb_preview()

        self.active_dialog = open_question_edit_dialog(self, q, on_save=_on_save)

    def _remove_qb_preview_question(self, idx):
        if 0 <= idx < len(self.preview_questions):
            del self.preview_questions[idx]
        self.render_qb_preview()

    def _add_manual_qb_preview_question(self):
        self.preview_questions.append({
            "question_number": len(self.preview_questions) + 1,
            "question_text": "",
            "question_type": "MCQ",
            "options": {"A": "", "B": "", "C": "", "D": ""},
            "options_json": {"A": "", "B": "", "C": "", "D": ""},
            "correct_answer": "A",
            "difficulty": "Medium",
            "marks": 1.0,
            "explanation": "",
        })
        self._edit_qb_preview_question(len(self.preview_questions) - 1)

    def prompt_save_qb_preview(self):
        if not self.preview_questions:
            self.show_banner("No questions available to save.", kind="warning")
            return

        for idx, q in enumerate(self.preview_questions, start=1):
            opts = options_to_dict(q.get("options") or q.get("options_json"), q.get("question_type", "MCQ"))
            ans = (q.get("correct_answer") or "").strip().upper()[:1]
            if not (q.get("question_text") or "").strip() or not ans or ans not in opts:
                self.show_banner(
                    f"Question {idx} is missing a valid text or answer. Please edit or remove it before saving.",
                    kind="error",
                )
                return

        default_bank_name = f"{self.current_topic['topic_name']} Bank"
        self.active_dialog = open_text_prompt_dialog(
            self,
            "Save Question Bank",
            "Enter a name for this Question Bank.",
            initial_value=default_bank_name,
            confirm_text="Save Bank & Questions",
            on_submit=self.save_qb_preview_with_name,
        )

    def save_qb_preview_with_name(self, bank_name):
        topic_id = self.current_topic["revision_topic_id"]
        formatted = []
        for q in self.preview_questions:
            opts = options_to_dict(q.get("options") or q.get("options_json"), q.get("question_type", "MCQ"))
            formatted.append({
                "topic_id": topic_id,
                "question_text": q["question_text"].strip(),
                "question_type": q.get("question_type", "MCQ"),
                "options_json": opts,
                "correct_answer": q["correct_answer"].strip().upper()[:1],
                "explanation": q.get("explanation") or "",
                "difficulty": q.get("difficulty", "Medium"),
                "marks": q.get("marks", 1.0),
                "source_type": "QB_EXTRACTED",
            })

        self.show_banner("Creating question bank and saving questions...", kind="info")

        def _create_and_save():
            b_res = self.api_client.create_question_bank(
                topic_id,
                bank_name,
                document_id=self.preview_document_id,
                source_kind="EXTRACTED_QB",
            )
            if not b_res.get("ok"):
                return b_res
            bank_id = b_res["data"]["bank"]["bank_id"]
            return self.api_client.save_bank_questions(
                bank_id,
                formatted,
                document_id=self.preview_document_id,
            )

        run_async(self, _create_and_save, self._on_qb_saved)

    def _on_qb_saved(self, res):
        if not self.winfo_exists():
            return
        if not res.get("ok"):
            self._handle_api_error(res, "Failed to save Question Bank.")
            return

        total = res["data"].get("total_questions", len(self.preview_questions))
        self.preview_questions = []
        self.preview_document_id = None
        self.open_topic(
            self.current_topic,
            toast=f"Saved {total} question(s) to Question Bank and common repository.",
        )
