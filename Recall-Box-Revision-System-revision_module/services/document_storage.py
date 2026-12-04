"""Managed storage for user-uploaded study PDFs."""

import os
import re
import shutil
import uuid

from revision_api.database import BASE_DIR


def store_uploaded_pdf(source_path, user_id):
    """Copy a validated PDF into a private per-user directory and return its path."""
    if not source_path or not os.path.isfile(source_path):
        raise FileNotFoundError("The selected PDF is no longer available.")
    filename = os.path.basename(source_path)
    if os.path.splitext(filename)[1].lower() != ".pdf":
        raise ValueError("Choose a PDF file (.pdf).")
    safe_name = re.sub(r"[^A-Za-z0-9._-]+", "_", filename).strip("._") or "study.pdf"
    if not safe_name.lower().endswith(".pdf"):
        safe_name += ".pdf"
    user_dir = os.path.join(BASE_DIR, "uploaded_pdfs", str(int(user_id)))
    os.makedirs(user_dir, exist_ok=True)
    destination = os.path.join(user_dir, f"{uuid.uuid4().hex[:10]}_{safe_name}")
    shutil.copy2(source_path, destination)
    return destination
