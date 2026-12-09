"""Shared CustomTkinter dialogs for RecallBox question editing and confirmations."""

import customtkinter as ctk


PURPLE = "#6955D9"
DARK_PURPLE = "#5743C1"
LIGHT_PURPLE = "#EEEAFE"
TEXT = "#302A45"
MUTED = "#77718F"
WHITE = "#FFFFFF"
BORDER = "#DDD6F2"
DANGER = "#D93848"


def normalize_ui_question_type(raw_type):
    val = str(raw_type or "MCQ").strip().lower()
    if val in ("true/false", "true_false", "true / false", "tf"):
        return "TRUE_FALSE"
    if val in ("short answer", "short_answer"):
        return "SHORT_ANSWER"
    return "MCQ"


def options_to_dict(raw_options, q_type="MCQ"):
    norm_type = normalize_ui_question_type(q_type)
    if norm_type == "TRUE_FALSE":
        return {"A": "True", "B": "False"}
    if isinstance(raw_options, dict):
        return {str(k).upper()[:1]: str(v) for k, v in raw_options.items()}
    if isinstance(raw_options, list):
        out = {}
        for idx, item in enumerate(raw_options):
            if isinstance(item, dict):
                letter = str(item.get("letter") or item.get("option_letter") or chr(65 + idx)).upper()[:1]
                text = item.get("text") if "text" in item else item.get("option_text", "")
                out[letter] = str(text)
        return out
    return {}


def resolve_answer_display(question):
    q_type = normalize_ui_question_type(question.get("question_type"))
    raw_ans = str(question.get("correct_answer") if "correct_answer" in question else question.get("answer", "")).strip()
    opts = options_to_dict(question.get("options_json") or question.get("options"), q_type)

    if q_type == "TRUE_FALSE":
        low = raw_ans.lower()
        if low in ("a", "true", "t", "1", "yes"):
            return "True"
        if low in ("b", "false", "f", "0", "no"):
            return "False"
        return raw_ans or "Not set"

    if q_type == "MCQ":
        letter = raw_ans.upper()[:1] if raw_ans else ""
        if letter in opts:
            return f"{letter}. {opts[letter]}"
        return raw_ans or "Not set"

    return raw_ans or "Not set"


def open_text_prompt_dialog(parent, title, prompt, initial_value="", confirm_text="Save", on_submit=None):
    """Open a themed single-input modal dialog and return the dialog widget."""
    dialog = ctk.CTkToplevel(parent)
    dialog.title(title)
    dialog.geometry("430x220")
    dialog.resizable(False, False)
    dialog.transient(parent)
    dialog.grab_set()
    dialog.configure(fg_color=WHITE)

    ctk.CTkLabel(dialog, text=title, font=("Arial", 19, "bold"), text_color=TEXT).pack(
        anchor="w", padx=22, pady=(20, 4)
    )
    ctk.CTkLabel(dialog, text=prompt, font=("Arial", 12), text_color=MUTED, wraplength=380, justify="left").pack(
        anchor="w", padx=22, pady=(0, 10)
    )

    entry = ctk.CTkEntry(dialog, height=38, border_color=BORDER)
    entry.pack(fill="x", padx=22, pady=(0, 6))
    if initial_value:
        entry.insert(0, initial_value)
    entry.focus()

    err_lbl = ctk.CTkLabel(dialog, text="", font=("Arial", 11), text_color=DANGER)
    err_lbl.pack(anchor="w", padx=22, pady=(0, 8))

    def _submit():
        val = entry.get().strip()
        if not val:
            err_lbl.configure(text="Value cannot be empty.")
            return
        dialog.destroy()
        if on_submit:
            on_submit(val)

    btn_row = ctk.CTkFrame(dialog, fg_color="transparent")
    btn_row.pack(fill="x", padx=22, pady=(4, 16))
    ctk.CTkButton(btn_row, text=confirm_text, fg_color=PURPLE, hover_color=DARK_PURPLE, command=_submit).pack(
        side="right", padx=(8, 0)
    )
    ctk.CTkButton(
        btn_row, text="Cancel", fg_color=LIGHT_PURPLE, text_color=PURPLE, hover_color="#DDD5FA", command=dialog.destroy
    ).pack(side="right")

    entry.bind("<Return>", lambda _e: _submit())
    dialog.entry = entry
    dialog.submit_fn = _submit
    return dialog


