"""
Service for extracting text and metadata from PDF files using PyMuPDF.
Handles standard PDFs, scanned PDFs (no text layer), corrupted and empty files gracefully.
Fixes the closed-document bug during optional OCR fallback.
"""

import logging
import os
import re
import pymupdf

logger = logging.getLogger(__name__)


def extract_text_from_pdf(pdf_path, use_ocr=False):
    """
    Extracts text from a given PDF file path.

    Returns:
        dict: {
            "success": bool,
            "text": str,
            "page_count": int,
            "is_scanned": bool,
            "error": str or None,
            "filename": str
        }
    """
    if not pdf_path or not os.path.exists(pdf_path):
        return {
            "success": False,
            "text": "",
            "page_count": 0,
            "is_scanned": False,
            "error": "The specified PDF file could not be found.",
            "filename": os.path.basename(pdf_path) if pdf_path else "",
        }

    filename = os.path.basename(pdf_path)

    if os.path.splitext(filename)[1].lower() != ".pdf":
        return {
            "success": False,
            "text": "",
            "page_count": 0,
            "is_scanned": False,
            "error": "Choose a PDF file (.pdf).",
            "filename": filename,
        }

    document = None
    try:
        file_size = os.path.getsize(pdf_path)
        if file_size == 0:
            return {
                "success": False,
                "text": "",
                "page_count": 0,
                "is_scanned": False,
                "error": "The selected PDF file is completely empty (0 bytes).",
                "filename": filename,
            }

        document = pymupdf.open(pdf_path)
        if document.is_encrypted and not document.authenticate(""):
            return {
                "success": False,
                "text": "",
                "page_count": 0,
                "is_scanned": False,
                "error": "This PDF is password protected. Remove its password and try again.",
                "filename": filename,
            }

        page_count = len(document)
        if page_count == 0:
            return {
                "success": False,
                "text": "",
                "page_count": 0,
                "is_scanned": False,
                "error": "The PDF contains no pages.",
                "filename": filename,
            }

        extracted_pages = []
        total_chars = 0

        for page_num in range(page_count):
            page = document[page_num]
            text = page.get_text("text", sort=True)
            text = re.sub(r"[\t\f\v ]+", " ", text)
            text = re.sub(r" *\n *", "\n", text)
            text = re.sub(r"\n{3,}", "\n\n", text).strip()
            total_chars += len(text.strip())
            if text:
                extracted_pages.append(f"--- Page {page_num + 1} ---\n{text}")

        # Keep document open until optional OCR finishes (fixes closed-document error).
        if total_chars < 40:
            if use_ocr:
                try:
                    import pytesseract

                    ocr_pages = []
                    for page_num in range(page_count):
                        page = document[page_num]
                        pixmap = page.get_pixmap(matrix=pymupdf.Matrix(2, 2), alpha=False)
                        image = pixmap.pil_image()
                        page_text = pytesseract.image_to_string(image).strip()
                        if page_text:
                            ocr_pages.append(f"--- Page {page_num + 1} ---\n{page_text}")
                    ocr_text = "\n\n".join(ocr_pages)
                    if len(re.sub(r"\s", "", ocr_text)) >= 40:
                        return {
                            "success": True,
                            "text": ocr_text,
                            "page_count": page_count,
                            "is_scanned": False,
                            "error": None,
                            "filename": filename,
                            "used_ocr": True,
                        }
                    return {
                        "success": False,
                        "text": "",
                        "page_count": page_count,
                        "is_scanned": True,
                        "error": "OCR did not find enough readable text in this scan.",
                        "filename": filename,
                    }
                except ImportError:
                    return {
                        "success": False,
                        "text": "",
                        "page_count": page_count,
                        "is_scanned": True,
                        "error": "Optional OCR needs pytesseract and the Tesseract OCR engine installed.",
                        "filename": filename,
                    }
                except Exception:
                    logger.exception("OCR failed for %s", filename)
                    return {
                        "success": False,
                        "text": "",
                        "page_count": page_count,
                        "is_scanned": True,
                        "error": "OCR could not read this scan. Check the optional Tesseract installation.",
                        "filename": filename,
                    }

            return {
                "success": False,
                "text": "",
                "page_count": page_count,
                "is_scanned": True,
                "error": (
                    "This PDF appears to be a scanned document or image without an embedded text layer. "
                    "RecallBox requires text-based PDFs to generate questions. "
                    "No usable text layer was found. OCR is not configured; run OCR on this document, then try again."
                ),
                "filename": filename,
            }

        return {
            "success": True,
            "text": "\n\n".join(extracted_pages),
            "page_count": page_count,
            "is_scanned": False,
            "error": None,
            "filename": filename,
        }

    except pymupdf.FileDataError:
        return {
            "success": False,
            "text": "",
            "page_count": 0,
            "is_scanned": False,
            "error": "The file is corrupted or is not a valid PDF document.",
            "filename": filename,
        }
    except Exception:
        logger.exception("PDF text extraction failed for %s", filename)
        return {
            "success": False,
            "text": "",
            "page_count": 0,
            "is_scanned": False,
            "error": "Could not read this PDF. It may be corrupted or use an unsupported security setting.",
            "filename": filename,
        }
    finally:
        if document is not None:
            try:
                document.close()
            except Exception:
                pass
