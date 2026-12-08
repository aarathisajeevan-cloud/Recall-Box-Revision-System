import customtkinter as ctk

from modules.analytics.performance import create_performance_cards
from modules.analytics.components.learning_activity import create_learning_activity
from modules.analytics.components.test_analysis import create_test_analysis
from modules.analytics.components.learning_insight import create_learning_insights


class PerformancePage(ctk.CTkFrame):

    def __init__(self, parent):
        super().__init__(parent, fg_color="#F7F6FC", corner_radius=0)

        # Scrollable main container
        self.container = ctk.CTkScrollableFrame(
            self, fg_color="#F7F6FC", corner_radius=0
        )
        self.container.pack(fill="both", expand=True, padx=25, pady=20)

        # Page heading
        self.create_header()

        # Performance summary cards
        create_performance_cards(self.container)

        # Learning activity chart
        create_learning_activity(self.container)

        # Test performance analysis
        create_test_analysis(self.container)

        # Learning insights
        create_learning_insights(self.container)

    def create_header(self):

        ctk.CTkLabel(
            self.container,
            text="Performance & Analytics",
            font=("Arial", 27, "bold"),
            text_color="#302A45",
        ).pack(anchor="w", pady=(5, 3))

        ctk.CTkLabel(
            self.container,
            text="Monitor your learning performance and study progress.",
            font=("Arial", 13),
            text_color="#77718F",
        ).pack(anchor="w", pady=(0, 20))
