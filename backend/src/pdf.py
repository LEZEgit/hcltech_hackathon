"""Turns an uploaded PDF into text, one string per page."""

import io

from pypdf import PdfReader

MAX_BYTES = 10 * 1024 * 1024
MAX_PAGES = 50
MAX_CHARACTERS = 200_000


class PdfError(ValueError):
    """The PDF can't be used. The message is safe to show to the admin."""


def extract_pages(data: bytes) -> list[str]:
    """The text a PDF contains, including any that is invisible on the page."""
    if len(data) > MAX_BYTES:
        raise PdfError(f"The file is larger than {MAX_BYTES // (1024 * 1024)} MB.")
    if not data.startswith(b"%PDF-"):
        raise PdfError("This is not a PDF file.")
    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted:
            raise PdfError("The PDF is password protected. Remove the password and try again.")
        if len(reader.pages) > MAX_PAGES:
            raise PdfError(f"The PDF has more than {MAX_PAGES} pages. Split it and try again.")
        pages = [page.extract_text().replace("\x00", "").strip() for page in reader.pages]
    except PdfError:
        raise
    except Exception as exc:  # pypdf raises many different types on damaged files
        raise PdfError("The PDF is damaged and couldn't be read.") from exc

    if not any(pages):
        raise PdfError("No text found. Scanned PDFs (images of pages) aren't supported.")
    if sum(map(len, pages)) > MAX_CHARACTERS:
        raise PdfError("The PDF contains too much text. Split it and try again.")
    return pages
