import sys
import os
import time
import customtkinter as ctk

# Path setup to ensure both project root and revision modules are discoverable
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

REVISION_DIR = os.path.dirname(os.path.abspath(__file__))
if REVISION_DIR not in sys.path:
    sys.path.insert(0, REVISION_DIR)

from api_client import start_revision_session, get_questions, save_answer_attempt
from my_subjects_ui import show_my_subjects
from revision_api.database import (
    get_current_session,
    clear_current_session,
    get_user_by_id,
    get_question_stats
)
from modules.question_management import QuestionManagementUI
from modules.profile_management import ProfileManagementUI
from services.profile_service import perform_logout


def get_active_user():
    """Retrieve the currently authenticated user from active session or fallback."""
    user = get_current_session()
    if not user:
        user = {
            "user_id": 1,
            "username": "anand",
            "full_name": "Anand",
            "email": "as@gmail.com"
        }
    return user


# ---------------- REVISION FUNCTIONS ----------------

def handle_start_revision():
    user = get_active_user()
    user_id = user["user_id"]
    topic_id = 1

    result = start_revision_session(user_id, topic_id)

    if "error" in result:
        messagebox.showerror(
            "Error",
            str(result["error"])
        )
    else:
        session_id = result["session"]["session_id"]
        messagebox.showinfo(
            "Success",
            f"Revision session started!\nSession ID: {session_id}"
        )


# Revision mode popup
def show_revision_mode_popup():
    popup = ctk.CTkToplevel(app)
    popup.title("Choose Revision Mode")
    popup.geometry("400x350")
    popup.resizable(False, False)
    popup.grab_set()

    ctk.CTkLabel(
        popup,
        text="Choose Your Revision Mode",
        font=("Arial", 22, "bold"),
        text_color=TEXT
    ).pack(pady=(25, 10))

    ctk.CTkLabel(
        popup,
        text="How would you like to revise today?",
        font=("Arial", 13),
        text_color=MUTED
    ).pack(pady=5)

    ctk.CTkButton(
        popup,
        text="Smart Revision",
        height=45,
        fg_color=PURPLE,
        command=lambda: select_revision_mode("SCHEDULED", popup)
    ).pack(fill="x", padx=35, pady=10)

    ctk.CTkButton(
        popup,
        text="Topic Practice",
        height=45,
        fg_color=PURPLE,
        command=lambda: select_revision_mode("TOPIC_PRACTICE", popup)
    ).pack(fill="x", padx=35, pady=10)

    ctk.CTkButton(
        popup,
        text="Mixed Revision",
        height=45,
        fg_color=PURPLE,
        command=lambda: select_revision_mode("MIXED", popup)
    ).pack(fill="x", padx=35, pady=10)


# Select revision mode
def select_revision_mode(mode, popup):
    popup.destroy()

    user = get_active_user()
    user_id = user["user_id"]
    topic_id = 1

    # Create revision session
    result = start_revision_session(
        user_id,
        topic_id,
        mode
    )

    if "error" in result:
        messagebox.showerror(
            "Error",
            str(result["error"])
        )
        return

    session_id = result["session"]["session_id"]

    # Retrieve questions
    question_result = get_questions(topic_id)

    if "error" in question_result:
        messagebox.showerror(
            "Error",
            str(question_result["error"])
        )
        return

    questions = question_result.get("questions", [])

    if not questions:
        messagebox.showinfo(
            "No Questions",
            "No questions available for this topic."
        )
        return

    # Open question screen
    show_question_screen(
        questions,
        session_id,
        mode
    )


