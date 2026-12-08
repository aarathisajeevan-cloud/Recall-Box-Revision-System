import customtkinter as ctk


class SettingsPage(ctk.CTkFrame):

    def __init__(self, parent):
        super().__init__(parent, fg_color="#F7F6FC", corner_radius=0)

        self.pack_propagate(False)

        container = ctk.CTkScrollableFrame(self, fg_color="#F7F6FC", corner_radius=0)
        container.pack(fill="both", expand=True, padx=25, pady=20)

        ctk.CTkLabel(
            container, text="Settings", font=("Arial", 27, "bold"), text_color="#302A45"
        ).pack(anchor="w", pady=(5, 3))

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
        ctk.CTkButton(
            container,
            text="Save Settings",
            fg_color="#6955D9",
            hover_color="#5844C4",
            command=self.save_settings,
        ).pack(anchor="w", pady=15)

        self.status = ctk.CTkLabel(
            container, text="", text_color="#218653", font=("Arial", 12)
        )
        self.status.pack(anchor="w")

    def create_field(self, parent, label):
        ctk.CTkLabel(parent, text=label, text_color="#77718F").pack(
            anchor="w", padx=20, pady=(5, 3)
        )

        entry = ctk.CTkEntry(
            parent, width=350, height=38, placeholder_text=label, border_color="#DDD6F2"
        )
        entry.pack(anchor="w", padx=20, pady=(0, 10))
        return entry

    def change_theme(self, value):
        ctk.set_appearance_mode(value.lower())

    def save_settings(self):
        # Temporary frontend-only save confirmation.
        # Persistent account settings will be connected to the backend later.
        self.status.configure(text="Settings updated for this session.")
