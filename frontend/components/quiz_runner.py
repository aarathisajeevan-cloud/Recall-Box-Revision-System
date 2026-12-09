"""Reusable interactive Quiz Runner for Tests and Revision sessions."""

import time
import customtkinter as ctk

from components.question_dialogs import (
    normalize_ui_question_type,
    options_to_dict,
    resolve_answer_display,
)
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


def _fmt_elapsed(seconds):
    secs = max(0, int(seconds))
    return f"{secs // 60:02d}:{secs % 60:02d}"


class QuizRunnerFrame(ctk.CTkFrame):
    """Interactive quiz player supporting MCQ, True/False, navigation, timers, and session summary."""

    def __init__(
        self,
        parent,
        *,
        api_client,
        questions,
        session_id,
        mode_label,
        on_exit,
        on_auth_expired=None,
        subtitle=None,
    ):
        super().__init__(parent, fg_color=BG, corner_radius=0)
        self.api_client = api_client
        self.questions = list(questions or [])
        self.session_id = session_id
        self.mode_label = mode_label
        self.subtitle = subtitle
        self.on_exit = on_exit
        self.on_auth_expired = on_auth_expired

        self.current_index = 0
        self.submissions = {}  # question_id -> dict(selected_answer, is_correct, correct_answer, time_taken)
        self.draft_answers = {}  # question_id -> str
        self.session_start_ts = time.time()
        self.question_start_ts = time.time()
        self.is_submitting = False
        self.is_completing = False
        self.completed = False
        self._timer_after_id = None

        self.selected_var = ctk.StringVar(value="")

        self._build_shell()
        self.render_question()
        self._tick_timer()

    def _build_shell(self):
        # Top Header Bar
        top_bar = ctk.CTkFrame(self, fg_color=WHITE, corner_radius=14, border_width=1, border_color=BORDER)
        top_bar.pack(fill="x", padx=22, pady=(16, 10))

        left_info = ctk.CTkFrame(top_bar, fg_color="transparent")
        left_info.pack(side="left", padx=18, pady=12)

        ctk.CTkLabel(
            left_info,
            text=self.mode_label,
            font=("Arial", 18, "bold"),
            text_color=PURPLE,
        ).pack(anchor="w")

        if self.subtitle:
            ctk.CTkLabel(
                left_info,
                text=self.subtitle,
                font=("Arial", 12),
                text_color=MUTED,
            ).pack(anchor="w")

        right_controls = ctk.CTkFrame(top_bar, fg_color="transparent")
        right_controls.pack(side="right", padx=18, pady=12)

        self.timer_label = ctk.CTkLabel(
            right_controls,
            text="Session 00:00  •  Question 00:00",
            font=("Arial", 12, "bold"),
            text_color=TEXT,
            fg_color=LIGHT_PURPLE,
            corner_radius=8,
            padx=12,
            pady=6,
        )
        self.timer_label.pack(side="left", padx=(0, 10))

        self.finish_btn = ctk.CTkButton(
            right_controls,
            text="Finish Session",
            height=34,
            fg_color=PURPLE,
            hover_color=DARK_PURPLE,
            font=("Arial", 12, "bold"),
            command=self.finish_session,
        )
        self.finish_btn.pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            right_controls,
            text="Exit",
            width=70,
            height=34,
            fg_color=LIGHT_PURPLE,
            text_color=PURPLE,
            hover_color="#DCD4FF",
            command=self._exit_runner,
        ).pack(side="left")

        # Question Navigation Strip
        self.nav_strip = ctk.CTkScrollableFrame(
            self,
            fg_color=WHITE,
            corner_radius=12,
            border_width=1,
            border_color=BORDER,
            height=46,
            orientation="horizontal",
        )
        self.nav_strip.pack(fill="x", padx=22, pady=(0, 10))

        # Main Body Area
        self.body = ctk.CTkScrollableFrame(self, fg_color="transparent")
        self.body.pack(fill="both", expand=True, padx=22, pady=(0, 14))

    def _tick_timer(self):
        if not self.winfo_exists() or self.completed:
            return
        sess_elapsed = _fmt_elapsed(time.time() - self.session_start_ts)
        q_elapsed = _fmt_elapsed(time.time() - self.question_start_ts)
        if hasattr(self, "timer_label") and self.timer_label.winfo_exists():
            q = self.questions[self.current_index] if self.questions else None
            if q and q["question_id"] in self.submissions:
                recorded = _fmt_elapsed(self.submissions[q["question_id"]]["time_taken"])
                self.timer_label.configure(text=f"Session {sess_elapsed}  •  Recorded {recorded}")
            else:
                self.timer_label.configure(text=f"Session {sess_elapsed}  •  Question {q_elapsed}")
        self._timer_after_id = self.after(1000, self._tick_timer)

    def _exit_runner(self):
        self.completed = True
        if self._timer_after_id:
            try:
                self.after_cancel(self._timer_after_id)
            except Exception:
                pass
        if self.on_exit:
            self.on_exit()

    def _render_nav_pills(self):
        for w in self.nav_strip.winfo_children():
            w.destroy()

        for idx, q in enumerate(self.questions):
            qid = q["question_id"]
            sub = self.submissions.get(qid)
            is_curr = idx == self.current_index

            if is_curr:
                fg, tc = PURPLE, WHITE
            elif sub is not None:
                if sub["is_correct"]:
                    fg, tc = SUCCESS_BG, SUCCESS
                else:
                    fg, tc = DANGER_BG, DANGER
            else:
                fg, tc = BG, MUTED

            ctk.CTkButton(
                self.nav_strip,
                text=f"Q{idx + 1}",
                width=46,
                height=30,
                corner_radius=8,
                fg_color=fg,
                text_color=tc,
                hover_color="#DCD4FF" if not is_curr else DARK_PURPLE,
                font=("Arial", 12, "bold"),
                command=lambda i=idx: self.go_to_question(i),
            ).pack(side="left", padx=4, pady=4)

    def go_to_question(self, index):
        if self.is_submitting or self.completed or not (0 <= index < len(self.questions)):
            return
        # Save current draft selection before switching
        curr_q = self.questions[self.current_index]
        if curr_q["question_id"] not in self.submissions:
            draft = self._read_current_input()
            if draft:
                self.draft_answers[curr_q["question_id"]] = draft

        self.current_index = index
        self.question_start_ts = time.time()
        self.render_question()

    def _read_current_input(self):
        q = self.questions[self.current_index]
        q_type = normalize_ui_question_type(q.get("question_type"))
        if q_type == "SHORT_ANSWER" and hasattr(self, "short_answer_entry") and self.short_answer_entry.winfo_exists():
            return self.short_answer_entry.get().strip()
        return self.selected_var.get().strip()

    def render_question(self):
        if not self.winfo_exists():
            return
        self._render_nav_pills()

        for w in self.body.winfo_children():
            w.destroy()

        if not self.questions:
            ctk.CTkLabel(
                self.body,
                text="No questions available for this session.",
                font=("Arial", 15),
                text_color=MUTED,
            ).pack(pady=40)
            return

        q = self.questions[self.current_index]
        qid = q["question_id"]
        sub = self.submissions.get(qid)
        q_type = normalize_ui_question_type(q.get("question_type"))

        # Progress & Priority Header
        meta_row = ctk.CTkFrame(self.body, fg_color="transparent")
        meta_row.pack(fill="x", pady=(4, 8))

        ctk.CTkLabel(
            meta_row,
            text=f"Question {self.current_index + 1} of {len(self.questions)}   •   Answered: {len(self.submissions)}/{len(self.questions)}",
            font=("Arial", 15, "bold"),
            text_color=TEXT,
        ).pack(side="left")

        priority = q.get("priority", "NORMAL")
        prio_colors = {
            "HIGH": (DANGER_BG, DANGER),
            "MEDIUM": ("#FFF5E8", WARNING),
            "LOW": (SUCCESS_BG, SUCCESS),
            "NORMAL": (LIGHT_PURPLE, PURPLE),
        }
        p_bg, p_fg = prio_colors.get(priority, (LIGHT_PURPLE, PURPLE))
        ctk.CTkLabel(
            meta_row,
            text=f"{priority} PRIORITY (Score: {q.get('priority_score', 0)})",
            font=("Arial", 11, "bold"),
            fg_color=p_bg,
            text_color=p_fg,
            corner_radius=8,
            padx=10,
            pady=4,
        ).pack(side="right")

        topic_label = q.get("topic_name") or q.get("subject_name") or ""
        if topic_label:
            ctk.CTkLabel(
                self.body,
                text=f"Topic: {topic_label}  •  Difficulty: {q.get('difficulty', 'Medium')}  •  {q.get('priority_reason', '')}",
                font=("Arial", 12),
                text_color=MUTED,
            ).pack(anchor="w", pady=(0, 8))

        # Question Card
        q_card = ctk.CTkFrame(self.body, fg_color=WHITE, corner_radius=15, border_width=1, border_color=BORDER)
        q_card.pack(fill="x", pady=6)

        ctk.CTkLabel(
            q_card,
            text=q.get("question_text", ""),
            font=("Arial", 17, "bold"),
            text_color=TEXT,
            wraplength=780,
            justify="left",
        ).pack(anchor="w", padx=24, pady=(20, 14))

        initial_val = sub["selected_answer"] if sub else self.draft_answers.get(qid, "")
        self.selected_var.set(initial_val)
        option_state = "disabled" if sub is not None else "normal"

        if q_type == "MCQ":
            opts = options_to_dict(q.get("options_json"), q_type)
            for letter, opt_text in opts.items():
                ctk.CTkRadioButton(
                    q_card,
                    text=f"{letter}. {opt_text}",
                    variable=self.selected_var,
                    value=letter,
                    font=("Arial", 14),
                    text_color=TEXT,
                    fg_color=PURPLE,
                    state=option_state,
                ).pack(anchor="w", padx=32, pady=7)
        elif q_type == "TRUE_FALSE":
            for letter, val in (("A", "True"), ("B", "False")):
                ctk.CTkRadioButton(
                    q_card,
                    text=f"{letter}. {val}",
                    variable=self.selected_var,
                    value=val,
                    font=("Arial", 14),
                    text_color=TEXT,
                    fg_color=PURPLE,
                    state=option_state,
                ).pack(anchor="w", padx=32, pady=7)
        else:
            self.short_answer_entry = ctk.CTkEntry(
                q_card,
                placeholder_text="Type your answer...",
                height=38,
                border_color="#DDD6F2",
            )
            self.short_answer_entry.pack(fill="x", padx=32, pady=10)
            if initial_val:
                self.short_answer_entry.insert(0, initial_val)
            if sub is not None:
                self.short_answer_entry.configure(state="disabled")

        ctk.CTkLabel(q_card, text="", height=8).pack()

        # Inline feedback or validation label
        self.feedback_box = ctk.CTkFrame(self.body, fg_color="transparent")
        self.feedback_box.pack(fill="x", pady=(6, 4))

        if sub is not None:
            self._render_submission_feedback(q, sub)

        # Action & Navigation Bar
        action_bar = ctk.CTkFrame(self.body, fg_color="transparent")
        action_bar.pack(fill="x", pady=(10, 14))

        ctk.CTkButton(
            action_bar,
            text="← Previous",
            width=110,
            height=38,
            fg_color=LIGHT_PURPLE,
            text_color=PURPLE,
            hover_color="#DCD4FF",
            state="normal" if self.current_index > 0 else "disabled",
            command=lambda: self.go_to_question(self.current_index - 1),
        ).pack(side="left")

        if sub is None:
            self.submit_btn = ctk.CTkButton(
                action_bar,
                text="Submit Answer",
                width=165,
                height=40,
                fg_color=PURPLE,
                hover_color=DARK_PURPLE,
                font=("Arial", 13, "bold"),
                command=self.submit_current_answer,
            )
            self.submit_btn.pack(side="left", padx=12)

        if self.current_index + 1 < len(self.questions):
            ctk.CTkButton(
                action_bar,
                text="Next →",
                width=110,
                height=38,
                fg_color=PURPLE if sub is not None else LIGHT_PURPLE,
                text_color=WHITE if sub is not None else PURPLE,
                hover_color=DARK_PURPLE if sub is not None else "#DCD4FF",
                command=lambda: self.go_to_question(self.current_index + 1),
            ).pack(side="right")
        else:
            ctk.CTkButton(
                action_bar,
                text="Finish & View Summary",
                width=185,
                height=40,
                fg_color=SUCCESS if len(self.submissions) == len(self.questions) else PURPLE,
                hover_color="#1A6E43" if len(self.submissions) == len(self.questions) else DARK_PURPLE,
                font=("Arial", 13, "bold"),
                command=self.finish_session,
            ).pack(side="right")

    def _render_submission_feedback(self, question, sub):
        for w in self.feedback_box.winfo_children():
            w.destroy()

        is_ok = sub["is_correct"]
        bg_c = SUCCESS_BG if is_ok else DANGER_BG
        fg_c = SUCCESS if is_ok else DANGER
        status_text = "Correct Answer!" if is_ok else "Incorrect Answer"

        card = ctk.CTkFrame(self.feedback_box, fg_color=bg_c, corner_radius=12, border_width=1, border_color=BORDER)
        card.pack(fill="x", pady=4)

        ctk.CTkLabel(card, text=status_text, font=("Arial", 16, "bold"), text_color=fg_c).pack(
            anchor="w", padx=18, pady=(12, 4)
        )
        ctk.CTkLabel(
            card,
            text=f"Your Answer: {sub['selected_answer']}   •   Correct Answer: {resolve_answer_display(question)}   •   Time: {sub['time_taken']:.1f}s",
            font=("Arial", 13, "bold"),
            text_color=TEXT,
        ).pack(anchor="w", padx=18, pady=(0, 4))

        expl = question.get("explanation") or "No explanation available."
        ctk.CTkLabel(
            card,
            text=f"Explanation: {expl}",
            font=("Arial", 12),
            text_color=TEXT,
            wraplength=760,
            justify="left",
        ).pack(anchor="w", padx=18, pady=(2, 12))

    def _show_inline_error(self, message):
        for w in self.feedback_box.winfo_children():
            w.destroy()
        ctk.CTkLabel(self.feedback_box, text=message, font=("Arial", 12, "bold"), text_color=DANGER).pack(
            anchor="w", pady=4
        )

    def submit_current_answer(self):
        if self.is_submitting or self.completed:
            return
        q = self.questions[self.current_index]
        qid = q["question_id"]
        if qid in self.submissions:
            return

        answer = self._read_current_input()
        if not answer:
            self._show_inline_error("Please select or enter an answer first.")
            return

        elapsed = round(max(0.1, time.time() - self.question_start_ts), 2)
        self.is_submitting = True
        if hasattr(self, "submit_btn") and self.submit_btn.winfo_exists():
            self.submit_btn.configure(state="disabled", text="Submitting...")

        run_async(
            self,
            lambda: self.api_client.save_answer_attempt(self.session_id, qid, answer, elapsed),
            lambda res: self._on_answer_saved(q, answer, elapsed, res),
        )

    def _on_answer_saved(self, question, selected_answer, elapsed, res):
        if not self.winfo_exists():
            return
        self.is_submitting = False

        if not res.get("ok"):
            if res.get("auth_error") and self.on_auth_expired:
                self.on_auth_expired()
                return
            if hasattr(self, "submit_btn") and self.submit_btn.winfo_exists():
                self.submit_btn.configure(state="normal", text="Submit Answer")
            self._show_inline_error(res.get("error") or "Could not save answer.")
            return

        data = res["data"]
        if data.get("correct_answer"):
            question["correct_answer"] = data["correct_answer"]

        self.submissions[question["question_id"]] = {
            "selected_answer": selected_answer,
            "is_correct": bool(data.get("is_correct")),
            "correct_answer": question.get("correct_answer", ""),
            "time_taken": elapsed,
        }
        self.render_question()

    def finish_session(self):
        if self.is_completing or self.completed:
            return
        self.is_completing = True
        if hasattr(self, "finish_btn") and self.finish_btn.winfo_exists():
            self.finish_btn.configure(state="disabled", text="Completing...")

        run_async(
            self,
            lambda: self.api_client.complete_revision_session(self.session_id),
            self._on_session_completed,
        )

    def _on_session_completed(self, res):
        if not self.winfo_exists():
            return
        self.is_completing = False

        if not res.get("ok"):
            if res.get("auth_error") and self.on_auth_expired:
                self.on_auth_expired()
                return
            if hasattr(self, "finish_btn") and self.finish_btn.winfo_exists():
                self.finish_btn.configure(state="normal", text="Finish Session")
            self._show_inline_error(res.get("error") or "Could not complete session.")
            return

        self.completed = True
        if self._timer_after_id:
            try:
                self.after_cancel(self._timer_after_id)
            except Exception:
                pass
        self.render_summary(res["data"])

    def render_summary(self, completion_data):
        for w in self.winfo_children():
            w.destroy()

        scroll = ctk.CTkScrollableFrame(self, fg_color=BG, corner_radius=0)
        scroll.pack(fill="both", expand=True, padx=24, pady=20)

        total_q = len(self.questions)
        answered_q = len(self.submissions)
        correct_q = sum(1 for s in self.submissions.values() if s["is_correct"])
        incorrect_q = answered_q - correct_q
        accuracy = (correct_q / answered_q * 100) if answered_q > 0 else 0.0
        total_duration = completion_data.get("duration", "0 min 0 sec")
        total_seconds = completion_data.get("total_seconds", 0)
        avg_time = (sum(s["time_taken"] for s in self.submissions.values()) / answered_q) if answered_q > 0 else 0.0

        hero = ctk.CTkFrame(scroll, fg_color=PURPLE, corner_radius=18)
        hero.pack(fill="x", pady=(0, 16))
        ctk.CTkLabel(hero, text="Session Completed!", font=("Arial", 26, "bold"), text_color=WHITE).pack(
            anchor="w", padx=24, pady=(20, 4)
        )
        ctk.CTkLabel(
            hero,
            text=f"{self.mode_label}  •  Session #{self.session_id}  •  Duration: {total_duration}",
            font=("Arial", 13),
            text_color="#E7E1FF",
        ).pack(anchor="w", padx=24, pady=(0, 20))

        kpi_row = ctk.CTkFrame(scroll, fg_color="transparent")
        kpi_row.pack(fill="x", pady=(0, 14))
        for title, val, col in (
            ("Answered", f"{answered_q} / {total_q}", PURPLE),
            ("Correct", str(correct_q), SUCCESS),
            ("Incorrect", str(incorrect_q), DANGER),
            ("Accuracy", f"{accuracy:.1f}%", PURPLE),
            ("Avg Time / Q", f"{avg_time:.1f}s", TEXT),
        ):
            card = ctk.CTkFrame(kpi_row, fg_color=WHITE, corner_radius=12, border_width=1, border_color=BORDER)
            card.pack(side="left", fill="both", expand=True, padx=4)
            ctk.CTkLabel(card, text=title, font=("Arial", 11, "bold"), text_color=MUTED).pack(anchor="w", padx=12, pady=(10, 2))
            ctk.CTkLabel(card, text=val, font=("Arial", 21, "bold"), text_color=col).pack(anchor="w", padx=12, pady=(0, 10))

        scheduling = completion_data.get("scheduling")
        if scheduling:
            sched_card = ctk.CTkFrame(scroll, fg_color=LIGHT_PURPLE, corner_radius=14, border_width=1, border_color="#D8D0F8")
            sched_card.pack(fill="x", pady=(0, 16))
            if scheduling.get("topics_updated"):
                lines = ["Smart Revision Schedules Updated:"]
                for item in scheduling["topics_updated"]:
                    days = item["revision_interval_days"]
                    lines.append(
                        f"• {item['topic_name']}: {item['accuracy']}% accuracy → Next review in {days} day{'s' if days != 1 else ''}"
                    )
                sched_txt = "\n".join(lines)
            else:
                next_date = str(scheduling.get("next_revision_at", ""))[:10]
                days = scheduling.get("revision_interval_days", 0)
                sched_txt = (
                    f"Next Revision Scheduled: {next_date} "
                    f"(Interval: {days} day{'s' if days != 1 else ''}, Accuracy: {scheduling.get('accuracy', 0)}%)"
                )
            ctk.CTkLabel(
                sched_card,
                text=sched_txt,
                font=("Arial", 13, "bold"),
                text_color=DARK_PURPLE,
                justify="left",
                wraplength=780,
            ).pack(anchor="w", padx=18, pady=14)

        self.summary_done_btn = ctk.CTkButton(
            scroll,
            text="Back",
            width=180,
            height=42,
            fg_color=PURPLE,
            hover_color=DARK_PURPLE,
            font=("Arial", 14, "bold"),
            command=self._exit_runner,
        )
        self.summary_done_btn.pack(anchor="w", pady=(4, 16))