# Fetch questions and show question screen
def show_question_screen(questions, session_id, mode):
    if not questions:
        messagebox.showinfo(
            "No Questions",
            "No questions are available for this revision."
        )
        show_page("Start Revision")
        return

    current_index = 0
    score = 0
    total_questions = len(questions)

    question_start_time = time.time()
    user = get_active_user()
    user_id = user["user_id"]

    selected_answer = ctk.StringVar(value="")

    def clear_main_screen():
        for widget in main.winfo_children():
            widget.destroy()

    # DISPLAY QUESTION
    def display_question():
        nonlocal question_start_time

        clear_main_screen()

        question = questions[current_index]

        selected_answer.set("")
        question_start_time = time.time()

        ctk.CTkLabel(
            main,
            text=mode.replace('_', ' ').title(),
            font=("Arial", 16, "bold"),
            text_color=PURPLE
        ).pack(pady=(20, 5))

        ctk.CTkLabel(
            main,
            text=f"Question {current_index + 1} of {total_questions}",
            font=("Arial", 20, "bold"),
            text_color=TEXT
        ).pack(pady=15)

        ctk.CTkLabel(
            main,
            text=question["question_text"],
            font=("Arial", 18),
            text_color=TEXT,
            wraplength=750
        ).pack(pady=20)

        options = question.get("options_json") or {}

        for letter, option_text in options.items():
            ctk.CTkRadioButton(
                main,
                text=f"{letter}. {option_text}",
                variable=selected_answer,
                value=letter,
                font=("Arial", 15),
                text_color=TEXT
            ).pack(anchor="w", padx=100, pady=10)

        ctk.CTkButton(
            main,
            text="Submit Answer",
            fg_color=PURPLE,
            hover_color="#5745C5",
            height=40,
            command=submit_answer
        ).pack(pady=25)

    # SUBMIT ANSWER
    def submit_answer():
        nonlocal score

        answer = selected_answer.get()

        if not answer:
            messagebox.showwarning(
                "Select Answer",
                "Please select an answer first."
            )
            return

        question = questions[current_index]

        time_taken = round(
            time.time() - question_start_time, 2
        )

        # Save answer through Django
        result = save_answer_attempt(
            user_id,
            session_id,
            question["question_id"],
            answer,
            time_taken
        )

        # Handle API errors
        if "error" in result:
            messagebox.showerror(
                "Save Error",
                f"Could not save your answer:\n{result['error']}"
            )
            return

        # Get correctness from Django
        is_correct = result["is_correct"]

        if is_correct:
            score += 1
            feedback = "Correct Answer!"
            feedback_color = "#2EAD63"
        else:
            feedback = "Incorrect Answer!"
            feedback_color = "#E5484D"

        correct_answer = question["correct_answer"].strip()

        clear_main_screen()

        # Feedback
        ctk.CTkLabel(
            main,
            text=feedback,
            font=("Arial", 24, "bold"),
            text_color=feedback_color
        ).pack(pady=25)

        # Correct answer
        ctk.CTkLabel(
            main,
            text=f"Correct Answer: {correct_answer}",
            font=("Arial", 16, "bold"),
            text_color=TEXT
        ).pack(pady=10)

        # Explanation
        ctk.CTkLabel(
            main,
            text=question.get("explanation") or "No explanation available.",
            font=("Arial", 15),
            text_color=TEXT,
            wraplength=750
        ).pack(pady=20)

        # Next question
        ctk.CTkButton(
            main,
            text="Next Question",
            fg_color=PURPLE,
            hover_color="#5745C5",
            height=40,
            command=next_question
        ).pack(pady=25)

    # NEXT QUESTION
    def next_question():
        nonlocal current_index

        current_index += 1

        if current_index < total_questions:
            display_question()
        else:
            show_revision_result()

    # FINAL RESULT
    def show_revision_result():
        clear_main_screen()

        accuracy = (score / total_questions) * 100

        ctk.CTkLabel(
            main,
            text="Revision Completed!",
            font=("Arial", 28, "bold"),
            text_color=PURPLE
        ).pack(pady=30)

        ctk.CTkLabel(
            main,
            text=f"Session ID: {session_id}",
            font=("Arial", 15),
            text_color=MUTED
        ).pack(pady=10)

        ctk.CTkLabel(
            main,
            text=f"Total Questions: {total_questions}",
            font=("Arial", 18),
            text_color=TEXT
        ).pack(pady=10)

        ctk.CTkLabel(
            main,
            text=f"Correct Answers: {score}",
            font=("Arial", 18, "bold"),
            text_color="#2EAD63"
        ).pack(pady=10)

        ctk.CTkLabel(
            main,
            text=f"Incorrect Answers: {total_questions - score}",
            font=("Arial", 18, "bold"),
            text_color="#E5484D"
        ).pack(pady=10)

        ctk.CTkLabel(
            main,
            text=f"Accuracy: {accuracy:.1f}%",
            font=("Arial", 22, "bold"),
            text_color=PURPLE
        ).pack(pady=20)

        # Back to Home
        ctk.CTkButton(
            main,
            text="Back to Home",
            fg_color=PURPLE,
            hover_color="#5745C5",
            height=45,
            width=180,
            command=lambda: show_page("Dashboard")
        ).pack(pady=25)

    display_question()


