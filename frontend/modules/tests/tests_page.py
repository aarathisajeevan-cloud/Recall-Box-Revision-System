"""Tests page: Topic Practice, Mixed Revision, and Quick Question Bank Practice."""

import customtkinter as ctk

from components.quiz_runner import QuizRunnerFrame
from services.async_ui import run_async


PURPLE = "#6955D9"
DARK_PURPLE = "#5743C1"
LIGHT_PURPLE = "#EEEAFE"
BG = "#F7F6FC"
WHITE = "#FFFFFF"
BORDER = "#E5E1F5"
TEXT = "#25243A"
MUTED = "#77718F"
DANGER = "#D93848"
DANGER_BG = "#FEECEE"


class TestsPage(ctk.CTkFrame):
    """Test launcher and QuizRunner host for the Tests sidebar section."""

    def __init__(self, parent, api_client=None, on_auth_expired=None):
        super().__init__(parent, fg_color=BG, corner_radius=0)
        self.api_client = api_client
        self.on_auth_expired = on_auth_expired
        self.quiz_runner = None
        self.active_banner = None

        self.container = ctk.CTkFrame(self, fg_color=BG, corner_radius=0)
        self.container.pack(fill="both", expand=True, padx=24, pady=18)

        self.show_mode_home()

    def _clear(self):
        self.quiz_runner = None
        for w in self.container.winfo_children():
            w.destroy()

    def show_banner(self, message, kind="error"):
        if not self.winfo_exists():
            return
        if self.active_banner is not None:
            try:
                self.active_banner.destroy()
            except Exception:
                pass
        bg_c = DANGER_BG if kind == "error" else LIGHT_PURPLE
        fg_c = DANGER if kind == "error" else PURPLE
        children = self.container.winfo_children()
        bar = ctk.CTkFrame(self.container, fg_color=bg_c, corner_radius=10, border_width=1, border_color=BORDER)
        if children:
            bar.pack(fill="x", pady=(0, 10), before=children[0])
        else:
            bar.pack(fill="x", pady=(0, 10))
        self.active_banner = bar
        ctk.CTkLabel(bar, text=message, font=("Arial", 12, "bold"), text_color=fg_c, wraplength=760, justify="left").pack(
            side="left", padx=14, pady=8
        )
        ctk.CTkButton(
            bar, text="✕", width=26, height=24, fg_color="transparent", text_color=fg_c, command=bar.destroy
        ).pack(side="right", padx=8)

    def _handle_error(self, res, fallback="Request failed."):
        if res.get("auth_error") and self.on_auth_expired:
            self.on_auth_expired()
            return
        self.show_banner(res.get("error") or fallback, kind="error")

    # ==================================================================
    # TESTS HOME (MODE SELECTOR)
    # ==================================================================

    def show_mode_home(self):
        self._clear()

        ctk.CTkLabel(self.container, text="Tests & Practice", font=("Arial", 27, "bold"), text_color="#302A45").pack(
            anchor="w", pady=(2, 4)
        )
        ctk.CTkLabel(
            self.container,
            text="Choose how you want to test yourself using questions from your common repository.",
            font=("Arial", 13),
            text_color=MUTED,
        ).pack(anchor="w", pady=(0, 18))

        grid = ctk.CTkFrame(self.container, fg_color="transparent")
        grid.pack(fill="x", pady=4)
        grid.grid_columnconfigure((0, 1, 2), weight=1)

        modes = [
            (
                "Topic Practice",
                "Focus on a single subject and topic. Questions are ordered by your personal priority.",
                "Choose Topic →",
                self.open_topic_practice_subjects,
            ),
            (
                "Mixed Revision",
                "Combine 2 or more topics within one subject into a balanced mixed test.",
                "Select Topics →",
                self.open_mixed_subjects,
            ),
            (
                "Quick Question Bank Practice",
                "Practice directly from any saved Question Bank or test across all saved questions.",
                "Open Quick Practice →",
                self.open_quick_bank_practice,
            ),
        ]

        for col, (title, desc, btn_text, cmd) in enumerate(modes):
            card = ctk.CTkFrame(grid, fg_color=WHITE, corner_radius=15, border_width=1, border_color=BORDER)
            card.grid(row=0, column=col, padx=8, pady=6, sticky="nsew")

            ctk.CTkLabel(card, text=title, font=("Arial", 18, "bold"), text_color=PURPLE, wraplength=260, justify="left").pack(
                anchor="w", padx=20, pady=(20, 8)
            )
            ctk.CTkLabel(card, text=desc, font=("Arial", 12), text_color=MUTED, wraplength=260, justify="left").pack(
                anchor="w", padx=20, pady=(0, 18)
            )
            ctk.CTkButton(
                card,
                text=btn_text,
                height=38,
                fg_color=PURPLE,
                hover_color=DARK_PURPLE,
                font=("Arial", 13, "bold"),
                command=cmd,
            ).pack(anchor="w", padx=20, pady=(0, 20))

    # ==================================================================
    # 1. TOPIC PRACTICE
    # ==================================================================

    def open_topic_practice_subjects(self):
        self._clear()
        self._render_sub_header("Topic Practice — Choose a Subject", "Pick a subject to view its available topics.")
        self.list_scroll = ctk.CTkScrollableFrame(self.container, fg_color="transparent")
        self.list_scroll.pack(fill="both", expand=True)
        ctk.CTkLabel(self.list_scroll, text="Loading subjects...", font=("Arial", 13), text_color=MUTED).pack(pady=30)

        run_async(self, self.api_client.get_subjects, self._on_topic_subjects_loaded)

    def _on_topic_subjects_loaded(self, res):
        if not self.winfo_exists() or not self.list_scroll.winfo_exists():
            return
        for w in self.list_scroll.winfo_children():
            w.destroy()
        if not res.get("ok"):
            self._handle_error(res, "Failed to load subjects.")
            return

        subjects = res["data"].get("subject_details") or []
        if not subjects:
            ctk.CTkLabel(
                self.list_scroll,
                text="No subjects found. Add subjects or generate questions from a PDF first.",
                font=("Arial", 14),
                text_color=MUTED,
            ).pack(pady=30)
            return

        for subj in subjects:
            card = ctk.CTkFrame(self.list_scroll, fg_color=WHITE, corner_radius=12, border_width=1, border_color=BORDER)
            card.pack(fill="x", pady=6)
            ctk.CTkLabel(card, text=subj["name"], font=("Arial", 16, "bold"), text_color=TEXT).pack(
                side="left", padx=18, pady=14
            )
            ctk.CTkButton(
                card,
                text="Select Topic →",
                height=34,
                fg_color=LIGHT_PURPLE,
                text_color=PURPLE,
                hover_color="#DCD4FF",
                font=("Arial", 12, "bold"),
                command=lambda s=subj: self.open_topic_practice_topics(s),
            ).pack(side="right", padx=16, pady=10)

    def open_topic_practice_topics(self, subj):
        self._clear()
        self._render_sub_header(
            f"{subj['name']} — Choose a Topic",
            "Select a topic to start Topic Practice.",
            back_cmd=self.open_topic_practice_subjects,
        )
        self.list_scroll = ctk.CTkScrollableFrame(self.container, fg_color="transparent")
        self.list_scroll.pack(fill="both", expand=True)
        ctk.CTkLabel(self.list_scroll, text="Loading topics...", font=("Arial", 13), text_color=MUTED).pack(pady=30)

        run_async(
            self,
            lambda: self.api_client.get_topics(subject_id=subj["subject_id"]),
            lambda res: self._on_topic_practice_topics_loaded(subj, res),
        )

    def _on_topic_practice_topics_loaded(self, subj, res):
        if not self.winfo_exists() or not self.list_scroll.winfo_exists():
            return
        for w in self.list_scroll.winfo_children():
            w.destroy()
        if not res.get("ok"):
            self._handle_error(res, "Failed to load topics.")
            return

        topics = res["data"].get("topics") or []
        if not topics:
            ctk.CTkLabel(self.list_scroll, text="No topics under this subject.", font=("Arial", 14), text_color=MUTED).pack(
                pady=30
            )
            return

        for topic in topics:
            card = ctk.CTkFrame(self.list_scroll, fg_color=WHITE, corner_radius=12, border_width=1, border_color=BORDER)
            card.pack(fill="x", pady=6)
            ctk.CTkLabel(card, text=topic["topic_name"], font=("Arial", 15, "bold"), text_color=TEXT).pack(
                side="left", padx=18, pady=14
            )
            ctk.CTkButton(
                card,
                text="Start Practice →",
                height=34,
                fg_color=PURPLE,
                hover_color=DARK_PURPLE,
                font=("Arial", 12, "bold"),
                command=lambda t=topic: self.start_topic_practice(t),
            ).pack(side="right", padx=16, pady=10)

    def start_topic_practice(self, topic):
        self.show_banner("Starting Topic Practice session...", kind="info")

        def _launch():
            q_res = self.api_client.get_revision_questions(topic_id=topic["revision_topic_id"])
            if not q_res.get("ok"):
                return q_res
            questions = q_res["data"].get("questions") or []
            if not questions:
                return {"ok": False, "error": "No questions available for this topic yet."}
            s_res = self.api_client.start_revision_session(
                "TOPIC_PRACTICE",
                topic_id=topic["revision_topic_id"],
                subject_name=topic["subject_name"],
            )
            if not s_res.get("ok"):
                return s_res
            return {"ok": True, "questions": questions, "session": s_res["data"]["session"]}

        run_async(
            self,
            _launch,
            lambda res: self._mount_quiz_from_result(
                res,
                mode_label=f"Topic Practice • {topic['topic_name']}",
                subtitle=f"Subject: {topic['subject_name']}",
            ),
        )

    # ==================================================================
    # 2. MIXED REVISION (MULTI-TOPIC WITHIN ONE SUBJECT)
    # ==================================================================

    def open_mixed_subjects(self):
        self._clear()
        self._render_sub_header(
            "Mixed Revision — Choose a Subject",
            "Pick one subject, then select 2 or more topics inside it to mix together.",
        )
        self.list_scroll = ctk.CTkScrollableFrame(self.container, fg_color="transparent")
        self.list_scroll.pack(fill="both", expand=True)
        ctk.CTkLabel(self.list_scroll, text="Loading subjects...", font=("Arial", 13), text_color=MUTED).pack(pady=30)

        run_async(self, self.api_client.get_subjects, self._on_mixed_subjects_loaded)

    def _on_mixed_subjects_loaded(self, res):
        if not self.winfo_exists() or not self.list_scroll.winfo_exists():
            return
        for w in self.list_scroll.winfo_children():
            w.destroy()
        if not res.get("ok"):
            self._handle_error(res, "Failed to load subjects.")
            return

        subjects = res["data"].get("subject_details") or []
        if not subjects:
            ctk.CTkLabel(self.list_scroll, text="No subjects available.", font=("Arial", 14), text_color=MUTED).pack(pady=30)
            return

        for subj in subjects:
            card = ctk.CTkFrame(self.list_scroll, fg_color=WHITE, corner_radius=12, border_width=1, border_color=BORDER)
            card.pack(fill="x", pady=6)
            info = ctk.CTkFrame(card, fg_color="transparent")
            info.pack(side="left", padx=18, pady=12)
            ctk.CTkLabel(info, text=subj["name"], font=("Arial", 16, "bold"), text_color=TEXT).pack(anchor="w")
            ctk.CTkLabel(info, text=f"{subj.get('topic_count', 0)} topic(s)", font=("Arial", 12), text_color=MUTED).pack(
                anchor="w"
            )
            ctk.CTkButton(
                card,
                text="Select Topics →",
                height=34,
                fg_color=LIGHT_PURPLE,
                text_color=PURPLE,
                hover_color="#DCD4FF",
                font=("Arial", 12, "bold"),
                command=lambda s=subj: self.open_mixed_topic_picker(s),
            ).pack(side="right", padx=16)

    def open_mixed_topic_picker(self, subj):
        self._clear()
        self._render_sub_header(
            f"{subj['name']} — Select Topics to Mix",
            "Choose 2 or more topics from this subject for Mixed Revision.",
            back_cmd=self.open_mixed_subjects,
        )
        self.list_scroll = ctk.CTkScrollableFrame(self.container, fg_color="transparent")
        self.list_scroll.pack(fill="both", expand=True)
        ctk.CTkLabel(self.list_scroll, text="Loading topics...", font=("Arial", 13), text_color=MUTED).pack(pady=30)

        run_async(
            self,
            lambda: self.api_client.get_topics(subject_id=subj["subject_id"]),
            lambda res: self._on_mixed_topics_loaded(subj, res),
        )

    def _on_mixed_topics_loaded(self, subj, res):
        if not self.winfo_exists() or not self.list_scroll.winfo_exists():
            return
        for w in self.list_scroll.winfo_children():
            w.destroy()
        if not res.get("ok"):
            self._handle_error(res, "Failed to load topics.")
            return

        topics = res["data"].get("topics") or []
        if not topics:
            ctk.CTkLabel(self.list_scroll, text="No topics in this subject.", font=("Arial", 14), text_color=MUTED).pack(
                pady=30
            )
            return

        self.mixed_vars = {}
        toolbar = ctk.CTkFrame(self.list_scroll, fg_color="transparent")
        toolbar.pack(fill="x", pady=(0, 8))
        count_lbl = ctk.CTkLabel(toolbar, text="Selected: 0 topic(s)", font=("Arial", 13, "bold"), text_color=PURPLE)
        count_lbl.pack(side="left")

        def _update_count():
            cnt = sum(1 for v in self.mixed_vars.values() if v.get())
            count_lbl.configure(text=f"Selected: {cnt} topic(s)")

        def _set_all(state):
            for v in self.mixed_vars.values():
                v.set(state)
            _update_count()

        ctk.CTkButton(
            toolbar, text="Clear", width=75, height=30, fg_color="#E5E5E5", text_color=TEXT, command=lambda: _set_all(False)
        ).pack(side="right", padx=(6, 0))
        ctk.CTkButton(
            toolbar, text="Select All", width=90, height=30, fg_color=LIGHT_PURPLE, text_color=PURPLE, command=lambda: _set_all(True)
        ).pack(side="right")

        for t in topics:
            var = ctk.BooleanVar(value=len(topics) >= 2)
            self.mixed_vars[t["revision_topic_id"]] = var
            card = ctk.CTkFrame(self.list_scroll, fg_color=WHITE, corner_radius=12, border_width=1, border_color=BORDER)
            card.pack(fill="x", pady=4)
            ctk.CTkCheckBox(
                card,
                text=t["topic_name"],
                variable=var,
                font=("Arial", 14, "bold"),
                text_color=TEXT,
                fg_color=PURPLE,
                command=_update_count,
            ).pack(side="left", padx=18, pady=12)

        _update_count()

        self.start_mixed_btn = ctk.CTkButton(
            self.list_scroll,
            text="Start Mixed Revision →",
            height=42,
            fg_color=PURPLE,
            hover_color=DARK_PURPLE,
            font=("Arial", 14, "bold"),
            command=lambda: self.start_mixed_revision(subj["name"]),
        )
        self.start_mixed_btn.pack(anchor="e", pady=14)

    def start_mixed_revision(self, subject_name):
        selected_ids = [tid for tid, var in self.mixed_vars.items() if var.get()]
        if len(selected_ids) < 2:
            self.show_banner("Select at least 2 topics within this subject for Mixed Revision.", kind="error")
            return

        self.show_banner("Starting Mixed Revision session...", kind="info")

        def _launch():
            q_res = self.api_client.get_revision_questions(topic_ids=selected_ids)
            if not q_res.get("ok"):
                return q_res
            questions = q_res["data"].get("questions") or []
            if not questions:
                return {"ok": False, "error": "No questions available across the selected topics."}
            s_res = self.api_client.start_revision_session(
                "MIXED",
                topic_ids=selected_ids,
                subject_name=subject_name,
            )
            if not s_res.get("ok"):
                return s_res
            return {"ok": True, "questions": questions, "session": s_res["data"]["session"]}

        run_async(
            self,
            _launch,
            lambda res: self._mount_quiz_from_result(
                res,
                mode_label=f"Mixed Revision • {subject_name}",
                subtitle=f"{len(selected_ids)} topics combined",
            ),
        )

    # ==================================================================
    # 3. QUICK QUESTION BANK PRACTICE
    # ==================================================================

    def open_quick_bank_practice(self):
        self._clear()
        self._render_sub_header(
            "Quick Question Bank Practice",
            "Practice all repository questions or choose a saved Question Bank.",
        )
        self.list_scroll = ctk.CTkScrollableFrame(self.container, fg_color="transparent")
        self.list_scroll.pack(fill="both", expand=True)

        # Practice All Saved Questions card
        all_card = ctk.CTkFrame(self.list_scroll, fg_color=WHITE, corner_radius=14, border_width=1, border_color=BORDER)
        all_card.pack(fill="x", pady=(4, 12))
        info = ctk.CTkFrame(all_card, fg_color="transparent")
        info.pack(side="left", padx=18, pady=14)
        ctk.CTkLabel(info, text="All Common Repository Questions", font=("Arial", 16, "bold"), text_color=PURPLE).pack(
            anchor="w"
        )
        ctk.CTkLabel(
            info,
            text="Practice across Notes-generated, QB-extracted, and manual questions prioritized for you.",
            font=("Arial", 12),
            text_color=MUTED,
        ).pack(anchor="w")
        ctk.CTkButton(
            all_card,
            text="Practice All →",
            height=36,
            fg_color=PURPLE,
            hover_color=DARK_PURPLE,
            font=("Arial", 13, "bold"),
            command=self.start_all_repository_practice,
        ).pack(side="right", padx=18)

        self.banks_holder = ctk.CTkFrame(self.list_scroll, fg_color="transparent")
        self.banks_holder.pack(fill="x")
        ctk.CTkLabel(self.banks_holder, text="Loading saved question banks...", font=("Arial", 13), text_color=MUTED).pack(
            pady=20
        )

        run_async(self, self.api_client.get_question_banks, self._on_quick_banks_loaded)

    def _on_quick_banks_loaded(self, res):
        if not self.winfo_exists() or not self.banks_holder.winfo_exists():
            return
        for w in self.banks_holder.winfo_children():
            w.destroy()
        if not res.get("ok"):
            self._handle_error(res, "Failed to load question banks.")
            return

        banks = res["data"].get("banks") or []
        ctk.CTkLabel(
            self.banks_holder,
            text="Saved Question Banks",
            font=("Arial", 17, "bold"),
            text_color=TEXT,
        ).pack(anchor="w", pady=(8, 8))

        if not banks:
            ctk.CTkLabel(
                self.banks_holder,
                text="No named Question Banks found. Use 'Practice All' above or upload a Question Bank PDF in Subjects.",
                font=("Arial", 13),
                text_color=MUTED,
            ).pack(anchor="w", pady=10)
            return

        for bank in banks:
            card = ctk.CTkFrame(self.banks_holder, fg_color=WHITE, corner_radius=12, border_width=1, border_color=BORDER)
            card.pack(fill="x", pady=5)
            b_info = ctk.CTkFrame(card, fg_color="transparent")
            b_info.pack(side="left", padx=18, pady=12)
            ctk.CTkLabel(b_info, text=bank["bank_name"], font=("Arial", 15, "bold"), text_color=TEXT).pack(anchor="w")
            ctk.CTkLabel(
                b_info,
                text=f"{bank.get('subject_name', '')} • {bank.get('topic_name', '')} • {bank.get('question_count', 0)} question(s)",
                font=("Arial", 12),
                text_color=MUTED,
            ).pack(anchor="w")
            ctk.CTkButton(
                card,
                text="Start Bank Test →",
                height=34,
                fg_color=LIGHT_PURPLE,
                text_color=PURPLE,
                hover_color="#DCD4FF",
                font=("Arial", 12, "bold"),
                command=lambda b=bank: self.start_bank_practice(b),
            ).pack(side="right", padx=16)

    def start_all_repository_practice(self):
        self.show_banner("Preparing Quick Practice test...", kind="info")

        def _launch():
            q_res = self.api_client.get_revision_questions(all_questions=True)
            if not q_res.get("ok"):
                return q_res
            questions = q_res["data"].get("questions") or []
            if not questions:
                return {"ok": False, "error": "No questions saved in your repository yet."}
            s_res = self.api_client.start_revision_session(
                "TOPIC_PRACTICE",
                subject_name="Quick Repository Practice",
            )
            if not s_res.get("ok"):
                return s_res
            return {"ok": True, "questions": questions, "session": s_res["data"]["session"]}

        run_async(
            self,
            _launch,
            lambda res: self._mount_quiz_from_result(
                res,
                mode_label="Quick Repository Practice",
                subtitle="All available repository questions",
            ),
        )

    def start_bank_practice(self, bank):
        self.show_banner(f"Preparing '{bank['bank_name']}'...", kind="info")

        def _launch():
            q_res = self.api_client.get_bank_questions(bank["bank_id"])
            if not q_res.get("ok"):
                return q_res
            questions = q_res["data"].get("questions") or []
            if not questions:
                return {"ok": False, "error": "This Question Bank has no active questions."}
            s_res = self.api_client.start_revision_session(
                "TOPIC_PRACTICE",
                topic_id=bank.get("topic_id"),
                subject_name=bank.get("subject_name"),
            )
            if not s_res.get("ok"):
                return s_res
            return {"ok": True, "questions": questions, "session": s_res["data"]["session"]}

        run_async(
            self,
            _launch,
            lambda res: self._mount_quiz_from_result(
                res,
                mode_label=f"Quick Bank Practice • {bank['bank_name']}",
                subtitle=f"{bank.get('subject_name', '')} • {bank.get('topic_name', '')}",
            ),
        )

    # ==================================================================
    # SHARED HELPERS
    # ==================================================================

    def _render_sub_header(self, title, subtitle, back_cmd=None):
        top = ctk.CTkFrame(self.container, fg_color="transparent")
        top.pack(fill="x", pady=(2, 12))
        ctk.CTkButton(
            top,
            text="← Back",
            width=90,
            height=34,
            fg_color=LIGHT_PURPLE,
            text_color=PURPLE,
            hover_color="#DCD4FF",
            command=back_cmd or self.show_mode_home,
        ).pack(side="left", padx=(0, 12))
        col = ctk.CTkFrame(top, fg_color="transparent")
        col.pack(side="left")
        ctk.CTkLabel(col, text=title, font=("Arial", 22, "bold"), text_color="#302A45").pack(anchor="w")
        ctk.CTkLabel(col, text=subtitle, font=("Arial", 12), text_color=MUTED).pack(anchor="w")

    def _mount_quiz_from_result(self, res, mode_label, subtitle=None):
        if not self.winfo_exists():
            return
        if not res.get("ok"):
            self._handle_error(res, "Could not start test session.")
            return

        questions = res["questions"]
        session_id = res["session"]["session_id"]
        self._clear()
        self.quiz_runner = QuizRunnerFrame(
            self.container,
            api_client=self.api_client,
            questions=questions,
            session_id=session_id,
            mode_label=mode_label,
            subtitle=subtitle,
            on_exit=self.show_mode_home,
            on_auth_expired=self.on_auth_expired,
        )
        self.quiz_runner.pack(fill="both", expand=True)
