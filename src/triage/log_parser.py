"""Parse raw security log lines into fields for retrieval and triage."""

from __future__ import annotations

import logging
import re

logger = logging.getLogger(__name__)

REQUIRED_FIELDS = ("user", "event", "src_ip", "host", "process", "size")

_KV_PATTERN = re.compile(r"([a-zA-Z_][a-zA-Z0-9_]*)=([^|]+)")
_TIMESTAMP_PATTERN = re.compile(r"^(\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2})")


def parse_log_line(line: str) -> dict[str, str]:
    """Parse a single pipe-separated SOC log line into structured fields.

    Always includes the 6 core keys:
      user, event, src_ip, host, process, size
    (empty string if absent), plus any extra key=value pairs found in the line.
    """
    raw = line.strip()
    parsed: dict[str, str] = {field: "" for field in REQUIRED_FIELDS}
    parsed["raw"] = raw

    ts_match = _TIMESTAMP_PATTERN.match(raw)
    if ts_match:
        parsed["timestamp"] = ts_match.group(1).strip()

    for key, value in _KV_PATTERN.findall(raw):
        norm_key = key.strip().lower()
        norm_val = value.strip()
        # Keep the first non-empty value if repeated, except event: prefer later critical transition
        # (e.g. LOGIN_FAILED ... LOGIN_SUCCESS keeps both context in raw, event holds first or latest).
        if norm_key == "event" and parsed.get("event"):
            if norm_val not in parsed["event"]:
                parsed["event"] = f"{parsed['event']} {norm_val}"
        elif not parsed.get(norm_key):
            parsed[norm_key] = norm_val

    return parsed


def format_parsed_fields(parsed: dict[str, str]) -> str:
    """Return a concise readable summary of the 6 core extracted fields."""
    return " | ".join(
        f"{field}={parsed.get(field) or 'N/A'}" for field in REQUIRED_FIELDS
    )


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    sample = (
        "2026-12-22 11:15:42 | host=LAPTOP-FIN-03 | user=amit.verma | "
        "event=PROCESS_CREATED | process=powershell.exe | args=-enc JABjAA== | parent=winword.exe"
    )
    logger.info("%s", parse_log_line(sample))
