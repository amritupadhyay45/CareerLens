"""PDF text extraction service.

Kept deliberately thin: takes raw bytes, returns plain text. All storage
and validation concerns live in the API layer.
"""

from io import BytesIO

from pypdf import PdfReader
from pypdf.errors import PdfReadError

from app.core.config import settings


class PdfExtractionError(Exception):
    """Raised when a PDF cannot be parsed into usable text."""


def extract_text_from_pdf(file_bytes: bytes) -> str:
    try:
        reader = PdfReader(BytesIO(file_bytes))
        if reader.is_encrypted:
            raise PdfExtractionError("Password-protected PDFs are not supported")
        if len(reader.pages) > settings.max_pdf_pages:
            raise PdfExtractionError(
                f"The PDF has {len(reader.pages)} pages; the limit is {settings.max_pdf_pages}"
            )

        pages_text = [page.extract_text() or "" for page in reader.pages]
    except PdfReadError as exc:
        raise PdfExtractionError("The uploaded file is not a valid PDF") from exc

    text = "\n".join(pages_text).strip()
    if not text:
        raise PdfExtractionError(
            "No extractable text found. Scanned-image PDFs are not supported yet."
        )
    return text