# ---------------- LOGOUT HANDLER ----------------

def handle_logout():
    confirm = messagebox.askyesno(
        "Confirm Logout",
        "Are you sure you want to log out of RecallBox?",
        parent=app
    )
    if not confirm:
        return

    perform_logout()
    app.destroy()

    import subprocess
    subprocess.Popen([
        sys.executable,
        os.path.join(PROJECT_ROOT, "test_register.py")
    ])


# ---------------- CONFIGURATION ----------------

ctk.set_appearance_mode("light")
ctk.set_default_color_theme("blue")

app = ctk.CTk()
app.title("RecallBox | Smart Revision System")
app.geometry("1200x750")
app.minsize(1000, 650)

# Colours
BG = "#F7F7FC"
SIDEBAR = "#FFFFFF"
PURPLE = "#6957D8"
LIGHT_PURPLE = "#EEEAFE"
TEXT = "#25243A"
MUTED = "#85849A"
WHITE = "#FFFFFF"
BORDER = "#E5E1F5"

app.configure(fg_color=BG)


# ---------------- SIDEBAR ----------------

sidebar = ctk.CTkFrame(
    app,
    width=230,
    corner_radius=0,
    fg_color=SIDEBAR
)
sidebar.pack(side="left", fill="y")
sidebar.pack_propagate(False)

logo = ctk.CTkLabel(
    sidebar,
    text="✦ RecallBox",
    font=("Arial", 25, "bold"),
    text_color=PURPLE
)
logo.pack(pady=(35, 30))

menu_items = [
    "Dashboard",
    "My Questions",
    "Start Revision",
    "My Subjects",
    "Profile",
    "Revision Schedule",
    "Revision History",
    "Analytics"
]

# Store sidebar buttons
sidebar_buttons = {}

for item in menu_items:
    active = item == "Dashboard"

    button = ctk.CTkButton(
        sidebar,
        text="   " + item,
        height=44,
        corner_radius=10,
        anchor="w",
        fg_color=LIGHT_PURPLE if active else SIDEBAR,
        hover_color=LIGHT_PURPLE,
        text_color=PURPLE if active else MUTED,
        font=("Arial", 13, "bold" if active else "normal"),
        command=lambda name=item: show_page(name)
    )
    button.pack(fill="x", padx=16, pady=4)
    sidebar_buttons[item] = button

# Spacer to push user profile pill to bottom of sidebar
sidebar_spacer = ctk.CTkFrame(sidebar, fg_color="transparent")
sidebar_spacer.pack(fill="both", expand=True)

# User session pill at bottom of sidebar
user_info = get_active_user()
user_card = ctk.CTkFrame(
    sidebar,
    fg_color="#FAF9FF",
    corner_radius=12,
    border_width=1,
    border_color=BORDER
)
user_card.pack(fill="x", padx=14, pady=16)

initials = (user_info.get("full_name") or user_info.get("username") or "U")[:2].upper()
av_circle = ctk.CTkFrame(user_card, width=36, height=36, corner_radius=18, fg_color=LIGHT_PURPLE)
av_circle.pack(side="left", padx=(10, 8), pady=10)
av_circle.pack_propagate(False)

ctk.CTkLabel(
    av_circle,
    text=initials,
    font=("Arial", 12, "bold"),
    text_color=PURPLE
).place(relx=0.5, rely=0.5, anchor="center")

