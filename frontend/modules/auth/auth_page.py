"""Themed Login and Registration screens matching RecallBox's UI palette."""

import re
import customtkinter as ctk

from services.async_ui import run_async


BG_COLOR = "#F7F6FC"
CARD_BG = "#FFFFFF"
CARD_BORDER = "#EEEAF8"
PURPLE = "#6955D9"
PURPLE_HOVER = "#5743C1"
LIGHT_PURPLE = "#EEEAFE"
TEXT_DARK = "#302A45"
TEXT_MUTED = "#77718F"
INPUT_BORDER = "#DDD6F2"
ERROR_RED = "#D93848"
SUCCESS_GREEN = "#218653"

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class AuthPage(ctk.CTkFrame):
    """Authentication gate hosting Login and Registration views."""

    def __init__(self, parent, api_client, on_auth_success, initial_error=None):
        super().__init__(parent, fg_color=BG_COLOR, corner_radius=0)
        self.api_client = api_client
        self.on_auth_success = on_auth_success
        self.mode = "login"
        self.is_submitting = False

        self.wrapper = ctk.CTkScrollableFrame(self, fg_color=BG_COLOR, corner_radius=0)
        self.wrapper.pack(fill="both", expand=True)

        self.card = ctk.CTkFrame(
            self.wrapper,
            fg_color=CARD_BG,
            corner_radius=18,
            border_width=1,
            border_color=CARD_BORDER,
            width=460,
        )
        self.card.pack(pady=(45, 35), padx=20)

        self._render_form(initial_error=initial_error)

    def _clear_card(self):
        for widget in self.card.winfo_children():
            widget.destroy()

    def _render_form(self, initial_error=None):
        self._clear_card()
        self.is_submitting = False

        # Brand header
        brand_bar = ctk.CTkFrame(self.card, fg_color=PURPLE, corner_radius=14)
        brand_bar.pack(fill="x", padx=20, pady=(20, 16))

        ctk.CTkLabel(
            brand_bar,
            text="RecallBox",
            font=("Arial", 24, "bold"),
            text_color="#FFFFFF",
        ).pack(anchor="w", padx=20, pady=(14, 2))

        ctk.CTkLabel(
            brand_bar,
            text="Smart Revision & Question Bank System",
            font=("Arial", 12),
            text_color="#E7E1FF",
        ).pack(anchor="w", padx=20, pady=(0, 14))

        # Mode switcher tabs
        tabs = ctk.CTkFrame(self.card, fg_color=LIGHT_PURPLE, corner_radius=10)
        tabs.pack(fill="x", padx=28, pady=(0, 14))
        tabs.grid_columnconfigure((0, 1), weight=1)

        login_active = self.mode == "login"
        ctk.CTkButton(
            tabs,
            text="Sign In",
            height=36,
            corner_radius=8,
            fg_color=PURPLE if login_active else "transparent",
            hover_color=PURPLE_HOVER if login_active else "#E2DCFC",
            text_color="#FFFFFF" if login_active else PURPLE,
            font=("Arial", 13, "bold"),
            command=lambda: self._switch_mode("login"),
        ).grid(row=0, column=0, padx=4, pady=4, sticky="ew")

        ctk.CTkButton(
            tabs,
            text="Create Account",
            height=36,
            corner_radius=8,
            fg_color=PURPLE if not login_active else "transparent",
            hover_color=PURPLE_HOVER if not login_active else "#E2DCFC",
            text_color="#FFFFFF" if not login_active else PURPLE,
            font=("Arial", 13, "bold"),
            command=lambda: self._switch_mode("register"),
        ).grid(row=0, column=1, padx=4, pady=4, sticky="ew")

        if self.mode == "login":
            self._build_login_fields()
        else:
            self._build_register_fields()

        self.status_label = ctk.CTkLabel(
            self.card,
            text=initial_error or "",
            font=("Arial", 12),
            text_color=ERROR_RED,
            wraplength=390,
            justify="left",
        )
        self.status_label.pack(anchor="w", padx=28, pady=(4, 18))

    def _switch_mode(self, target_mode):
        if self.is_submitting or self.mode == target_mode:
            return
        self.mode = target_mode
        self._render_form()

    def _add_field(self, label, placeholder, show=""):
        ctk.CTkLabel(
            self.card,
            text=label,
            font=("Arial", 12, "bold"),
            text_color=TEXT_DARK,
        ).pack(anchor="w", padx=28, pady=(8, 3))

        entry = ctk.CTkEntry(
            self.card,
            width=404,
            height=40,
            placeholder_text=placeholder,
            border_color=INPUT_BORDER,
            show=show,
        )
        entry.pack(padx=28, pady=(0, 4))
        return entry

    def _build_login_fields(self):
        ctk.CTkLabel(
            self.card,
            text="Welcome back! Sign in to continue.",
            font=("Arial", 14),
            text_color=TEXT_MUTED,
        ).pack(anchor="w", padx=28, pady=(0, 8))

        self.login_identifier = self._add_field("Username or Email", "Enter your username or email")
        self.login_password = self._add_field("Password", "Enter your password", show="*")

        self.show_login_pwd = ctk.BooleanVar(value=False)
        ctk.CTkCheckBox(
            self.card,
            text="Show password",
            variable=self.show_login_pwd,
            command=lambda: self.login_password.configure(show="" if self.show_login_pwd.get() else "*"),
            fg_color=PURPLE,
            text_color=TEXT_MUTED,
            font=("Arial", 12),
        ).pack(anchor="w", padx=28, pady=(6, 14))

        self.submit_btn = ctk.CTkButton(
            self.card,
            text="Sign In",
            width=404,
            height=42,
            corner_radius=10,
            fg_color=PURPLE,
            hover_color=PURPLE_HOVER,
            font=("Arial", 14, "bold"),
            command=self.handle_login,
        )
        self.submit_btn.pack(padx=28, pady=(4, 6))

        self.login_identifier.bind("<Return>", lambda _e: self.handle_login())
        self.login_password.bind("<Return>", lambda _e: self.handle_login())

    def _build_register_fields(self):
        ctk.CTkLabel(
            self.card,
            text="Create your student account to start revising.",
            font=("Arial", 14),
            text_color=TEXT_MUTED,
        ).pack(anchor="w", padx=28, pady=(0, 6))

        self.reg_full_name = self._add_field("Full Name", "e.g. Aarathi S")
        self.reg_username = self._add_field("Username", "e.g. aarathi_26")
        self.reg_email = self._add_field("Email Address", "e.g. aarathi@example.com")
        self.reg_password = self._add_field("Password (min 8 characters)", "Create a password", show="*")
        self.reg_confirm = self._add_field("Confirm Password", "Re-enter your password", show="*")

        self.show_reg_pwd = ctk.BooleanVar(value=False)

        def _toggle():
            ch = "" if self.show_reg_pwd.get() else "*"
            self.reg_password.configure(show=ch)
            self.reg_confirm.configure(show=ch)

        ctk.CTkCheckBox(
            self.card,
            text="Show passwords",
            variable=self.show_reg_pwd,
            command=_toggle,
            fg_color=PURPLE,
            text_color=TEXT_MUTED,
            font=("Arial", 12),
        ).pack(anchor="w", padx=28, pady=(6, 14))

        self.submit_btn = ctk.CTkButton(
            self.card,
            text="Create Account",
            width=404,
            height=42,
            corner_radius=10,
            fg_color=PURPLE,
            hover_color=PURPLE_HOVER,
            font=("Arial", 14, "bold"),
            command=self.handle_register,
        )
        self.submit_btn.pack(padx=28, pady=(4, 6))

        self.reg_confirm.bind("<Return>", lambda _e: self.handle_register())

    def _set_status(self, message, color=ERROR_RED):
        if self.winfo_exists() and hasattr(self, "status_label"):
            self.status_label.configure(text=message, text_color=color)

    def _set_loading(self, loading, button_text):
        self.is_submitting = loading
        if self.winfo_exists() and hasattr(self, "submit_btn"):
            self.submit_btn.configure(
                state="disabled" if loading else "normal",
                text=button_text,
            )

    def handle_login(self):
        if self.is_submitting:
            return
        identifier = self.login_identifier.get().strip()
        password = self.login_password.get()

        if not identifier:
            self._set_status("Please enter your username or email.")
            return
        if not password:
            self._set_status("Please enter your password.")
            return

        self._set_status("Signing in...", PURPLE)
        self._set_loading(True, "Signing in...")

        run_async(
            self,
            lambda: self.api_client.login(identifier, password),
            lambda res: self._on_auth_complete(res, "Sign In"),
        )

    def handle_register(self):
        if self.is_submitting:
            return
        full_name = self.reg_full_name.get().strip()
        username = self.reg_username.get().strip()
        email = self.reg_email.get().strip()
        password = self.reg_password.get()
        confirm = self.reg_confirm.get()

        if len(full_name) < 2:
            self._set_status("Full Name must be at least 2 characters.")
            return
        if len(username) < 3:
            self._set_status("Username must be at least 3 characters.")
            return
        if not EMAIL_RE.match(email):
            self._set_status("Please enter a valid email address.")
            return
        if len(password) < 8:
            self._set_status("Password must be at least 8 characters long.")
            return
        if password != confirm:
            self._set_status("Passwords do not match.")
            return

        self._set_status("Creating your account...", PURPLE)
        self._set_loading(True, "Creating account...")

        run_async(
            self,
            lambda: self.api_client.register(username, email, password, full_name=full_name),
            lambda res: self._on_auth_complete(res, "Create Account"),
        )

    def _on_auth_complete(self, res, default_btn_text):
        if not self.winfo_exists():
            return
        self._set_loading(False, default_btn_text)
        if res.get("ok"):
            self._set_status("Success!", SUCCESS_GREEN)
            self.on_auth_success(res["data"].get("user"))
        else:
            self._set_status(res.get("error") or "Authentication failed.", ERROR_RED)
