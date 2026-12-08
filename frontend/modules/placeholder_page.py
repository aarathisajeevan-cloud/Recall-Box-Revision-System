import customtkinter as ctk


class PlaceholderPage(ctk.CTkFrame):

    def __init__(self, parent, page_name, description):
        super().__init__(parent, fg_color="#F7F6FC", corner_radius=0)

        ctk.CTkLabel(
            self, text=page_name, font=("Arial", 27, "bold"), text_color="#302A45"
        ).pack(anchor="w", padx=30, pady=(30, 5))

        ctk.CTkLabel(
            self, text=description, font=("Arial", 14), text_color="#77718F"
        ).pack(anchor="w", padx=30, pady=5)

        ctk.CTkLabel(
            self,
            text="This section is being prepared.",
            font=("Arial", 13),
            text_color="#9991A8",
        ).pack(anchor="w", padx=30, pady=15)