def open_confirm_dialog(parent, title, message, confirm_text="Confirm", danger=False, on_confirm=None):
    """Open a themed confirmation modal dialog."""
    dialog = ctk.CTkToplevel(parent)
    dialog.title(title)
    dialog.geometry("440x210")
    dialog.resizable(False, False)
    dialog.transient(parent)
    dialog.grab_set()
    dialog.configure(fg_color=WHITE)

    ctk.CTkLabel(dialog, text=title, font=("Arial", 19, "bold"), text_color=TEXT).pack(
        anchor="w", padx=22, pady=(20, 6)
    )
    ctk.CTkLabel(dialog, text=message, font=("Arial", 12), text_color=MUTED, wraplength=390, justify="left").pack(
        anchor="w", padx=22, pady=(0, 16)
    )

    def _ok():
        dialog.destroy()
        if on_confirm:
            on_confirm()

    btn_row = ctk.CTkFrame(dialog, fg_color="transparent")
    btn_row.pack(side="bottom", fill="x", padx=22, pady=(0, 18))
    ctk.CTkButton(
        btn_row,
        text=confirm_text,
        fg_color=DANGER if danger else PURPLE,
        hover_color="#B92B39" if danger else DARK_PURPLE,
        command=_ok,
    ).pack(side="right", padx=(8, 0))
    ctk.CTkButton(
        btn_row, text="Cancel", fg_color=LIGHT_PURPLE, text_color=PURPLE, hover_color="#DDD5FA", command=dialog.destroy
    ).pack(side="right")

    dialog.confirm_fn = _ok
    return dialog


