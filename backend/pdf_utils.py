"""Utilities for extracting text from uploaded PDF work reports."""

from io import BytesIO

from pypdf import PdfReader

MAX_PDF_BYTES = 5 * 1024 * 1024  # 5 MB
MAX_EXTRACTED_CHARS = 20000


class PDFExtractionError(Exception):
    """Raised when an uploaded PDF cannot be read or contains no text."""


def extract_text_from_pdf(file_bytes: bytes) -> str:
    """Extract plain text from PDF bytes, validating size and non-empty content."""
    if not file_bytes:
        raise PDFExtractionError("Uploaded PDF file is empty.")
    if len(file_bytes) > MAX_PDF_BYTES:
        raise PDFExtractionError("PDF file size exceeds the 5 MB limit.")

    try:
        reader = PdfReader(BytesIO(file_bytes))
        pages_text = [page.extract_text() or "" for page in reader.pages]
    except Exception as exc:
        raise PDFExtractionError("Failed to read PDF file. Ensure it is a valid PDF.") from exc

    combined = "\n".join(part.strip() for part in pages_text if part.strip()).strip()
    if not combined:
        raise PDFExtractionError(
            "PDF contains no extractable text (scanned/image-only PDFs are not supported)."
        )

    if len(combined) > MAX_EXTRACTED_CHARS:
        raise PDFExtractionError(
            f"Extracted PDF text exceeds maximum length of {MAX_EXTRACTED_CHARS} characters."
        )

    return combined
