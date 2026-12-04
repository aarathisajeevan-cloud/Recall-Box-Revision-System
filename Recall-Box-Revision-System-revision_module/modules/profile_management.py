"""
User Profile Management Module for RecallBox.

Provides:
1. Profile Overview (Avatar, Full Name, Username, Email, Account Creation Date, Question stats).
2. Edit Profile (Full Name, Username, Email with uniqueness & format validation).
3. Change Password (Current Password verification, minimum length, confirmation check, PBKDF2 hashing).
4. Profile Settings & Logout (Session clearance and transition back to login).
"""

import customtkinter as ctk
from tkinter import messagebox
from services.profile_service import (
    get_profile,
    update_profile,
    update_username,
    update_password,
    perform_logout
)
from revision_api.database import get_question_stats

# Visual Theme Constants
PURPLE = "#6957D8"
DARK_PURPLE = "#5544B8"
LIGHT_PURPLE = "#EEEAFE"
BG = "#F7F7FC"
TEXT = "#25243A"
MUTED = "#85849A"
WHITE = "#FFFFFF"
BORDER = "#E5E1F5"
SUCCESS = "#2EAD63"
DANGER = "#E5484D"


class ProfileManagementUI:
    def __init__(self, parent, user_id, on_logout_callback=None):
        self.parent = parent
        self.user_id = user_id
        self.on_logout_callback = on_logout_callback

        self.current_user = get_profile(self.user_id) or {
            "user_id": self.user_id,
            "full_name": "User",
            "username": "user",
            "email": "user@example.com",
            "created_at": "Unknown"
        }

        # Show profile overview initially
        self.show_overview()

    def clear(self):
        for widget in self.parent.winfo_children():
            widget.destroy()

    def refresh_user(self):
        updated = get_profile(self.user_id)
        if updated:
            self.current_user = updated

    # =========================================================================
    # A. PROFILE OVERVIEW
    # =========================================================================
    def show_overview(self):
        self.refresh_user()
        self.clear()

        # Header
        header = ctk.CTkFrame(self.parent, fg_color="transparent")
        header.pack(fill="x", pady=(15, 10))

        ctk.CTkLabel(
            header,
            text="User Profile",
            font=("Arial", 28, "bold"),
            text_color=TEXT
        ).pack(anchor="w")

        ctk.CTkLabel(
            header,
            text="Manage your personal information, credentials, and revision account.",
            font=("Arial", 14),
            text_color=MUTED
        ).pack(anchor="w", pady=(2, 0))

        # Main Scrollable Area
        scroll = ctk.CTkScrollableFrame(self.parent, fg_color="transparent")
        scroll.pack(fill="both", expand=True, pady=5)

        # Profile Hero Card
        hero_card = ctk.CTkFrame(
            scroll,
            fg_color=WHITE,
            corner_radius=18,
            border_width=1,
            border_color=BORDER
        )
        hero_card.pack(fill="x", pady=(0, 20))

        hero_content = ctk.CTkFrame(hero_card, fg_color="transparent")
        hero_content.pack(fill="x", padx=25, pady=25)

        # Avatar circle / badge
        avatar_frame = ctk.CTkFrame(
            hero_content,
            width=80,
            height=80,
            corner_radius=40,
            fg_color=LIGHT_PURPLE
        )
        avatar_frame.pack(side="left", padx=(0, 25))
        avatar_frame.pack_propagate(False)

        initials = (self.current_user.get("full_name") or self.current_user.get("username") or "U")[:2].upper()
        ctk.CTkLabel(
            avatar_frame,
            text=initials,
            font=("Arial", 28, "bold"),
            text_color=PURPLE
        ).place(relx=0.5, rely=0.5, anchor="center")

        # Name and basic info
        info_box = ctk.CTkFrame(hero_content, fg_color="transparent")
        info_box.pack(side="left", fill="both", expand=True)

        full_name = self.current_user.get("full_name") or self.current_user.get("username") or "RecallBox Learner"
        ctk.CTkLabel(
            info_box,
            text=full_name,
            font=("Arial", 22, "bold"),
            text_color=TEXT
        ).pack(anchor="w")

        # Username and inline update button
        user_row = ctk.CTkFrame(info_box, fg_color="transparent")
        user_row.pack(anchor="w", pady=(3, 0))

        ctk.CTkLabel(
            user_row,
            text=f"@{self.current_user.get('username', '')}",
            font=("Arial", 14, "bold"),
            text_color=PURPLE,
            fg_color=LIGHT_PURPLE,
            corner_radius=6,
            padx=10,
            pady=3
        ).pack(side="left", padx=(0, 10))

        ctk.CTkButton(
            user_row,
            text="✏ Update Username",
            width=135,
            height=28,
            corner_radius=6,
            fg_color=PURPLE,
            hover_color=DARK_PURPLE,
            text_color=WHITE,
            font=("Arial", 12, "bold"),
            command=self.open_update_username_dialog
        ).pack(side="left")

        ctk.CTkLabel(
            info_box,
            text=f"Email: {self.current_user.get('email', '')}",
            font=("Arial", 13),
            text_color=MUTED
        ).pack(anchor="w", pady=(3, 0))

        created_str = str(self.current_user.get("created_at", ""))[:10]
        ctk.CTkLabel(
            info_box,
            text=f"Member since: {created_str if created_str else 'Recently joined'}",
            font=("Arial", 12),
            text_color=PURPLE
        ).pack(anchor="w", pady=(3, 0))

        # Quick Actions Strip
        actions_card = ctk.CTkFrame(scroll, fg_color="transparent")
        actions_card.pack(fill="x", pady=(0, 20))

        ctk.CTkButton(
            actions_card,
            text="👤 Update Username",
            fg_color=PURPLE,
            hover_color=DARK_PURPLE,
            height=42,
            font=("Arial", 13, "bold"),
            command=self.open_update_username_dialog
        ).pack(side="left", padx=(0, 10), fill="x", expand=True)

        ctk.CTkButton(
            actions_card,
            text="✏ Edit Full Profile",
            fg_color=LIGHT_PURPLE,
            hover_color="#DCD4FF",
            text_color=PURPLE,
            height=42,
            font=("Arial", 13, "bold"),
            command=self.show_edit_profile
        ).pack(side="left", padx=(0, 10), fill="x", expand=True)

        ctk.CTkButton(
            actions_card,
            text="🔒 Change Password",
            fg_color=LIGHT_PURPLE,
            hover_color="#DCD4FF",
            text_color=PURPLE,
            height=42,
            font=("Arial", 13, "bold"),
            command=self.show_change_password
        ).pack(side="left", padx=(0, 10), fill="x", expand=True)

        ctk.CTkButton(
            actions_card,
            text="🚪 Logout",
            fg_color="#FEECEE",
            hover_color="#FDD8DC",
            text_color=DANGER,
            height=42,
            font=("Arial", 13, "bold"),
            command=self.handle_logout
        ).pack(side="left", fill="x", expand=True)

        # Account Details Section
        details_card = ctk.CTkFrame(
            scroll,
            fg_color=WHITE,
            corner_radius=16,
            border_width=1,
            border_color=BORDER
        )
        details_card.pack(fill="x", pady=(0, 20))

        ctk.CTkLabel(
            details_card,
            text="Account Information",
            font=("Arial", 18, "bold"),
            text_color=TEXT
        ).pack(anchor="w", padx=25, pady=(20, 15))

        detail_rows = [
            ("User ID", f"#{self.current_user.get('user_id', '')}"),
            ("Full Name", self.current_user.get("full_name") or "-"),
            ("Username", self.current_user.get("username") or "-"),
            ("Email Address", self.current_user.get("email") or "-"),
            ("Account Creation Date", str(self.current_user.get("created_at") or "Unknown")),
            ("Account Status", "Active (Authenticated)")
        ]

        for label, val in detail_rows:
            row = ctk.CTkFrame(details_card, fg_color="#FAF9FF", corner_radius=10)
            row.pack(fill="x", padx=25, pady=5)

            ctk.CTkLabel(
                row,
                text=label,
                width=180,
                anchor="w",
                font=("Arial", 13, "bold"),
                text_color=MUTED
            ).pack(side="left", padx=16, pady=10)

            ctk.CTkLabel(
                row,
                text=val,
                font=("Arial", 13),
                text_color=TEXT
            ).pack(side="left", padx=10, pady=10)

        ctk.CTkLabel(details_card, text="", height=10).pack()

        # Learner Question Statistics Card
        stats = get_question_stats(self.user_id)
        stats_card = ctk.CTkFrame(
            scroll,
            fg_color=WHITE,
            corner_radius=16,
            border_width=1,
            border_color=BORDER
        )
        stats_card.pack(fill="x", pady=(0, 20))

        ctk.CTkLabel(
            stats_card,
            text="Your Repository Summary",
            font=("Arial", 18, "bold"),
            text_color=TEXT
        ).pack(anchor="w", padx=25, pady=(20, 15))

        stat_strip = ctk.CTkFrame(stats_card, fg_color="transparent")
        stat_strip.pack(fill="x", padx=25, pady=(0, 20))

        stat_boxes = [
            ("Total Questions", str(stats["total"])),
            ("Multiple Choice", str(stats["mcq"])),
            ("True / False", str(stats.get("true_false", 0))),
            ("Other Formats", str(stats.get("short_answer", 0) + stats.get("long_answer", 0))),
        ]

        for title, val in stat_boxes:
            box = ctk.CTkFrame(stat_strip, fg_color="#FAF9FF", corner_radius=12, height=80)
            box.pack(side="left", fill="both", expand=True, padx=5)
            box.pack_propagate(False)

            ctk.CTkLabel(box, text=title, font=("Arial", 12), text_color=MUTED).pack(pady=(12, 2))
            ctk.CTkLabel(box, text=val, font=("Arial", 22, "bold"), text_color=PURPLE).pack()

    # =========================================================================
    # DEDICATED STUDENT USERNAME UPDATE DIALOG
    # =========================================================================
    def open_update_username_dialog(self):
        """Open dedicated student username update dialog."""
        dialog = ctk.CTkToplevel(self.parent)
        dialog.title("Update Student Username")
        dialog.geometry("500x420")
        dialog.resizable(False, False)
        dialog.grab_set()

        ctk.CTkLabel(
            dialog,
            text="Update Student Username",
            font=("Arial", 20, "bold"),
            text_color=TEXT
        ).pack(anchor="w", padx=25, pady=(25, 4))

        ctk.CTkLabel(
            dialog,
            text="Students must maintain a valid, unique username for revision records, performance analytics, and exam score tracking.",
            font=("Arial", 12),
            text_color=MUTED,
            wraplength=450,
            justify="left"
        ).pack(anchor="w", padx=25, pady=(0, 15))

        # Current username display
        curr_box = ctk.CTkFrame(dialog, fg_color="#FAF9FF", corner_radius=10, border_width=1, border_color=BORDER)
        curr_box.pack(fill="x", padx=25, pady=(0, 15))
        ctk.CTkLabel(
            curr_box,
            text=f"Current Username: @{self.current_user.get('username', '')}",
            font=("Arial", 13, "bold"),
            text_color=PURPLE
        ).pack(padx=16, pady=10, anchor="w")

        # New username input
        ctk.CTkLabel(dialog, text="New Student Username *", font=("Arial", 13, "bold"), text_color=TEXT).pack(anchor="w", padx=25, pady=(5, 5))
        u_entry = ctk.CTkEntry(dialog, placeholder_text="e.g., student_alex, anand_26", height=42)
        u_entry.pack(fill="x", padx=25, pady=5)
        u_entry.focus()

        err_label = ctk.CTkLabel(dialog, text="", font=("Arial", 12))
        err_label.pack(anchor="w", padx=25, pady=(5, 10))

        def do_update():
            new_u = u_entry.get().strip()
            if not new_u:
                err_label.configure(text="Please enter a new username.", text_color=DANGER)
                return
            if new_u.lower() == (self.current_user.get("username") or "").lower():
                err_label.configure(text="New username cannot be identical to your current username.", text_color=DANGER)
                return

            success, msg = update_username(self.user_id, new_u)
            if success:
                messagebox.showinfo(
                    "Username Updated",
                    f"Your student username has been successfully updated to @{new_u}!",
                    parent=dialog
                )
                dialog.destroy()
                self.show_overview()
            else:
                err_label.configure(text=msg, text_color=DANGER)

        btn_row = ctk.CTkFrame(dialog, fg_color="transparent")
        btn_row.pack(fill="x", padx=25, pady=(15, 20))

        ctk.CTkButton(
            btn_row,
            text="Save Username",
            fg_color=PURPLE,
            hover_color=DARK_PURPLE,
            height=42,
            font=("Arial", 13, "bold"),
            command=do_update
        ).pack(side="left", padx=(0, 10))

        ctk.CTkButton(
            btn_row,
            text="Cancel",
            fg_color="#EDEAFB",
            text_color=PURPLE,
            hover_color="#DFD8F9",
            height=42,
            font=("Arial", 13, "bold"),
            command=dialog.destroy
        ).pack(side="left")

    # =========================================================================
    # B. EDIT PROFILE
    # =========================================================================
    def show_edit_profile(self):
        self.refresh_user()
        self.clear()

        # Top Bar
        top_bar = ctk.CTkFrame(self.parent, fg_color="transparent")
        top_bar.pack(fill="x", pady=(10, 10))

        ctk.CTkButton(
            top_bar,
            text="← Back to Profile",
            fg_color="transparent",
            text_color=PURPLE,
            hover_color=LIGHT_PURPLE,
            font=("Arial", 13, "bold"),
            command=self.show_overview
        ).pack(side="left")

        ctk.CTkLabel(
            self.parent,
            text="Edit Profile Details",
            font=("Arial", 26, "bold"),
            text_color=TEXT
        ).pack(anchor="w", pady=(5, 3))

        ctk.CTkLabel(
            self.parent,
            text="Update your display name, username, and email address.",
            font=("Arial", 13),
            text_color=MUTED
        ).pack(anchor="w", pady=(0, 20))

        # Form Card
        form = ctk.CTkFrame(self.parent, fg_color=WHITE, corner_radius=16, border_width=1, border_color=BORDER)
        form.pack(fill="x", pady=5)

        # Full Name
        ctk.CTkLabel(form, text="Full Name *", font=("Arial", 13, "bold"), text_color=TEXT).pack(anchor="w", padx=30, pady=(25, 5))
        self.edit_name_entry = ctk.CTkEntry(form, height=42)
        self.edit_name_entry.pack(fill="x", padx=30, pady=5)
        self.edit_name_entry.insert(0, self.current_user.get("full_name") or "")

        # Username
        ctk.CTkLabel(form, text="Student Username *", font=("Arial", 13, "bold"), text_color=TEXT).pack(anchor="w", padx=30, pady=(15, 5))
        self.edit_username_entry = ctk.CTkEntry(form, height=42)
        self.edit_username_entry.pack(fill="x", padx=30, pady=5)
        self.edit_username_entry.insert(0, self.current_user.get("username") or "")
        ctk.CTkLabel(form, text="💡 Students must maintain a unique username for performance tracking and exam analytics.", font=("Arial", 11), text_color=MUTED).pack(anchor="w", padx=30, pady=(0, 2))

        # Email
        ctk.CTkLabel(form, text="Email Address *", font=("Arial", 13, "bold"), text_color=TEXT).pack(anchor="w", padx=30, pady=(15, 5))
        self.edit_email_entry = ctk.CTkEntry(form, height=42)
        self.edit_email_entry.pack(fill="x", padx=30, pady=5)
        self.edit_email_entry.insert(0, self.current_user.get("email") or "")

        # Feedback Label
        self.edit_status_label = ctk.CTkLabel(form, text="", font=("Arial", 12))
        self.edit_status_label.pack(anchor="w", padx=30, pady=(10, 0))

        # Buttons
        btn_row = ctk.CTkFrame(form, fg_color="transparent")
        btn_row.pack(fill="x", padx=30, pady=(25, 30))

        ctk.CTkButton(
            btn_row,
            text="Save Changes",
            fg_color=PURPLE,
            hover_color=DARK_PURPLE,
            height=44,
            font=("Arial", 14, "bold"),
            command=self.handle_save_profile
        ).pack(side="left", padx=(0, 15))

        ctk.CTkButton(
            btn_row,
            text="Cancel",
            fg_color="#EDEAFB",
            text_color=PURPLE,
            hover_color="#DFD8F9",
            height=44,
            font=("Arial", 14, "bold"),
            command=self.show_overview
        ).pack(side="left")

    def handle_save_profile(self):
        full_name = self.edit_name_entry.get().strip()
        username = self.edit_username_entry.get().strip()
        email = self.edit_email_entry.get().strip()

        success, msg = update_profile(self.user_id, full_name, username, email)

        if success:
            messagebox.showinfo("Profile Updated", "Your profile details were updated successfully!", parent=self.parent)
            self.show_overview()
        else:
            self.edit_status_label.configure(text=msg, text_color=DANGER)
            messagebox.showerror("Update Error", msg, parent=self.parent)

    # =========================================================================
    # C. CHANGE PASSWORD
    # =========================================================================
    def show_change_password(self):
        self.clear()

        # Top Bar
        top_bar = ctk.CTkFrame(self.parent, fg_color="transparent")
        top_bar.pack(fill="x", pady=(10, 10))

        ctk.CTkButton(
            top_bar,
            text="← Back to Profile",
            fg_color="transparent",
            text_color=PURPLE,
            hover_color=LIGHT_PURPLE,
            font=("Arial", 13, "bold"),
            command=self.show_overview
        ).pack(side="left")

        ctk.CTkLabel(
            self.parent,
            text="Change Account Password",
            font=("Arial", 26, "bold"),
            text_color=TEXT
        ).pack(anchor="w", pady=(5, 3))

        ctk.CTkLabel(
            self.parent,
            text="Protect your account by setting a strong, secure password.",
            font=("Arial", 13),
            text_color=MUTED
        ).pack(anchor="w", pady=(0, 20))

        # Form Card
        form = ctk.CTkFrame(self.parent, fg_color=WHITE, corner_radius=16, border_width=1, border_color=BORDER)
        form.pack(fill="x", pady=5)

        # Current Password
        ctk.CTkLabel(form, text="Current Password *", font=("Arial", 13, "bold"), text_color=TEXT).pack(anchor="w", padx=30, pady=(25, 5))
        self.curr_pwd_entry = ctk.CTkEntry(form, placeholder_text="Enter your current password", show="*", height=42)
        self.curr_pwd_entry.pack(fill="x", padx=30, pady=5)

        # New Password
        ctk.CTkLabel(form, text="New Password * (min 8 characters)", font=("Arial", 13, "bold"), text_color=TEXT).pack(anchor="w", padx=30, pady=(15, 5))
        self.new_pwd_entry = ctk.CTkEntry(form, placeholder_text="Enter new password (8+ characters)", show="*", height=42)
        self.new_pwd_entry.pack(fill="x", padx=30, pady=5)

        # Confirm Password
        ctk.CTkLabel(form, text="Confirm New Password *", font=("Arial", 13, "bold"), text_color=TEXT).pack(anchor="w", padx=30, pady=(15, 5))
        self.confirm_pwd_entry = ctk.CTkEntry(form, placeholder_text="Re-type new password", show="*", height=42)
        self.confirm_pwd_entry.pack(fill="x", padx=30, pady=5)

        # Show / Hide Checkbox
        self.show_pwd_var = ctk.BooleanVar(value=False)

        def toggle_pwds():
            char = "" if self.show_pwd_var.get() else "*"
            self.curr_pwd_entry.configure(show=char)
            self.new_pwd_entry.configure(show=char)
            self.confirm_pwd_entry.configure(show=char)

        ctk.CTkCheckBox(
            form,
            text="Show passwords",
            variable=self.show_pwd_var,
            command=toggle_pwds,
            font=("Arial", 12),
            text_color=MUTED,
            fg_color=PURPLE
        ).pack(anchor="w", padx=30, pady=(10, 10))

        # Buttons
        btn_row = ctk.CTkFrame(form, fg_color="transparent")
        btn_row.pack(fill="x", padx=30, pady=(20, 30))

        ctk.CTkButton(
            btn_row,
            text="Update Password",
            fg_color=PURPLE,
            hover_color=DARK_PURPLE,
            height=44,
            font=("Arial", 14, "bold"),
            command=self.handle_save_password
        ).pack(side="left", padx=(0, 15))

        ctk.CTkButton(
            btn_row,
            text="Cancel",
            fg_color="#EDEAFB",
            text_color=PURPLE,
            hover_color="#DFD8F9",
            height=44,
            font=("Arial", 14, "bold"),
            command=self.show_overview
        ).pack(side="left")

    def handle_save_password(self):
        curr_pwd = self.curr_pwd_entry.get()
        new_pwd = self.new_pwd_entry.get()
        confirm_pwd = self.confirm_pwd_entry.get()

        success, msg = update_password(self.user_id, curr_pwd, new_pwd, confirm_pwd)

        if success:
            messagebox.showinfo(
                "Password Changed",
                "Your password has been changed successfully. Please remember your new password.",
                parent=self.parent
            )
            self.show_overview()
        else:
            messagebox.showerror("Error", msg, parent=self.parent)

    # =========================================================================
    # D. LOGOUT
    # =========================================================================
    def handle_logout(self):
        confirm = messagebox.askyesno(
            "Confirm Logout",
            "Are you sure you want to log out of RecallBox?",
            parent=self.parent
        )
        if not confirm:
            return

        perform_logout()

        if self.on_logout_callback:
            self.on_logout_callback()
        else:
            messagebox.showinfo("Logged Out", "You have been logged out.", parent=self.parent)
