import os
import sys

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

import customtkinter as ctk
from tkinter import messagebox
from revision_api.database import register_user


PURPLE = "#6957D8"
DARK_PURPLE = "#5544B8"
LIGHT_PURPLE = "#EEEAFE"
BACKGROUND = "#F6F4FF"
TEXT = "#25243A"
MUTED = "#85849A"
WHITE = "#FFFFFF"
BORDER = "#E5E1F5"


def show_register(root, open_login):

    root.configure(fg_color=BACKGROUND)

    for widget in root.winfo_children():
        widget.destroy()

    # Main card
    card = ctk.CTkFrame(
        root,
        width=460,
        height=610,
        fg_color=WHITE,
        corner_radius=24,
        border_width=1,
        border_color=BORDER
    )

    card.place(relx=0.5, rely=0.5, anchor="center")
    card.pack_propagate(False)

    # Logo
    ctk.CTkLabel(
        card,
        text="RecallBox",
        font=("Arial", 34, "bold"),
        text_color=PURPLE
    ).pack(pady=(28, 5))

    ctk.CTkLabel(
        card,
        text="Create your account",
        font=("Arial", 21, "bold"),
        text_color=TEXT
    ).pack(pady=(8, 4))

    ctk.CTkLabel(
        card,
        text="Start your smart revision journey",
        font=("Arial", 13),
        text_color=MUTED
    ).pack(pady=(0, 18))

    # Input styling
    entry_style = {
        "width": 350,
        "height": 45,
        "corner_radius": 10,
        "border_width": 1,
        "border_color": BORDER,
        "fg_color": "#FAF9FF",
        "text_color": TEXT,
        "placeholder_text_color": MUTED,
        "font": ("Arial", 13)
    }

    username = ctk.CTkEntry(
        card,
        placeholder_text="Username",
        **entry_style
    )
    username.pack(pady=7)

    email = ctk.CTkEntry(
        card,
        placeholder_text="Email address",
        **entry_style
    )
    email.pack(pady=7)

    password = ctk.CTkEntry(
        card,
        placeholder_text="Password",
        show="*",
        **entry_style
    )
    password.pack(pady=7)

    confirm_password = ctk.CTkEntry(
        card,
        placeholder_text="Confirm password",
        show="*",
        **entry_style
    )
    confirm_password.pack(pady=7)

    # Password visibility
    show_password = ctk.BooleanVar(value=False)

    def toggle_password():

        if show_password.get():
            password.configure(show="")
            confirm_password.configure(show="")
        else:
            password.configure(show="*")
            confirm_password.configure(show="*")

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
    ).pack(anchor="w", padx=55, pady=(5, 0))

    # Registration functionality
    def create_account():

        name = username.get().strip()
        user_email = email.get().strip()
        user_password = password.get()
        confirm = confirm_password.get()

        if not name or not user_email or not user_password or not confirm:
            messagebox.showwarning(
                "Missing Details",
                "Please fill in all fields."
            )
            return

        if "@" not in user_email or "." not in user_email:
            messagebox.showwarning(
                "Invalid Email",
                "Please enter a valid email address."
            )
            return

        if len(user_password) < 8:
            messagebox.showwarning(
                "Weak Password",
                "Password must contain at least 8 characters."
            )
            return

        if user_password != confirm:
            messagebox.showerror(
                "Password Error",
                "Passwords do not match."
            )
            return

        success = register_user(
            name,
            user_email,
            user_password
        )

        if success:
            messagebox.showinfo(
                "Success",
                "Account created successfully!"
            )
            open_login()

        else:
            messagebox.showerror(
                "Registration Failed",
                "This email is already registered."
            )

    # Main button
    ctk.CTkButton(
        card,
        text="Create Account",
        width=350,
        height=47,
        corner_radius=10,
        fg_color=PURPLE,
        hover_color=DARK_PURPLE,
        text_color=WHITE,
        font=("Arial", 15, "bold"),
        command=create_account
    ).pack(pady=(17, 12))

    # Login navigation
    ctk.CTkLabel(
        card,
        text="Already have an account?",
        font=("Arial", 12),
        text_color=MUTED
    ).pack(pady=(5, 0))

    ctk.CTkButton(
        card,
        text="Login",
        width=120,
        height=30,
        fg_color="transparent",
        hover_color=LIGHT_PURPLE,
        text_color=PURPLE,
        font=("Arial", 13, "bold"),
        command=open_login
    ).pack(pady=3)