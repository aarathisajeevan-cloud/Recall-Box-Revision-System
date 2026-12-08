
import customtkinter as ctk


class DashboardPage(ctk.CTkFrame):

    def __init__(self, parent):
        super().__init__(parent, fg_color="#F7F6FC", corner_radius=0)

        self.pack_propagate(False)

        # Main scrollable area
        self.container = ctk.CTkScrollableFrame(
            self,
            fg_color="#F7F6FC",
            corner_radius=0
        )
        self.container.pack(fill="both", expand=True, padx=22, pady=18)

        # Page heading
        heading = ctk.CTkLabel(
            self.container,
            text="Dashboard",
            font=("Arial", 27, "bold"),
            text_color="#302A45"
        )
        heading.pack(anchor="w", pady=(5, 15))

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

        revisions = [
            ("Python", "Data Structures", "Today"),
            ("Linux", "Shell Scripting", "Tomorrow")
        ]

        for subject, topic, date in revisions:

            row = ctk.CTkFrame(
                card,
                fg_color="#F8F6FF",
                corner_radius=10
            )
            row.pack(fill="x", padx=15, pady=5)

            details = ctk.CTkFrame(row, fg_color="transparent")
            details.pack(side="left", padx=12, pady=10)

            ctk.CTkLabel(
                details,
                text=subject,
                font=("Arial", 14, "bold"),
                text_color="#5140B5"
            ).pack(anchor="w")

            ctk.CTkLabel(
                details,
                text=topic,
                font=("Arial", 12),
                text_color="#77718F"
            ).pack(anchor="w")

            ctk.CTkLabel(
                row,
                text=date,
                font=("Arial", 12, "bold"),
                text_color="#6955D9"
            ).pack(side="right", padx=12)

        ctk.CTkButton(
            card,
            text="View Revision Planner",
            height=34,
            fg_color="#6955D9",
            hover_color="#5743C1",
            corner_radius=8
        ).pack(anchor="e", padx=15, pady=15)

    # ------------------------------------------------
    # OVERDUE REVISIONS
    # ------------------------------------------------

    def create_overdue_revisions(self, parent):

        card = self.create_section(parent, "Pending Revisions")

        overdue = [
            ("Computer Science", "Computer Networks", "2 days ago"),
            ("Mathematics", "Probability", "Yesterday")
        ]

        for subject, topic, date in overdue:

            row = ctk.CTkFrame(
                card,
                fg_color="#FFF8F1",
                corner_radius=10
            )
            row.pack(fill="x", padx=15, pady=5)

            details = ctk.CTkFrame(row, fg_color="transparent")
            details.pack(side="left", padx=12, pady=10)

            ctk.CTkLabel(
                details,
                text=subject,
                font=("Arial", 14, "bold"),
                text_color="#51465B"
            ).pack(anchor="w")

            ctk.CTkLabel(
                details,
                text=topic,
                font=("Arial", 12),
                text_color="#77718F"
            ).pack(anchor="w")

            ctk.CTkLabel(
                row,
                text=date,
                font=("Arial", 11, "bold"),
                text_color="#D97706"
            ).pack(side="right", padx=12)

        ctk.CTkLabel(
            card,
            text="Complete overdue revisions to stay on track.",
            font=("Arial", 11),
            text_color="#9991A8"
        ).pack(anchor="w", padx=18, pady=(10, 15))

    # ------------------------------------------------
    # OVERALL PERFORMANCE
    # ------------------------------------------------

    def create_performance_card(self, parent):

        card = self.create_section(parent, "Overall Performance")

        ctk.CTkLabel(
            card,
            text="0%",
            font=("Arial", 38, "bold"),
            text_color="#6955D9"
        ).pack(pady=(5, 0))

        ctk.CTkLabel(
            card,
            text="Overall learning progress",
            font=("Arial", 12),
            text_color="#77718F"
        ).pack(pady=(0, 15))

        progress = ctk.CTkProgressBar(
            card,
            width=220,
            height=12,
            progress_color="#6955D9",
            fg_color="#EEEAFE",
            corner_radius=10
        )
        progress.pack(padx=20, pady=(0, 20))
        progress.set(0)

    # ------------------------------------------------
    # COMPLETED STUDY SESSIONS
    # ------------------------------------------------

    def create_sessions_card(self, parent):

        card = self.create_section(parent, "Study Sessions")

        ctk.CTkLabel(
            card,
            text="0",
            font=("Arial", 38, "bold"),
            text_color="#6955D9"
        ).pack(pady=(5, 0))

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

        ctk.CTkLabel(
            row,
            text="6",
            font=("Arial", 22, "bold"),
            text_color="#6955D9"
        ).pack(side="right")
