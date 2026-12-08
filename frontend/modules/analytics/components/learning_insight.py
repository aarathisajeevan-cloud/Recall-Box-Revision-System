import customtkinter as ctk


def create_learning_insights(parent):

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

    ctk.CTkLabel(
        focus_card,
        text="Topics requiring more attention will appear here.",
        font=("Arial", 12),
        text_color="#77718F",
        wraplength=260,
    ).pack(anchor="w", padx=18, pady=(5, 15))

    return insights_frame
