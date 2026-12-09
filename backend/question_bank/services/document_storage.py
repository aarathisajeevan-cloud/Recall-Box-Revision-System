"""Managed storage for user-uploaded study PDFs inside backend MEDIA_ROOT."""

import os
import re
import uuid
from django.conf import settings


def store_uploaded_pdf_file(uploaded_file, user_id, subfolder="uploaded_pdfs"):
    """Persist a Django UploadedFile into a private per-user directory and return (abs_path, rel_path, safe_name)."""
    original_name = os.path.basename(getattr(uploaded_file, "name", "") or "study.pdf")
    if os.path.splitext(original_name)[1].lower() != ".pdf":
        raise ValueError("Choose a PDF file (.pdf).")

    safe_name = re.sub(r"[^A-Za-z0-9._-]+", "_", original_name).strip("._") or "study.pdf"
    if not safe_name.lower().endswith(".pdf"):
        safe_name += ".pdf"

    media_root = str(settings.MEDIA_ROOT)
    rel_dir = os.path.join(subfolder, str(int(user_id)))
    abs_dir = os.path.join(media_root, rel_dir)
    os.makedirs(abs_dir, exist_ok=True)

    unique_name = f"{uuid.uuid4().hex[:10]}_{safe_name}"
    abs_path = os.path.join(abs_dir, unique_name)
    rel_path = os.path.join(rel_dir, unique_name).replace("\\", "/")

    if hasattr(uploaded_file, "seek"):
        uploaded_file.seek(0)

    with open(abs_path, "wb") as dest:
        if hasattr(uploaded_file, "chunks"):
            for chunk in uploaded_file.chunks():
                dest.write(chunk)
        else:
            dest.write(uploaded_file.read())

    return abs_path, rel_path, original_name
