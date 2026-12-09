import re
import customtkinter as ctk

from services.async_ui import run_async


EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class SettingsPage(ctk.CTkFrame):

    def __init__(self, parent, api_client=None, on_logout=None, on_auth_expired=None):
        super().__init__(parent, fg_color="#F7F6FC", corner_radius=0)

        self.api_client = api_client
        self.on_logout = on_logout
        self.on_auth_expired = on_auth_expired
        self.is_saving_profile = False
        self.is_changing_password = False
        self.is_logging_out = False

        self.pack_propagate(False)

        container = ctk.CTkScrollableFrame(self, fg_color="#F7F6FC", corner_radius=0)
        container.pack(fill="both", expand=True, padx=25, pady=20)

        header_row = ctk.CTkFrame(container, fg_color="transparent")
        header_row.pack(fill="x", pady=(5, 3))

        ctk.CTkLabel(
            header_row, text="Settings", font=("Arial", 27, "bold"), text_color="#302A45"
        ).pack(side="left")

        if self.api_client is not None:
            self.logout_btn = ctk.CTkButton(
                header_row,
                text="Logout",
                width=100,
                height=36,
                corner_radius=8,
                fg_color="#FEECEE",
                hover_color="#FDD8DC",
                text_color="#D93848",
                font=("Arial", 13, "bold"),
                command=self.handle_logout,
            )
            self.logout_btn.pack(side="right")

        ctk.CTkLabel(
            container,
            text="Manage your account and application preferences.",
            font=("Arial", 13),
            text_color="#77718F",
        ).pack(anchor="w", pady=(0, 20))

        # Account section
        account = ctk.CTkFrame(
            container,
            fg_color="white",
            corner_radius=15,
            border_width=1,
            border_color="#EEEAF8",
        )
        account.pack(fill="x", pady=10)

        ctk.CTkLabel(
            account,
            text="Account Information",
            font=("Arial", 19, "bold"),
            text_color="#39334F",
        ).pack(anchor="w", padx=20, pady=(18, 12))

        self.name_entry = self.create_field(account, "Full Name")
        self.email_entry = self.create_field(account, "Email Address")
        self.username_entry = self.create_field(account, "Username")

        # Preferences section
        preferences = ctk.CTkFrame(
            container,
            fg_color="white",
            corner_radius=15,
            border_width=1,
            border_color="#EEEAF8",
        )
        preferences.pack(fill="x", pady=10)

        ctk.CTkLabel(
            preferences,
            text="Preferences",
            font=("Arial", 19, "bold"),
            text_color="#39334F",
        ).pack(anchor="w", padx=20, pady=(18, 12))

        self.theme = ctk.StringVar(value="Light")
        ctk.CTkLabel(preferences, text="Appearance", text_color="#77718F").pack(
            anchor="w", padx=20
        )

        ctk.CTkOptionMenu(
            preferences,
            values=["Light", "Dark", "System"],
            variable=self.theme,
            command=self.change_theme,
            fg_color="#6955D9",
            button_color="#5844C4",
        ).pack(anchor="w", padx=20, pady=(5, 15))

        self.reminders = ctk.BooleanVar(value=True)
        ctk.CTkSwitch(
            preferences,
            text="Enable revision reminders",
            variable=self.reminders,
            progress_color="#6955D9",
        ).pack(anchor="w", padx=20, pady=(5, 20))

        # Save button
        self.save_btn = ctk.CTkButton(
            container,
            text="Save Settings",
            fg_color="#6955D9",
            hover_color="#5844C4",
            command=self.save_settings,
        )
        self.save_btn.pack(anchor="w", pady=(10, 4))

        self.status = ctk.CTkLabel(
            container, text="", text_color="#218653", font=("Arial", 12), wraplength=520, justify="left"
        )
        self.status.pack(anchor="w", pady=(0, 12))

        # Change Password section
        security = ctk.CTkFrame(
            container,
            fg_color="white",
            corner_radius=15,
            border_width=1,
            border_color="#EEEAF8",
        )
        security.pack(fill="x", pady=10)

        ctk.CTkLabel(
            security,
            text="Change Password",
            font=("Arial", 19, "bold"),
            text_color="#39334F",
        ).pack(anchor="w", padx=20, pady=(18, 12))

        self.current_pwd_entry = self.create_field(security, "Current Password", show="*")
        self.new_pwd_entry = self.create_field(security, "New Password", show="*")
        self.confirm_pwd_entry = self.create_field(security, "Confirm New Password", show="*")

        self.show_pwd_var = ctk.BooleanVar(value=False)

        def _toggle_pwds():
            ch = "" if self.show_pwd_var.get() else "*"
            self.current_pwd_entry.configure(show=ch)
            self.new_pwd_entry.configure(show=ch)
            self.confirm_pwd_entry.configure(show=ch)

        ctk.CTkCheckBox(
            security,
            text="Show passwords",
            variable=self.show_pwd_var,
            command=_toggle_pwds,
            fg_color="#6955D9",
            text_color="#77718F",
            font=("Arial", 12),
        ).pack(anchor="w", padx=20, pady=(2, 12))

        self.change_pwd_btn = ctk.CTkButton(
            security,
            text="Update Password",
            fg_color="#6955D9",
            hover_color="#5844C4",
            command=self.change_password,
        )
        self.change_pwd_btn.pack(anchor="w", padx=20, pady=(0, 10))

        self.pwd_status = ctk.CTkLabel(
            security, text="", text_color="#218653", font=("Arial", 12), wraplength=520, justify="left"
        )
        self.pwd_status.pack(anchor="w", padx=20, pady=(0, 16))

        if self.api_client is not None:
            if isinstance(self.api_client.user, dict):
                self._populate_user(self.api_client.user)
            self._refresh_profile_async()

    def create_field(self, parent, label, show=""):
        ctk.CTkLabel(parent, text=label, text_color="#77718F").pack(
            anchor="w", padx=20, pady=(5, 3)
        )

        entry = ctk.CTkEntry(
            parent,
            width=350,
            height=38,
            placeholder_text=label,
            border_color="#DDD6F2",
            show=show,
        )
        entry.pack(anchor="w", padx=20, pady=(0, 10))
        return entry

    def _populate_user(self, user):
        if not self.winfo_exists() or not isinstance(user, dict):
            return
        self.name_entry.delete(0, "end")
        self.name_entry.insert(0, user.get("full_name") or "")

        self.email_entry.delete(0, "end")
        self.email_entry.insert(0, user.get("email") or "")

        self.username_entry.delete(0, "end")
        self.username_entry.insert(0, user.get("username") or "")

        theme_val = (user.get("theme") or "light").capitalize()
        if theme_val in ("Light", "Dark", "System"):
            self.theme.set(theme_val)

        if "reminders_enabled" in user:
            self.reminders.set(bool(user["reminders_enabled"]))

    def _refresh_profile_async(self):
        if self.api_client is None or not self.winfo_exists():
            return
        run_async(self, self.api_client.get_profile, self._on_profile_loaded)

    def _on_profile_loaded(self, res):
        if not self.winfo_exists():
            return
        if res.get("ok"):
            self._populate_user(res["data"].get("user"))
        elif res.get("auth_error") and self.on_auth_expired:
            self.on_auth_expired()

    def change_theme(self, value):
        ctk.set_appearance_mode(value.lower())

    def save_settings(self):
        if self.api_client is None:
            self.status.configure(text="Settings updated for this session.", text_color="#218653")
            return
        if self.is_saving_profile:
            return

        full_name = self.name_entry.get().strip()
        email = self.email_entry.get().strip()
        username = self.username_entry.get().strip()
        theme_val = self.theme.get().lower()
        reminders_val = bool(self.reminders.get())

        if len(full_name) < 2:
            self.status.configure(text="Full Name must be at least 2 characters.", text_color="#D93848")
            return
        if len(username) < 3:
            self.status.configure(text="Username must be at least 3 characters.", text_color="#D93848")
            return
        if not EMAIL_RE.match(email):
            self.status.configure(text="Please enter a valid email address.", text_color="#D93848")
            return

        self.is_saving_profile = True
        self.save_btn.configure(state="disabled", text="Saving...")
        self.status.configure(text="Saving profile...", text_color="#6955D9")

        run_async(
            self,
            lambda: self.api_client.update_profile(
                full_name=full_name,
                username=username,
                email=email,
                theme=theme_val,
                reminders_enabled=reminders_val,
            ),
            self._on_profile_saved,
        )

    def _on_profile_saved(self, res):
        if not self.winfo_exists():
            return
        self.is_saving_profile = False
        self.save_btn.configure(state="normal", text="Save Settings")

        if res.get("ok"):
            self._populate_user(res["data"].get("user"))
            self.status.configure(text="Account settings saved.", text_color="#218653")
        elif res.get("auth_error") and self.on_auth_expired:
            self.on_auth_expired()
        else:
            self.status.configure(text=res.get("error") or "Failed to update settings.", text_color="#D93848")

    def change_password(self):
        if self.api_client is None or self.is_changing_password:
            return

        curr = self.current_pwd_entry.get()
        new_pwd = self.new_pwd_entry.get()
        confirm = self.confirm_pwd_entry.get()

        if not curr:
            self.pwd_status.configure(text="Current password is required.", text_color="#D93848")
            return
        if len(new_pwd) < 8:
            self.pwd_status.configure(text="New password must be at least 8 characters.", text_color="#D93848")
            return
        if new_pwd != confirm:
            self.pwd_status.configure(text="New passwords do not match.", text_color="#D93848")
            return

        self.is_changing_password = True
        self.change_pwd_btn.configure(state="disabled", text="Updating...")
        self.pwd_status.configure(text="Updating password...", text_color="#6955D9")

        run_async(
            self,
            lambda: self.api_client.change_password(curr, new_pwd, confirm),
            self._on_password_changed,
        )

    def _on_password_changed(self, res):
        if not self.winfo_exists():
            return
        self.is_changing_password = False
        self.change_pwd_btn.configure(state="normal", text="Update Password")

        if res.get("ok"):
            self.current_pwd_entry.delete(0, "end")
            self.new_pwd_entry.delete(0, "end")
            self.confirm_pwd_entry.delete(0, "end")
            self.pwd_status.configure(text="Password updated successfully.", text_color="#218653")
        elif res.get("auth_error") and self.on_auth_expired:
            self.on_auth_expired()
        else:
            self.pwd_status.configure(text=res.get("error") or "Failed to update password.", text_color="#D93848")

    def handle_logout(self):
        if self.api_client is None or self.is_logging_out:
            return
        self.is_logging_out = True
        if hasattr(self, "logout_btn"):
            self.logout_btn.configure(state="disabled", text="Logging out...")

        run_async(
            self,
            self.api_client.logout,
            lambda _res: self._on_logout_finished(),
        )

    def _on_logout_finished(self):
        self.is_logging_out = False
        if self.on_logout:
            self.on_logout()
