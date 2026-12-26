"""Build retrieval queries and orchestrate playbook-grounded log triage."""

from __future__ import annotations

import json
import re
from pathlib import Path

from src.config import load_config, resolve_config_path
from src.llm.llm_client import LLMClient, build_no_match_response
from src.models import RetrievalResult, TriageResult
from src.rag.retriever import Retriever
from src.triage.log_parser import REQUIRED_FIELDS, parse_log_line


def load_new_logs(logs_path: str | Path | None = None) -> list[str]:
    """Read non-empty, non-comment log lines from new_logs.txt."""
    config = load_config() if logs_path is None else {}
    path = (
        Path(logs_path)
        if logs_path is not None
        else resolve_config_path(config, "new_logs_path", "new_logs.txt")
    )
    if not path.exists():
        raise FileNotFoundError(f"Log file not found: {path}")

    lines: list[str] = []
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        stripped = raw_line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        lines.append(stripped)
    return lines


def build_query(parsed_log: dict[str, str]) -> str:
    """Construct a semantic/lexical retrieval query from extracted log fields."""
    parts: list[str] = []

    for field in REQUIRED_FIELDS:
        value = parsed_log.get(field, "").strip()
        if value:
            parts.append(f"{field}={value}")

    # Include useful extra context fields when present in the log line.
    for extra in (
        "dest_ip",
        "dest_country",
        "protocol",
        "args",
        "parent",
        "from",
        "subject",
        "link",
        "time",
    ):
        value = parsed_log.get(extra, "").strip()
        if value:
            parts.append(f"{extra}={value}")

    return " ".join(parts) if parts else parsed_log.get("raw", "")


def _format_retrieved_chunks(retrieval: RetrievalResult) -> str:
    if retrieval["status"] == "no match":
        return (
            f"NO MATCH FOUND (best_score={retrieval['best_score']} < "
            f"threshold={retrieval['threshold']}). "
            "Set Severity to Needs Review. Do not assign a severity without a "
            "matching playbook; route the alert to a human analyst."
        )

    blocks: list[str] = []
    for idx, item in enumerate(retrieval["results"], start=1):
        chunk = item["chunk"]
        meta = chunk["metadata"]
        blocks.append(
            f"[Chunk {idx} | score={item['score']} | alert_type={meta['alert_type']} | "
            f"severity={meta['severity']} | page={meta['page']}]\n{chunk['text']}"
        )
    return "\n\n---\n\n".join(blocks)


def _extract_severity_from_response(response_text: str) -> str:
    match = re.search(
        r"Severity:\s*(Needs Review|Critical|High|Medium|Low)",
        response_text,
        re.IGNORECASE,
    )
    if match:
        severity = match.group(1)
        return (
            "Needs Review"
            if severity.lower() == "needs review"
            else severity.capitalize()
        )
    return "Medium"


class SOCAnalyst:
    """End-to-end triage analyst combining parser, retriever, prompt builder, and LLM."""

    def __init__(
        self,
        retriever: Retriever | None = None,
        llm_client: LLMClient | None = None,
    ) -> None:
        """Use injected components or initialize the configured defaults."""
        self.retriever = retriever or Retriever()
        self.llm_client = llm_client or LLMClient()

    def build_prompt(self, log_line: str, retrieval: RetrievalResult) -> str:
        """Fill chat_template.txt with system prompt, 3 few-shot examples, chunks, and new log."""
        config = load_config()
        system_prompt = (
            resolve_config_path(
                config,
                "system_prompt_path",
                "prompts/system_prompt.txt",
            )
            .read_text(encoding="utf-8")
            .strip()
        )
        few_shot_path = resolve_config_path(
            config,
            "few_shot_examples_path",
            "prompts/few_shot_examples.json",
        )
        few_shot_data = json.loads(few_shot_path.read_text(encoding="utf-8"))
        template_path = resolve_config_path(
            config,
            "chat_template_path",
            "prompts/chat_template.txt",
        )
        chat_template = template_path.read_text(encoding="utf-8")

        formatted_examples = "\n\n".join(
            f"Example {i}:\nLog: {ex['log']}\n{ex['response']}"
            for i, ex in enumerate(few_shot_data, start=1)
        )
        retrieved_text = _format_retrieved_chunks(retrieval)

        return chat_template.format(
            system_prompt=system_prompt,
            few_shot_examples=formatted_examples,
            retrieved_chunks=retrieved_text,
            new_log=log_line,
        )

    def triage_log(self, log_line: str) -> TriageResult:
        """Parse a log line, retrieve playbooks, generate triage response, and return details."""
        parsed = parse_log_line(log_line)
        query = build_query(parsed)
        retrieval = self.retriever.retrieve(query)
        if retrieval["status"] == "no match":
            prompt = ""
            response_text = build_no_match_response(log_line)
        else:
            prompt = self.build_prompt(log_line, retrieval)
            response_text = self.llm_client.generate(
                prompt=prompt,
                retrieval=retrieval,
                log_line=log_line,
            )
        severity = _extract_severity_from_response(response_text)

        return {
            "log": log_line,
            "parsed": parsed,
            "query": query,
            "retrieval": retrieval,
            "prompt": prompt,
            "severity": severity,
            "response": response_text,
        }
