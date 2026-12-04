"""
PDF-Based Question Generator Module for RecallBox.

Allows authenticated users to:
1. Select an existing uploaded PDF or upload a new PDF.
2. Extract text and validate against scanned/empty/corrupted files.
3. Configure generation options (Count, MCQ and/or True/False, Difficulty, Subject, Topic).
4. Preview generated questions with full editing, deletion, and selection capabilities.
5. Save selected questions directly to My Questions with zero blocking dialogue popups.

Generates MCQ and True/False questions from the selected source document.
"""

import os
import threading
import logging
import customtkinter as ctk
from tkinter import filedialog
from services.pdf_extractor import extract_text_from_pdf
from services.document_storage import store_uploaded_pdf
from services.question_generation_service import (
    generate_questions_from_text
)
from revision_api.database import (
    save_uploaded_pdf,
    get_uploaded_pdfs,
    get_uploaded_pdf_by_id,
    add_question,
    create_generation_session,
    update_generation_session_count,
    update_generation_session_preview
)

logger = logging.getLogger(__name__)

# Theme Palette (Exact Colors Preserved)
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


class QuestionGeneratorView:
    def __init__(self, parent, user_id, on_questions_saved_callback=None, on_cancel_callback=None):
        self.parent = parent
        self.user_id = user_id
        self.on_questions_saved_callback = on_questions_saved_callback
        self.on_cancel_callback = on_cancel_callback

        self.selected_pdf_id = None
        self.selected_pdf_path = None
        self.selected_pdf_name = None
        self.source_size = 0
        self.generation_id = None
        self.extracted_text = ""
        self.page_count = 1

        self.current_subject = ""
        self.current_topic = ""
        self.current_count = 6
        self.current_difficulty = "Mixed Levels"
        self.current_types = ["MCQ", "True/False"]

        self.generated_questions = []
        self.selected_question_indices = set()
        self.toast_banner = None

        self.render_step_1_source_selection()

    def clear(self):
        for widget in self.parent.winfo_children():
            widget.destroy()

    # ==========================================
    # IN-WINDOW STATUS NOTIFICATION (ZERO POPUPS)
    # ==========================================
    def show_inline_banner(self, container, message, kind="info"):
        """Display a non-blocking in-window notification banner."""
        if hasattr(self, "_active_banner") and self._active_banner:
            try:
                self._active_banner.destroy()
            except Exception:
                pass

        color_map = {
            "success": (BADGE_EASY_BG, SUCCESS, "✓"),
            "error": (BADGE_HARD_BG, DANGER, "✕"),
            "warning": ("#FFF8E6", "#B7791F", "⚠"),
            "info": (LIGHT_PURPLE, PURPLE, "ℹ")
        }
        bg_col, text_col, icon = color_map.get(kind, (LIGHT_PURPLE, PURPLE, "ℹ"))

        banner = ctk.CTkFrame(container, fg_color=bg_col, corner_radius=10, border_width=1, border_color=BORDER)
        banner.pack(fill="x", padx=10, pady=(0, 12), before=container.winfo_children()[0] if container.winfo_children() else None)
        self._active_banner = banner

        inner = ctk.CTkFrame(banner, fg_color="transparent")
        inner.pack(fill="x", padx=16, pady=10)

        ctk.CTkLabel(
            inner,
            text=f"{icon}  {message}",
            font=("Arial", 13, "bold"),
            text_color=text_col,
            wraplength=700,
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

    # ==========================================
    # LOCAL ENGINE STATUS BANNER
    # ==========================================
    def render_engine_status_banner(self, container):
        """Display informative banner highlighting the 100% offline local question extractor."""
        card = ctk.CTkFrame(
            container,
            fg_color=LIGHT_PURPLE,
            corner_radius=14,
            border_width=1,
            border_color="#D8D0F8"
        )
        card.pack(fill="x", pady=(0, 15))

        inner = ctk.CTkFrame(card, fg_color="transparent")
        inner.pack(fill="x", padx=18, pady=12)

        left = ctk.CTkFrame(inner, fg_color="transparent")
        left.pack(side="left", fill="both", expand=True)

        ctk.CTkLabel(
            left,
            text="Offline rule-based question generation",
            font=("Arial", 13, "bold"),
            text_color=DARK_PURPLE
        ).pack(anchor="w")

        ctk.CTkLabel(
            left,
            text="Questions are created locally from explicit statements in the source text. Generation uses no API key or internet connection.",
            font=("Arial", 12),
            text_color=TEXT,
            wraplength=720,
            justify="left"
        ).pack(anchor="w", pady=(2, 0))

    # ==========================================
    # STEP 1: SOURCE SELECTION & UPLOAD
    # ==========================================
    def render_step_1_source_selection(self, error_message=None):
        self.clear()

        # Header
        header_frame = ctk.CTkFrame(self.parent, fg_color="transparent")
        header_frame.pack(fill="x", pady=(10, 15))

        if self.on_cancel_callback:
            ctk.CTkButton(
                header_frame,
                text="← Back to My Questions",
                fg_color="transparent",
                text_color=PURPLE,
                hover_color=LIGHT_PURPLE,
                font=("Arial", 13, "bold"),
                command=self.on_cancel_callback
            ).pack(side="left")

        ctk.CTkLabel(
            self.parent,
            text="Generate Questions from PDF",
            font=("Arial", 26, "bold"),
            text_color=TEXT
        ).pack(anchor="w", pady=(5, 5))

        ctk.CTkLabel(
            self.parent,
            text="Step 1 of 3: Select or upload study material to extract questions from.",
            font=("Arial", 14),
            text_color=MUTED
        ).pack(anchor="w", pady=(0, 15))

        # Inline Error Banner if any
        if error_message:
            self.show_inline_banner(self.parent, error_message, kind="error")
            if getattr(self, "ocr_candidate_path", None):
                ctk.CTkButton(self.parent, text="Try optional OCR for this scanned PDF", fg_color=LIGHT_PURPLE,
                              text_color=PURPLE, hover_color="#DCD4FF", height=36,
                              command=self.handle_ocr_candidate).pack(anchor="w", pady=(0, 10))

        # Engine Status Banner
        self.render_engine_status_banner(self.parent)

        # Main Selection Container
        container = ctk.CTkScrollableFrame(self.parent, fg_color="transparent")
        container.pack(fill="both", expand=True)

        # Upload New PDF Card
        upload_card = ctk.CTkFrame(
            container,
            fg_color=WHITE,
            corner_radius=16,
            border_width=1,
            border_color=BORDER
        )
        upload_card.pack(fill="x", pady=10)

        ctk.CTkLabel(
            upload_card,
            text="📄 Option A: Upload a New Study PDF",
            font=("Arial", 17, "bold"),
            text_color=TEXT
        ).pack(anchor="w", padx=20, pady=(18, 5))

        ctk.CTkLabel(
            upload_card,
            text="Select any PDF document (lecture notes, textbook chapter, or report) from your computer.",
            font=("Arial", 13),
            text_color=MUTED
        ).pack(anchor="w", padx=20, pady=(0, 15))

        ctk.CTkButton(upload_card, text="Enter a topic or study text", fg_color=LIGHT_PURPLE,
                      hover_color="#DCD4FF", text_color=PURPLE, height=38,
                      command=self.render_manual_source).pack(anchor="w", padx=20, pady=(0, 12))

        ctk.CTkButton(
            upload_card,
            text="Choose PDF File...",
            fg_color=PURPLE,
            hover_color=DARK_PURPLE,
            height=40,
            font=("Arial", 14, "bold"),
            command=self.handle_upload_new_pdf
        ).pack(anchor="w", padx=20, pady=(0, 20))

        # Previously Uploaded Documents Card
        history_card = ctk.CTkFrame(
            container,
            fg_color=WHITE,
            corner_radius=16,
            border_width=1,
            border_color=BORDER
        )
        history_card.pack(fill="x", pady=15)

        ctk.CTkLabel(
            history_card,
            text="📚 Option B: Select an Already Uploaded Document",
            font=("Arial", 17, "bold"),
            text_color=TEXT
        ).pack(anchor="w", padx=20, pady=(18, 5))

        ctk.CTkLabel(
            history_card,
            text="Pick from your document library to extract and generate new questions.",
            font=("Arial", 13),
            text_color=MUTED
        ).pack(anchor="w", padx=20, pady=(0, 15))

        uploaded_docs = get_uploaded_pdfs(self.user_id)

        if not uploaded_docs:
            empty_box = ctk.CTkFrame(history_card, fg_color="#FAF9FF", corner_radius=10)
            empty_box.pack(fill="x", padx=20, pady=(0, 20))
            ctk.CTkLabel(
                empty_box,
                text="No previously uploaded documents found. Upload a PDF using Option A above.",
                font=("Arial", 13),
                text_color=MUTED
            ).pack(padx=20, pady=25)
        else:
            for doc in uploaded_docs:
                row = ctk.CTkFrame(
                    history_card,
                    fg_color="#FAF9FF",
                    corner_radius=10,
                    border_width=1,
                    border_color=BORDER
                )
                row.pack(fill="x", padx=20, pady=6)

                left_info = ctk.CTkFrame(row, fg_color="transparent")
                left_info.pack(side="left", padx=15, pady=12)

                ctk.CTkLabel(
                    left_info,
                    text=f"📄 {doc['filename']}",
                    font=("Arial", 14, "bold"),
                    text_color=TEXT
                ).pack(anchor="w")

                upload_date = doc["uploaded_at"][:16] if doc["uploaded_at"] else "Unknown date"
                ctk.CTkLabel(
                    left_info,
                    text=f"Uploaded: {upload_date} • Text: ~{doc['text_length']} chars",
                    font=("Arial", 11),
                    text_color=MUTED
                ).pack(anchor="w")

                ctk.CTkButton(
                    row,
                    text="Use This Document →",
                    width=170,
                    height=36,
                    fg_color=LIGHT_PURPLE,
                    hover_color="#DCD4FF",
                    text_color=PURPLE,
                    font=("Arial", 12, "bold"),
                    command=lambda d=doc: self.handle_select_existing_pdf(d)
                ).pack(side="right", padx=15, pady=12)

            ctk.CTkLabel(history_card, text="", height=10).pack()

    def handle_upload_new_pdf(self):
        pdf_path = filedialog.askopenfilename(
            title="Select Study Material PDF",
            filetypes=[("PDF Documents", "*.pdf")]
        )
        if not pdf_path:
            return

        self.show_inline_banner(self.parent, "Processing PDF pages and extracting readable text…", kind="info")
        threading.Thread(target=self._extract_uploaded_pdf, args=(pdf_path,), daemon=True).start()

    def _extract_uploaded_pdf(self, pdf_path):
        result = extract_text_from_pdf(pdf_path)
        self.parent.after(0, lambda: self._uploaded_pdf_extracted(pdf_path, result))

    def _uploaded_pdf_extracted(self, pdf_path, result):

        if not result["success"]:
            self.ocr_candidate_path = pdf_path if result.get("is_scanned") else None
            self.render_step_1_source_selection(error_message=result.get("error", "Failed to extract text from PDF."))
            return

        filename = os.path.basename(pdf_path)
        try:
            stored_path = store_uploaded_pdf(pdf_path, self.user_id)
            pdf_id = save_uploaded_pdf(user_id=self.user_id, filename=filename,
                                       filepath=stored_path, extracted_text=result["text"])
        except Exception:
            logger.exception("Could not store uploaded PDF")
            self.render_step_1_source_selection(error_message="PDF text was read, but RecallBox could not save the document. Check storage permissions and try again.")
            return

        self.selected_pdf_id = pdf_id
        self.selected_pdf_name = filename
        self.selected_pdf_path = stored_path
        self.source_size = os.path.getsize(stored_path)
        self.extracted_text = result["text"]

        self.render_step_2_configuration(result["page_count"])

    def handle_ocr_candidate(self):
        path = getattr(self, "ocr_candidate_path", None)
        if not path:
            return
        self.show_inline_banner(self.parent, "Running optional OCR on the scanned pages…", kind="info")
        threading.Thread(target=self._extract_scanned_pdf, args=(path,), daemon=True).start()

    def _extract_scanned_pdf(self, path):
        result = extract_text_from_pdf(path, use_ocr=True)
        self.parent.after(0, lambda: self._scanned_pdf_extracted(path, result))

    def _scanned_pdf_extracted(self, path, result):
        if not result["success"]:
            self.render_step_1_source_selection(error_message=result.get("error", "OCR could not read this PDF."))
            return
        self.ocr_candidate_path = None
        self.selected_pdf_name = os.path.basename(path)
        try:
            stored_path = store_uploaded_pdf(path, self.user_id)
            self.selected_pdf_id = save_uploaded_pdf(self.user_id, self.selected_pdf_name, stored_path, result["text"])
        except Exception:
            logger.exception("Could not store OCR-processed PDF")
            self.render_step_1_source_selection(error_message="OCR succeeded, but RecallBox could not save the document. Check storage permissions and try again.")
            return
        self.selected_pdf_path = stored_path
        self.source_size = os.path.getsize(stored_path)
        self.extracted_text = result["text"]
        self.render_step_2_configuration(result["page_count"])

    def handle_select_existing_pdf(self, doc_dict):
        pdf_id = doc_dict["pdf_id"]
        full_doc = get_uploaded_pdf_by_id(pdf_id, self.user_id)

        if not full_doc:
            self.render_step_1_source_selection(error_message="Selected document could not be retrieved.")
            return

        text = full_doc.get("extracted_text")
        filepath = full_doc.get("filepath")
        page_count = 1

        if not text and filepath and os.path.exists(filepath):
            result = extract_text_from_pdf(filepath)
            if not result["success"]:
                self.render_step_1_source_selection(error_message=result.get("error", "Failed to extract PDF text."))
                return
            text = result["text"]
            page_count = result["page_count"]
        elif not text:
            self.render_step_1_source_selection(error_message="The original file is missing and has no cached text.")
            return

        self.selected_pdf_id = pdf_id
        self.selected_pdf_name = full_doc["filename"]
        self.selected_pdf_path = filepath
        self.extracted_text = text
        self.source_size = os.path.getsize(filepath) if filepath and os.path.exists(filepath) else 0

        self.render_step_2_configuration(page_count)

    # ==========================================
    # STEP 2: CONFIGURE GENERATION OPTIONS
    # ==========================================
    def render_step_2_configuration(self, page_count=None, error_msg=None):
        if page_count is not None:
            self.page_count = page_count
        self.clear()

        # Header
        top_bar = ctk.CTkFrame(self.parent, fg_color="transparent")
        top_bar.pack(fill="x", pady=(10, 15))

        ctk.CTkButton(
            top_bar,
            text="← Change Document",
            fg_color="transparent",
            text_color=PURPLE,
            hover_color=LIGHT_PURPLE,
            font=("Arial", 13, "bold"),
            command=self.render_step_1_source_selection
        ).pack(side="left")

        ctk.CTkLabel(
            self.parent,
            text="Configure Question Generation",
            font=("Arial", 26, "bold"),
            text_color=TEXT
        ).pack(anchor="w", pady=(5, 5))

        ctk.CTkLabel(
            self.parent,
            text=f"Selected: {self.selected_pdf_name} ({self.page_count} pages, {self.source_size / 1024:.1f} KB, {len(self.extracted_text):,} readable characters)",
            font=("Arial", 14),
            text_color=PURPLE
        ).pack(anchor="w", pady=(0, 12))

        # Inline Error Banner if validation failed
        if error_msg:
            self.show_inline_banner(self.parent, error_msg, kind="warning")

        # Engine Status Banner
        self.render_engine_status_banner(self.parent)

        # Scrollable Form
        form = ctk.CTkScrollableFrame(self.parent, fg_color=WHITE, corner_radius=16)
        form.pack(fill="both", expand=True, pady=5)

        # Subject & Topic
        meta_frame = ctk.CTkFrame(form, fg_color="transparent")
        meta_frame.pack(fill="x", padx=25, pady=(20, 10))

        subj_box = ctk.CTkFrame(meta_frame, fg_color="transparent")
        subj_box.pack(side="left", fill="x", expand=True, padx=(0, 15))
        ctk.CTkLabel(subj_box, text="Subject *", font=("Arial", 13, "bold"), text_color=TEXT).pack(anchor="w")
        self.subject_entry = ctk.CTkEntry(subj_box, placeholder_text="e.g. Computer Science", height=40)
        self.subject_entry.pack(fill="x", pady=6)
        default_subj = self.current_subject or (os.path.splitext(self.selected_pdf_name)[0].replace("_", " ").title() if self.selected_pdf_name else "General")
        self.subject_entry.insert(0, default_subj)

        topic_box = ctk.CTkFrame(meta_frame, fg_color="transparent")
        topic_box.pack(side="right", fill="x", expand=True)
        ctk.CTkLabel(topic_box, text="Topic *", font=("Arial", 13, "bold"), text_color=TEXT).pack(anchor="w")
        self.topic_entry = ctk.CTkEntry(topic_box, placeholder_text="e.g. System Architecture", height=40)
        self.topic_entry.pack(fill="x", pady=6)
        default_top = self.current_topic or "General Concepts"
        self.topic_entry.insert(0, default_top)

        # Number of Questions
        ctk.CTkLabel(form, text="Number of Questions to Generate", font=("Arial", 13, "bold"), text_color=TEXT).pack(anchor="w", padx=25, pady=(15, 5))
        count_frame = ctk.CTkFrame(form, fg_color="transparent")
        count_frame.pack(fill="x", padx=25, pady=5)

        self.count_var = ctk.IntVar(value=self.current_count or 6)
        self.count_slider = ctk.CTkSlider(
            count_frame,
            from_=1,
            to=15,
            number_of_steps=14,
            variable=self.count_var,
            width=300,
            progress_color=PURPLE,
            button_color=DARK_PURPLE
        )
        self.count_slider.pack(side="left", padx=(0, 15))

        self.count_label = ctk.CTkLabel(
            count_frame,
            text=f"{self.count_var.get()} questions",
            font=("Arial", 14, "bold"),
            text_color=PURPLE
        )
        self.count_label.pack(side="left")

        def update_slider_label(value):
            self.count_label.configure(text=f"{int(value)} questions")

        self.count_slider.configure(command=update_slider_label)

        ctk.CTkLabel(form, text="Question Type *", font=("Arial", 13, "bold"), text_color=TEXT).pack(anchor="w", padx=25, pady=(20, 5))
        type_row = ctk.CTkFrame(form, fg_color="transparent")
        type_row.pack(fill="x", padx=25, pady=5)
        self.type_mcq = ctk.BooleanVar(value="MCQ" in self.current_types)
        self.type_tf = ctk.BooleanVar(value="True/False" in self.current_types)
        ctk.CTkCheckBox(type_row, text="MCQ", variable=self.type_mcq, fg_color=PURPLE).pack(side="left", padx=(0, 22))
        ctk.CTkCheckBox(type_row, text="True / False", variable=self.type_tf, fg_color=PURPLE).pack(side="left")

        # Difficulty Level Classification (Easy, Medium, Hard, Mixed Levels)
        ctk.CTkLabel(form, text="Difficulty Level Classification *", font=("Arial", 13, "bold"), text_color=TEXT).pack(anchor="w", padx=25, pady=(20, 5))
        ctk.CTkLabel(form, text="Choose a target level or 'Mixed Levels' to produce a balanced set of Easy, Medium, and Hard questions.", font=("Arial", 12), text_color=MUTED).pack(anchor="w", padx=25, pady=(0, 8))

        diff_options = ["Mixed", "Easy", "Medium", "Hard"]
        current_diff = self.current_difficulty if self.current_difficulty in diff_options else "Mixed"
        self.diff_var = ctk.StringVar(value=current_diff)

        diff_seg = ctk.CTkSegmentedButton(
            form,
            values=diff_options,
            variable=self.diff_var,
            selected_color=PURPLE,
            selected_hover_color=DARK_PURPLE,
            width=420,
            height=38
        )
        diff_seg.pack(anchor="w", padx=25, pady=5)

        # Inline validation feedback row
        self.step2_feedback_label = ctk.CTkLabel(form, text="", font=("Arial", 13, "bold"), text_color=DANGER)
        self.step2_feedback_label.pack(anchor="w", padx=25, pady=(15, 0))

        # Generate Action Button
        action_bar = ctk.CTkFrame(form, fg_color="transparent")
        action_bar.pack(fill="x", padx=25, pady=(15, 30))

        self.generate_btn = ctk.CTkButton(
            action_bar,
            text="⚡ Generate Questions Now",
            fg_color=PURPLE,
            hover_color=DARK_PURPLE,
            height=46,
            font=("Arial", 15, "bold"),
            command=self.handle_run_generation
        )
        self.generate_btn.pack(side="left", padx=(0, 15))

    def handle_run_generation(self):
        subject = self.subject_entry.get().strip()
        topic = self.topic_entry.get().strip()

        if not subject or not topic:
            self.step2_feedback_label.configure(text="⚠️ Please specify both Subject and Topic.")
            return

        selected_types = []
        if self.type_mcq.get():
            selected_types.append("MCQ")
        if self.type_tf.get():
            selected_types.append("True/False")
        if not selected_types:
            self.step2_feedback_label.configure(text="Select MCQ, True / False, or both.", text_color=DANGER)
            return

        self.step2_feedback_label.configure(text="")
        count = self.count_var.get()
        difficulty = self.diff_var.get()

        # Cache parameters on self
        self.current_subject = subject
        self.current_topic = topic
        self.current_count = count
        self.current_difficulty = difficulty
        self.current_types = selected_types

        self.generate_btn.configure(text="Generating questions…", state="disabled")
        self.step2_feedback_label.configure(text="Preparing source text and contacting the AI service…", text_color=PURPLE)
        threading.Thread(target=self._generate_in_background,
                         args=(self.extracted_text, count, selected_types, difficulty, subject, topic), daemon=True).start()

    def _generate_in_background(self, source_text, count, question_types, difficulty, subject, topic):
        result = generate_questions_from_text(source_text, count, question_types, difficulty, subject, topic)
        self.parent.after(0, lambda: self._generation_finished(result, count, question_types, difficulty, subject, topic))

    def _generation_finished(self, result, count, question_types, difficulty, subject, topic):
        try:
            self.generate_btn.configure(text="⚡ Generate Questions Now", state="normal")
            if not result["success"] or not result["questions"]:
                self.step2_feedback_label.configure(text=f"⚠️ {result.get('message', 'Could not generate questions from document.')}", text_color=DANGER)
                return
            self.generated_questions = result["questions"]
            self.selected_question_indices = set(range(len(self.generated_questions)))
            self.generation_id = create_generation_session(
                self.user_id, self.selected_pdf_id, self.selected_pdf_name or topic, subject, topic,
                ", ".join(question_types), difficulty, count, len(self.generated_questions), self.generated_questions)
            self.render_step_3_preview()
        except Exception:
            logger.exception("Could not finish generation in the question UI")
            self.step2_feedback_label.configure(text="Generation completed, but RecallBox could not record it. Try again.", text_color=DANGER)

    def render_manual_source(self):
        self.clear()
        ctk.CTkButton(self.parent, text="← Back", fg_color="transparent", text_color=PURPLE,
                      command=self.render_step_1_source_selection).pack(anchor="w", pady=(8, 12))
        ctk.CTkLabel(self.parent, text="Generate from your notes", font=("Arial", 25, "bold"), text_color=TEXT).pack(anchor="w", pady=(4, 8))
        ctk.CTkLabel(self.parent, text="Paste study text to generate questions offline. A topic alone is not enough to make source-grounded questions.", font=("Arial", 13), text_color=MUTED).pack(anchor="w", pady=(0, 10))
        self.manual_topic_entry = ctk.CTkEntry(self.parent, placeholder_text="Topic (required)", height=40)
        self.manual_topic_entry.pack(fill="x", pady=6)
        self.manual_text_box = ctk.CTkTextbox(self.parent, height=260)
        self.manual_text_box.pack(fill="both", expand=True, pady=8)
        self.manual_feedback = ctk.CTkLabel(self.parent, text="", text_color=DANGER)
        self.manual_feedback.pack(anchor="w")
        ctk.CTkButton(self.parent, text="Continue to question settings", fg_color=PURPLE,
                      command=self.use_manual_source).pack(anchor="e", pady=12)

    def use_manual_source(self):
        topic = self.manual_topic_entry.get().strip()
        source_text = self.manual_text_box.get("1.0", "end").strip()
        if not topic:
            self.manual_feedback.configure(text="Enter a topic to continue.")
            return
        if len(source_text) < 40:
            self.manual_feedback.configure(text="Paste at least 40 readable characters of study text. A topic by itself cannot support grounded questions.")
            return
        self.extracted_text = source_text
        self.selected_pdf_id = None
        self.selected_pdf_name = f"Topic: {topic}"
        self.source_size = 0
        self.current_topic = topic
        self.render_step_2_configuration(page_count=1)

    def handle_regenerate(self):
        """Regenerate questions using the cached configuration."""
        indices = list(range(len(self.generated_questions)))
        self.selected_question_indices = set(indices)
        self.preview_status_label.configure(text="Regenerating question set…", text_color=PURPLE)
        threading.Thread(target=self._regenerate_selected_in_background, args=(indices,), daemon=True).start()

    def _regenerate_selected_in_background(self, indices):
        result = generate_questions_from_text(self.extracted_text, len(indices), self.current_types,
                                             self.current_difficulty, self.current_subject, self.current_topic)
        self.parent.after(0, lambda: self._regenerate_selected_finished(indices, result))

    def _regenerate_selected_finished(self, indices, result):
        if not result.get("success"):
            self.preview_status_label.configure(text=result.get("message", "Could not regenerate selected questions."), text_color=DANGER)
            return
        for index, question in zip(indices, result["questions"]):
            self.generated_questions[index] = question
        if self.generation_id:
            update_generation_session_preview(self.generation_id, self.user_id, self.generated_questions)
        self.selected_question_indices = set(indices)
        self.render_preview_question_cards()
        self.preview_status_label.configure(text=f"Regenerated {min(len(indices), len(result['questions']))} selected question(s).", text_color=SUCCESS)

    def handle_save_all(self):
        self.selected_question_indices = set(range(len(self.generated_questions)))
        self.handle_save_selected()

    # ==========================================
    # STEP 3: PREVIEW, EDIT & SAVE
    # ==========================================
    def render_step_3_preview(self):
        self.clear()

        # Top Navigation Bar
        top_bar = ctk.CTkFrame(self.parent, fg_color="transparent")
        top_bar.pack(fill="x", pady=(10, 10))

        ctk.CTkButton(
            top_bar,
            text="← Reconfigure Options",
            fg_color="transparent",
            text_color=PURPLE,
            hover_color=LIGHT_PURPLE,
            font=("Arial", 13, "bold"),
            command=lambda: self.render_step_2_configuration()
        ).pack(side="left")

        # Action Buttons on Top Right
        right_actions = ctk.CTkFrame(top_bar, fg_color="transparent")
        right_actions.pack(side="right")

        ctk.CTkButton(
            right_actions,
            text="🔄 Regenerate",
            fg_color=LIGHT_PURPLE,
            hover_color="#DCD4FF",
            text_color=PURPLE,
            font=("Arial", 13, "bold"),
            height=38,
            command=self.handle_regenerate
        ).pack(side="left", padx=8)

        self.save_btn = ctk.CTkButton(
            right_actions,
            text=f"💾 Save Selected ({len(self.selected_question_indices)}) to My Questions",
            fg_color=PURPLE,
            hover_color=DARK_PURPLE,
            font=("Arial", 13, "bold"),
            height=38,
            command=self.handle_save_selected
        )
        self.save_btn.pack(side="left")
        ctk.CTkButton(right_actions, text="Save All", fg_color=DARK_PURPLE, hover_color=PURPLE,
                      font=("Arial", 12, "bold"), height=38,
                      command=self.handle_save_all).pack(side="left", padx=(8, 0))

        # Heading
        ctk.CTkLabel(
            self.parent,
            text="Preview Generated Questions",
            font=("Arial", 26, "bold"),
            text_color=TEXT
        ).pack(anchor="w", pady=(5, 3))

        ctk.CTkLabel(
            self.parent,
            text="Review each question and answer, then save all or select specific questions.",
            font=("Arial", 13),
            text_color=MUTED
        ).pack(anchor="w", pady=(0, 12))

        # Select All / Deselect All Controls
        select_bar = ctk.CTkFrame(self.parent, fg_color="transparent")
        select_bar.pack(fill="x", pady=(0, 10))

        ctk.CTkButton(
            select_bar,
            text="Select All",
            width=100,
            height=28,
            fg_color="#EDEAFB",
            text_color=PURPLE,
            hover_color="#DFD8F9",
            command=self.handle_select_all
        ).pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            select_bar,
            text="Deselect All",
            width=100,
            height=28,
            fg_color="#EDEAFB",
            text_color=PURPLE,
            hover_color="#DFD8F9",
            command=self.handle_deselect_all
        ).pack(side="left")

        self.preview_status_label = ctk.CTkLabel(select_bar, text="", font=("Arial", 12, "bold"), text_color=DANGER)
        self.preview_status_label.pack(side="left", padx=15)

        # Question List Scrollable Frame
        self.preview_scroll = ctk.CTkScrollableFrame(self.parent, fg_color="transparent")
        self.preview_scroll.pack(fill="both", expand=True, pady=5)

        self.render_preview_question_cards()

    def render_preview_question_cards(self):
        for widget in self.preview_scroll.winfo_children():
            widget.destroy()
        if hasattr(self, "save_btn") and self.save_btn.winfo_exists():
            self.save_btn.configure(text=f"Save Selected ({len(self.selected_question_indices)})")
        if not self.generated_questions:
            ctk.CTkLabel(self.preview_scroll, text="No questions to preview.", font=("Arial", 14),
                         text_color=MUTED).pack(pady=40)
            return
        for index, question in enumerate(self.generated_questions):
            card = ctk.CTkFrame(self.preview_scroll, fg_color=WHITE, corner_radius=12,
                                border_width=1, border_color=BORDER)
            card.pack(fill="x", padx=4, pady=6)
            top = ctk.CTkFrame(card, fg_color="transparent")
            top.pack(fill="x", padx=14, pady=(12, 4))
            selected = ctk.BooleanVar(value=index in self.selected_question_indices)
            ctk.CTkCheckBox(top, text="Save", variable=selected, fg_color=PURPLE,
                            command=lambda i=index: self.toggle_question_selection(i)).pack(side="left")
            ctk.CTkButton(top, text="Edit", width=66, height=28, fg_color=LIGHT_PURPLE,
                          text_color=PURPLE, hover_color="#DCD4FF",
                          command=lambda i=index: self.open_edit_dialog(i)).pack(side="right", padx=4)
            ctk.CTkButton(top, text="Delete", width=66, height=28, fg_color="#FEECEE",
                          text_color=DANGER, hover_color="#FDD8DC",
                          command=lambda i=index: self.delete_preview_question(i)).pack(side="right", padx=4)
            content = ctk.CTkFrame(card, fg_color="transparent")
            content.pack(fill="x", padx=16, pady=(4, 12))
            ctk.CTkLabel(content, text=question.get("question_text", ""), font=("Arial", 14, "bold"),
                         text_color=TEXT, wraplength=780, justify="left").pack(anchor="w")
            options = question.get("options") or []
            answer = str(question.get("answer", "")).strip()
            if question.get("question_type") == "MCQ":
                correct = next((item for item in options if item.get("is_correct")), None)
                if not correct:
                    correct = next((item for item in options if item.get("letter") == answer), None)
                answer = f"{correct.get('letter', '')}. {correct.get('text', '')}".strip(". ") if correct else answer
            ctk.CTkLabel(content, text=f"Answer: {answer}", font=("Arial", 12), text_color=MUTED,
                         wraplength=780, justify="left").pack(anchor="w", pady=(5, 0))
            evidence = question.get("explanation", "")
            if evidence:
                ctk.CTkLabel(content, text=evidence, font=("Arial", 11), text_color=MUTED,
                             wraplength=780, justify="left").pack(anchor="w", pady=(4, 0))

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
            new_indices = set()
            for old_idx in self.selected_question_indices:
                if old_idx < idx:
                    new_indices.add(old_idx)
                elif old_idx > idx:
                    new_indices.add(old_idx - 1)
            self.selected_question_indices = new_indices
            self.render_preview_question_cards()

    def open_edit_dialog(self, idx):
        question = self.generated_questions[idx]
        dialog = ctk.CTkToplevel(self.parent)
        dialog.title("Edit generated question")
        dialog.geometry("600x560")
        dialog.transient(self.parent)
        dialog.grab_set()
        form = ctk.CTkScrollableFrame(dialog, fg_color="transparent")
        form.pack(fill="both", expand=True, padx=18, pady=18)
        ctk.CTkLabel(form, text="Edit question", font=("Arial", 21, "bold"), text_color=TEXT).pack(anchor="w", pady=(0, 10))
        stem = ctk.CTkTextbox(form, height=90)
        stem.pack(fill="x", pady=(0, 12))
        stem.insert("1.0", question.get("question_text", ""))
        answer_var = ctk.StringVar(value=str(question.get("answer", "A")))
        entries = {}
        if question.get("question_type") == "MCQ":
            for option in question.get("options", []):
                letter = option.get("letter", "")
                row = ctk.CTkFrame(form, fg_color="transparent")
                row.pack(fill="x", pady=3)
                entry = ctk.CTkEntry(row, height=36)
                entry.pack(side="left", fill="x", expand=True, padx=(0, 10))
                entry.insert(0, option.get("text", ""))
                entries[letter] = entry
                if option.get("is_correct"):
                    answer_var.set(letter)
                ctk.CTkRadioButton(row, text="Correct", variable=answer_var, value=letter,
                                   fg_color=PURPLE).pack(side="right")
        else:
            row = ctk.CTkFrame(form, fg_color="transparent")
            row.pack(anchor="w", pady=8)
            ctk.CTkRadioButton(row, text="True", variable=answer_var, value="True", fg_color=PURPLE).pack(side="left", padx=(0, 14))
            ctk.CTkRadioButton(row, text="False", variable=answer_var, value="False", fg_color=PURPLE).pack(side="left")
        error = ctk.CTkLabel(form, text="", text_color=DANGER)
        error.pack(anchor="w", pady=8)

        def save():
            question_text = stem.get("1.0", "end").strip()
            if not question_text:
                error.configure(text="Question text is required.")
                return
            if question.get("question_type") == "MCQ":
                options = []
                for letter, entry in entries.items():
                    option_text = entry.get().strip()
                    if not option_text:
                        error.configure(text=f"Option {letter} is required.")
                        return
                    options.append({"letter": letter, "text": option_text,
                                    "is_correct": letter == answer_var.get()})
                question["options"] = options
                question["answer"] = answer_var.get()
            else:
                question["answer"] = answer_var.get()
            question["question_text"] = question_text
            if self.generation_id:
                update_generation_session_preview(self.generation_id, self.user_id, self.generated_questions)
            dialog.destroy()
            self.render_preview_question_cards()

        buttons = ctk.CTkFrame(form, fg_color="transparent")
        buttons.pack(fill="x", pady=12)
        ctk.CTkButton(buttons, text="Save", fg_color=PURPLE, hover_color=DARK_PURPLE,
                      command=save).pack(side="left", padx=(0, 8))
        ctk.CTkButton(buttons, text="Cancel", fg_color=LIGHT_PURPLE, text_color=PURPLE,
                      hover_color="#DCD4FF", command=dialog.destroy).pack(side="left")

    # ==========================================
    # SAVE SELECTED QUESTIONS (ZERO MODAL POPUPS)
    # ==========================================
    def handle_save_selected(self):
        if not self.selected_question_indices:
            self.preview_status_label.configure(text="⚠️ Please select at least one question to save.")
            return

        self.preview_status_label.configure(text="")
        saved_count = 0
        errors = []
        failed_indices = set()

        for idx in sorted(self.selected_question_indices):
            q = self.generated_questions[idx]
            q_subject = q.get("subject") or self.current_subject or "General"
            q_topic = q.get("topic") or self.current_topic or "General"
            q_difficulty = q.get("difficulty") or self.current_difficulty
            if q_difficulty == "Mixed Levels":
                q_difficulty = "Medium"

            try:
                add_question(
                    user_id=self.user_id,
                    question_text=q["question_text"],
                    question_type=q.get("question_type", "MCQ"),
                    subject=q_subject,
                    topic=q_topic,
                    difficulty=q_difficulty,
                    marks=q.get("marks", 1.0),
                    answer=q.get("answer", ""),
                    explanation=q.get("explanation", ""),
                    options=q.get("options", []),
                    pdf_id=self.selected_pdf_id,
                    source_page=q.get("source_page"),
                    generation_id=self.generation_id
                )
                saved_count += 1
            except Exception as e:
                failed_indices.add(idx)
                logger.exception("Could not save generated question %s", idx + 1)
                errors.append(f"Question #{idx+1}: {str(e)}")

        if self.generation_id:
            update_generation_session_count(self.generation_id, self.user_id, len(self.generated_questions))

        if errors:
            self.selected_question_indices = failed_indices
            self.render_preview_question_cards()
            self.preview_status_label.configure(
                text=f"Saved {saved_count}; {len(errors)} question(s) could not be saved. The failed questions remain selected for retry.",
                text_color=DANGER)
            return

        # Smooth redirection directly into My Questions with no modal popup!
        if self.on_questions_saved_callback:
            self.on_questions_saved_callback(saved_count)
        elif self.on_cancel_callback:
            self.on_cancel_callback()
