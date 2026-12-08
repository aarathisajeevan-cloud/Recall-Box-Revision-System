import customtkinter as ctk


class SubjectsPage(ctk.CTkFrame):

    def __init__(self, parent):
        super().__init__(parent)

        self.configure(fg_color="#FFFFFF", corner_radius=0)

        # Subject and topic data
        self.subject_data = {
            "Python": [
                "Python Variables",
                "Data Types",
                "Operators",
                "Conditional Statements",
                "Loops",
                "Functions",
                "Object-Oriented Programming",
                "Inheritance and Polymorphism",
            ],
            "Computer Science": [
                "Computer Fundamentals",
                "Data Structures",
                "Algorithms",
                "Operating Systems",
                "Computer Networks",
                "Database Concepts",
            ],
            "Data Management": [
                "Introduction to Databases",
                "ER Model",
                "Relational Model",
                "SQL",
                "Normalization",
                "Transactions",
                "Database Security",
            ],
            "Mathematics": [
                "Sets and Relations",
                "Matrices",
                "Probability",
                "Statistics",
                "Permutations and Combinations",
                "Calculus",
            ],
            "Linux": [
                "Linux Basics",
                "File Management",
                "Shell Commands",
                "Process Management",
                "Shell Scripting",
            ],
            "Data Visualization": [
                "Introduction to Visualization",
                "Charts and Graphs",
                "Excel Visualization",
                "Power BI",
                "Data Interpretation",
            ],
        }

        # Subjects heading
        self.heading = ctk.CTkLabel(
            self, text="My Subjects", font=("Arial", 28, "bold"), text_color="#1E293B"
        )
        self.heading.pack(anchor="w", padx=30, pady=(30, 5))

        # Description
        self.description = ctk.CTkLabel(
            self,
            text="Manage your subjects and explore their topics.",
            font=("Arial", 14),
            text_color="#77718F",
        )
        self.description.pack(anchor="w", padx=30, pady=(0, 20))

        # Main content frame
        self.content_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.content_frame.pack(fill="both", expand=True, padx=30, pady=10)

        # Display all subjects
        self.show_subjects()

    # Display subject cards
    def show_subjects(self):

        # Clear previous content
        for widget in self.content_frame.winfo_children():
            widget.destroy()

        # Configure two columns
        for i in range(2):
            self.content_frame.grid_columnconfigure(i, weight=1)

        # Create subject cards
        for index, (subject, topics) in enumerate(self.subject_data.items()):

            card = ctk.CTkFrame(
                self.content_frame,
                fg_color="#FFFFFF",
                corner_radius=15,
                border_width=1,
                border_color="#BEB1F3",
            )

            card.grid(row=index // 2, column=index % 2, padx=12, pady=12, sticky="nsew")

            # Subject name
            subject_label = ctk.CTkLabel(
                card, text=subject, font=("Arial", 19, "bold"), text_color="#6955D9"
            )
            subject_label.pack(anchor="w", padx=20, pady=(20, 8))

            # Number of topics
            topic_label = ctk.CTkLabel(
                card,
                text=f"{len(topics)} Topics",
                font=("Arial", 14),
                text_color="#77718F",
            )
            topic_label.pack(anchor="w", padx=20, pady=(0, 15))

            # View topics button
            view_button = ctk.CTkButton(
                card,
                text="View Topics",
                height=35,
                fg_color="#6955D9",
                hover_color="#5743C0",
                corner_radius=8,
                command=lambda s=subject: self.show_topics(s),
            )
            view_button.pack(anchor="w", padx=20, pady=(0, 20))

    # Display topics of selected subject
    def show_topics(self, subject):

        # Clear previous content
        for widget in self.content_frame.winfo_children():
            widget.destroy()

        # Back button
        back_button = ctk.CTkButton(
            self.content_frame,
            text="← Back to Subjects",
            width=150,
            fg_color="#EEEAFE",
            text_color="#6955D9",
            hover_color="#DDD5FA",
            command=self.show_subjects,
        )
        back_button.pack(anchor="w", pady=(5, 20))

        # Selected subject heading
        subject_heading = ctk.CTkLabel(
            self.content_frame,
            text=subject,
            font=("Arial", 25, "bold"),
            text_color="#6955D9",
        )
        subject_heading.pack(anchor="w", pady=(0, 15))

        # Display topics
        for index, topic in enumerate(self.subject_data[subject], start=1):

            topic_frame = ctk.CTkFrame(
                self.content_frame, fg_color="#F7F6FC", corner_radius=10
            )
            topic_frame.pack(fill="x", pady=6)

            topic_label = ctk.CTkLabel(
                topic_frame,
                text=f"{index}.  {topic}",
                font=("Arial", 16),
                text_color="#4B4565",
            )
            topic_label.pack(anchor="w", padx=20, pady=15)
