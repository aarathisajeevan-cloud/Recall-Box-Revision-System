import customtkinter as ctk


def create_performance_cards(parent, card_stats=None):

    stats_frame = ctk.CTkFrame(parent, fg_color="transparent")
    stats_frame.pack(fill="x", pady=10)

    for i in range(4):
        stats_frame.grid_columnconfigure(i, weight=1)

    card_stats = card_stats or {}
    tests_val = str(card_stats.get("tests_attended", 0))
    avg_raw = card_stats.get("average_marks")
    avg_val = f"{avg_raw}%" if avg_raw is not None else "—"
    cons_raw = card_stats.get("consistency")
    cons_val = f"{cons_raw}%" if cons_raw is not None else "—%"
    acc_raw = card_stats.get("accuracy")
    acc_val = f"{acc_raw}%" if acc_raw is not None else "—%"

    cards = [
        ("Tests Attended", tests_val, "Total tests attempted", "#EEEAFE", "#6955D9"),
        ("Average Marks", avg_val, "Across completed tests", "#EAF7F0", "#218653"),
        ("Consistency", cons_val, "Regular study activity", "#FFF5E8", "#B7791F"),
        ("Accuracy", acc_val, "Correct answers", "#EEF4FF", "#4169A8"),
    ]

    for column, (title, value, description, bg_color, text_color) in enumerate(cards):

        card = ctk.CTkFrame(
            stats_frame,
            fg_color="#FFFFFF",
            corner_radius=15,
            border_width=1,
            border_color="#EEEAF8",
        )

        card.grid(row=0, column=column, padx=7, pady=5, sticky="nsew")

        ctk.CTkLabel(
            card, text=title, font=("Arial", 13, "bold"), text_color="#77718F"
        ).pack(anchor="w", padx=15, pady=(16, 5))

        ctk.CTkLabel(
            card, text=value, font=("Arial", 29, "bold"), text_color=text_color
        ).pack(anchor="w", padx=15)

        ctk.CTkLabel(
            card, text=description, font=("Arial", 10), text_color="#9991A8"
        ).pack(anchor="w", padx=15, pady=(3, 16))

    return stats_frame
