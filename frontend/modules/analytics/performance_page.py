import customtkinter as ctk

from modules.analytics.components.learning_activity import create_learning_activity
from modules.analytics.components.learning_insight import create_learning_insights
from modules.analytics.components.test_analysis import create_test_analysis
from modules.analytics.performance import create_performance_cards
from services.async_ui import run_async


class PerformancePage(ctk.CTkFrame):

    def __init__(self, parent, api_client=None, on_auth_expired=None):
        super().__init__(parent, fg_color="#F7F6FC", corner_radius=0)
        self.api_client = api_client
        self.on_auth_expired = on_auth_expired

        # Scrollable main container
        self.container = ctk.CTkScrollableFrame(
            self, fg_color="#F7F6FC", corner_radius=0
        )
        self.container.pack(fill="both", expand=True, padx=25, pady=20)

        self.create_header()

        self.body_holder = ctk.CTkFrame(self.container, fg_color="transparent")
        self.body_holder.pack(fill="both", expand=True)

        self._render_sections()
        if self.api_client is not None:
            self.refresh_data()

    def create_header(self):
        top = ctk.CTkFrame(self.container, fg_color="transparent")
        top.pack(fill="x", pady=(5, 3))

        ctk.CTkLabel(
            top,
            text="Performance & Analytics",
            font=("Arial", 27, "bold"),
            text_color="#302A45",
        ).pack(side="left")

        if self.api_client is not None:
            ctk.CTkButton(
                top,
                text="Refresh",
                width=90,
                height=34,
                fg_color="#EEEAFE",
                text_color="#6955D9",
                hover_color="#DCD4FF",
                font=("Arial", 12, "bold"),
                command=self.refresh_data,
            ).pack(side="right")

        self.subtitle_label = ctk.CTkLabel(
            self.container,
            text="Monitor your learning performance and study progress.",
            font=("Arial", 13),
            text_color="#77718F",
        )
        self.subtitle_label.pack(anchor="w", pady=(0, 14))

    def _clear_body(self):
        for w in self.body_holder.winfo_children():
            w.destroy()

    def _render_sections(self, perf_data=None, rev_analytics=None):
        self._clear_body()

        perf_data = perf_data or {}
        cards = perf_data.get("cards")
        weekly = perf_data.get("weekly_activity") or {}
        test_analysis_raw = perf_data.get("test_analysis") or []
        test_data = [(item["label"], item["score"]) for item in test_analysis_raw]
        insights = perf_data.get("insights") or {}

        self.cards_frame = create_performance_cards(self.body_holder, card_stats=cards)
        self.activity_frame = create_learning_activity(
            self.body_holder,
            days=weekly.get("days"),
            sessions=weekly.get("sessions"),
        )
        self.test_frame = create_test_analysis(self.body_holder, test_data=test_data)
        self.insights_frame = create_learning_insights(
            self.body_holder,
            continue_learning=insights.get("continue_learning"),
            main_focus=insights.get("main_focus"),
        )

        # Subject-wise breakdown from /api/revision/analytics/
        subjects_perf = (rev_analytics or {}).get("subject_performance") or []
        if subjects_perf:
            subj_card = ctk.CTkFrame(
                self.body_holder,
                fg_color="#FFFFFF",
                corner_radius=15,
                border_width=1,
                border_color="#EEEAF8",
            )
            subj_card.pack(fill="x", pady=10)
            ctk.CTkLabel(
                subj_card,
                text="Subject-Wise Breakdown",
                font=("Arial", 18, "bold"),
                text_color="#39334F",
            ).pack(anchor="w", padx=20, pady=(16, 10))

            for subj in subjects_perf:
                row = ctk.CTkFrame(subj_card, fg_color="#F8F6FF", corner_radius=10)
                row.pack(fill="x", padx=20, pady=4)
                ctk.CTkLabel(
                    row,
                    text=f"{subj['subject_name']}  ({subj.get('topic_count', 0)} topics)",
                    font=("Arial", 13, "bold"),
                    text_color="#39334F",
                ).pack(side="left", padx=14, pady=10)
                ctk.CTkLabel(
                    row,
                    text=f"Accuracy: {subj.get('accuracy', 0)}%  •  {subj.get('total_attempts', 0)} attempts",
                    font=("Arial", 12, "bold"),
                    text_color="#6955D9",
                ).pack(side="right", padx=14)
            ctk.CTkLabel(subj_card, text="", height=10).pack()

    def refresh_data(self):
        if self.api_client is None or not self.winfo_exists():
            return
        self.subtitle_label.configure(text="Loading latest performance analytics...", text_color="#6955D9")

        def _fetch():
            perf = self.api_client.get_dashboard_performance()
            rev = self.api_client.get_revision_analytics()
            return perf, rev

        run_async(self, _fetch, self._on_loaded)

    def _on_loaded(self, results):
        if not self.winfo_exists():
            return
        perf_res, rev_res = results
        if not perf_res.get("ok"):
            if perf_res.get("auth_error") and self.on_auth_expired:
                self.on_auth_expired()
                return
            self.subtitle_label.configure(
                text=perf_res.get("error") or "Could not load performance analytics.",
                text_color="#D93848",
            )
            return

        self.subtitle_label.configure(
            text="Monitor your learning performance and study progress.",
            text_color="#77718F",
        )
        rev_data = rev_res["data"] if rev_res.get("ok") else {}
        self._render_sections(perf_data=perf_res["data"], rev_analytics=rev_data)