u_text_box = ctk.CTkFrame(user_card, fg_color="transparent")
u_text_box.pack(side="left", fill="both", expand=True, pady=8)

display_name = user_info.get("full_name") or user_info.get("username") or "User"
if len(display_name) > 12:
    display_name = display_name[:12] + ".."

ctk.CTkLabel(
    u_text_box,
    text=display_name,
    font=("Arial", 12, "bold"),
    text_color=TEXT
).pack(anchor="w")

ctk.CTkButton(
    u_text_box,
    text="Logout",
    font=("Arial", 11),
    text_color=MUTED,
    hover_color=LIGHT_PURPLE,
    fg_color="transparent",
    height=18,
    width=40,
    anchor="w",
    command=handle_logout
).pack(anchor="w")


# ---------------- MAIN CONTENT ----------------

main = ctk.CTkFrame(
    app,
    fg_color=BG,
    corner_radius=0
)
main.pack(
    side="left",
    fill="both",
    expand=True,
    padx=30,
    pady=25
)


def clear_main():
    for widget in main.winfo_children():
        widget.destroy()


# ---------------- SIDEBAR NAVIGATION ----------------

def update_sidebar(selected_page):
    canonical = "My Questions" if selected_page in ("Questions", "My Questions") else selected_page
    for item, button in sidebar_buttons.items():
        if item == canonical:
            button.configure(
                fg_color=LIGHT_PURPLE,
                text_color=PURPLE,
                font=("Arial", 13, "bold")
            )
        else:
            button.configure(
                fg_color=SIDEBAR,
                text_color=MUTED,
                font=("Arial", 13, "normal")
            )


# ---------------- PAGE NAVIGATION ----------------

def show_page(page_name):
    update_sidebar(page_name)
    clear_main()

    user = get_active_user()
    user_id = user["user_id"]

    if page_name == "Dashboard":
        show_main_dashboard()

    elif page_name in ("My Questions", "Questions"):
        QuestionManagementUI(main, user_id, initial_view="my_questions")

    elif page_name == "Profile":
        ProfileManagementUI(main, user_id, on_logout_callback=handle_logout)

    elif page_name == "My Subjects":
        show_my_subjects(main)

    elif page_name == "Start Revision":
        heading = ctk.CTkLabel(
            main,
            text=page_name,
            font=("Arial", 30, "bold"),
            text_color=TEXT
        )
        heading.pack(anchor="w", pady=(15, 5))

        subtitle = ctk.CTkLabel(
            main,
            text="Manage your learning and improve your memory.",
            font=("Arial", 14),
            text_color=MUTED
        )
        subtitle.pack(anchor="w", pady=(0, 25))

        show_revision_home()

    else:
        heading = ctk.CTkLabel(
            main,
            text=page_name,
            font=("Arial", 30, "bold"),
            text_color=TEXT
        )
        heading.pack(anchor="w", pady=(15, 5))

        placeholder = ctk.CTkLabel(
            main,
            text=f"{page_name} module is scheduled for future updates.",
            font=("Arial", 16),
            text_color=MUTED
        )
        placeholder.pack(pady=100)


# ---------------- INTEGRATED MAIN DASHBOARD ----------------

