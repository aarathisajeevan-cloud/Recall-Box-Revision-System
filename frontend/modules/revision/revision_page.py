"""Revision Hub: Smart Revision, Schedule, Notifications, and Revision History."""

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
SUCCESS = "#218653"
SUCCESS_BG = "#EAF8F0"
DANGER = "#D93848"
DANGER_BG = "#FEECEE"
WARNING = "#D97706"


class RevisionPage(ctk.CTkFrame):
    """Smart Revision & Planner hub hosted in the Revision sidebar tab."""

    def __init__(self, parent, api_client=None, initial_tab="smart", on_auth_expired=None):
        super().__init__(parent, fg_color=BG, corner_radius=0)
        self.api_client = api_client
        self.on_auth_expired = on_auth_expired
        self.current_tab = initial_tab if initial_tab in ("smart", "schedule", "notifications", "history") else "smart"
        self.quiz_runner = None
        self.tab_buttons = {}
        self.active_banner = None

        self.container = ctk.CTkFrame(self, fg_color=BG, corner_radius=0)
        self.container.pack(fill="both", expand=True, padx=24, pady=18)

        self._render_shell()

    def _render_shell(self):
        self.quiz_runner = None
        for w in self.container.winfo_children():
            w.destroy()

        header = ctk.CTkFrame(self.container, fg_color="transparent")
        header.pack(fill="x", pady=(2, 10))
        ctk.CTkLabel(header, text="Revision Hub", font=("Arial", 27, "bold"), text_color="#302A45").pack(side="left")
        ctk.CTkButton(
            header,
            text="Refresh",
            width=90,
            height=34,
            fg_color=LIGHT_PURPLE,
            text_color=PURPLE,
            hover_color="#DCD4FF",
            font=("Arial", 12, "bold"),
            command=lambda: self.switch_tab(self.current_tab),
        ).pack(side="right")

        # Sub-navigation bar
        nav = ctk.CTkFrame(self.container, fg_color=WHITE, corner_radius=12, border_width=1, border_color=BORDER)
        nav.pack(fill="x", pady=(0, 12))
        self.tab_buttons = {}
        for key, label in (
            ("smart", "Smart Revision"),
            ("schedule", "Revision Schedule"),
            ("notifications", "Notifications"),
            ("history", "Revision History"),
        ):
            btn = ctk.CTkButton(
                nav,
                text=label,
                height=36,
                corner_radius=8,
                font=("Arial", 13, "bold"),
                command=lambda k=key: self.switch_tab(k),
            )
            btn.pack(side="left", padx=6, pady=6)
            self.tab_buttons[key] = btn

        self.banner_holder = ctk.CTkFrame(self.container, fg_color="transparent")
        self.banner_holder.pack(fill="x")

        self.body = ctk.CTkScrollableFrame(self.container, fg_color="transparent")
        self.body.pack(fill="both", expand=True)

        self.switch_tab(self.current_tab)

    def _update_tab_styles(self):
        for key, btn in self.tab_buttons.items():
            if key == self.current_tab:
                btn.configure(fg_color=PURPLE, text_color=WHITE, hover_color=DARK_PURPLE)
            else:
                btn.configure(fg_color="transparent", text_color=MUTED, hover_color=LIGHT_PURPLE)

    def switch_tab(self, tab_key):
        self.current_tab = tab_key
        self._update_tab_styles()
        self._clear_banner()
        self._clear_body()

        if self.api_client is None:
            return

        if tab_key == "smart":
            self.load_smart_revision()
        elif tab_key == "schedule":
            self.load_schedule()
        elif tab_key == "notifications":
            self.load_notifications()
        elif tab_key == "history":
            self.load_history()

    def _clear_body(self):
        if hasattr(self, "body") and self.body.winfo_exists():
            for w in self.body.winfo_children():
                w.destroy()

    def _clear_banner(self):
        if hasattr(self, "banner_holder") and self.banner_holder.winfo_exists():
            for w in self.banner_holder.winfo_children():
                w.destroy()

    def show_banner(self, message, kind="error"):
        if not self.winfo_exists() or not hasattr(self, "banner_holder"):
            return
        self._clear_banner()
        bg_c = DANGER_BG if kind == "error" else LIGHT_PURPLE
        fg_c = DANGER if kind == "error" else PURPLE
        bar = ctk.CTkFrame(self.banner_holder, fg_color=bg_c, corner_radius=10, border_width=1, border_color=BORDER)
        bar.pack(fill="x", pady=(0, 8))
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
    # 1. SMART REVISION (PRIORITY RANKING)
    # ==================================================================

    def load_smart_revision(self):
        ctk.CTkLabel(self.body, text="Calculating smart revision priorities...", font=("Arial", 13), text_color=MUTED).pack(
            pady=30
        )
        run_async(self, self.api_client.get_smart_revision_topics, self._on_smart_loaded)

    def _on_smart_loaded(self, res):
        if not self.winfo_exists() or not self.body.winfo_exists():
            return
        self._clear_body()
        if not res.get("ok"):
            self._handle_error(res, "Failed to load smart revision recommendations.")
            return

        topics = res["data"].get("topics") or []
        ready_topics = [t for t in topics if t.get("available_questions", 0) > 0]

        if not ready_topics:
            empty = ctk.CTkFrame(self.body, fg_color=WHITE, corner_radius=14, border_width=1, border_color=BORDER)
            empty.pack(fill="x", pady=14)
            ctk.CTkLabel(
                empty,
                text="No topics with questions ready for Smart Revision yet.",
                font=("Arial", 16, "bold"),
                text_color=TEXT,
            ).pack(pady=(26, 6))
            ctk.CTkLabel(
                empty,
                text="Add questions via Question Bank (Notes PDF) or Subjects (Question Bank PDF) to enable smart recommendations.",
                font=("Arial", 13),
                text_color=MUTED,
                wraplength=650,
            ).pack(pady=(0, 26))
            return

        top_topic = ready_topics[0]
        acc = float(top_topic.get("overall_accuracy", 0.0))
        prio = top_topic.get("revision_priority", "MEDIUM")
        prio_col = DANGER if prio == "HIGH" else (WARNING if prio == "MEDIUM" else SUCCESS)

        if acc < 50:
            reason = f"Your accuracy is {acc:.1f}% (below 50%). Revising this topic now will strengthen weak areas."
        elif acc < 75:
            reason = f"Your accuracy is {acc:.1f}%. Targeted practice will push this topic toward mastery."
        else:
            reason = "Selected to reinforce and maintain your strong recall."

        # Recommended Topic Hero Card
        hero = ctk.CTkFrame(self.body, fg_color=WHITE, corner_radius=16, border_width=1, border_color=BORDER)
        hero.pack(fill="x", pady=(4, 14))

        top_strip = ctk.CTkFrame(hero, fg_color=PURPLE, corner_radius=12)
        top_strip.pack(fill="x", padx=16, pady=(16, 12))
        ctk.CTkLabel(
            top_strip,
            text=f"RECOMMENDED NEXT: {top_topic['subject_name']}  •  {top_topic['topic_name']}",
            font=("Arial", 16, "bold"),
            text_color=WHITE,
        ).pack(side="left", padx=16, pady=12)
        ctk.CTkLabel(
            top_strip,
            text=f"Priority Score: {top_topic.get('priority_score', 0)}/100 ({prio})",
            font=("Arial", 12, "bold"),
            text_color="#E7E1FF",
        ).pack(side="right", padx=16)

        kpi_strip = ctk.CTkFrame(hero, fg_color="transparent")
        kpi_strip.pack(fill="x", padx=16, pady=(0, 10))
        for label, val, col in (
            ("Overall Accuracy", f"{acc:.1f}%", prio_col),
            ("Performance Level", top_topic.get("performance_level", "NOT_ATTEMPTED"), TEXT),
            ("Priority", prio, prio_col),
            ("Available Questions", str(top_topic.get("available_questions", 0)), PURPLE),
        ):
            box = ctk.CTkFrame(kpi_strip, fg_color=BG, corner_radius=10)
            box.pack(side="left", fill="both", expand=True, padx=4)
            ctk.CTkLabel(box, text=label, font=("Arial", 11, "bold"), text_color=MUTED).pack(anchor="w", padx=12, pady=(8, 0))
            ctk.CTkLabel(box, text=val, font=("Arial", 18, "bold"), text_color=col).pack(anchor="w", padx=12, pady=(0, 8))

        ctk.CTkLabel(
            hero,
            text=f"Why this topic?  {reason}",
            font=("Arial", 12),
            text_color=TEXT,
            fg_color=LIGHT_PURPLE,
            corner_radius=10,
            padx=14,
            pady=10,
            wraplength=760,
            justify="left",
        ).pack(fill="x", padx=16, pady=(0, 12))

        ctk.CTkButton(
            hero,
            text="▶  Start Smart Revision",
            height=40,
            fg_color=PURPLE,
            hover_color=DARK_PURPLE,
            font=("Arial", 14, "bold"),
            command=lambda t=top_topic: self.start_topic_revision(t["topic_id"], t["subject_name"], t["topic_name"], mode="SCHEDULED"),
        ).pack(anchor="e", padx=16, pady=(0, 16))

        # Ranked List of All Topics
        ctk.CTkLabel(
            self.body,
            text="Priority-Ranked Topics",
            font=("Arial", 18, "bold"),
            text_color=TEXT,
        ).pack(anchor="w", pady=(6, 8))

        for t in ready_topics:
            t_prio = t.get("revision_priority", "LOW")
            t_col = DANGER if t_prio == "HIGH" else (WARNING if t_prio == "MEDIUM" else SUCCESS)
            card = ctk.CTkFrame(self.body, fg_color=WHITE, corner_radius=12, border_width=1, border_color=BORDER)
            card.pack(fill="x", pady=4)

            info = ctk.CTkFrame(card, fg_color="transparent")
            info.pack(side="left", padx=16, pady=10)
            ctk.CTkLabel(
                info,
                text=f"{t['topic_name']}  ({t['subject_name']})",
                font=("Arial", 14, "bold"),
                text_color=TEXT,
            ).pack(anchor="w")
            ctk.CTkLabel(
                info,
                text=f"Accuracy: {t.get('overall_accuracy', 0)}%  •  Score: {t.get('priority_score', 0)}/100  •  {t.get('available_questions', 0)} questions",
                font=("Arial", 12),
                text_color=MUTED,
            ).pack(anchor="w")

            ctk.CTkButton(
                card,
                text="Revise →",
                width=95,
                height=32,
                fg_color=LIGHT_PURPLE,
                text_color=PURPLE,
                hover_color="#DCD4FF",
                font=("Arial", 12, "bold"),
                command=lambda item=t: self.start_topic_revision(
                    item["topic_id"], item["subject_name"], item["topic_name"], mode="SCHEDULED"
                ),
            ).pack(side="right", padx=14)

            ctk.CTkLabel(
                card,
                text=t_prio,
                font=("Arial", 11, "bold"),
                text_color=WHITE,
                fg_color=t_col,
                corner_radius=6,
                padx=8,
                pady=3,
            ).pack(side="right", padx=4)

    # ==================================================================
    # 2. REVISION SCHEDULE
    # ==================================================================

    def load_schedule(self):
        ctk.CTkLabel(self.body, text="Loading revision schedule...", font=("Arial", 13), text_color=MUTED).pack(pady=30)
        run_async(self, self.api_client.get_revision_schedule, self._on_schedule_loaded)

    def _on_schedule_loaded(self, res):
        if not self.winfo_exists() or not self.body.winfo_exists():
            return
        self._clear_body()
        if not res.get("ok"):
            self._handle_error(res, "Failed to load revision schedule.")
            return

        data = res["data"]
        due_topics = data.get("due_topics") or []
        overdue_topics = [t for t in due_topics if t.get("status") == "OVERDUE"]
        due_today_topics = [t for t in due_topics if t.get("status") != "OVERDUE"]
        upcoming_topics = data.get("upcoming_topics") or []
        unscheduled_topics = data.get("unscheduled_topics") or []

        # Summary Cards
        summary = ctk.CTkFrame(self.body, fg_color="transparent")
        summary.pack(fill="x", pady=(4, 12))
        for title, count, col in (
            ("Overdue", len(overdue_topics), DANGER),
            ("Due Today", len(due_today_topics), WARNING),
            ("Upcoming", len(upcoming_topics), SUCCESS),
            ("Not Scheduled", len(unscheduled_topics), MUTED),
        ):
            card = ctk.CTkFrame(summary, fg_color=WHITE, corner_radius=12, border_width=1, border_color=BORDER)
            card.pack(side="left", fill="both", expand=True, padx=4)
            ctk.CTkLabel(card, text=str(count), font=("Arial", 24, "bold"), text_color=col).pack(pady=(12, 2))
            ctk.CTkLabel(card, text=title, font=("Arial", 12, "bold"), text_color=MUTED).pack(pady=(0, 12))

        self._render_schedule_group("Overdue", overdue_topics, DANGER, "No overdue topics.")
        self._render_schedule_group("Due Today", due_today_topics, WARNING, "No topics due today.")
        self._render_schedule_group("Upcoming", upcoming_topics, SUCCESS, "No upcoming revisions scheduled.")
        self._render_schedule_group("Not Scheduled", unscheduled_topics, MUTED, "All topics have a revision schedule.")

    def _render_schedule_group(self, title, items, badge_col, empty_msg):
        ctk.CTkLabel(self.body, text=f"{title} ({len(items)})", font=("Arial", 17, "bold"), text_color=TEXT).pack(
            anchor="w", pady=(12, 6)
        )
        if not items:
            empty = ctk.CTkFrame(self.body, fg_color=WHITE, corner_radius=10, border_width=1, border_color=BORDER)
            empty.pack(fill="x", pady=3)
            ctk.CTkLabel(empty, text=empty_msg, font=("Arial", 12), text_color=MUTED).pack(anchor="w", padx=16, pady=12)
            return

        for item in items:
            card = ctk.CTkFrame(self.body, fg_color=WHITE, corner_radius=12, border_width=1, border_color=BORDER)
            card.pack(fill="x", pady=4)

            info = ctk.CTkFrame(card, fg_color="transparent")
            info.pack(side="left", padx=16, pady=10)
            ctk.CTkLabel(info, text=f"{item['topic_name']} ({item['subject_name']})", font=("Arial", 14, "bold"), text_color=TEXT).pack(
                anchor="w"
            )

            next_date = str(item.get("next_revision_at") or "")[:10] or "Not scheduled"
            avail = item.get("available_questions", 0)
            ctk.CTkLabel(
                info,
                text=f"Next Revision: {next_date}  •  Interval: {item.get('revision_interval_days', 0)}d  •  {avail} question(s)",
                font=("Arial", 12),
                text_color=MUTED,
            ).pack(anchor="w")

            ctk.CTkButton(
                card,
                text="Revise Now →",
                width=115,
                height=32,
                fg_color=PURPLE,
                hover_color=DARK_PURPLE,
                font=("Arial", 12, "bold"),
                command=lambda it=item: self.start_topic_revision(
                    it["topic_id"], it["subject_name"], it["topic_name"], mode="SCHEDULED"
                ),
            ).pack(side="right", padx=14)

            ctk.CTkLabel(
                card,
                text=item.get("status", ""),
                font=("Arial", 10, "bold"),
                text_color=WHITE,
                fg_color=badge_col,
                corner_radius=6,
                padx=8,
                pady=3,
            ).pack(side="right", padx=4)

    # ==================================================================
    # 3. NOTIFICATIONS
    # ==================================================================

    def load_notifications(self):
        ctk.CTkLabel(self.body, text="Loading notifications...", font=("Arial", 13), text_color=MUTED).pack(pady=30)
        run_async(self, self.api_client.get_revision_notifications, self._on_notifications_loaded)

    def _on_notifications_loaded(self, res):
        if not self.winfo_exists() or not self.body.winfo_exists():
            return
        self._clear_body()
        if not res.get("ok"):
            self._handle_error(res, "Failed to load notifications.")
            return

        data = res["data"]
        counts = data.get("counts") or {}
        notifications = data.get("notifications") or []

        summary = ctk.CTkFrame(self.body, fg_color="transparent")
        summary.pack(fill="x", pady=(4, 12))
        for label, val, col in (
            ("Overdue", counts.get("overdue_count", 0), DANGER),
            ("Due Today", counts.get("due_today_count", 0), WARNING),
            ("Upcoming (7d)", counts.get("upcoming_count", 0), SUCCESS),
        ):
            card = ctk.CTkFrame(summary, fg_color=WHITE, corner_radius=12, border_width=1, border_color=BORDER)
            card.pack(side="left", fill="both", expand=True, padx=4)
            ctk.CTkLabel(card, text=str(val), font=("Arial", 24, "bold"), text_color=col).pack(pady=(12, 2))
            ctk.CTkLabel(card, text=label, font=("Arial", 12, "bold"), text_color=MUTED).pack(pady=(0, 12))

        if not notifications:
            empty = ctk.CTkFrame(self.body, fg_color=WHITE, corner_radius=12, border_width=1, border_color=BORDER)
            empty.pack(fill="x", pady=10)
            ctk.CTkLabel(
                empty,
                text="You're all caught up! No overdue, due-today, or upcoming alerts.",
                font=("Arial", 14, "bold"),
                text_color=SUCCESS,
            ).pack(pady=24)
            return

        for item in notifications:
            ntype = item.get("type")
            b_col = DANGER if ntype == "OVERDUE" else (WARNING if ntype == "DUE_TODAY" else SUCCESS)
            card = ctk.CTkFrame(self.body, fg_color=WHITE, corner_radius=12, border_width=1, border_color=BORDER)
            card.pack(fill="x", pady=5)

            left = ctk.CTkFrame(card, fg_color="transparent")
            left.pack(side="left", fill="both", expand=True, padx=16, pady=12)

            ctk.CTkLabel(left, text=item.get("title", ""), font=("Arial", 14, "bold"), text_color=b_col).pack(anchor="w")
            ctk.CTkLabel(
                left,
                text=item.get("message", ""),
                font=("Arial", 12),
                text_color=TEXT,
                wraplength=650,
                justify="left",
            ).pack(anchor="w", pady=(2, 0))

            ctk.CTkButton(
                card,
                text="Revise Now →",
                width=115,
                height=34,
                fg_color=PURPLE,
                hover_color=DARK_PURPLE,
                font=("Arial", 12, "bold"),
                command=lambda it=item: self.start_topic_revision(
                    it["topic_id"], it["subject_name"], it["topic_name"], mode="SCHEDULED"
                ),
            ).pack(side="right", padx=16)

    # ==================================================================
    # 4. REVISION HISTORY & SESSION DETAILS
    # ==================================================================

    def load_history(self):
        ctk.CTkLabel(self.body, text="Loading revision history...", font=("Arial", 13), text_color=MUTED).pack(pady=30)
        run_async(self, self.api_client.get_revision_history, self._on_history_loaded)

    def _on_history_loaded(self, res):
        if not self.winfo_exists() or not self.body.winfo_exists():
            return
        self._clear_body()
        if not res.get("ok"):
            self._handle_error(res, "Failed to load revision history.")
            return

        self.all_history = res["data"].get("history") or []

        filter_bar = ctk.CTkFrame(self.body, fg_color=WHITE, corner_radius=12, border_width=1, border_color=BORDER)
        filter_bar.pack(fill="x", pady=(4, 10))
        f_inner = ctk.CTkFrame(filter_bar, fg_color="transparent")
        f_inner.pack(fill="x", padx=14, pady=10)

        self.hist_search = ctk.CTkEntry(f_inner, placeholder_text="Search by topic or subject...", height=34)
        self.hist_search.pack(side="left", fill="x", expand=True, padx=(0, 10))
        self.hist_search.bind("<KeyRelease>", lambda _e: self._render_history_rows())

        self.hist_mode_var = ctk.StringVar(value="All Modes")
        ctk.CTkOptionMenu(
            f_inner,
            values=["All Modes", "Topic Practice", "Scheduled", "Mixed"],
            variable=self.hist_mode_var,
            width=155,
            height=34,
            fg_color=LIGHT_PURPLE,
            text_color=PURPLE,
            button_color="#DCD4FF",
            command=lambda _c: self._render_history_rows(),
        ).pack(side="left")

        self.hist_list_frame = ctk.CTkFrame(self.body, fg_color="transparent")
        self.hist_list_frame.pack(fill="x")
        self._render_history_rows()

    def _render_history_rows(self):
        for w in self.hist_list_frame.winfo_children():
            w.destroy()

        query = self.hist_search.get().strip().lower()
        mode_choice = self.hist_mode_var.get()

        filtered = []
        for sess in self.all_history:
            topic_txt = (sess.get("topic_name") or "").lower()
            subj_txt = (sess.get("subject_name") or "").lower()
            mode_disp = (sess.get("revision_mode") or "").replace("_", " ").title()
            if query and query not in topic_txt and query not in subj_txt:
                continue
            if mode_choice != "All Modes" and mode_disp != mode_choice:
                continue
            filtered.append(sess)

        if not filtered:
            ctk.CTkLabel(self.hist_list_frame, text="No matching revision sessions found.", font=("Arial", 14), text_color=MUTED).pack(
                pady=30
            )
            return

        for sess in filtered:
            card = ctk.CTkFrame(self.hist_list_frame, fg_color=WHITE, corner_radius=12, border_width=1, border_color=BORDER)
            card.pack(fill="x", pady=5)

            info = ctk.CTkFrame(card, fg_color="transparent")
            info.pack(side="left", padx=18, pady=12)

            mode_title = (sess.get("revision_mode") or "").replace("_", " ").title()
            date_str = str(sess.get("date") or "").replace("T", " ")[:19]
            ctk.CTkLabel(
                info,
                text=f"Session #{sess['session_id']}  •  {sess.get('topic_name', '')}",
                font=("Arial", 15, "bold"),
                text_color=PURPLE,
            ).pack(anchor="w")
            ctk.CTkLabel(
                info,
                text=(
                    f"{mode_title}  •  {sess.get('status', '')}  •  "
                    f"Score: {sess.get('correct_answers', 0)}/{sess.get('total_questions', 0)} ({sess.get('accuracy', 0)}%)  •  "
                    f"{date_str}"
                ),
                font=("Arial", 12),
                text_color=MUTED,
            ).pack(anchor="w", pady=(2, 0))

            ctk.CTkButton(
                card,
                text="View Details →",
                width=120,
                height=34,
                fg_color=LIGHT_PURPLE,
                text_color=PURPLE,
                hover_color="#DCD4FF",
                font=("Arial", 12, "bold"),
                command=lambda sid=sess["session_id"]: self.open_session_details(sid),
            ).pack(side="right", padx=16)

    def open_session_details(self, session_id):
        self._clear_body()
        ctk.CTkButton(
            self.body,
            text="← Back to History",
            width=140,
            height=34,
            fg_color=LIGHT_PURPLE,
            text_color=PURPLE,
            hover_color="#DCD4FF",
            command=lambda: self.switch_tab("history"),
        ).pack(anchor="w", pady=(4, 10))
        ctk.CTkLabel(self.body, text=f"Loading Session #{session_id} details...", font=("Arial", 13), text_color=MUTED).pack(
            pady=24
        )
        run_async(
            self,
            lambda: self.api_client.get_revision_session_details(session_id),
            lambda res: self._on_session_details_loaded(session_id, res),
        )

    def _on_session_details_loaded(self, session_id, res):
        if not self.winfo_exists() or not self.body.winfo_exists():
            return
        self._clear_body()

        ctk.CTkButton(
            self.body,
            text="← Back to History",
            width=140,
            height=34,
            fg_color=LIGHT_PURPLE,
            text_color=PURPLE,
            hover_color="#DCD4FF",
            command=lambda: self.switch_tab("history"),
        ).pack(anchor="w", pady=(4, 10))

        if not res.get("ok"):
            self._handle_error(res, "Failed to load session details.")
            return

        questions = res["data"].get("questions") or []
        total = len(questions)
        correct = sum(1 for q in questions if q.get("is_correct"))
        acc = (correct / total * 100) if total > 0 else 0.0

        ctk.CTkLabel(
            self.body,
            text=f"Session #{session_id} Details  •  {correct}/{total} Correct ({acc:.1f}%)",
            font=("Arial", 20, "bold"),
            text_color=TEXT,
        ).pack(anchor="w", pady=(2, 12))

        if not questions:
            ctk.CTkLabel(self.body, text="No answer attempts recorded for this session.", font=("Arial", 13), text_color=MUTED).pack(
                pady=20
            )
            return

        for idx, q in enumerate(questions, start=1):
            card = ctk.CTkFrame(self.body, fg_color=WHITE, corner_radius=12, border_width=1, border_color=BORDER)
            card.pack(fill="x", pady=5)
            is_ok = q.get("is_correct")
            st_col = SUCCESS if is_ok else DANGER
            st_txt = "Correct" if is_ok else "Incorrect"

            ctk.CTkLabel(
                card,
                text=f"Q{idx}: {q.get('question_text', '')}",
                font=("Arial", 14, "bold"),
                text_color=TEXT,
                wraplength=760,
                justify="left",
            ).pack(anchor="w", padx=16, pady=(12, 4))
            ctk.CTkLabel(
                card,
                text=f"{st_txt}  •  Your Answer: {q.get('selected_answer')}  •  Correct: {q.get('correct_answer')}  •  Time: {q.get('time_taken', 0)}s",
                font=("Arial", 12, "bold"),
                text_color=st_col,
            ).pack(anchor="w", padx=16, pady=(0, 4))
            ctk.CTkLabel(
                card,
                text=f"Explanation: {q.get('explanation') or 'No explanation available.'}",
                font=("Arial", 12),
                text_color=MUTED,
                wraplength=760,
                justify="left",
            ).pack(anchor="w", padx=16, pady=(0, 12))

    # ==================================================================
    # LAUNCH QUIZ RUNNER FROM SCHEDULE / SMART REVISION / NOTIFICATIONS
    # ==================================================================

    def start_topic_revision(self, topic_id, subject_name, topic_name, mode="SCHEDULED"):
        self.show_banner(f"Starting revision for '{topic_name}'...", kind="info")

        def _launch():
            q_res = self.api_client.get_revision_questions(topic_id=topic_id)
            if not q_res.get("ok"):
                return q_res
            questions = q_res["data"].get("questions") or []
            if not questions:
                return {"ok": False, "error": "This topic has no active questions yet. Add questions first."}
            s_res = self.api_client.start_revision_session(
                mode,
                topic_id=topic_id,
                subject_name=subject_name,
            )
            if not s_res.get("ok"):
                return s_res
            return {"ok": True, "questions": questions, "session": s_res["data"]["session"]}

        run_async(
            self,
            _launch,
            lambda res: self._mount_quiz(res, f"Smart Revision • {topic_name}", f"Subject: {subject_name}"),
        )

    def _mount_quiz(self, res, mode_label, subtitle=None):
        if not self.winfo_exists():
            return
        if not res.get("ok"):
            self._handle_error(res, "Could not start revision session.")
            return

        for w in self.container.winfo_children():
            w.destroy()
        self.quiz_runner = QuizRunnerFrame(
            self.container,
            api_client=self.api_client,
            questions=res["questions"],
            session_id=res["session"]["session_id"],
            mode_label=mode_label,
            subtitle=subtitle,
            on_exit=self._render_shell,
            on_auth_expired=self.on_auth_expired,
        )
        self.quiz_runner.pack(fill="both", expand=True)
