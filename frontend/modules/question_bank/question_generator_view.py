"""Refactored Case A (Notes PDF -> Question Generation -> Preview -> Save) view."""

import os
from tkinter import filedialog
import customtkinter as ctk

from components.question_dialogs import (
    open_question_edit_dialog,
    options_to_dict,
    resolve_answer_display,
)
from services.async_ui import run_async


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
WARNING = "#B7791F"


class QuestionGeneratorView:
    """3-step Case A workflow backed by Django REST APIs via ApiClient."""

    def __init__(self, parent, api_client, on_questions_saved_callback=None, on_cancel_callback=None, on_auth_expired=None):
        self.parent = parent
        self.api_client = api_client
        self.on_questions_saved_callback = on_questions_saved_callback
        self.on_cancel_callback = on_cancel_callback
        self.on_auth_expired = on_auth_expired

        self.selected_document_id = None
        self.selected_pdf_name = None
        self.extracted_text = ""
        self.page_count = 1
        self.text_length = 0
        self.ocr_candidate_path = None

        self.current_subject = ""
        self.current_topic = ""
        self.current_count = 6
        self.current_difficulty = "Mixed"
        self.current_types = ["MCQ", "True/False"]

        self.generation_id = None
        self.generated_questions = []
        self.selected_question_indices = set()
        self._active_banner = None
        self.active_dialog = None

        self.render_step_1_source_selection()

    def clear(self):
        for widget in self.parent.winfo_children():
            widget.destroy()

    def show_inline_banner(self, container, message, kind="info"):
        if self._active_banner is not None:
            try:
                self._active_banner.destroy()
            except Exception:
                pass
            self._active_banner = None

        color_map = {
            "success": (SUCCESS_BG, SUCCESS, "✓"),
            "error": (DANGER_BG, DANGER, "✕"),
            "warning": ("#FFF8E6", WARNING, "⚠"),
            "info": (LIGHT_PURPLE, PURPLE, "ℹ"),
        }
        bg_col, text_col, icon = color_map.get(kind, (LIGHT_PURPLE, PURPLE, "ℹ"))

        children = container.winfo_children()
        banner = ctk.CTkFrame(container, fg_color=bg_col, corner_radius=10, border_width=1, border_color=BORDER)
        if children:
            banner.pack(fill="x", padx=10, pady=(0, 10), before=children[0])
        else:
            banner.pack(fill="x", padx=10, pady=(0, 10))
        self._active_banner = banner

        inner = ctk.CTkFrame(banner, fg_color="transparent")
        inner.pack(fill="x", padx=16, pady=8)
        ctk.CTkLabel(
            inner,
            text=f"{icon}  {message}",
            font=("Arial", 12, "bold"),
            text_color=text_col,
            wraplength=700,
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

    def render_engine_status_banner(self, container):
        card = ctk.CTkFrame(container, fg_color=LIGHT_PURPLE, corner_radius=12, border_width=1, border_color="#D8D0F8")
        card.pack(fill="x", pady=(0, 12))
        inner = ctk.CTkFrame(card, fg_color="transparent")
        inner.pack(fill="x", padx=16, pady=10)
        ctk.CTkLabel(
            inner,
            text="Offline rule-based question generation",
            font=("Arial", 13, "bold"),
            text_color=DARK_PURPLE,
        ).pack(anchor="w")
        ctk.CTkLabel(
            inner,
            text="Generates MCQ and True/False items grounded in explicit definitions and statements from your study notes.",
            font=("Arial", 12),
            text_color=TEXT,
            wraplength=760,
            justify="left",
        ).pack(anchor="w", pady=(2, 0))

    # ==================================================================
    # STEP 1: NOTES PDF / MANUAL TEXT / EXISTING DOCUMENT
    # ==================================================================

    def render_step_1_source_selection(self, error_message=None):
        self.clear()

        header_frame = ctk.CTkFrame(self.parent, fg_color="transparent")
        header_frame.pack(fill="x", pady=(6, 10))

        if self.on_cancel_callback:
            ctk.CTkButton(
                header_frame,
                text="← Back to My Questions",
                fg_color="transparent",
                text_color=PURPLE,
                hover_color=LIGHT_PURPLE,
                font=("Arial", 13, "bold"),
                command=self.on_cancel_callback,
            ).pack(side="left")

        ctk.CTkLabel(
            self.parent,
            text="Generate Questions from Notes PDF",
            font=("Arial", 25, "bold"),
            text_color=TEXT,
        ).pack(anchor="w", pady=(2, 4))

        ctk.CTkLabel(
            self.parent,
            text="Step 1 of 3: Upload study notes PDF, paste study notes, or reuse an uploaded document.",
            font=("Arial", 13),
            text_color=MUTED,
        ).pack(anchor="w", pady=(0, 12))

        if error_message:
            self.show_inline_banner(self.parent, error_message, kind="error")
            if self.ocr_candidate_path:
                ctk.CTkButton(
                    self.parent,
                    text="Try optional OCR for this scanned PDF",
                    fg_color=LIGHT_PURPLE,
                    text_color=PURPLE,
                    hover_color="#DCD4FF",
                    height=34,
                    command=self.handle_ocr_candidate,
                ).pack(anchor="w", pady=(0, 10))

        self.render_engine_status_banner(self.parent)

        container = ctk.CTkScrollableFrame(self.parent, fg_color="transparent")
        container.pack(fill="both", expand=True)

        # Option A: Upload New PDF or Paste Text
        upload_card = ctk.CTkFrame(container, fg_color=WHITE, corner_radius=15, border_width=1, border_color=BORDER)
        upload_card.pack(fill="x", pady=8)

        ctk.CTkLabel(
            upload_card,
            text="Option A: Upload a New Study Notes PDF",
            font=("Arial", 16, "bold"),
            text_color=TEXT,
        ).pack(anchor="w", padx=20, pady=(16, 4))

        ctk.CTkLabel(
            upload_card,
            text="Select lecture notes, a chapter PDF, or paste study text directly.",
            font=("Arial", 12),
            text_color=MUTED,
        ).pack(anchor="w", padx=20, pady=(0, 12))

        btn_row = ctk.CTkFrame(upload_card, fg_color="transparent")
        btn_row.pack(anchor="w", padx=20, pady=(0, 18))

        ctk.CTkButton(
            btn_row,
            text="Choose PDF File...",
            fg_color=PURPLE,
            hover_color=DARK_PURPLE,
            height=38,
            font=("Arial", 13, "bold"),
            command=self.handle_upload_new_pdf,
        ).pack(side="left", padx=(0, 10))

        ctk.CTkButton(
            btn_row,
            text="Paste Study Text",
            fg_color=LIGHT_PURPLE,
            hover_color="#DCD4FF",
            text_color=PURPLE,
            height=38,
            command=self.render_manual_source,
        ).pack(side="left")

        # Option B: Previously Uploaded Documents
        history_card = ctk.CTkFrame(container, fg_color=WHITE, corner_radius=15, border_width=1, border_color=BORDER)
        history_card.pack(fill="x", pady=10)

        ctk.CTkLabel(
            history_card,
            text="Option B: Select an Already Uploaded Notes PDF",
            font=("Arial", 16, "bold"),
            text_color=TEXT,
        ).pack(anchor="w", padx=20, pady=(16, 4))

        self.docs_holder = ctk.CTkFrame(history_card, fg_color="transparent")
        self.docs_holder.pack(fill="x", padx=20, pady=(6, 16))
        ctk.CTkLabel(self.docs_holder, text="Loading your uploaded documents...", font=("Arial", 12), text_color=MUTED).pack(
            anchor="w", pady=8
        )

        run_async(
            self.parent,
            lambda: self.api_client.get_documents(doc_kind="NOTES"),
            self._on_documents_loaded,
        )

    def _on_documents_loaded(self, res):
        if not self.parent.winfo_exists() or not hasattr(self, "docs_holder") or not self.docs_holder.winfo_exists():
            return
        for w in self.docs_holder.winfo_children():
            w.destroy()

        if not res.get("ok"):
            if res.get("auth_error") and self.on_auth_expired:
                self.on_auth_expired()
                return
            ctk.CTkLabel(
                self.docs_holder,
                text=res.get("error") or "Could not load document library.",
                font=("Arial", 12),
                text_color=DANGER,
            ).pack(anchor="w", pady=8)
            return

        docs = res["data"].get("documents") or []
        if not docs:
            ctk.CTkLabel(
                self.docs_holder,
                text="No previously uploaded Notes PDFs found. Upload a PDF using Option A above.",
                font=("Arial", 12),
                text_color=MUTED,
            ).pack(anchor="w", pady=8)
            return

        for doc in docs:
            row = ctk.CTkFrame(self.docs_holder, fg_color=BG, corner_radius=10, border_width=1, border_color=BORDER)
            row.pack(fill="x", pady=4)

            info = ctk.CTkFrame(row, fg_color="transparent")
            info.pack(side="left", padx=14, pady=10)
            ctk.CTkLabel(info, text=doc["filename"], font=("Arial", 13, "bold"), text_color=TEXT).pack(anchor="w")
            uploaded = str(doc.get("uploaded_at") or "")[:16].replace("T", " ")
            ctk.CTkLabel(
                info,
                text=f"Uploaded: {uploaded} • {doc.get('page_count', 1)} page(s) • ~{doc.get('text_length', 0):,} chars",
                font=("Arial", 11),
                text_color=MUTED,
            ).pack(anchor="w")

            ctk.CTkButton(
                row,
                text="Use This Document →",
                width=165,
                height=34,
                fg_color=LIGHT_PURPLE,
                hover_color="#DCD4FF",
                text_color=PURPLE,
                font=("Arial", 12, "bold"),
                command=lambda d=doc: self.handle_select_existing_pdf(d),
            ).pack(side="right", padx=14, pady=10)

    def handle_upload_new_pdf(self):
        pdf_path = filedialog.askopenfilename(
            title="Select Study Notes PDF",
            filetypes=[("PDF Documents", "*.pdf")],
        )
        if pdf_path:
            self.upload_notes_pdf_file(pdf_path, use_ocr=False)

    def upload_notes_pdf_file(self, pdf_path, use_ocr=False):
        self.show_inline_banner(self.parent, "Uploading Notes PDF and extracting readable text...", kind="info")
        run_async(
            self.parent,
            lambda: self.api_client.upload_notes_pdf(pdf_path, use_ocr=use_ocr),
            lambda res: self._on_notes_pdf_uploaded(pdf_path, res),
        )

    def _on_notes_pdf_uploaded(self, pdf_path, res):
        if not self.parent.winfo_exists():
            return
        if not res.get("ok"):
            if res.get("auth_error") and self.on_auth_expired:
                self.on_auth_expired()
                return
            raw = res.get("raw") or {}
            self.ocr_candidate_path = pdf_path if raw.get("is_scanned") else None
            self.render_step_1_source_selection(error_message=res.get("error") or "Failed to extract text from PDF.")
            return

        self.ocr_candidate_path = None
        doc = res["data"].get("document") or {}
        self.selected_document_id = doc.get("document_id")
        self.selected_pdf_name = doc.get("filename") or os.path.basename(pdf_path)
        self.extracted_text = doc.get("extracted_text") or ""
        self.page_count = doc.get("page_count") or 1
        self.text_length = doc.get("text_length") or len(self.extracted_text)
        self.render_step_2_configuration()

    def handle_ocr_candidate(self):
        if self.ocr_candidate_path:
            self.upload_notes_pdf_file(self.ocr_candidate_path, use_ocr=True)

    def handle_select_existing_pdf(self, doc):
        self.show_inline_banner(self.parent, "Loading document...", kind="info")
        run_async(
            self.parent,
            lambda: self.api_client.get_document(doc["document_id"]),
            self._on_existing_doc_loaded,
        )

    def _on_existing_doc_loaded(self, res):
        if not self.parent.winfo_exists():
            return
        if not res.get("ok"):
            if res.get("auth_error") and self.on_auth_expired:
                self.on_auth_expired()
                return
            self.render_step_1_source_selection(error_message=res.get("error") or "Could not load document.")
            return

        doc = res["data"].get("document") or {}
        self.selected_document_id = doc.get("document_id")
        self.selected_pdf_name = doc.get("filename")
        self.extracted_text = doc.get("extracted_text") or ""
        self.page_count = doc.get("page_count") or 1
        self.text_length = doc.get("text_length") or len(self.extracted_text)
        self.render_step_2_configuration()

    def render_manual_source(self):
        self.clear()
        ctk.CTkButton(
            self.parent,
            text="← Back",
            fg_color="transparent",
            text_color=PURPLE,
            hover_color=LIGHT_PURPLE,
            command=self.render_step_1_source_selection,
        ).pack(anchor="w", pady=(6, 10))
        ctk.CTkLabel(self.parent, text="Generate from Study Notes Text", font=("Arial", 24, "bold"), text_color=TEXT).pack(
            anchor="w", pady=(2, 6)
        )
        ctk.CTkLabel(
            self.parent,
            text="Paste study notes containing definitions or factual statements (minimum 40 characters).",
            font=("Arial", 13),
            text_color=MUTED,
        ).pack(anchor="w", pady=(0, 10))

        self.manual_topic_entry = ctk.CTkEntry(self.parent, placeholder_text="Topic (required)", height=38, border_color=BORDER)
        self.manual_topic_entry.pack(fill="x", pady=6)
        self.manual_text_box = ctk.CTkTextbox(self.parent, height=250, border_width=1, border_color=BORDER)
        self.manual_text_box.pack(fill="both", expand=True, pady=8)
        self.manual_feedback = ctk.CTkLabel(self.parent, text="", text_color=DANGER, font=("Arial", 12))
        self.manual_feedback.pack(anchor="w")
        ctk.CTkButton(
            self.parent,
            text="Continue to Question Settings →",
            fg_color=PURPLE,
            hover_color=DARK_PURPLE,
            command=self.use_manual_source,
        ).pack(anchor="e", pady=10)

    def use_manual_source(self):
        topic = self.manual_topic_entry.get().strip()
        source_text = self.manual_text_box.get("1.0", "end").strip()
        if not topic:
            self.manual_feedback.configure(text="Enter a topic to continue.")
            return
        if len(source_text) < 40:
            self.manual_feedback.configure(text="Paste at least 40 readable characters of study text.")
            return
        self.selected_document_id = None
        self.selected_pdf_name = f"Topic: {topic}"
        self.extracted_text = source_text
        self.page_count = 1
        self.text_length = len(source_text)
        self.current_topic = topic
        self.render_step_2_configuration()

    # ==================================================================
    # STEP 2: CONFIGURE GENERATION OPTIONS
    # ==================================================================

    def render_step_2_configuration(self, error_msg=None):
        self.clear()

        top_bar = ctk.CTkFrame(self.parent, fg_color="transparent")
        top_bar.pack(fill="x", pady=(6, 10))
        ctk.CTkButton(
            top_bar,
            text="← Change Document",
            fg_color="transparent",
            text_color=PURPLE,
            hover_color=LIGHT_PURPLE,
            font=("Arial", 13, "bold"),
            command=self.render_step_1_source_selection,
        ).pack(side="left")

        ctk.CTkLabel(
            self.parent,
            text="Configure Question Generation",
            font=("Arial", 25, "bold"),
            text_color=TEXT,
        ).pack(anchor="w", pady=(2, 4))

        ctk.CTkLabel(
            self.parent,
            text=f"Selected: {self.selected_pdf_name} ({self.page_count} page(s), {self.text_length:,} readable chars)",
            font=("Arial", 13),
            text_color=PURPLE,
        ).pack(anchor="w", pady=(0, 10))

        if error_msg:
            self.show_inline_banner(self.parent, error_msg, kind="warning")

        form = ctk.CTkScrollableFrame(self.parent, fg_color=WHITE, corner_radius=15, border_width=1, border_color=BORDER)
        form.pack(fill="both", expand=True, pady=4)

        meta_frame = ctk.CTkFrame(form, fg_color="transparent")
        meta_frame.pack(fill="x", padx=24, pady=(18, 8))

        subj_box = ctk.CTkFrame(meta_frame, fg_color="transparent")
        subj_box.pack(side="left", fill="x", expand=True, padx=(0, 14))
        ctk.CTkLabel(subj_box, text="Subject *", font=("Arial", 13, "bold"), text_color=TEXT).pack(anchor="w")
        self.subject_entry = ctk.CTkEntry(subj_box, placeholder_text="e.g. Computer Science", height=38, border_color=BORDER)
        self.subject_entry.pack(fill="x", pady=6)
        default_subj = self.current_subject or (
            os.path.splitext(self.selected_pdf_name)[0].replace("_", " ").title()
            if self.selected_pdf_name and not self.selected_pdf_name.startswith("Topic:")
            else "General"
        )
        self.subject_entry.insert(0, default_subj)

        topic_box = ctk.CTkFrame(meta_frame, fg_color="transparent")
        topic_box.pack(side="right", fill="x", expand=True)
        ctk.CTkLabel(topic_box, text="Topic *", font=("Arial", 13, "bold"), text_color=TEXT).pack(anchor="w")
        self.topic_entry = ctk.CTkEntry(topic_box, placeholder_text="e.g. Data Structures", height=38, border_color=BORDER)
        self.topic_entry.pack(fill="x", pady=6)
        self.topic_entry.insert(0, self.current_topic or "General Concepts")

        ctk.CTkLabel(form, text="Number of Questions to Generate", font=("Arial", 13, "bold"), text_color=TEXT).pack(
            anchor="w", padx=24, pady=(12, 4)
        )
        count_frame = ctk.CTkFrame(form, fg_color="transparent")
        count_frame.pack(fill="x", padx=24, pady=4)

        self.count_var = ctk.IntVar(value=self.current_count or 6)
        self.count_slider = ctk.CTkSlider(
            count_frame,
            from_=1,
            to=15,
            number_of_steps=14,
            variable=self.count_var,
            width=300,
            progress_color=PURPLE,
            button_color=DARK_PURPLE,
        )
        self.count_slider.pack(side="left", padx=(0, 14))

        self.count_label = ctk.CTkLabel(
            count_frame,
            text=f"{self.count_var.get()} questions",
            font=("Arial", 14, "bold"),
            text_color=PURPLE,
        )
        self.count_label.pack(side="left")
        self.count_slider.configure(command=lambda val: self.count_label.configure(text=f"{int(val)} questions"))

        ctk.CTkLabel(form, text="Question Type *", font=("Arial", 13, "bold"), text_color=TEXT).pack(
            anchor="w", padx=24, pady=(16, 4)
        )
        type_row = ctk.CTkFrame(form, fg_color="transparent")
        type_row.pack(fill="x", padx=24, pady=4)
        self.type_mcq = ctk.BooleanVar(value="MCQ" in self.current_types)
        self.type_tf = ctk.BooleanVar(value="True/False" in self.current_types)
        ctk.CTkCheckBox(type_row, text="MCQ", variable=self.type_mcq, fg_color=PURPLE).pack(side="left", padx=(0, 22))
        ctk.CTkCheckBox(type_row, text="True / False", variable=self.type_tf, fg_color=PURPLE).pack(side="left")

        ctk.CTkLabel(form, text="Difficulty Level *", font=("Arial", 13, "bold"), text_color=TEXT).pack(
            anchor="w", padx=24, pady=(16, 4)
        )
        diff_options = ["Mixed", "Easy", "Medium", "Hard"]
        current_diff = self.current_difficulty if self.current_difficulty in diff_options else "Mixed"
        self.diff_var = ctk.StringVar(value=current_diff)
        ctk.CTkSegmentedButton(
            form,
            values=diff_options,
            variable=self.diff_var,
            selected_color=PURPLE,
            selected_hover_color=DARK_PURPLE,
            width=420,
            height=36,
        ).pack(anchor="w", padx=24, pady=4)

        self.step2_feedback_label = ctk.CTkLabel(form, text="", font=("Arial", 12, "bold"), text_color=DANGER)
        self.step2_feedback_label.pack(anchor="w", padx=24, pady=(12, 0))

        action_bar = ctk.CTkFrame(form, fg_color="transparent")
        action_bar.pack(fill="x", padx=24, pady=(12, 24))
        self.generate_btn = ctk.CTkButton(
            action_bar,
            text="Generate Questions Now",
            fg_color=PURPLE,
            hover_color=DARK_PURPLE,
            height=42,
            font=("Arial", 14, "bold"),
            command=self.handle_run_generation,
        )
        self.generate_btn.pack(side="left")

    def handle_run_generation(self):
        subject = self.subject_entry.get().strip()
        topic = self.topic_entry.get().strip()
        if not subject or not topic:
            self.step2_feedback_label.configure(text="Please specify both Subject and Topic.", text_color=DANGER)
            return

        selected_types = []
        if self.type_mcq.get():
            selected_types.append("MCQ")
        if self.type_tf.get():
            selected_types.append("True/False")
        if not selected_types:
            self.step2_feedback_label.configure(text="Select MCQ, True / False, or both.", text_color=DANGER)
            return

        count = self.count_var.get()
        difficulty = self.diff_var.get()

        self.current_subject = subject
        self.current_topic = topic
        self.current_count = count
        self.current_difficulty = difficulty
        self.current_types = selected_types

        self.generate_btn.configure(text="Generating questions...", state="disabled")
        self.step2_feedback_label.configure(text="Generating questions from study notes...", text_color=PURPLE)

        run_async(
            self.parent,
            lambda: self.api_client.generate_questions(
                document_id=self.selected_document_id,
                source_text="" if self.selected_document_id else self.extracted_text,
                source_name=self.selected_pdf_name or topic,
                subject=subject,
                topic=topic,
                count=count,
                question_types=selected_types,
                difficulty=difficulty,
            ),
            self._on_generation_finished,
        )

    def _on_generation_finished(self, res):
        if not self.parent.winfo_exists():
            return
        if hasattr(self, "generate_btn") and self.generate_btn.winfo_exists():
            self.generate_btn.configure(text="Generate Questions Now", state="normal")

        if not res.get("ok"):
            if res.get("auth_error") and self.on_auth_expired:
                self.on_auth_expired()
                return
            if hasattr(self, "step2_feedback_label") and self.step2_feedback_label.winfo_exists():
                self.step2_feedback_label.configure(
                    text=res.get("error") or "Could not generate questions.",
                    text_color=DANGER,
                )
            return

        data = res["data"]
        self.generation_id = data.get("generation_id")
        self.generated_questions = data.get("questions") or []
        self.selected_question_indices = set(range(len(self.generated_questions)))
        self.render_step_3_preview()

    # ==================================================================
    # STEP 3: PREVIEW, EDIT, DELETE & SAVE TO COMMON REPOSITORY
    # ==================================================================

    def render_step_3_preview(self):
        self.clear()

        top_bar = ctk.CTkFrame(self.parent, fg_color="transparent")
        top_bar.pack(fill="x", pady=(6, 8))

        ctk.CTkButton(
            top_bar,
            text="← Reconfigure Options",
            fg_color="transparent",
            text_color=PURPLE,
            hover_color=LIGHT_PURPLE,
            font=("Arial", 13, "bold"),
            command=self.render_step_2_configuration,
        ).pack(side="left")

        right_actions = ctk.CTkFrame(top_bar, fg_color="transparent")
        right_actions.pack(side="right")

        ctk.CTkButton(
            right_actions,
            text="Regenerate",
            fg_color=LIGHT_PURPLE,
            hover_color="#DCD4FF",
            text_color=PURPLE,
            font=("Arial", 12, "bold"),
            height=36,
            command=self.handle_regenerate,
        ).pack(side="left", padx=6)

        self.save_btn = ctk.CTkButton(
            right_actions,
            text=f"Save Selected ({len(self.selected_question_indices)}) to My Questions",
            fg_color=PURPLE,
            hover_color=DARK_PURPLE,
            font=("Arial", 12, "bold"),
            height=36,
            command=self.handle_save_selected,
        )
        self.save_btn.pack(side="left", padx=(0, 6))

        ctk.CTkButton(
            right_actions,
            text="Save All",
            fg_color=DARK_PURPLE,
            hover_color=PURPLE,
            font=("Arial", 12, "bold"),
            height=36,
            command=self.handle_save_all,
        ).pack(side="left")

        ctk.CTkLabel(
            self.parent,
            text="Preview Generated Questions",
            font=("Arial", 25, "bold"),
            text_color=TEXT,
        ).pack(anchor="w", pady=(2, 2))

        ctk.CTkLabel(
            self.parent,
            text="Review, edit, or remove questions, then save them to the common Question repository.",
            font=("Arial", 13),
            text_color=MUTED,
        ).pack(anchor="w", pady=(0, 10))

        select_bar = ctk.CTkFrame(self.parent, fg_color="transparent")
        select_bar.pack(fill="x", pady=(0, 8))

        ctk.CTkButton(
            select_bar,
            text="Select All",
            width=96,
            height=28,
            fg_color="#EDEAFB",
            text_color=PURPLE,
            hover_color="#DFD8F9",
            command=self.handle_select_all,
        ).pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            select_bar,
            text="Deselect All",
            width=102,
            height=28,
            fg_color="#EDEAFB",
            text_color=PURPLE,
            hover_color="#DFD8F9",
            command=self.handle_deselect_all,
        ).pack(side="left")

        self.preview_status_label = ctk.CTkLabel(select_bar, text="", font=("Arial", 12, "bold"), text_color=DANGER)
        self.preview_status_label.pack(side="left", padx=14)

        self.preview_scroll = ctk.CTkScrollableFrame(self.parent, fg_color="transparent")
        self.preview_scroll.pack(fill="both", expand=True, pady=4)

        self.render_preview_question_cards()

    def render_preview_question_cards(self):
        for w in self.preview_scroll.winfo_children():
            w.destroy()
        if hasattr(self, "save_btn") and self.save_btn.winfo_exists():
            self.save_btn.configure(text=f"Save Selected ({len(self.selected_question_indices)}) to My Questions")

        if not self.generated_questions:
            ctk.CTkLabel(self.preview_scroll, text="No questions to preview.", font=("Arial", 14), text_color=MUTED).pack(
                pady=40
            )
            return

        for idx, q in enumerate(self.generated_questions):
            card = ctk.CTkFrame(self.preview_scroll, fg_color=WHITE, corner_radius=12, border_width=1, border_color=BORDER)
            card.pack(fill="x", padx=4, pady=6)

            top = ctk.CTkFrame(card, fg_color="transparent")
            top.pack(fill="x", padx=14, pady=(12, 4))

            selected = ctk.BooleanVar(value=idx in self.selected_question_indices)
            ctk.CTkCheckBox(
                top,
                text=f"Save  •  {q.get('question_type', 'MCQ')}  •  {q.get('difficulty', 'Medium')}",
                variable=selected,
                fg_color=PURPLE,
                command=lambda i=idx: self.toggle_question_selection(i),
            ).pack(side="left")

            ctk.CTkButton(
                top,
                text="Delete",
                width=68,
                height=28,
                fg_color=DANGER_BG,
                text_color=DANGER,
                hover_color="#FDD8DC",
                command=lambda i=idx: self.delete_preview_question(i),
            ).pack(side="right", padx=(6, 0))

            ctk.CTkButton(
                top,
                text="Edit",
                width=66,
                height=28,
                fg_color=LIGHT_PURPLE,
                text_color=PURPLE,
                hover_color="#DCD4FF",
                command=lambda i=idx: self.open_edit_dialog(i),
            ).pack(side="right")

            content = ctk.CTkFrame(card, fg_color="transparent")
            content.pack(fill="x", padx=16, pady=(4, 12))
            ctk.CTkLabel(
                content,
                text=q.get("question_text", ""),
                font=("Arial", 14, "bold"),
                text_color=TEXT,
                wraplength=760,
                justify="left",
            ).pack(anchor="w")

            opts = options_to_dict(q.get("options") or q.get("options_json"), q.get("question_type", "MCQ"))
            for letter, text in opts.items():
                ctk.CTkLabel(content, text=f"{letter}. {text}", font=("Arial", 12), text_color=MUTED).pack(
                    anchor="w", padx=12, pady=1
                )

            ctk.CTkLabel(
                content,
                text=f"Answer: {resolve_answer_display(q)}",
                font=("Arial", 12, "bold"),
                text_color=SUCCESS,
                wraplength=760,
                justify="left",
            ).pack(anchor="w", pady=(6, 0))

            evidence = q.get("explanation", "")
            if evidence:
                ctk.CTkLabel(
                    content,
                    text=evidence,
                    font=("Arial", 11),
                    text_color=MUTED,
                    wraplength=760,
                    justify="left",
                ).pack(anchor="w", pady=(4, 0))

    def toggle_question_selection(self, idx):
        if idx in self.selected_question_indices:
            self.selected_question_indices.remove(idx)
        else:
            self.selected_question_indices.add(idx)
        self.render_preview_question_cards()

    def handle_select_all(self):
        self.selected_question_indices = set(range(len(self.generated_questions)))
        self.render_preview_question_cards()

    def handle_deselect_all(self):
        self.selected_question_indices.clear()
        self.render_preview_question_cards()

    def delete_preview_question(self, idx):
        if 0 <= idx < len(self.generated_questions):
            del self.generated_questions[idx]
            self.selected_question_indices = {
                (old - 1 if old > idx else old)
                for old in self.selected_question_indices
                if old != idx
            }
            self.render_preview_question_cards()
            if self.generation_id:
                run_async(
                    self.parent,
                    lambda: self.api_client.update_generation_preview(self.generation_id, self.generated_questions),
                    lambda _r: None,
                )

    def open_edit_dialog(self, idx):
        q = self.generated_questions[idx]

        def _on_save(payload):
            q["question_text"] = payload["question_text"]
            q["question_type"] = payload["question_type"]
            q["options_json"] = payload["options_json"]
            q["options"] = [
                {
                    "letter": letter,
                    "text": text,
                    "is_correct": (
                        (text == payload["correct_answer"])
                        if payload["question_type"] == "TRUE_FALSE"
                        else (letter == payload["correct_answer"])
                    ),
                }
                for letter, text in payload["options_json"].items()
            ]
            q["answer"] = payload["correct_answer"]
            q["correct_answer"] = payload["correct_answer"]
            q["difficulty"] = payload["difficulty"]
            q["marks"] = payload["marks"]
            q["explanation"] = payload["explanation"]

            self.render_preview_question_cards()
            if self.generation_id:
                run_async(
                    self.parent,
                    lambda: self.api_client.update_generation_preview(self.generation_id, self.generated_questions),
                    lambda _r: None,
                )

        self.active_dialog = open_question_edit_dialog(self.parent, q, on_save=_on_save)

    def handle_regenerate(self):
        self.preview_status_label.configure(text="Regenerating questions...", text_color=PURPLE)
        run_async(
            self.parent,
            lambda: self.api_client.generate_questions(
                document_id=self.selected_document_id,
                source_text="" if self.selected_document_id else self.extracted_text,
                source_name=self.selected_pdf_name or self.current_topic,
                subject=self.current_subject,
                topic=self.current_topic,
                count=self.current_count,
                question_types=self.current_types,
                difficulty=self.current_difficulty,
            ),
            self._on_regenerated,
        )

    def _on_regenerated(self, res):
        if not self.parent.winfo_exists():
            return
        if not res.get("ok"):
            if res.get("auth_error") and self.on_auth_expired:
                self.on_auth_expired()
                return
            self.preview_status_label.configure(text=res.get("error") or "Regeneration failed.", text_color=DANGER)
            return

        data = res["data"]
        self.generation_id = data.get("generation_id")
        self.generated_questions = data.get("questions") or []
        self.selected_question_indices = set(range(len(self.generated_questions)))
        self.render_preview_question_cards()
        self.preview_status_label.configure(
            text=f"Regenerated {len(self.generated_questions)} question(s).",
            text_color=SUCCESS,
        )

    def handle_save_all(self):
        self.selected_question_indices = set(range(len(self.generated_questions)))
        self.handle_save_selected()

    def handle_save_selected(self):
        if not self.selected_question_indices:
            self.preview_status_label.configure(text="Select at least one question to save.", text_color=DANGER)
            return

        to_save = []
        for idx in sorted(self.selected_question_indices):
            q = dict(self.generated_questions[idx])
            q["subject"] = q.get("subject") or self.current_subject or "General"
            q["topic"] = q.get("topic") or self.current_topic or "General"
            if q.get("difficulty") in ("Mixed", "Mixed Levels"):
                q["difficulty"] = "Medium"
            to_save.append(q)

        self.save_btn.configure(state="disabled", text="Saving...")
        self.preview_status_label.configure(text="Saving questions to common repository...", text_color=PURPLE)

        run_async(
            self.parent,
            lambda: self.api_client.save_generated_questions(
                to_save,
                generation_id=self.generation_id,
                document_id=self.selected_document_id,
            ),
            self._on_save_finished,
        )

    def _on_save_finished(self, res):
        if not self.parent.winfo_exists():
            return
        if not res.get("ok"):
            if hasattr(self, "save_btn") and self.save_btn.winfo_exists():
                self.save_btn.configure(
                    state="normal",
                    text=f"Save Selected ({len(self.selected_question_indices)}) to My Questions",
                )
            if res.get("auth_error") and self.on_auth_expired:
                self.on_auth_expired()
                return
            self.preview_status_label.configure(text=res.get("error") or "Failed to save questions.", text_color=DANGER)
            return

        saved_count = res["data"].get("saved_count", len(self.selected_question_indices))
        if self.on_questions_saved_callback:
            self.on_questions_saved_callback(saved_count)
        elif self.on_cancel_callback:
            self.on_cancel_callback()
