import customtkinter as ctk


def create_learning_insights(parent, continue_learning=None, main_focus=None):

    # Main container for both sections
    insights_frame = ctk.CTkFrame(parent, fg_color="transparent")
    insights_frame.pack(fill="x", pady=10)

    insights_frame.grid_columnconfigure(0, weight=1)
    insights_frame.grid_columnconfigure(1, weight=1)

    # ---------------- CONTINUE LEARNING ----------------

    continue_card = ctk.CTkFrame(
        insights_frame,
        fg_color="#FFFFFF",
        corner_radius=15,
        border_width=1,
        border_color="#EEEAF8",
    )
    continue_card.grid(row=0, column=0, padx=7, pady=5, sticky="nsew")

    ctk.CTkLabel(
        continue_card,
        text="Continue Learning",
        font=("Arial", 18, "bold"),
        text_color="#39334F",
    ).pack(anchor="w", padx=18, pady=(18, 10))

    if continue_learning:
        for item in continue_learning[:3]:
            row = ctk.CTkFrame(continue_card, fg_color="#F8F6FF", corner_radius=8)
            row.pack(fill="x", padx=18, pady=4)
            ctk.CTkLabel(
                row,
                text=f"{item.get('topic_name', '')} ({item.get('subject_name', '')})",
                font=("Arial", 12, "bold"),
                text_color="#39334F",
            ).pack(side="left", padx=12, pady=8)
            ctk.CTkLabel(
                row,
                text=f"{item.get('accuracy', 0)}%",
                font=("Arial", 12, "bold"),
                text_color="#6955D9",
            ).pack(side="right", padx=12)
        ctk.CTkLabel(continue_card, text="", height=8).pack()
    else:
        ctk.CTkLabel(
            continue_card,
            text="Recently studied topics will appear here.",
            font=("Arial", 12),
            text_color="#77718F",
            wraplength=260,
        ).pack(anchor="w", padx=18, pady=(5, 15))

    # ---------------- MAIN FOCUS ----------------

    focus_card = ctk.CTkFrame(
        insights_frame,
        fg_color="#FFFFFF",
        corner_radius=15,
        border_width=1,
        border_color="#EEEAF8",
    )
    focus_card.grid(row=0, column=1, padx=7, pady=5, sticky="nsew")

    ctk.CTkLabel(
        focus_card, text="Main Focus", font=("Arial", 18, "bold"), text_color="#39334F"
    ).pack(anchor="w", padx=18, pady=(18, 10))

    if main_focus:
        for item in main_focus[:3]:
            row = ctk.CTkFrame(focus_card, fg_color="#FFF5E8", corner_radius=8)
            row.pack(fill="x", padx=18, pady=4)
            ctk.CTkLabel(
                row,
                text=f"{item.get('topic_name', '')} ({item.get('subject_name', '')})",
                font=("Arial", 12, "bold"),
                text_color="#39334F",
            ).pack(side="left", padx=12, pady=8)
            ctk.CTkLabel(
                row,
                text=f"{item.get('accuracy', 0)}% ({item.get('revision_priority', 'HIGH')})",
                font=("Arial", 11, "bold"),
                text_color="#D93848" if item.get("accuracy", 0) < 50 else "#D97706",
            ).pack(side="right", padx=12)
        ctk.CTkLabel(focus_card, text="", height=8).pack()
    else:
        ctk.CTkLabel(
            focus_card,
            text="Topics requiring more attention will appear here.",
            font=("Arial", 12),
            text_color="#77718F",
            wraplength=260,
        ).pack(anchor="w", padx=18, pady=(5, 15))

    return insights_frame
