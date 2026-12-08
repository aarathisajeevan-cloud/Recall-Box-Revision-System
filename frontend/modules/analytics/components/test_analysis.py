import customtkinter as ctk
from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg


def create_test_analysis(parent, test_data=None):

    # Main section container
    analysis_frame = ctk.CTkFrame(
        parent,
        fg_color="#FFFFFF",
        corner_radius=15,
        border_width=1,
        border_color="#EEEAF8",
    )
    analysis_frame.pack(fill="x", pady=10)

    # Section heading
    ctk.CTkLabel(
        analysis_frame,
        text="Test Performance Analysis",
        font=("Arial", 19, "bold"),
        text_color="#39334F",
    ).pack(anchor="w", padx=20, pady=(18, 5))

    ctk.CTkLabel(
        analysis_frame,
        text="Track your marks and performance across completed tests.",
        font=("Arial", 12),
        text_color="#77718F",
    ).pack(anchor="w", padx=20, pady=(0, 10))

    # Test data format: [("Test 1", 70), ("Test 2", 85)]
    if test_data is None:
        test_data = []

    figure = Figure(figsize=(8, 3.2), dpi=90)
    figure.patch.set_facecolor("#FFFFFF")

    ax = figure.add_subplot(111)
    ax.set_facecolor("#FFFFFF")

    if test_data:

        test_names = [item[0] for item in test_data]
        marks = [item[1] for item in test_data]

        # Display test scores
        ax.plot(
            test_names, marks, marker="o", color="#6955D9", linewidth=2, markersize=7
        )

        ax.set_ylim(0, 100)
        ax.set_ylabel("Marks (%)", fontsize=9)
        ax.set_title("Test Score History", fontsize=12, color="#39334F")

        # Display average marks
        average = sum(marks) / len(marks)

        ax.axhline(
            average, color="#E5A13A", linestyle="--", label=f"Average: {average:.1f}%"
        )

        ax.legend(fontsize=8)

    else:

        # Empty-state message when no tests are available
        ax.text(
            0.5,
            0.5,
            "No test results available yet.\nComplete a test to view your performance.",
            ha="center",
            va="center",
            fontsize=11,
            color="#77718F",
            transform=ax.transAxes,
        )

        ax.set_xticks([])
        ax.set_yticks([])

    # Chart styling
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_color("#E5E0F0")
    ax.spines["bottom"].set_color("#E5E0F0")

    ax.tick_params(axis="both", labelsize=8)
    ax.grid(axis="y", alpha=0.15)

    figure.tight_layout()

    # Embed chart inside CustomTkinter
    canvas = FigureCanvasTkAgg(figure, master=analysis_frame)

    canvas.draw()

    canvas.get_tk_widget().pack(fill="both", expand=True, padx=15, pady=10)

    return analysis_frame