def show_main_dashboard():
    user = get_active_user()
    user_id = user["user_id"]
    stats = get_question_stats(user_id)

    # Header
    name_display = user.get("full_name") or user.get("username") or "Learner"
    ctk.CTkLabel(
        main,
        text=f"Welcome back, {name_display}!",
        font=("Arial", 28, "bold"),
        text_color=TEXT
    ).pack(anchor="w", pady=(10, 3))

    ctk.CTkLabel(
        main,
        text="Review your learning metrics, maintain your questions, and start smart revision.",
        font=("Arial", 14),
        text_color=MUTED
    ).pack(anchor="w", pady=(0, 20))

    scroll = ctk.CTkScrollableFrame(main, fg_color="transparent")
    scroll.pack(fill="both", expand=True)

    # Hero Banner
    banner = ctk.CTkFrame(scroll, fg_color=PURPLE, corner_radius=18, height=140)
    banner.pack(fill="x", pady=(0, 20))
    banner.pack_propagate(False)

    ctk.CTkLabel(
        banner,
        text="Ready to reinforce your knowledge?",
        font=("Arial", 22, "bold"),
        text_color=WHITE
    ).pack(anchor="w", padx=25, pady=(18, 4))

    ctk.CTkLabel(
        banner,
        text="Continuous active recall strengthens long-term memory and boosts exam retention.",
        font=("Arial", 13),
        text_color="#E8E3FF"
    ).pack(anchor="w", padx=25)

    btn_row = ctk.CTkFrame(banner, fg_color="transparent")
    btn_row.pack(anchor="w", padx=25, pady=10)

    ctk.CTkButton(
        btn_row,
        text="⚡ Start Revision Now",
        fg_color=WHITE,
        text_color=PURPLE,
        hover_color="#E8E3FF",
        font=("Arial", 13, "bold"),
        command=show_revision_mode_popup
    ).pack(side="left", padx=(0, 12))

    ctk.CTkButton(
        btn_row,
        text="📄 Generate Questions from PDF",
        fg_color="#5544B8",
        text_color=WHITE,
        hover_color="#4534A8",
        font=("Arial", 13, "bold"),
        command=lambda: show_page("My Questions")
    ).pack(side="left")

    # Overview Metrics Row
    metrics_row = ctk.CTkFrame(scroll, fg_color="transparent")
    metrics_row.pack(fill="x", pady=(0, 20))

    cards_data = [
        ("Total Questions", str(stats["total"]), "In personal question bank", PURPLE),
        ("Multiple Choice", str(stats["mcq"]), "MCQ revision items", "#2EAD63"),
        ("Short & Long Answers", str(stats["short_answer"] + stats["long_answer"]), "Conceptual questions", "#E67E22"),
        ("Revision Accuracy", "85%", "Overall performance", "#2980B9"),
    ]

    for title, val, subtitle, color in cards_data:
        card = ctk.CTkFrame(
            metrics_row,
            fg_color=WHITE,
            corner_radius=14,
            border_width=1,
            border_color=BORDER,
            height=110
        )
        card.pack(side="left", fill="both", expand=True, padx=5)
        card.pack_propagate(False)

        ctk.CTkLabel(card, text=title, font=("Arial", 13), text_color=MUTED).pack(anchor="w", padx=16, pady=(14, 2))
        ctk.CTkLabel(card, text=val, font=("Arial", 25, "bold"), text_color=color).pack(anchor="w", padx=16)
        ctk.CTkLabel(card, text=subtitle, font=("Arial", 11), text_color=MUTED).pack(anchor="w", padx=16, pady=(0, 8))

    # Quick Access Hub Card
    hub = ctk.CTkFrame(scroll, fg_color=WHITE, corner_radius=16, border_width=1, border_color=BORDER)
    hub.pack(fill="x", pady=(0, 20))

    ctk.CTkLabel(hub, text="Quick Management Shortcuts", font=("Arial", 16, "bold"), text_color=TEXT).pack(anchor="w", padx=20, pady=(16, 12))

    hub_btns = ctk.CTkFrame(hub, fg_color="transparent")
    hub_btns.pack(fill="x", padx=20, pady=(0, 20))

    shortcuts = [
        ("➕ Add Question", lambda: show_page("My Questions")),
        ("⭐ My Questions", lambda: show_page("My Questions")),
        ("📚 My Subjects", lambda: show_page("My Subjects")),
        ("👤 Account Profile", lambda: show_page("Profile")),
    ]

    for text, cmd in shortcuts:
        ctk.CTkButton(
            hub_btns,
            text=text,
            height=38,
            fg_color="#FAF9FF",
            text_color=PURPLE,
            hover_color=LIGHT_PURPLE,
            border_width=1,
            border_color=BORDER,
            font=("Arial", 12, "bold"),
            command=cmd
        ).pack(side="left", fill="x", expand=True, padx=4)

    # Recently Added Questions
    recents = stats.get("recent", [])
    if recents:
        rec_card = ctk.CTkFrame(scroll, fg_color=WHITE, corner_radius=16, border_width=1, border_color=BORDER)
        rec_card.pack(fill="x", pady=(0, 20))

        rec_head = ctk.CTkFrame(rec_card, fg_color="transparent")
        rec_head.pack(fill="x", padx=20, pady=(16, 10))

        ctk.CTkLabel(rec_head, text="Recently Created Questions", font=("Arial", 16, "bold"), text_color=TEXT).pack(side="left")
        ctk.CTkButton(
            rec_head,
            text="Manage Questions →",
            fg_color="transparent",
            text_color=PURPLE,
            hover_color=LIGHT_PURPLE,
            font=("Arial", 12, "bold"),
            command=lambda: show_page("My Questions")
        ).pack(side="right")

        for q in recents[:3]:
            q_row = ctk.CTkFrame(rec_card, fg_color="#FAF9FF", corner_radius=10)
            q_row.pack(fill="x", padx=20, pady=4)

            q_text = q["question_text"]
            if len(q_text) > 85:
                q_text = q_text[:85] + "..."

            ctk.CTkLabel(
                q_row,
                text=f"• [{q['question_type']}] {q_text}",
                font=("Arial", 13),
                text_color=TEXT
            ).pack(side="left", padx=12, pady=10)

            ctk.CTkLabel(
                q_row,
                text=f"{q['subject']} › {q['topic']}",
                font=("Arial", 11, "bold"),
                text_color=PURPLE
            ).pack(side="right", padx=12, pady=10)

        ctk.CTkLabel(rec_card, text="", height=8).pack()


