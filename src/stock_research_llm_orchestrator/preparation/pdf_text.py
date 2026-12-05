"""Extract PDF text in physical page order."""

import io
import subprocess

from pypdf import PdfReader
from pypdf.errors import PdfReadError


def pdf_pages(body: bytes, extractor: str = "pypdf") -> list[list[str]]:
    """Return normalized lines grouped by physical page."""
    try:
        if extractor == "poppler":
            process = subprocess.run(
                ["pdftotext", "-layout", "-enc", "UTF-8", "-", "-"],
                input=body,
                capture_output=True,
                check=True,
                timeout=30,
            )
            pages = process.stdout.decode().split("\f")
            if pages.pop() != "" or not pages:
                raise ValueError("pdf_poppler_page_boundaries_missing")
        elif extractor == "pypdf":
            reader = PdfReader(io.BytesIO(body), strict=True)
            if reader.is_encrypted and not reader.decrypt(""):
                raise ValueError("follow_up_pdf_encrypted")
            pages = [page.extract_text(extraction_mode="layout") for page in reader.pages]
        else:
            raise ValueError("pdf_extractor_invalid")
    except OSError, ValueError, TypeError, KeyError, PdfReadError, subprocess.SubprocessError:
        raise ValueError("follow_up_pdf_invalid") from None
    return [[line.strip() for line in page.splitlines() if line.strip()] for page in pages]


def acquisition_pdf_pages(body: bytes) -> tuple[str, list[list[str]]]:
    """Try Poppler when layout extraction leaves empty pages or mostly headings."""
    pages = pdf_pages(body)
    line_count = sum(map(len, pages))
    sparse = line_count <= 2 * len(pages)
    if sparse or any(not page for page in pages):
        try:
            alternative = pdf_pages(body, "poppler")
        except ValueError:
            return "pypdf", pages
        if len(alternative) == len(pages) and (
            (sparse and sum(map(len, alternative)) > line_count)
            or any(not original and len(derived) >= 3 for original, derived in zip(pages, alternative, strict=True))
        ):
            return "poppler", alternative
    return "pypdf", pages
