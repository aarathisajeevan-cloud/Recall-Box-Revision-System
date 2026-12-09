
import customtkinter as ctk

from services.async_ui import run_async


class DashboardPage(ctk.CTkFrame):

    def __init__(self, parent, api_client=None, on_open_revision_planner=None, on_auth_expired=None):
        super().__init__(parent, fg_color="#F7F6FC", corner_radius=0)

        self.api_client = api_client
        self.on_open_revision_planner = on_open_revision_planner
        self.on_auth_expired = on_auth_expired

        self.pack_propagate(False)

        # Main scrollable area
        self.container = ctk.CTkScrollableFrame(
            self,
            fg_color="#F7F6FC",
            corner_radius=0
        )
        self.container.pack(fill="both", expand=True, padx=22, pady=18)

        # Page heading
        heading_row = ctk.CTkFrame(self.container, fg_color="transparent")
        heading_row.pack(fill="x", pady=(5, 15))

        heading = ctk.CTkLabel(
            heading_row,
            text="Dashboard",
            font=("Arial", 27, "bold"),
            text_color="#302A45"
        )
        heading.pack(side="left")

        self.sync_status_label = ctk.CTkLabel(
            heading_row,
            text="",
            font=("Arial", 12),
            text_color="#77718F"
        )
        self.sync_status_label.pack(side="right", pady=(6, 0))

        self.error_banner = None

        # Welcome banner
        self.create_welcome_banner()

        # Main content: left and right columns
        content = ctk.CTkFrame(
            self.container,
            fg_color="transparent"
        )
        content.pack(fill="both", expand=True, pady=18)

        content.grid_columnconfigure(0, weight=3)
        content.grid_columnconfigure(1, weight=2)

        # LEFT COLUMN
        left = ctk.CTkFrame(content, fg_color="transparent")
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 12))

        self.create_upcoming_revisions(left)
        self.create_overdue_revisions(left)

        # RIGHT COLUMN
        right = ctk.CTkFrame(content, fg_color="transparent")
        right.grid(row=0, column=1, sticky="nsew", padx=(12, 0))

        self.create_performance_card(right)
        self.create_sessions_card(right)
        self.create_subjects_card(right)

        if self.api_client is not None:
            self.refresh_data()

    # ------------------------------------------------
    # WELCOME BANNER
    # ------------------------------------------------

    def create_welcome_banner(self):

        banner = ctk.CTkFrame(
            self.container,
            fg_color="#6955D9",
            corner_radius=18,
            height=145
        )
        banner.pack(fill="x", pady=(0, 10))
        banner.pack_propagate(False)

        ctk.CTkLabel(
            banner,
            text="WELCOME TO RECALLBOX!",
            font=("Arial", 13, "bold"),
            text_color="#E7E1FF"
        ).pack(anchor="w", padx=25, pady=(22, 5))

        ctk.CTkLabel(
            banner,
            text="Your Learning Journey Starts Here",
            font=("Arial", 23, "bold"),
            text_color="#FFFFFF"
        ).pack(anchor="w", padx=25)

        ctk.CTkLabel(
            banner,
            text="Stay consistent, revise regularly and track your progress.",
            font=("Arial", 13),
            text_color="#F0EDFF"
        ).pack(anchor="w", padx=25, pady=(5, 0))

    # ------------------------------------------------
    # REUSABLE SECTION CARD
    # ------------------------------------------------

    def create_section(self, parent, title):

        card = ctk.CTkFrame(
            parent,
            fg_color="#FFFFFF",
            corner_radius=15,
            border_width=1,
            border_color="#EEEAF8"
        )
        card.pack(fill="x", pady=(0, 15))

        ctk.CTkLabel(
            card,
            text=title,
            font=("Arial", 18, "bold"),
            text_color="#39334F"
        ).pack(anchor="w", padx=20, pady=(18, 12))

        return card

    # ------------------------------------------------
    # UPCOMING REVISIONS
    # ------------------------------------------------

    def create_upcoming_revisions(self, parent):

        card = self.create_section(parent, "Upcoming Revisions")

        self.upcoming_list_frame = ctk.CTkFrame(card, fg_color="transparent")
        self.upcoming_list_frame.pack(fill="x")

        self._render_upcoming_rows([
            {"subject_name": "Python", "topic_name": "Data Structures", "label": "Today"},
            {"subject_name": "Linux", "topic_name": "Shell Scripting", "label": "Tomorrow"},
        ] if self.api_client is None else [])

        ctk.CTkButton(
            card,
            text="View Revision Planner",
            height=34,
            fg_color="#6955D9",
            hover_color="#5743C1",
            corner_radius=8,
            command=self._handle_open_planner
        ).pack(anchor="e", padx=15, pady=15)

    def _render_upcoming_rows(self, items):
        for w in self.upcoming_list_frame.winfo_children():
            w.destroy()

        if not items:
            empty = ctk.CTkFrame(self.upcoming_list_frame, fg_color="#F8F6FF", corner_radius=10)
            empty.pack(fill="x", padx=15, pady=5)
            ctk.CTkLabel(
                empty,
                text="No upcoming revisions scheduled yet.",
                font=("Arial", 12),
                text_color="#77718F"
            ).pack(anchor="w", padx=12, pady=12)
            return

        for item in items[:5]:
            row = ctk.CTkFrame(
                self.upcoming_list_frame,
                fg_color="#F8F6FF",
                corner_radius=10
            )
            row.pack(fill="x", padx=15, pady=5)

            details = ctk.CTkFrame(row, fg_color="transparent")
            details.pack(side="left", padx=12, pady=10)

            ctk.CTkLabel(
                details,
                text=item.get("subject_name", "General"),
                font=("Arial", 14, "bold"),
                text_color="#5140B5"
            ).pack(anchor="w")

            ctk.CTkLabel(
                details,
                text=item.get("topic_name", ""),
                font=("Arial", 12),
                text_color="#77718F"
            ).pack(anchor="w")

            ctk.CTkLabel(
                row,
                text=item.get("label", ""),
                font=("Arial", 12, "bold"),
                text_color="#6955D9"
            ).pack(side="right", padx=12)

    # ------------------------------------------------
    # OVERDUE REVISIONS
    # ------------------------------------------------

    def create_overdue_revisions(self, parent):

        card = self.create_section(parent, "Pending Revisions")

        self.pending_list_frame = ctk.CTkFrame(card, fg_color="transparent")
        self.pending_list_frame.pack(fill="x")

        self._render_pending_rows([
            {"subject_name": "Computer Science", "topic_name": "Computer Networks", "label": "2 days ago"},
            {"subject_name": "Mathematics", "topic_name": "Probability", "label": "Yesterday"},
        ] if self.api_client is None else [])

        ctk.CTkLabel(
            card,
            text="Complete overdue revisions to stay on track.",
            font=("Arial", 11),
            text_color="#9991A8"
        ).pack(anchor="w", padx=18, pady=(10, 15))

    def _render_pending_rows(self, items):
        for w in self.pending_list_frame.winfo_children():
            w.destroy()

        if not items:
            empty = ctk.CTkFrame(self.pending_list_frame, fg_color="#FFF8F1", corner_radius=10)
            empty.pack(fill="x", padx=15, pady=5)
            ctk.CTkLabel(
                empty,
                text="No overdue revisions right now.",
                font=("Arial", 12),
                text_color="#77718F"
            ).pack(anchor="w", padx=12, pady=12)
            return

        for item in items[:5]:
            row = ctk.CTkFrame(
                self.pending_list_frame,
                fg_color="#FFF8F1",
                corner_radius=10
            )
            row.pack(fill="x", padx=15, pady=5)

            details = ctk.CTkFrame(row, fg_color="transparent")
            details.pack(side="left", padx=12, pady=10)

            ctk.CTkLabel(
                details,
                text=item.get("subject_name", "General"),
                font=("Arial", 14, "bold"),
                text_color="#51465B"
            ).pack(anchor="w")

            ctk.CTkLabel(
                details,
                text=item.get("topic_name", ""),
                font=("Arial", 12),
                text_color="#77718F"
            ).pack(anchor="w")

            ctk.CTkLabel(
                row,
                text=item.get("label", ""),
                font=("Arial", 11, "bold"),
                text_color="#D97706"
            ).pack(side="right", padx=12)

    # ------------------------------------------------
    # OVERALL PERFORMANCE
    # ------------------------------------------------

    def create_performance_card(self, parent):

        card = self.create_section(parent, "Overall Performance")

        self.performance_value_label = ctk.CTkLabel(
            card,
            text="0%",
            font=("Arial", 38, "bold"),
            text_color="#6955D9"
        )
        self.performance_value_label.pack(pady=(5, 0))

        ctk.CTkLabel(
            card,
            text="Overall learning progress",
            font=("Arial", 12),
            text_color="#77718F"
        ).pack(pady=(0, 15))

        self.performance_progress = ctk.CTkProgressBar(
            card,
            width=220,
            height=12,
            progress_color="#6955D9",
            fg_color="#EEEAFE",
            corner_radius=10
        )
        self.performance_progress.pack(padx=20, pady=(0, 20))
        self.performance_progress.set(0)

    # ------------------------------------------------
    # COMPLETED STUDY SESSIONS
    # ------------------------------------------------

    def create_sessions_card(self, parent):

        card = self.create_section(parent, "Study Sessions")

        self.sessions_value_label = ctk.CTkLabel(
            card,
            text="0",
            font=("Arial", 38, "bold"),
            text_color="#6955D9"
        )
        self.sessions_value_label.pack(pady=(5, 0))

        ctk.CTkLabel(
            card,
            text="Completed study sessions",
            font=("Arial", 12),
            text_color="#77718F"
        ).pack(pady=(0, 18))

    # ------------------------------------------------
    # TOTAL SUBJECTS
    # ------------------------------------------------

    def create_subjects_card(self, parent):

        card = self.create_section(parent, "Your Learning")

        row = ctk.CTkFrame(card, fg_color="transparent")
        row.pack(fill="x", padx=20, pady=(0, 15))

        ctk.CTkLabel(
            row,
            text="Active Subjects",
            font=("Arial", 14),
            text_color="#77718F"
        ).pack(side="left")

        self.subjects_value_label = ctk.CTkLabel(
            row,
            text="6" if self.api_client is None else "0",
            font=("Arial", 22, "bold"),
            text_color="#6955D9"
        )
        self.subjects_value_label.pack(side="right")

    # ------------------------------------------------
    # BACKEND DATA SYNC
    # ------------------------------------------------

    def _handle_open_planner(self):
        if self.on_open_revision_planner:
            self.on_open_revision_planner()

    def _show_error_banner(self, message):
        if not self.winfo_exists():
            return
        if self.error_banner is not None:
            try:
                self.error_banner.destroy()
            except Exception:
                pass
        banner = ctk.CTkFrame(
            self.container,
            fg_color="#FEECEE",
            corner_radius=12,
            border_width=1,
            border_color="#F5C2C7",
        )
        children = self.container.winfo_children()
        if len(children) > 1:
            banner.pack(fill="x", pady=(0, 10), before=children[1])
        else:
            banner.pack(fill="x", pady=(0, 10))
        self.error_banner = banner

        ctk.CTkLabel(
            banner,
            text=message,
            font=("Arial", 12, "bold"),
            text_color="#B42318",
            wraplength=650,
            justify="left",
        ).pack(side="left", padx=14, pady=10)

        ctk.CTkButton(
            banner,
            text="Retry",
            width=72,
            height=28,
            fg_color="#6955D9",
            hover_color="#5743C1",
            command=self.refresh_data,
        ).pack(side="right", padx=14, pady=8)

    def _clear_error_banner(self):
        if self.error_banner is not None:
            try:
                self.error_banner.destroy()
            except Exception:
                pass
            self.error_banner = None

    def refresh_data(self):
        if self.api_client is None or not self.winfo_exists():
            return
        self._clear_error_banner()
        self.sync_status_label.configure(text="Loading summary...")

        run_async(
            self,
            self.api_client.get_dashboard_summary,
            self._on_summary_loaded,
        )

    def _on_summary_loaded(self, res):
        if not self.winfo_exists():
            return
        if not res.get("ok"):
            self.sync_status_label.configure(text="")
            if res.get("auth_error") and self.on_auth_expired:
                self.on_auth_expired()
                return
            self._show_error_banner(res.get("error") or "Could not load dashboard summary.")
            return

        self.sync_status_label.configure(text="")
        self.apply_summary(res["data"])

    def apply_summary(self, data):
        """Update dashboard cards from a /api/dashboard/summary/ payload."""
        if not self.winfo_exists():
            return
        self._render_upcoming_rows(data.get("upcoming_revisions") or [])
        self._render_pending_rows(data.get("pending_revisions") or [])

        overall = float(data.get("overall_performance") or 0.0)
        overall_text = f"{int(overall)}%" if overall.is_integer() else f"{overall:.1f}%"
        self.performance_value_label.configure(text=overall_text)
        self.performance_progress.set(max(0.0, min(overall / 100.0, 1.0)))

        self.sessions_value_label.configure(text=str(data.get("study_sessions_count", 0)))
        self.subjects_value_label.configure(text=str(data.get("active_subjects_count", 0)))