def open_question_edit_dialog(parent, question, *, allow_topic_edit=False, on_save=None):
    """Open a unified MCQ / True-False / Short-Answer question edit modal."""
    dialog = ctk.CTkToplevel(parent)
    dialog.title("Edit Question")
    dialog.geometry("620x640")
    dialog.transient(parent)
    dialog.grab_set()
    dialog.configure(fg_color=WHITE)

    form = ctk.CTkScrollableFrame(dialog, fg_color="transparent")
    form.pack(fill="both", expand=True, padx=20, pady=16)

    ctk.CTkLabel(form, text="Edit Question", font=("Arial", 21, "bold"), text_color=TEXT).pack(
        anchor="w", pady=(0, 10)
    )

    subject_entry = None
    topic_entry = None
    if allow_topic_edit:
        meta = ctk.CTkFrame(form, fg_color="transparent")
        meta.pack(fill="x", pady=(0, 8))
        meta.grid_columnconfigure((0, 1), weight=1)

        s_col = ctk.CTkFrame(meta, fg_color="transparent")
        s_col.grid(row=0, column=0, sticky="ew", padx=(0, 8))
        ctk.CTkLabel(s_col, text="Subject", font=("Arial", 12, "bold"), text_color=TEXT).pack(anchor="w")
        subject_entry = ctk.CTkEntry(s_col, height=34, border_color=BORDER)
        subject_entry.pack(fill="x", pady=3)
        subject_entry.insert(0, question.get("subject_name") or question.get("subject") or "General")

        t_col = ctk.CTkFrame(meta, fg_color="transparent")
        t_col.grid(row=0, column=1, sticky="ew", padx=(8, 0))
        ctk.CTkLabel(t_col, text="Topic", font=("Arial", 12, "bold"), text_color=TEXT).pack(anchor="w")
        topic_entry = ctk.CTkEntry(t_col, height=34, border_color=BORDER)
        topic_entry.pack(fill="x", pady=3)
        topic_entry.insert(0, question.get("topic_name") or question.get("topic") or "General")

    ctk.CTkLabel(form, text="Question Text *", font=("Arial", 12, "bold"), text_color=TEXT).pack(anchor="w")
    stem = ctk.CTkTextbox(form, height=90, border_width=1, border_color=BORDER)
    stem.pack(fill="x", pady=(4, 10))
    stem.insert("1.0", question.get("question_text", ""))

    q_type = normalize_ui_question_type(question.get("question_type"))
    opts = options_to_dict(question.get("options_json") or question.get("options"), q_type)
    raw_ans = str(question.get("correct_answer") if "correct_answer" in question else question.get("answer", "")).strip()

    option_entries = {}
    answer_var = ctk.StringVar(value=raw_ans or "A")
    answer_entry = None

    if q_type == "MCQ":
        ctk.CTkLabel(form, text="Answer Choices (A–D) *", font=("Arial", 12, "bold"), text_color=TEXT).pack(anchor="w")
        ans_letter = raw_ans.upper()[:1] if raw_ans else "A"
        if ans_letter not in ("A", "B", "C", "D"):
            ans_letter = "A"
        answer_var.set(ans_letter)
        for letter in ("A", "B", "C", "D"):
            row = ctk.CTkFrame(form, fg_color="transparent")
            row.pack(fill="x", pady=3)
            ctk.CTkLabel(row, text=f"{letter}.", width=22, text_color=MUTED).pack(side="left")
            ent = ctk.CTkEntry(row, height=34, border_color=BORDER)
            ent.pack(side="left", fill="x", expand=True, padx=(0, 8))
            ent.insert(0, opts.get(letter, ""))
            option_entries[letter] = ent
            ctk.CTkRadioButton(row, text="Correct", variable=answer_var, value=letter, fg_color=PURPLE).pack(side="right")
    elif q_type == "TRUE_FALSE":
        low = raw_ans.lower()
        answer_var.set("False" if low in ("b", "false", "f", "0", "no") else "True")
        ctk.CTkLabel(form, text="Correct Answer *", font=("Arial", 12, "bold"), text_color=TEXT).pack(anchor="w", pady=(4, 4))
        row = ctk.CTkFrame(form, fg_color="transparent")
        row.pack(anchor="w", pady=(0, 8))
        ctk.CTkRadioButton(row, text="True", variable=answer_var, value="True", fg_color=PURPLE).pack(side="left", padx=(0, 18))
        ctk.CTkRadioButton(row, text="False", variable=answer_var, value="False", fg_color=PURPLE).pack(side="left")
    else:
        ctk.CTkLabel(form, text="Correct Answer *", font=("Arial", 12, "bold"), text_color=TEXT).pack(anchor="w")
        answer_entry = ctk.CTkEntry(form, height=36, border_color=BORDER)
        answer_entry.pack(fill="x", pady=(4, 10))
        answer_entry.insert(0, raw_ans)

    # Difficulty & Marks row
    dm_row = ctk.CTkFrame(form, fg_color="transparent")
    dm_row.pack(fill="x", pady=(10, 6))
    ctk.CTkLabel(dm_row, text="Difficulty:", font=("Arial", 12, "bold"), text_color=TEXT).pack(side="left", padx=(0, 8))
    diff_val = question.get("difficulty", "Medium")
    if diff_val not in ("Easy", "Medium", "Hard"):
        diff_val = "Medium"
    diff_var = ctk.StringVar(value=diff_val)
    ctk.CTkOptionMenu(
        dm_row,
        values=["Easy", "Medium", "Hard"],
        variable=diff_var,
        width=110,
        fg_color=LIGHT_PURPLE,
        text_color=PURPLE,
        button_color="#DDD5FA",
    ).pack(side="left", padx=(0, 18))

    ctk.CTkLabel(dm_row, text="Marks:", font=("Arial", 12, "bold"), text_color=TEXT).pack(side="left", padx=(0, 8))
    marks_entry = ctk.CTkEntry(dm_row, width=70, height=32, border_color=BORDER)
    marks_entry.pack(side="left")
    marks_entry.insert(0, str(question.get("marks", 1.0)))

    ctk.CTkLabel(form, text="Explanation", font=("Arial", 12, "bold"), text_color=TEXT).pack(anchor="w", pady=(8, 2))
    expl_box = ctk.CTkTextbox(form, height=70, border_width=1, border_color=BORDER)
    expl_box.pack(fill="x", pady=(0, 8))
    expl_box.insert("1.0", question.get("explanation") or "")

    err_lbl = ctk.CTkLabel(form, text="", font=("Arial", 12), text_color=DANGER, wraplength=540, justify="left")
    err_lbl.pack(anchor="w", pady=4)

    def _save():
        q_text = stem.get("1.0", "end").strip()
        if not q_text:
            err_lbl.configure(text="Question text is required.")
            return

        payload = {
            "question_text": q_text,
            "question_type": q_type,
            "difficulty": diff_var.get(),
            "explanation": expl_box.get("1.0", "end").strip(),
        }

        try:
            payload["marks"] = max(0.5, float(marks_entry.get().strip() or 1.0))
        except ValueError:
            err_lbl.configure(text="Marks must be a valid number.")
            return

        if allow_topic_edit and subject_entry and topic_entry:
            subj = subject_entry.get().strip()
            top = topic_entry.get().strip()
            if not subj or not top:
                err_lbl.configure(text="Both Subject and Topic are required.")
                return
            payload["subject"] = subj
            payload["topic"] = top

        if q_type == "MCQ":
            new_opts = {}
            for letter, ent in option_entries.items():
                txt = ent.get().strip()
                if txt:
                    new_opts[letter] = txt
            if len(new_opts) < 2:
                err_lbl.configure(text="At least 2 non-empty options are required.")
                return
            ans = answer_var.get()
            if ans not in new_opts:
                err_lbl.configure(text=f"Selected correct option {ans} must have non-empty text.")
                return
            payload["options_json"] = new_opts
            payload["correct_answer"] = ans
        elif q_type == "TRUE_FALSE":
            ans = answer_var.get()
            payload["options_json"] = {"A": "True", "B": "False"}
            payload["correct_answer"] = ans
        else:
            ans = answer_entry.get().strip()
            if not ans:
                err_lbl.configure(text="Correct answer is required.")
                return
            payload["options_json"] = {}
            payload["correct_answer"] = ans

        dialog.destroy()
        if on_save:
            on_save(payload)

    actions = ctk.CTkFrame(form, fg_color="transparent")
    actions.pack(fill="x", pady=(8, 10))
    ctk.CTkButton(actions, text="Save Changes", fg_color=PURPLE, hover_color=DARK_PURPLE, command=_save).pack(
        side="left", padx=(0, 8)
    )
    ctk.CTkButton(
        actions, text="Cancel", fg_color=LIGHT_PURPLE, text_color=PURPLE, hover_color="#DDD5FA", command=dialog.destroy
    ).pack(side="left")

    dialog.stem = stem
    dialog.save_fn = _save
    return dialog
