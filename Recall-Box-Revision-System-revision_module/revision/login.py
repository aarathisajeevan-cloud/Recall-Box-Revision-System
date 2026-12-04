import os
import sys

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

import customtkinter as ctk
from tkinter import messagebox
from revision_api.database import login_user


# ==============================
# THEME COLORS
# ==============================

PURPLE = "#6957D8"
DARK_PURPLE = "#5544B8"
LIGHT_PURPLE = "#EEEAFE"
BACKGROUND = "#F6F4FF"
TEXT = "#25243A"
MUTED = "#85849A"
WHITE = "#FFFFFF"
BORDER = "#E5E1F5"


# ==============================
# LOGIN PAGE
# ==============================

def show_login(root, open_register, open_dashboard, open_admin=None):

    root.configure(fg_color=BACKGROUND)

    # Clear existing widgets
    for widget in root.winfo_children():
        widget.destroy()

    # ==============================
    # MAIN LOGIN CARD
    # ==============================

    card = ctk.CTkFrame(
        root,
        width=470,
        height=570,
        fg_color=WHITE,
        corner_radius=24,
        border_width=1,
        border_color=BORDER
    )

    card.place(relx=0.5, rely=0.5, anchor="center")
    card.pack_propagate(False)

    # ==============================
    # LOGO
    # ==============================

    ctk.CTkLabel(
        card,
        text="RecallBox",
        font=("Arial", 36, "bold"),
        text_color=PURPLE
    ).pack(pady=(36, 6))

    # ==============================
    # HEADING
    # ==============================

    ctk.CTkLabel(
        card,
        text="Welcome Back!",
        font=("Arial", 22, "bold"),
        text_color=TEXT
    ).pack(pady=4)

    ctk.CTkLabel(
        card,
        text="Log in as a student or administrator",
        font=("Arial", 13),
        text_color=MUTED
    ).pack(pady=(0, 25))

    # ==============================
    # INPUT FIELD STYLING
    # ==============================

    entry_style = {
        "width": 360,
        "height": 48,
        "corner_radius": 10,
        "border_width": 1,
        "border_color": BORDER,
        "fg_color": "#FAF9FF",
        "text_color": TEXT,
        "placeholder_text_color": MUTED,
        "font": ("Arial", 13)
    }

    # Email / Username field
    email = ctk.CTkEntry(
        card,
        placeholder_text="Email or Username",
        **entry_style
    )
    email.pack(pady=8)

    # Password field
    password = ctk.CTkEntry(
        card,
        placeholder_text="Password",
        show="*",
        **entry_style
    )
    password.pack(pady=8)

    # ==============================
    # SHOW / HIDE PASSWORD
    # ==============================

    show_password = ctk.BooleanVar(value=False)

    def toggle_password():
        if show_password.get():
            password.configure(show="")
        else:
            password.configure(show="*")

    ctk.CTkCheckBox(
        card,
        text="Show password",
        variable=show_password,
        command=toggle_password,
        font=("Arial", 12),
        text_color=MUTED,
        fg_color=PURPLE,
        hover_color=DARK_PURPLE,
        checkbox_width=17,
        checkbox_height=17
    ).pack(
        anchor="w",
        padx=55,
        pady=(4, 10)
    )

    # ==============================
    # LOGIN AUTHENTICATION
    # ==============================

    def authenticate():
        ident = email.get().strip()
        user_password = password.get()

        if not ident or not user_password:
            messagebox.showwarning(
                "Missing Details",
                "Please enter your email/username and password."
            )
            return

        user = login_user(ident, user_password)

        if user:
            is_admin = isinstance(user, dict) and (user.get("is_admin") or user.get("role") == "admin" or user.get("username") == "admin")

            if is_admin:
                messagebox.showinfo(
                    "Admin Access Granted",
                    "Welcome Administrator to the RecallBox Management Console!"
                )
                if open_admin:
                    open_admin()
                else:
                    root.destroy()
                    import subprocess
                    subprocess.Popen([
                        sys.executable,
                        os.path.join(PROJECT_ROOT, "revision", "admin_ui.py")
                    ])
            else:
                student_name = user.get("full_name") or user.get("username")
                messagebox.showinfo(
                    "Login Successful",
                    f"Welcome back, {student_name}!"
                )
                open_dashboard()
        else:
            messagebox.showerror(
                "Login Failed",
                "Invalid credentials. Please verify your email/username and password."
            )

    # ==============================
    # LOGIN BUTTON
    # ==============================

    ctk.CTkButton(
        card,
        text="Login",
        width=360,
        height=48,
        corner_radius=10,
        fg_color=PURPLE,
        hover_color=DARK_PURPLE,
        text_color=WHITE,
        font=("Arial", 15, "bold"),
        command=authenticate
    ).pack(pady=(12, 12))

    # ==============================
    # REGISTER NAVIGATION
    # ==============================

    reg_row = ctk.CTkFrame(card, fg_color="transparent")
    reg_row.pack(pady=(2, 4))

    ctk.CTkLabel(
        reg_row,
        text="Don't have an account?",
        font=("Arial", 12),
        text_color=MUTED
    ).pack(side="left", padx=(0, 6))

    ctk.CTkButton(
        reg_row,
        text="Create Account",
        width=120,
        height=28,
        corner_radius=6,
        fg_color="transparent",
        hover_color=LIGHT_PURPLE,
        text_color=PURPLE,
        font=("Arial", 12, "bold"),
        command=open_register
    ).pack(side="left")

    # Default Credentials Hint
    hint_box = ctk.CTkFrame(card, fg_color="#F6F4FF", corner_radius=8)
    hint_box.pack(fill="x", padx=45, pady=(12, 0))

    ctk.CTkLabel(
        hint_box,
        text="🔑 Default Admin: admin / admin123",
        font=("Arial", 11, "bold"),
        text_color=PURPLE
    ).pack(pady=6)


# ==============================
# STANDALONE ENTRY POINT
# ==============================

if __name__ == "__main__":
    ctk.set_appearance_mode("light")

    app = ctk.CTk()
    app.geometry("900x650")
    app.minsize(800, 580)
    app.title("RecallBox - Login")

    def run_dashboard():
        app.destroy()
        import subprocess
        subprocess.Popen([sys.executable, os.path.join(PROJECT_ROOT, "revision", "revision_ui.py")])

    def run_admin():
        app.destroy()
        import subprocess
        subprocess.Popen([sys.executable, os.path.join(PROJECT_ROOT, "revision", "admin_ui.py")])

    def run_register():
        from revision.register import show_register
        show_register(app, lambda: show_login(app, run_register, run_dashboard, run_admin))

    show_login(app, run_register, run_dashboard, run_admin)
    app.mainloop()
