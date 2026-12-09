import customtkinter as ctk
from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg


def create_learning_activity(parent, days=None, sessions=None):

    # Main container for learning activity
    activity_frame = ctk.CTkFrame(
        parent,
        fg_color="#FFFFFF",
        corner_radius=15,
        border_width=1,
        border_color="#EEEAF8",
    )
    activity_frame.pack(fill="x", pady=10)

    # Section heading
    ctk.CTkLabel(
        activity_frame,
        text="Learning Activity",
        font=("Arial", 19, "bold"),
        text_color="#39334F",
    ).pack(anchor="w", padx=20, pady=(18, 5))

    ctk.CTkLabel(
        activity_frame,
        text="Track your study sessions throughout the week.",
        font=("Arial", 12),
        text_color="#77718F",
    ).pack(anchor="w", padx=20, pady=(0, 10))

    if not days:
        days = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    if not sessions:
        sessions = [0, 0, 0, 0, 0, 0, 0]

    # Create Matplotlib figure
    figure = Figure(figsize=(8, 3), dpi=90)
    figure.patch.set_facecolor("#FFFFFF")

    ax = figure.add_subplot(111)
    ax.set_facecolor("#FFFFFF")

    # Create bar chart
    ax.bar(days, sessions, color="#8B79E6", width=0.5)
    ax.set_ylim(0, max(5, max(sessions) + 1))

    ax.set_ylabel("Study Sessions", fontsize=9)
    ax.set_title("Weekly Study Activity", fontsize=12, color="#39334F")

    # Chart styling
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    ax.spines["left"].set_color("#E5E0F0")
    ax.spines["bottom"].set_color("#E5E0F0")

    ax.tick_params(axis="both", labelsize=9)
    ax.grid(axis="y", alpha=0.15)

    figure.tight_layout()

    # Display chart inside CustomTkinter
    canvas = FigureCanvasTkAgg(figure, master=activity_frame)

    canvas.draw()

    canvas.get_tk_widget().pack(fill="both", expand=True, padx=15, pady=10)

    return activity_frame
