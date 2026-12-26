"""Split extracted playbook text into heading-based retrieval chunks."""

from __future__ import annotations

import json
import logging
import re
from collections.abc import Sequence
from pathlib import Path

from src.config import load_config, resolve_config_path
from src.ingest.load_pdf import load_pdf
from src.models import Chunk, PageText

logger = logging.getLogger(__name__)

HEADING_PATTERN = re.compile(
    r"^(Quick Reference|Severity Guide|Alert\s+\d+:\s*.+)$",
    re.MULTILINE,
)
FOOTER_PATTERN = re.compile(r"^\s*\d+\s*/\s*\d+\s*$")
TIP_PATTERN = re.compile(r"\n?Tip for the Chatbot\b.*", re.DOTALL | re.IGNORECASE)
SEVERITY_PATTERN = re.compile(r"Severity:\s*(Critical|High|Medium|Low)", re.IGNORECASE)


def _clean_text(text: str) -> str:
    """Remove page number footers like '1 / 4' and extra blank lines."""
    lines = [
        line.rstrip() for line in text.splitlines() if not FOOTER_PATTERN.match(line)
    ]
    cleaned = "\n".join(lines).strip()
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned


def _extract_alert_type(heading: str) -> str:
    """Normalize heading into a clean alert_type value."""
    match = re.match(r"^Alert\s+\d+:\s*(.+)$", heading)
    if match:
        return match.group(1).strip()
    return heading.strip()


def _extract_severity(heading: str, content: str) -> str:
    """Extract severity level for alert playbooks, or 'N/A' for reference sections."""
    if heading in ("Quick Reference", "Severity Guide"):
        return "N/A"
    match = SEVERITY_PATTERN.search(content)
    if match:
        return match.group(1).capitalize()
    return "Medium"


def chunk_by_headings(pages: Sequence[PageText]) -> list[Chunk]:
    """Split extracted PDF pages into heading-based chunks with metadata."""
    # Combine lines across pages while keeping each line's page number.
    tagged_lines: list[tuple[int, str]] = []
    for p in pages:
        page_num = p["page"]
        for line in p["text"].splitlines():
            if FOOTER_PATTERN.match(line):
                continue
            tagged_lines.append((page_num, line))

    chunks: list[Chunk] = []
    current_heading: str | None = None
    current_page: int | None = None
    current_lines: list[str] = []

    def flush() -> None:
        if current_heading is None or current_page is None:
            return
        body = "\n".join(current_lines)
        body = TIP_PATTERN.sub("", body)
        content = _clean_text(body)
        if not content:
            return
        chunks.append(
            {
                "id": len(chunks) + 1,
                "heading": current_heading,
                "text": f"{current_heading}\n\n{content}",
                "metadata": {
                    "alert_type": _extract_alert_type(current_heading),
                    "severity": _extract_severity(current_heading, content),
                    "page": current_page,
                },
            }
        )

    for page_num, line in tagged_lines:
        stripped = line.strip()
        if HEADING_PATTERN.match(stripped):
            flush()
            current_heading = stripped
            current_page = page_num
            current_lines = []
        elif current_heading is not None:
            current_lines.append(line)

    flush()
    return chunks


def build_chunks(
    pdf_path: str | Path | None = None,
    output_path: str | Path | None = None,
) -> list[Chunk]:
    """Load the raw PDF, split into heading-based chunks, and save to chunks.json."""
    config = load_config() if pdf_path is None or output_path is None else {}
    pdf_file = (
        Path(pdf_path)
        if pdf_path is not None
        else resolve_config_path(
            config,
            "pdf_path",
            "data/raw/AI SOC Analyst Fake Alerts.pdf",
        )
    )
    out_file = (
        Path(output_path)
        if output_path is not None
        else resolve_config_path(config, "chunks_path", "data/chunks/chunks.json")
    )

    pages = load_pdf(pdf_file)
    chunks = chunk_by_headings(pages)

    out_file.parent.mkdir(parents=True, exist_ok=True)
    out_file.write_text(
        json.dumps(chunks, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    return chunks


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    result = build_chunks()
    logger.info("Created %d chunks:", len(result))
    for c in result:
        meta = c["metadata"]
        logger.info(
            "  [%d] %s | " "alert_type=%s | severity=%s | page=%s | chars=%d",
            c["id"],
            c["heading"],
            meta["alert_type"],
            meta["severity"],
            meta["page"],
            len(c["text"]),
        )