# ---------------- START REVISION HOME ----------------

def show_revision_home():
    # Welcome Card
    welcome = ctk.CTkFrame(
        main,
        fg_color=PURPLE,
        corner_radius=18,
        height=180
    )
    welcome.pack(fill="x", pady=(0, 25))
    welcome.pack_propagate(False)

    ctk.CTkLabel(
        welcome,
        text="Ready to strengthen your memory?",
        font=("Arial", 23, "bold"),
        text_color=WHITE
    ).pack(anchor="w", padx=25, pady=(20, 8))

    ctk.CTkLabel(
        welcome,
        text="Small revisions today lead to better learning tomorrow.",
        font=("Arial", 14),
        text_color="#E8E3FF"
    ).pack(anchor="w", padx=25)

    # Start Revision Button
    ctk.CTkButton(
        welcome,
        text="Start Revision",
        fg_color="#FFFFFF",
        text_color=PURPLE,
        hover_color="#E8E3FF",
        command=show_revision_mode_popup
    ).pack(anchor="w", padx=25, pady=12)

    # Statistics
    user = get_active_user()
    stats_data = get_question_stats(user["user_id"])

    stats = ctk.CTkFrame(
        main,
        fg_color="transparent"
    )
    stats.pack(fill="x", pady=5)

    cards = [
        ("Questions", str(stats_data["total"]), "Total questions"),
        ("Accuracy", "85%", "Overall performance"),
        ("Topics Due", "08", "Need revision"),
    ]

    for title, value, description in cards:
        card = ctk.CTkFrame(
            stats,
            fg_color=WHITE,
            corner_radius=15,
            height=125
        )
        card.pack(
            side="left",
            fill="both",
            expand=True,
            padx=7
        )
        card.pack_propagate(False)

        ctk.CTkLabel(
            card,
            text=title,
            font=("Arial", 14),
            text_color=MUTED
        ).pack(anchor="w", padx=18, pady=(15, 3))

        ctk.CTkLabel(
            card,
            text=value,
            font=("Arial", 27, "bold"),
            text_color=PURPLE
        ).pack(anchor="w", padx=18)

        ctk.CTkLabel(
            card,
            text=description,
            font=("Arial", 11),
            text_color=MUTED
        ).pack(anchor="w", padx=18)


# ---------------- START APPLICATION ----------------

show_page("Dashboard")

if __name__ == "__main__":
    app.mainloop()
