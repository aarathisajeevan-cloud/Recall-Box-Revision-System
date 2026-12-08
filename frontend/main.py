import customtkinter as ctk

from components.sidebar import Sidebar

from modules.dashboard.dashboard_page import DashboardPage
from modules.subjects.subjects_page import SubjectsPage
from modules.analytics.performance_page import PerformancePage
from modules.settings.settings_page import SettingsPage
from modules.placeholder_page import PlaceholderPage


class RecallBoxApp(ctk.CTk):

    def __init__(self):
        super().__init__()

        self.title("RecallBox - Revision System")
        self.geometry("1200x750")
        self.minsize(1000, 650)

        ctk.set_appearance_mode("light")
        ctk.set_default_color_theme("blue")

        self.configure(fg_color="#F7F6FC")

        self.sidebar = Sidebar(self)
        self.sidebar.pack(side="left", fill="y")

        self.main_content = ctk.CTkFrame(self, fg_color="#FFFFFF", corner_radius=0)
        self.main_content.pack(side="right", fill="both", expand=True)

        # Connect sidebar buttons
        self.sidebar.dashboard_btn.configure(command=self.show_dashboard)
        self.sidebar.subjects_btn.configure(command=self.show_subjects)
        self.sidebar.question_bank_btn.configure(command=self.show_question_bank)
        self.sidebar.tests_btn.configure(command=self.show_tests)
        self.sidebar.revision_btn.configure(command=self.show_revision)
        self.sidebar.analytics_btn.configure(command=self.show_performance)
        self.sidebar.settings_btn.configure(command=self.show_settings)

        self.show_dashboard()

    def clear_page(self):
        for widget in self.main_content.winfo_children():
            widget.destroy()

    def display_page(self, page, active_button):
        page.pack(fill="both", expand=True)
        self.set_active_button(active_button)

    def show_dashboard(self):
        self.clear_page()
        page = DashboardPage(self.main_content)
        self.display_page(page, self.sidebar.dashboard_btn)

    def show_subjects(self):
        self.clear_page()
        page = SubjectsPage(self.main_content)
        self.display_page(page, self.sidebar.subjects_btn)

    def show_performance(self):
        self.clear_page()
        page = PerformancePage(self.main_content)
        self.display_page(page, self.sidebar.analytics_btn)

    def show_settings(self):
        self.clear_page()
        page = SettingsPage(self.main_content)
        self.display_page(page, self.sidebar.settings_btn)

    def show_question_bank(self):
        self.clear_page()
        page = PlaceholderPage(
            self.main_content,
            "Question Bank",
            "Manage and explore your study questions.",
        )
        self.display_page(page, self.sidebar.question_bank_btn)

    def show_tests(self):
        self.clear_page()
        page = PlaceholderPage(
            self.main_content, "Tests", "Attempt tests and review your results."
        )
        self.display_page(page, self.sidebar.tests_btn)

    def show_revision(self):
        self.clear_page()
        page = PlaceholderPage(
            self.main_content, "Revision", "Manage your scheduled revision activities."
        )
        self.display_page(page, self.sidebar.revision_btn)

    def set_active_button(self, active_button):
        buttons = [
            self.sidebar.dashboard_btn,
            self.sidebar.subjects_btn,
            self.sidebar.question_bank_btn,
            self.sidebar.tests_btn,
            self.sidebar.revision_btn,
            self.sidebar.analytics_btn,
            self.sidebar.settings_btn,
        ]

        for button in buttons:
            button.configure(fg_color="#FFFFFF", text_color="#77718F")

        active_button.configure(fg_color="#EEEAFE", text_color="#6955D9")


if __name__ == "__main__":
    app = RecallBoxApp()
    app.mainloop()
