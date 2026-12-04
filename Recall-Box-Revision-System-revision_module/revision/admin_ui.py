"""
RecallBox Administrator UI Entry Point.

Displays the Executive Admin Console for user progress, analytics,
and system-wide monitoring.
"""

import os
import sys
import subprocess
import customtkinter as ctk

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from modules.admin_dashboard import AdminDashboardUI
from revision_api.database import clear_current_session


def launch_admin_console():
    ctk.set_appearance_mode("light")

    app = ctk.CTk()
    app.title("RecallBox - Administrator Management & Analytics Console")
    app.geometry("1150x760")
    app.minsize(980, 650)

    def on_logout():
        clear_current_session()
        app.destroy()

        # Relaunch login screen
        login_script = os.path.join(PROJECT_ROOT, "revision", "login.py")
        subprocess.Popen([sys.executable, login_script])

    # Mount the Admin Dashboard
    AdminDashboardUI(app, on_logout_callback=on_logout)

    app.mainloop()


if __name__ == "__main__":
    launch_admin_console()
