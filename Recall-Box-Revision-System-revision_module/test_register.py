import os
import sys

PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

import customtkinter as ctk
from revision.register import show_register
from revision.login import show_login

ctk.set_appearance_mode("light")

app = ctk.CTk()
app.geometry("900x650")
app.title("RecallBox")


def open_login():
    show_login(app, open_register, open_dashboard, open_admin)


def open_register():
    show_register(app, open_login)


def open_dashboard():
    app.destroy()
    import subprocess
    subprocess.Popen([
        sys.executable,
        os.path.join(PROJECT_ROOT, "revision", "revision_ui.py")
    ])


def open_admin():
    app.destroy()
    import subprocess
    subprocess.Popen([
        sys.executable,
        os.path.join(PROJECT_ROOT, "revision", "admin_ui.py")
    ])


open_login()

if __name__ == "__main__":
    app.mainloop()
