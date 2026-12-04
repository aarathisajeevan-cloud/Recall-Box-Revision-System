"""
Admin Dashboard & Analytics Console Module for RecallBox.

Provides:
1. Executive System Analytics (KPIs, student accuracy distribution, weak-topic detection).
2. Student Progress & Records (Interactive student directory + deep-dive student analytics).
3. Global Question Bank Oversight (Review all questions across all students).
"""

import customtkinter as ctk
from tkinter import messagebox
from services.admin_service import (
    get_admin_kpis,
    get_students_list,
    get_student_analytics,
    get_questions_oversight
)

# Theme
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
WARNING = "#E67E22"


class AdminDashboardUI:
    def __init__(self, parent, on_logout_callback=None):
        self.parent = parent
        self.on_logout_callback = on_logout_callback

        self.current_tab = "students"  # "overview", "students", "questions"
        self.selected_student_id = 1
        self.students_list = []

        self.search_query = ""
        self.filter_status = "All Students"
        self.sort_by = "default"

        self.init_layout()

    def clear(self):
        for widget in self.parent.winfo_children():
            widget.destroy()

    def init_layout(self):
        self.clear()

        # Top Header Bar
        header = ctk.CTkFrame(self.parent, fg_color=WHITE, height=70, corner_radius=0, border_width=1, border_color=BORDER)
        header.pack(fill="x", side="top")
        header.pack_propagate(False)

        header_inner = ctk.CTkFrame(header, fg_color="transparent")
        header_inner.pack(fill="both", expand=True, padx=25)

        # Brand / Title
        left_box = ctk.CTkFrame(header_inner, fg_color="transparent")
        left_box.pack(side="left", fill="y", pady=14)

        ctk.CTkLabel(
            left_box,
            text="RecallBox Admin",
            font=("Arial", 22, "bold"),
            text_color=PURPLE
        ).pack(side="left")

        ctk.CTkLabel(
            left_box,
            text="👑 Console",
            font=("Arial", 12, "bold"),
            text_color="#B38600",
            fg_color="#FFF8E6",
            corner_radius=6,
            padx=8,
            pady=3
        ).pack(side="left", padx=12)

        # Right Admin Info & Logout
        right_box = ctk.CTkFrame(header_inner, fg_color="transparent")
        right_box.pack(side="right", fill="y", pady=14)

        ctk.CTkLabel(
            right_box,
            text="Administrator (@admin)",
            font=("Arial", 13, "bold"),
            text_color=TEXT
        ).pack(side="left", padx=(0, 15))

        ctk.CTkButton(
            right_box,
            text="🚪 Logout",
            width=90,
            height=34,
            fg_color="#FEECEE",
            hover_color="#FDD8DC",
            text_color=DANGER,
            font=("Arial", 12, "bold"),
            command=self.handle_logout
        ).pack(side="left")

        # Navigation Bar
        nav_bar = ctk.CTkFrame(self.parent, fg_color="#F0EDFF", height=48, corner_radius=0)
        nav_bar.pack(fill="x")
        nav_bar.pack_propagate(False)

        nav_inner = ctk.CTkFrame(nav_bar, fg_color="transparent")
        nav_inner.pack(fill="both", expand=True, padx=25)

        self.tab_buttons = {}

        tabs = [
            ("students", "👥 Student Progress & Analytics"),
            ("overview", "📊 System Analytics Overview"),
            ("questions", "📚 Global Question Bank")
        ]

        for tab_key, label in tabs:
            btn = ctk.CTkButton(
                nav_inner,
                text=label,
                height=38,
                corner_radius=8,
                font=("Arial", 13, "bold"),
                command=lambda k=tab_key: self.switch_tab(k)
            )
            btn.pack(side="left", padx=(0, 10), pady=5)
            self.tab_buttons[tab_key] = btn

        # Main Workspace Container
        self.workspace = ctk.CTkFrame(self.parent, fg_color=BG)
        self.workspace.pack(fill="both", expand=True)

        self.update_nav_styles()
        self.render_active_tab()

    def update_nav_styles(self):
        for key, btn in self.tab_buttons.items():
            if key == self.current_tab:
                btn.configure(fg_color=PURPLE, text_color=WHITE, hover_color=DARK_PURPLE)
            else:
                btn.configure(fg_color="transparent", text_color=DARK_PURPLE, hover_color=LIGHT_PURPLE)

    def switch_tab(self, tab_key):
        self.current_tab = tab_key
        self.update_nav_styles()
        self.render_active_tab()

    def render_active_tab(self):
        for w in self.workspace.winfo_children():
            w.destroy()

        if self.current_tab == "students":
            self.render_students_tab()
        elif self.current_tab == "overview":
            self.render_overview_tab()
        elif self.current_tab == "questions":
            self.render_questions_tab()

    def handle_logout(self):
        confirm = messagebox.askyesno(
            "Confirm Logout",
            "Are you sure you want to log out of the Admin Console?",
            parent=self.parent
        )
        if confirm and self.on_logout_callback:
            self.on_logout_callback()

    # =========================================================================
    # TAB 1: STUDENT PROGRESS & ANALYTICS (CORE REQUIREMENT)
    # =========================================================================
    def render_students_tab(self):
        # Header strip
        top_strip = ctk.CTkFrame(self.workspace, fg_color="transparent")
        top_strip.pack(fill="x", padx=25, pady=(15, 10))

        ctk.CTkLabel(
            top_strip,
            text="Student Progress & Learning Analytics",
            font=("Arial", 24, "bold"),
            text_color=TEXT
        ).pack(anchor="w")

        ctk.CTkLabel(
            top_strip,
            text="Inspect individualized learning progress, accuracy rates, and weak topics for each student.",
            font=("Arial", 13),
            text_color=MUTED
        ).pack(anchor="w", pady=(2, 0))

        # Filter and Search Bar
        filter_bar = ctk.CTkFrame(self.workspace, fg_color=WHITE, corner_radius=12, border_width=1, border_color=BORDER)
        filter_bar.pack(fill="x", padx=25, pady=(0, 15))

        f_inner = ctk.CTkFrame(filter_bar, fg_color="transparent")
        f_inner.pack(fill="x", padx=16, pady=10)

        # Search Entry
        self.search_entry = ctk.CTkEntry(
            f_inner,
            placeholder_text="🔍 Search student by name, username, or email...",
            width=320,
            height=36
        )
        self.search_entry.pack(side="left", padx=(0, 12))
        if self.search_query:
            self.search_entry.insert(0, self.search_query)

        # Status Filter
        ctk.CTkLabel(f_inner, text="Status:", font=("Arial", 12, "bold"), text_color=MUTED).pack(side="left", padx=(10, 5))
        self.status_menu = ctk.CTkOptionMenu(
            f_inner,
            values=["All Students", "Mastered (>=75%)", "Needs Attention (<60%)", "Satisfactory (60-74%)", "New Students"],
            width=190,
            height=36,
            fg_color=LIGHT_PURPLE,
            button_color="#D8D0F8",
            text_color=PURPLE,
            command=self.on_filter_changed
        )
        self.status_menu.set(self.filter_status)
        self.status_menu.pack(side="left", padx=(0, 12))

        # Sort Filter
        ctk.CTkLabel(f_inner, text="Sort by:", font=("Arial", 12, "bold"), text_color=MUTED).pack(side="left", padx=(5, 5))
        self.sort_menu = ctk.CTkOptionMenu(
            f_inner,
            values=["Default", "Highest Accuracy", "Most Questions", "Most Sessions", "Name"],
            width=160,
            height=36,
            fg_color=LIGHT_PURPLE,
            button_color="#D8D0F8",
            text_color=PURPLE,
            command=self.on_sort_changed
        )
        self.sort_menu.set("Default")
        self.sort_menu.pack(side="left")

        # Apply Search Button
        ctk.CTkButton(
            f_inner,
            text="Filter",
            width=80,
            height=36,
            fg_color=PURPLE,
            hover_color=DARK_PURPLE,
            font=("Arial", 12, "bold"),
            command=self.on_search_clicked
        ).pack(side="left", padx=(10, 0))

        # Reset button
        ctk.CTkButton(
            f_inner,
            text="Reset",
            width=70,
            height=36,
            fg_color="#EDEAFB",
            hover_color="#DFD8F9",
            text_color=PURPLE,
            font=("Arial", 12),
            command=self.on_reset_filters
        ).pack(side="left", padx=(8, 0))

        # Two-Column Container: Left = Student List, Right = Detailed Analytics
        split_frame = ctk.CTkFrame(self.workspace, fg_color="transparent")
        split_frame.pack(fill="both", expand=True, padx=25, pady=(0, 20))

        # Left Column: Student Directory (350px wide)
        left_col = ctk.CTkFrame(split_frame, width=360, fg_color=WHITE, corner_radius=14, border_width=1, border_color=BORDER)
        left_col.pack(side="left", fill="both", padx=(0, 15))
        left_col.pack_propagate(False)

        ctk.CTkLabel(
            left_col,
            text="Student Directory",
            font=("Arial", 16, "bold"),
            text_color=TEXT
        ).pack(anchor="w", padx=16, pady=(14, 8))

        self.students_list_scroll = ctk.CTkScrollableFrame(left_col, fg_color="transparent")
        self.students_list_scroll.pack(fill="both", expand=True, padx=10, pady=(0, 10))

        # Right Column: Detailed Analytics Pane (expandable)
        self.detail_col = ctk.CTkScrollableFrame(split_frame, fg_color=WHITE, corner_radius=14, border_width=1, border_color=BORDER)
        self.detail_col.pack(side="left", fill="both", expand=True)

        self.load_students_directory()

    def on_search_clicked(self):
        self.search_query = self.search_entry.get().strip()
        self.load_students_directory()

    def on_filter_changed(self, choice):
        self.filter_status = choice
        self.load_students_directory()

    def on_sort_changed(self, choice):
        mapping = {
            "Default": "default",
            "Highest Accuracy": "highest_accuracy",
            "Most Questions": "most_questions",
            "Most Sessions": "most_sessions",
            "Name": "name"
        }
        self.sort_by = mapping.get(choice, "default")
        self.load_students_directory()

    def on_reset_filters(self):
        self.search_query = ""
        self.filter_status = "All Students"
        self.sort_by = "default"
        self.search_entry.delete(0, "end")
        self.status_menu.set("All Students")
        self.sort_menu.set("Default")
        self.load_students_directory()

    def load_students_directory(self):
        for w in self.students_list_scroll.winfo_children():
            w.destroy()

        self.students_list = get_students_list(
            search_query=self.search_query,
            filter_status=self.filter_status,
            sort_by=self.sort_by
        )

        if not self.students_list:
            ctk.CTkLabel(
                self.students_list_scroll,
                text="No students found matching filters.",
                font=("Arial", 13),
                text_color=MUTED
            ).pack(pady=40)
            self.render_empty_detail_pane()
            return

        # Ensure active selected student is valid
        active_ids = [s["user_id"] for s in self.students_list]
        if self.selected_student_id not in active_ids:
            self.selected_student_id = active_ids[0]

        for s in self.students_list:
            is_active = (s["user_id"] == self.selected_student_id)
            card_bg = "#F2EFFF" if is_active else "#FAF9FF"
            border_c = PURPLE if is_active else BORDER

            card = ctk.CTkFrame(
                self.students_list_scroll,
                fg_color=card_bg,
                corner_radius=10,
                border_width=1,
                border_color=border_c
            )
            card.pack(fill="x", pady=5)

            inner = ctk.CTkFrame(card, fg_color="transparent")
            inner.pack(fill="x", padx=12, pady=10)

            # Avatar
            avatar = ctk.CTkFrame(inner, width=42, height=42, corner_radius=21, fg_color=LIGHT_PURPLE)
            avatar.pack(side="left", padx=(0, 10))
            avatar.pack_propagate(False)

            initials = ((s.get("full_name") or s.get("username") or "S")[:2]).upper()
            ctk.CTkLabel(avatar, text=initials, font=("Arial", 14, "bold"), text_color=PURPLE).place(relx=0.5, rely=0.5, anchor="center")

            # Name and email
            info = ctk.CTkFrame(inner, fg_color="transparent")
            info.pack(side="left", fill="both", expand=True)

            name_txt = s.get("full_name") or s.get("username") or "Student"
            ctk.CTkLabel(info, text=name_txt[:18], font=("Arial", 13, "bold"), text_color=TEXT).pack(anchor="w")
            ctk.CTkLabel(info, text=f"@{s['username']}", font=("Arial", 11), text_color=MUTED).pack(anchor="w")

            # Metrics Chip
            right_chip = ctk.CTkFrame(inner, fg_color="transparent")
            right_chip.pack(side="right")

            acc_str = f"{s['accuracy']}%" if s["total_attempts"] > 0 else "N/A"
            ctk.CTkLabel(
                right_chip,
                text=acc_str,
                font=("Arial", 13, "bold"),
                text_color=s["status_color"]
            ).pack(anchor="e")

            ctk.CTkLabel(
                right_chip,
                text=f"{s['total_questions']} Qs",
                font=("Arial", 10),
                text_color=MUTED
            ).pack(anchor="e")

            # Make card clickable
            def make_click_handler(uid):
                return lambda event=None: self.select_student(uid)

            card.bind("<Button-1>", make_click_handler(s["user_id"]))
            inner.bind("<Button-1>", make_click_handler(s["user_id"]))

        # Render detail for the selected student
        self.render_selected_student_detail()

    def select_student(self, user_id):
        self.selected_student_id = user_id
        self.load_students_directory()

    def render_empty_detail_pane(self):
        for w in self.detail_col.winfo_children():
            w.destroy()
        ctk.CTkLabel(
            self.detail_col,
            text="Select a student from the directory to inspect learning analytics.",
            font=("Arial", 14),
            text_color=MUTED
        ).pack(pady=100)

    def render_selected_student_detail(self):
        for w in self.detail_col.winfo_children():
            w.destroy()

        analytics = get_student_analytics(self.selected_student_id)
        if not analytics:
            self.render_empty_detail_pane()
            return

        u = analytics["user_info"]
        q_stats = analytics["questions_stats"]
        rev = analytics["revision_summary"]
        weak = analytics["weak_topics"]
        topic_perf = analytics["topic_performance"]
        sessions = analytics["recent_sessions"]
        questions = analytics["recent_questions"]

        # Student Hero Banner
        hero = ctk.CTkFrame(self.detail_col, fg_color="#FAF9FF", corner_radius=12, border_width=1, border_color=BORDER)
        hero.pack(fill="x", padx=16, pady=(16, 15))

        hero_inner = ctk.CTkFrame(hero, fg_color="transparent")
        hero_inner.pack(fill="x", padx=16, pady=16)

        # Avatar
        av = ctk.CTkFrame(hero_inner, width=64, height=64, corner_radius=32, fg_color=LIGHT_PURPLE)
        av.pack(side="left", padx=(0, 16))
        av.pack_propagate(False)

        initials = ((u.get("full_name") or u.get("username") or "S")[:2]).upper()
        ctk.CTkLabel(av, text=initials, font=("Arial", 22, "bold"), text_color=PURPLE).place(relx=0.5, rely=0.5, anchor="center")

        # Info
        h_info = ctk.CTkFrame(hero_inner, fg_color="transparent")
        h_info.pack(side="left", fill="both", expand=True)

        full_name = u.get("full_name") or u.get("username") or "Student"
        ctk.CTkLabel(h_info, text=full_name, font=("Arial", 20, "bold"), text_color=TEXT).pack(anchor="w")

        ctk.CTkLabel(
            h_info,
            text=f"Student ID: #{u['user_id']} • @{u['username']} • {u['email']}",
            font=("Arial", 12),
            text_color=MUTED
        ).pack(anchor="w", pady=(2, 0))

        created_str = str(u.get("created_at", ""))[:10]
        ctk.CTkLabel(
            h_info,
            text=f"Enrolled since: {created_str if created_str else 'Recently enrolled'}",
            font=("Arial", 11),
            text_color=PURPLE
        ).pack(anchor="w", pady=(2, 0))

        # Status badge
        badge_frame = ctk.CTkFrame(hero_inner, fg_color="transparent")
        badge_frame.pack(side="right")

        badge_bg = "#EBFBF2" if rev["accuracy"] >= 75.0 else ("#FEECEE" if 0 < rev["accuracy"] < 60.0 else "#FFF8E6")
        ctk.CTkLabel(
            badge_frame,
            text=f"● {rev['status_badge']} ({rev['accuracy']}%)",
            font=("Arial", 13, "bold"),
            text_color=rev["status_color"],
            fg_color=badge_bg,
            corner_radius=8,
            padx=12,
            pady=6
        ).pack(anchor="e")

        # Weak Topic Warning Alert if student has weak areas (<60%)
        if weak:
            warn_card = ctk.CTkFrame(self.detail_col, fg_color="#FEECEE", corner_radius=10, border_width=1, border_color="#FDD8DC")
            warn_card.pack(fill="x", padx=16, pady=(0, 15))

            w_inner = ctk.CTkFrame(warn_card, fg_color="transparent")
            w_inner.pack(fill="x", padx=14, pady=10)

            ctk.CTkLabel(
                w_inner,
                text="⚠️ Weak Topic Alert: Targeted Revision Recommended",
                font=("Arial", 13, "bold"),
                text_color=DANGER
            ).pack(anchor="w")

            weak_names = ", ".join([f"'{item['topic']}' ({item['accuracy']}%)" for item in weak[:3]])
            ctk.CTkLabel(
                w_inner,
                text=f"This student is currently scoring below 60% accuracy in: {weak_names}. Consider assigning targeted practice.",
                font=("Arial", 12),
                text_color=TEXT,
                wraplength=600,
                justify="left"
            ).pack(anchor="w", pady=(2, 0))

        # 4 Metric KPI Strip
        kpi_strip = ctk.CTkFrame(self.detail_col, fg_color="transparent")
        kpi_strip.pack(fill="x", padx=16, pady=(0, 15))

        kpi_items = [
            ("Revision Sessions", str(rev["total_sessions"]), "Completed sessions", PURPLE),
            ("Questions Answered", str(rev["total_attempts"]), f"{rev['correct_attempts']} correct • {rev['incorrect_attempts']} incorrect", "#2980B9"),
            ("Accuracy Rate", f"{rev['accuracy']}%", f"Avg speed: {rev['avg_time']}s/q", rev["status_color"]),
            ("Question Repository", str(q_stats["total"]), f"{q_stats['mcq']} MCQ • {q_stats['tf']} T/F", SUCCESS),
        ]

        for title, val, sub, col in kpi_items:
            box = ctk.CTkFrame(kpi_strip, fg_color="#FAF9FF", corner_radius=10, border_width=1, border_color=BORDER)
            box.pack(side="left", fill="both", expand=True, padx=4)

            ctk.CTkLabel(box, text=title, font=("Arial", 11, "bold"), text_color=MUTED).pack(anchor="w", padx=12, pady=(10, 2))
            ctk.CTkLabel(box, text=val, font=("Arial", 20, "bold"), text_color=col).pack(anchor="w", padx=12)
            ctk.CTkLabel(box, text=sub, font=("Arial", 10), text_color=MUTED).pack(anchor="w", padx=12, pady=(2, 10))

        # Section: Topic Mastery & Performance
        ctk.CTkLabel(
            self.detail_col,
            text="Topic Mastery & Learning Breakdown",
            font=("Arial", 16, "bold"),
            text_color=TEXT
        ).pack(anchor="w", padx=16, pady=(10, 8))

        if not topic_perf:
            ctk.CTkLabel(
                self.detail_col,
                text="No topic practice records available yet for this student.",
                font=("Arial", 12),
                text_color=MUTED
            ).pack(anchor="w", padx=16, pady=5)
        else:
            topic_box = ctk.CTkFrame(self.detail_col, fg_color="#FAF9FF", corner_radius=10, border_width=1, border_color=BORDER)
            topic_box.pack(fill="x", padx=16, pady=(0, 15))

            for t in topic_perf:
                row = ctk.CTkFrame(topic_box, fg_color="transparent")
                row.pack(fill="x", padx=14, pady=8)

                left = ctk.CTkFrame(row, fg_color="transparent")
                left.pack(side="left")

                ctk.CTkLabel(left, text=f"• {t['topic']}", font=("Arial", 13, "bold"), text_color=TEXT).pack(anchor="w")
                ctk.CTkLabel(left, text=f"Subject: {t['subject']} • {t['questions_count']} questions in bank", font=("Arial", 11), text_color=MUTED).pack(anchor="w")

                right = ctk.CTkFrame(row, fg_color="transparent")
                right.pack(side="right")

                is_weak = "Weak" in t["status"]
                t_col = DANGER if is_weak else (SUCCESS if "Mastered" in t["status"] else WARNING)
                ctk.CTkLabel(
                    right,
                    text=f"{t['accuracy']}% ({t['status']})",
                    font=("Arial", 12, "bold"),
                    text_color=t_col
                ).pack(anchor="e")

        # Section: Recent Revision Sessions
        ctk.CTkLabel(
            self.detail_col,
            text="Recent Revision Sessions",
            font=("Arial", 16, "bold"),
            text_color=TEXT
        ).pack(anchor="w", padx=16, pady=(10, 8))

        if not sessions:
            ctk.CTkLabel(
                self.detail_col,
                text="No revision session attempts logged yet.",
                font=("Arial", 12),
                text_color=MUTED
            ).pack(anchor="w", padx=16, pady=5)
        else:
            sess_frame = ctk.CTkFrame(self.detail_col, fg_color="#FAF9FF", corner_radius=10, border_width=1, border_color=BORDER)
            sess_frame.pack(fill="x", padx=16, pady=(0, 15))

            for s in sessions[:5]:
                s_row = ctk.CTkFrame(sess_frame, fg_color="transparent")
                s_row.pack(fill="x", padx=14, pady=6)

                s_left = ctk.CTkFrame(s_row, fg_color="transparent")
                s_left.pack(side="left")

                ctk.CTkLabel(s_left, text=f"Session #{s['session_id']} - {s['session_mode']}", font=("Arial", 13, "bold"), text_color=TEXT).pack(anchor="w")
                ctk.CTkLabel(s_left, text=f"Date: {s['started_at']} • Status: {s['status']}", font=("Arial", 11), text_color=MUTED).pack(anchor="w")

                s_right = ctk.CTkFrame(s_row, fg_color="transparent")
                s_right.pack(side="right")

                s_col = SUCCESS if s["accuracy"] >= 75.0 else (DANGER if s["accuracy"] < 60.0 else WARNING)
                ctk.CTkLabel(
                    s_right,
                    text=f"Score: {s['score']}/{s['questions_count']} ({s['accuracy']}%)",
                    font=("Arial", 12, "bold"),
                    text_color=s_col
                ).pack(anchor="e")

        # Section: Student Question Bank Contributions
        ctk.CTkLabel(
            self.detail_col,
            text=f"Questions Created by Student ({q_stats['total']} Total)",
            font=("Arial", 16, "bold"),
            text_color=TEXT
        ).pack(anchor="w", padx=16, pady=(10, 8))

        if not questions:
            ctk.CTkLabel(
                self.detail_col,
                text="Student has not created questions in their repository yet.",
                font=("Arial", 12),
                text_color=MUTED
            ).pack(anchor="w", padx=16, pady=5)
        else:
            q_frame = ctk.CTkFrame(self.detail_col, fg_color="#FAF9FF", corner_radius=10, border_width=1, border_color=BORDER)
            q_frame.pack(fill="x", padx=16, pady=(0, 20))

            for q in questions[:6]:
                q_row = ctk.CTkFrame(q_frame, fg_color="transparent")
                q_row.pack(fill="x", padx=14, pady=6)

                ctk.CTkLabel(
                    q_row,
                    text=f"[{q['question_type']}] {q['question_text'][:80]}...",
                    font=("Arial", 12, "bold"),
                    text_color=TEXT
                ).pack(anchor="w")

                ctk.CTkLabel(
                    q_row,
                    text=f"Subject: {q['subject']} • Topic: {q['topic']} • Difficulty: {q['difficulty']} • {q['marks']} pts",
                    font=("Arial", 11),
                    text_color=MUTED
                ).pack(anchor="w")

    # =========================================================================
    # TAB 2: SYSTEM ANALYTICS OVERVIEW
    # =========================================================================
    def render_overview_tab(self):
        scroll = ctk.CTkScrollableFrame(self.workspace, fg_color="transparent")
        scroll.pack(fill="both", expand=True, padx=25, pady=15)

        ctk.CTkLabel(
            scroll,
            text="Executive System Analytics & KPI Overview",
            font=("Arial", 24, "bold"),
            text_color=TEXT
        ).pack(anchor="w")

        ctk.CTkLabel(
            scroll,
            text="Macro-level performance indicators, overall student accuracy, and repository health.",
            font=("Arial", 13),
            text_color=MUTED
        ).pack(anchor="w", pady=(2, 20))

        kpis = get_admin_kpis()

        # 4 Large KPI Cards
        card_strip = ctk.CTkFrame(scroll, fg_color="transparent")
        card_strip.pack(fill="x", pady=(0, 20))

        kpi_cards = [
            ("Total Students", str(kpis["total_students"]), "Enrolled student accounts", PURPLE),
            ("Global Question Bank", str(kpis["total_questions"]), f"{kpis['total_documents']} PDF study materials", "#2980B9"),
            ("Total Revision Sessions", str(kpis["total_sessions"]), f"{kpis['total_attempts']} questions attempted", "#8E44AD"),
            ("System Average Accuracy", f"{kpis['overall_accuracy']}%", f"{kpis['total_correct']} correct answers", SUCCESS),
        ]

        for title, val, sub, col in kpi_cards:
            card = ctk.CTkFrame(card_strip, fg_color=WHITE, corner_radius=14, border_width=1, border_color=BORDER)
            card.pack(side="left", fill="both", expand=True, padx=5)

            ctk.CTkLabel(card, text=title, font=("Arial", 13, "bold"), text_color=MUTED).pack(anchor="w", padx=16, pady=(15, 4))
            ctk.CTkLabel(card, text=val, font=("Arial", 28, "bold"), text_color=col).pack(anchor="w", padx=16)
            ctk.CTkLabel(card, text=sub, font=("Arial", 11), text_color=MUTED).pack(anchor="w", padx=16, pady=(4, 15))

        # Student Leaderboard & Weak Topic Overview Side-by-Side
        two_pane = ctk.CTkFrame(scroll, fg_color="transparent")
        two_pane.pack(fill="x", pady=(0, 20))

        # Left: Student Performance Leaderboard
        left_box = ctk.CTkFrame(two_pane, fg_color=WHITE, corner_radius=14, border_width=1, border_color=BORDER)
        left_box.pack(side="left", fill="both", expand=True, padx=(0, 10))

        ctk.CTkLabel(
            left_box,
            text="🏆 Student Accuracy Leaderboard",
            font=("Arial", 16, "bold"),
            text_color=TEXT
        ).pack(anchor="w", padx=18, pady=(16, 10))

        students = get_students_list(sort_by="highest_accuracy")
        for idx, s in enumerate(students[:6], 1):
            row = ctk.CTkFrame(left_box, fg_color="#FAF9FF", corner_radius=8)
            row.pack(fill="x", padx=16, pady=5)

            ctk.CTkLabel(row, text=f"#{idx}", width=25, font=("Arial", 12, "bold"), text_color=PURPLE).pack(side="left", padx=8)

            name = s.get("full_name") or s.get("username")
            ctk.CTkLabel(row, text=f"{name} (@{s['username']})", font=("Arial", 12, "bold"), text_color=TEXT).pack(side="left", padx=5)

            ctk.CTkLabel(row, text=f"{s['accuracy']}%", font=("Arial", 13, "bold"), text_color=s["status_color"]).pack(side="right", padx=12)
            ctk.CTkLabel(row, text=f"{s['total_attempts']} att", font=("Arial", 11), text_color=MUTED).pack(side="right", padx=8)

        ctk.CTkLabel(left_box, text="", height=10).pack()

        # Right: Weak Topic Diagnostics
        right_box = ctk.CTkFrame(two_pane, fg_color=WHITE, corner_radius=14, border_width=1, border_color=BORDER)
        right_box.pack(side="right", fill="both", expand=True, padx=(10, 0))

        ctk.CTkLabel(
            right_box,
            text="⚠️ System-Wide Weak Topic Diagnostics",
            font=("Arial", 16, "bold"),
            text_color=TEXT
        ).pack(anchor="w", padx=18, pady=(16, 10))

        # Find students with weak topics
        weak_count = 0
        for s in students:
            if s["status_badge"] == "Needs Attention":
                weak_count += 1
                w_row = ctk.CTkFrame(right_box, fg_color="#FEECEE", corner_radius=8, border_width=1, border_color="#FDD8DC")
                w_row.pack(fill="x", padx=16, pady=5)

                ctk.CTkLabel(
                    w_row,
                    text=f"Student @{s['username']} ({s['full_name']})",
                    font=("Arial", 12, "bold"),
                    text_color=DANGER
                ).pack(side="left", padx=10, pady=8)

                ctk.CTkLabel(
                    w_row,
                    text=f"Accuracy: {s['accuracy']}% (Needs Support)",
                    font=("Arial", 11, "bold"),
                    text_color=DANGER
                ).pack(side="right", padx=10)

        if weak_count == 0:
            ctk.CTkLabel(
                right_box,
                text="🟢 Great news! No critical weak areas currently detected across active students.",
                font=("Arial", 12),
                text_color=SUCCESS
            ).pack(anchor="w", padx=18, pady=25)

        ctk.CTkLabel(right_box, text="", height=10).pack()

    # =========================================================================
    # TAB 3: GLOBAL QUESTION BANK OVERSIGHT
    # =========================================================================
    def render_questions_tab(self):
        top_bar = ctk.CTkFrame(self.workspace, fg_color="transparent")
        top_bar.pack(fill="x", padx=25, pady=(15, 10))

        ctk.CTkLabel(
            top_bar,
            text="Global Question Bank Oversight",
            font=("Arial", 24, "bold"),
            text_color=TEXT
        ).pack(anchor="w")

        ctk.CTkLabel(
            top_bar,
            text="Browse and inspect all revision questions authored across all registered students.",
            font=("Arial", 13),
            text_color=MUTED
        ).pack(anchor="w", pady=(2, 0))

        # Search filter
        filter_card = ctk.CTkFrame(self.workspace, fg_color=WHITE, corner_radius=12, border_width=1, border_color=BORDER)
        filter_card.pack(fill="x", padx=25, pady=(0, 15))

        f_in = ctk.CTkFrame(filter_card, fg_color="transparent")
        f_in.pack(fill="x", padx=16, pady=10)

        self.q_search_entry = ctk.CTkEntry(f_in, placeholder_text="Search questions by keyword, topic, or author...", width=400, height=36)
        self.q_search_entry.pack(side="left", padx=(0, 12))

        ctk.CTkButton(
            f_in,
            text="Search",
            width=80,
            height=36,
            fg_color=PURPLE,
            hover_color=DARK_PURPLE,
            font=("Arial", 12, "bold"),
            command=self.load_global_questions
        ).pack(side="left")

        # Questions Scroll List
        self.q_scroll = ctk.CTkScrollableFrame(self.workspace, fg_color="transparent")
        self.q_scroll.pack(fill="both", expand=True, padx=25, pady=(0, 20))

        self.load_global_questions()

    def load_global_questions(self):
        for w in self.q_scroll.winfo_children():
            w.destroy()

        search = self.q_search_entry.get().strip() if hasattr(self, "q_search_entry") else ""
        questions = get_questions_oversight(search=search)

        if not questions:
            ctk.CTkLabel(
                self.q_scroll,
                text="No questions found in repository matching criteria.",
                font=("Arial", 14),
                text_color=MUTED
            ).pack(pady=60)
            return

        ctk.CTkLabel(
            self.q_scroll,
            text=f"Total Questions Listed: {len(questions)}",
            font=("Arial", 13, "bold"),
            text_color=PURPLE
        ).pack(anchor="w", pady=(0, 10))

        for q in questions:
            card = ctk.CTkFrame(self.q_scroll, fg_color=WHITE, corner_radius=12, border_width=1, border_color=BORDER)
            card.pack(fill="x", pady=6)

            inner = ctk.CTkFrame(card, fg_color="transparent")
            inner.pack(fill="x", padx=16, pady=12)

            top = ctk.CTkFrame(inner, fg_color="transparent")
            top.pack(fill="x")

            ctk.CTkLabel(
                top,
                text=f"#{q['question_id']} • {q['question_type']} • {q['difficulty']} • {q['marks']} pts",
                font=("Arial", 12, "bold"),
                text_color=PURPLE,
                fg_color=LIGHT_PURPLE,
                corner_radius=6,
                padx=8,
                pady=2
            ).pack(side="left")

            ctk.CTkLabel(
                top,
                text=f"Author: @{q.get('author_username', 'user')} ({q.get('author_name', '')})",
                font=("Arial", 12),
                text_color=MUTED
            ).pack(side="right")

            ctk.CTkLabel(
                inner,
                text=q["question_text"],
                font=("Arial", 13, "bold"),
                text_color=TEXT,
                wraplength=850,
                justify="left"
            ).pack(anchor="w", pady=(8, 4))

            ctk.CTkLabel(
                inner,
                text=f"Subject: {q['subject']} • Topic: {q['topic']} • Correct Answer: {q['answer']}",
                font=("Arial", 11),
                text_color=MUTED
            ).pack(anchor="w")
