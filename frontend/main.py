import os
import sys
import customtkinter as ctk

# Ensure frontend/ is importable regardless of working directory
FRONTEND_DIR = os.path.dirname(os.path.abspath(__file__))
if FRONTEND_DIR not in sys.path:
    sys.path.insert(0, FRONTEND_DIR)

from components.sidebar import Sidebar
from modules.analytics.performance_page import PerformancePage
from modules.auth.auth_page import AuthPage
from modules.dashboard.dashboard_page import DashboardPage
from modules.question_bank.question_bank_page import QuestionBankPage
from modules.revision.revision_page import RevisionPage
from modules.settings.settings_page import SettingsPage
from modules.subjects.subjects_page import SubjectsPage
from modules.tests.tests_page import TestsPage
from services.api_client import ApiClient
from services.async_ui import run_async


class RecallBoxApp(ctk.CTk):

    def __init__(self, api_client=None):
        super().__init__()

        self.title("RecallBox - Revision System")
        self.geometry("1200x750")
        self.minsize(1000, 650)

        ctk.set_appearance_mode("light")
        ctk.set_default_color_theme("blue")

        self.configure(fg_color="#F7F6FC")

        self.api_client = api_client or ApiClient()
        self.sidebar = None
        self.main_content = None
        self.auth_page = None
        self.loading_frame = None

        if self.api_client.is_authenticated:
            self._show_session_restore_screen()
            self._restore_session_async()
        else:
            self.show_auth()

    def _clear_root(self):
        for widget in self.winfo_children():
            widget.destroy()
        self.sidebar = None
        self.main_content = None
        self.auth_page = None
        self.loading_frame = None

    def _show_session_restore_screen(self):
        self._clear_root()
        self.loading_frame = ctk.CTkFrame(self, fg_color="#F7F6FC", corner_radius=0)
        self.loading_frame.pack(fill="both", expand=True)

        card = ctk.CTkFrame(
            self.loading_frame,
            fg_color="#FFFFFF",
            corner_radius=16,
            border_width=1,
            border_color="#EEEAF8",
            width=360,
            height=140,
        )
        card.place(relx=0.5, rely=0.5, anchor="center")
        card.pack_propagate(False)

        ctk.CTkLabel(
            card,
            text="RecallBox",
            font=("Arial", 22, "bold"),
            text_color="#6955D9",
        ).pack(pady=(28, 6))
        ctk.CTkLabel(
            card,
            text="Restoring your session...",
            font=("Arial", 13),
            text_color="#77718F",
        ).pack()

    def _restore_session_async(self):
        run_async(self, self.api_client.restore_session, self._on_session_restored)

    def _on_session_restored(self, res):
        if not self.winfo_exists():
            return
        if res.get("authenticated"):
            self._on_auth_success(res.get("user"))
        else:
            err = res.get("error") if res.get("connection_error") else None
            self.show_auth(initial_error=err)

    def show_auth(self, initial_error=None):
        self._clear_root()
        ctk.set_appearance_mode("light")
        self.auth_page = AuthPage(
            self,
            api_client=self.api_client,
            on_auth_success=self._on_auth_success,
            initial_error=initial_error,
        )
        self.auth_page.pack(fill="both", expand=True)

    def _on_auth_success(self, user):
        if isinstance(user, dict):
            theme = (user.get("theme") or "light").lower()
            if theme in ("light", "dark", "system"):
                ctk.set_appearance_mode(theme)
        self._mount_authenticated_shell()
        self.show_dashboard()

    def _mount_authenticated_shell(self):
        self._clear_root()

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

    def handle_logout(self):
        self.api_client.clear_session()
        self.show_auth()

    def handle_auth_expired(self):
        self.api_client.clear_session()
        self.show_auth(initial_error="Your session expired. Please sign in again.")

    def clear_page(self):
        if self.main_content is None:
            return
        for widget in self.main_content.winfo_children():
            widget.destroy()

    def display_page(self, page, active_button):
        page.pack(fill="both", expand=True)
        self.set_active_button(active_button)

    def show_dashboard(self):
        if self.main_content is None:
            return
        self.clear_page()
        page = DashboardPage(
            self.main_content,
            api_client=self.api_client,
            on_open_revision_planner=lambda: self.show_revision(initial_tab="schedule"),
            on_auth_expired=self.handle_auth_expired,
        )
        self.display_page(page, self.sidebar.dashboard_btn)

    def show_subjects(self):
        if self.main_content is None:
            return
        self.clear_page()
        page = SubjectsPage(
            self.main_content,
            api_client=self.api_client,
            on_auth_expired=self.handle_auth_expired,
        )
        self.display_page(page, self.sidebar.subjects_btn)

    def show_performance(self):
        if self.main_content is None:
            return
        self.clear_page()
        page = PerformancePage(
            self.main_content,
            api_client=self.api_client,
            on_auth_expired=self.handle_auth_expired,
        )
        self.display_page(page, self.sidebar.analytics_btn)

    def show_settings(self):
        if self.main_content is None:
            return
        self.clear_page()
        page = SettingsPage(
            self.main_content,
            api_client=self.api_client,
            on_logout=self.handle_logout,
            on_auth_expired=self.handle_auth_expired,
        )
        self.display_page(page, self.sidebar.settings_btn)

    def show_question_bank(self):
        if self.main_content is None:
            return
        self.clear_page()
        page = QuestionBankPage(
            self.main_content,
            api_client=self.api_client,
            on_auth_expired=self.handle_auth_expired,
        )
        self.display_page(page, self.sidebar.question_bank_btn)

    def show_tests(self):
        if self.main_content is None:
            return
        self.clear_page()
        page = TestsPage(
            self.main_content,
            api_client=self.api_client,
            on_auth_expired=self.handle_auth_expired,
        )
        self.display_page(page, self.sidebar.tests_btn)

    def show_revision(self, initial_tab="smart"):
        if self.main_content is None:
            return
        self.clear_page()
        page = RevisionPage(
            self.main_content,
            api_client=self.api_client,
            initial_tab=initial_tab,
            on_auth_expired=self.handle_auth_expired,
        )
        self.display_page(page, self.sidebar.revision_btn)

    def set_active_button(self, active_button):
        if self.sidebar is None:
            return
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
