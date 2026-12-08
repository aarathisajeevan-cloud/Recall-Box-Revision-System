import customtkinter as ctk


class Sidebar(ctk.CTkFrame):

    def __init__(self, parent):
        super().__init__(parent)

        self.configure(width=230, corner_radius=0, fg_color="#FFFFFF")

        self.pack_propagate(False)

        # Application title
        self.logo = ctk.CTkLabel(
            self, text="RecallBox", font=("Arial", 26, "bold"), text_color="#6955D9"
        )
        self.logo.pack(pady=(30, 40))

        # Navigation button style
        button_style = {
            "height": 42,
            "corner_radius": 8,
            "anchor": "w",
            "fg_color": "#FFFFFF",
            "text_color": "#77718F",
            "hover_color": "#EEEAFE",
            "font": ("Arial", 15),
        }

        # Dashboard
        self.dashboard_btn = ctk.CTkButton(
            self,
            text="Dashboard",
            fg_color="#EEEAFE",
            text_color="#6955D9",
            **{
                k: v
                for k, v in button_style.items()
                if k not in ("fg_color", "text_color")
            }
        )
        self.dashboard_btn.pack(fill="x", padx=15, pady=5)

        # Subjects
        self.subjects_btn = ctk.CTkButton(self, text="Subjects", **button_style)
        self.subjects_btn.pack(fill="x", padx=15, pady=5)

        # Question Bank
        self.question_bank_btn = ctk.CTkButton(
            self, text="Question Bank", **button_style
        )
        self.question_bank_btn.pack(fill="x", padx=15, pady=5)

        # Tests
        self.tests_btn = ctk.CTkButton(self, text="Tests", **button_style)
        self.tests_btn.pack(fill="x", padx=15, pady=5)

        # Revision Planner
        self.revision_btn = ctk.CTkButton(self, text="Revision", **button_style)
        self.revision_btn.pack(fill="x", padx=15, pady=5)

        # Analytics
        self.analytics_btn = ctk.CTkButton(self, text="Performance", **button_style)
        self.analytics_btn.pack(fill="x", padx=15, pady=5)

        # Settings
        self.settings_btn = ctk.CTkButton(self, text="Settings", **button_style)
        self.settings_btn.pack(fill="x", padx=15, pady=5)
