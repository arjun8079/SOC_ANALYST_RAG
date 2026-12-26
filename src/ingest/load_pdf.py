"""Extract text content from PDF alert documents."""

from __future__ import annotations

import logging
from pathlib import Path

from pypdf import PdfReader

from src.models import PageText

logger = logging.getLogger(__name__)


def load_pdf(pdf_path: str | Path) -> list[PageText]:
    """Read a PDF file and return each page's number and extracted text."""
    path = Path(pdf_path)
    if not path.exists():
        raise FileNotFoundError(f"PDF not found: {path}")

    reader = PdfReader(str(path))
    pages: list[PageText] = []

    for idx, page in enumerate(reader.pages, start=1):
        text = page.extract_text() or ""
        pages.append({"page": idx, "text": text})

    return pages


if __name__ == "__main__":
    from src.config import PROJECT_ROOT

    logging.basicConfig(level=logging.INFO, format="%(message)s")
    default_pdf = PROJECT_ROOT / "data" / "raw" / "AI SOC Analyst Fake Alerts.pdf"
    extracted = load_pdf(default_pdf)
    logger.info("Loaded %d pages from %s", len(extracted), default_pdf.name)
    for p in extracted:
        logger.info("  Page %d: %d chars", p["page"], len(p["text"]))
