"""Small modal dialogs built with CustomTkinter to match the application UI."""

import customtkinter as ctk

PURPLE = "#6957D8"
DARK_PURPLE = "#5544B8"
LIGHT_PURPLE = "#EEEAFE"
TEXT = "#25243A"
MUTED = "#85849A"
WHITE = "#FFFFFF"


def _dialog(title, message, parent, kind="info", confirm=False):
    parent = parent or ctk.CTk._get_default_root()
    if parent is None:
        return False if confirm else None
    win = ctk.CTkToplevel(parent)
    win.title(title)
    win.resizable(False, False)
    win.transient(parent)
    win.result = False
    width, height = 440, 230 if confirm else 205
    try:
        x = parent.winfo_rootx() + (parent.winfo_width() // 2) - (width // 2)
        y = parent.winfo_rooty() + (parent.winfo_height() // 2) - (height // 2)
        win.geometry(f"{width}x{height}+{max(0, x)}+{max(0, y)}")
    except Exception:
        win.geometry(f"{width}x{height}")

    frame = ctk.CTkFrame(win, fg_color=WHITE, corner_radius=16)
    frame.pack(fill="both", expand=True, padx=12, pady=12)
    accent = {"error": "#E5484D", "warning": "#D99A20", "info": PURPLE}.get(kind, PURPLE)
    ctk.CTkLabel(frame, text=title, text_color=TEXT, font=("Arial", 19, "bold")).pack(anchor="w", padx=20, pady=(18, 7))
    ctk.CTkLabel(frame, text=message, text_color=MUTED, font=("Arial", 13), justify="left", wraplength=390).pack(anchor="w", padx=20, pady=(0, 14))
    buttons = ctk.CTkFrame(frame, fg_color="transparent")
    buttons.pack(side="bottom", fill="x", padx=20, pady=(0, 16))

    def close(value=False):
        win.result = value
        try:
            win.destroy()
        except Exception:
            pass

    if confirm:
        ctk.CTkButton(buttons, text="Cancel", fg_color=LIGHT_PURPLE, text_color=PURPLE, hover_color="#DCD4FF", command=lambda: close(False)).pack(side="right", padx=(8, 0))
        ctk.CTkButton(buttons, text="Continue", fg_color=PURPLE, hover_color=DARK_PURPLE, command=lambda: close(True)).pack(side="right")
    else:
        ctk.CTkButton(buttons, text="OK", fg_color=PURPLE, hover_color=DARK_PURPLE, command=lambda: close(True)).pack(side="right")
    win.protocol("WM_DELETE_WINDOW", lambda: close(False))
    try:
        parent.wait_window(win)
    except Exception:
        pass
    return win.result


def showinfo(title, message, parent=None):
    _dialog(title, message, parent, "info")


def showwarning(title, message, parent=None):
    _dialog(title, message, parent, "warning")


def showerror(title, message, parent=None):
    _dialog(title, message, parent, "error")


def askyesno(title, message, parent=None):
    return _dialog(title, message, parent, "warning", confirm=True)
