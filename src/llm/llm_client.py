"""Call the configured LLM provider and fall back to local playbook guidance."""

from __future__ import annotations

import logging
import os
import re
import time

import requests

from src.config import load_config
from src.models import RetrievalResult

logger = logging.getLogger(__name__)


def build_no_match_response(log_line: str) -> str:
    """Return a five-field response that explicitly requires human severity review."""
    return (
        "Severity: Needs Review\n"
        "Analysis: No relevant playbook match was found, so severity cannot be "
        f"assigned automatically. Log reviewed: {log_line}\n"
        "Recommended Response: Route this alert to a SOC analyst for manual triage.\n"
        "Do: Preserve the original log and collect related user, host, and event context.\n"
        "Don't: Do not infer a severity or close the alert based on this result."
    )


def _extract_section(text: str, label: str) -> str:
    """Extract a single labeled section from a playbook chunk."""
    pattern = rf"{re.escape(label)}:\s*(.+?)(?=\n(?:Severity|Analysis|Recommended Response|Do|Don[’']t):|\Z)"
    match = re.search(pattern, text, re.DOTALL | re.IGNORECASE)
    if match:
        return " ".join(match.group(1).strip().splitlines()).strip()
    return ""


class LLMClient:
    """Sends the chat-template prompt to the configured LLM API, with a safe local fallback."""

    def __init__(self) -> None:
        """Load the configured provider and local API keys."""
        config = load_config()
        cfg = config.get("llm", {})
        if not isinstance(cfg, dict):
            raise ValueError("The 'llm' setting in config.json must be an object.")

        self.provider = str(cfg.get("provider", "gemini")).lower()
        if self.provider not in {"gemini", "google", "openai"}:
            raise ValueError(f"Unsupported LLM provider: {self.provider}")
        self.model = str(cfg.get("model", "gemini-3.5-flash-lite"))
        try:
            self.temperature = float(cfg.get("temperature", 0.1))
        except (TypeError, ValueError) as exc:
            raise ValueError("llm.temperature must be numeric.") from exc
        if not 0.0 <= self.temperature <= 2.0:
            raise ValueError("llm.temperature must be between 0 and 2.")

        self.openai_api_key = os.getenv("OPENAI_API_KEY", "").strip()
        self.gemini_api_key = os.getenv("GEMINI_API_KEY", "").strip()

    def _has_real_key(self, key: str) -> bool:
        """Return whether a configured API key is more than a placeholder."""
        return bool(key) and "your_" not in key.lower() and "_here" not in key.lower()

    def _call_openai(self, prompt: str) -> str:
        """Send one chat completion request to OpenAI."""
        url = "https://api.openai.com/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.openai_api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": self.model,
            "temperature": self.temperature,
            "messages": [{"role": "user", "content": prompt}],
        }
        resp = requests.post(url, headers=headers, json=payload, timeout=30)
        resp.raise_for_status()
        data = resp.json()
        try:
            content = data["choices"][0]["message"]["content"]
        except (IndexError, KeyError, TypeError) as exc:
            raise ValueError("OpenAI returned an unexpected response format.") from exc
        if not isinstance(content, str) or not content.strip():
            raise ValueError("OpenAI returned empty content.")
        return content.strip()

    def _call_gemini(self, prompt: str) -> str:
        """Send one content-generation request to Gemini."""
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent"
        headers = {
            "Content-Type": "application/json",
            "x-goog-api-key": self.gemini_api_key,
        }
        payload = {
            "contents": [
                {
                    "parts": [{"text": prompt}],
                }
            ],
            "generationConfig": {
                "temperature": self.temperature,
            },
        }
        resp = requests.post(url, headers=headers, json=payload, timeout=30)
        resp.raise_for_status()
        data = resp.json()
        if not isinstance(data, dict):
            raise ValueError("Gemini returned an unexpected response format.")
        candidates = data.get("candidates", [])
        if not isinstance(candidates, list) or not candidates:
            raise ValueError("Gemini returned no candidates.")
        candidate = candidates[0]
        if not isinstance(candidate, dict):
            raise ValueError("Gemini returned an unexpected candidate format.")
        content = candidate.get("content", {})
        if not isinstance(content, dict):
            raise ValueError("Gemini returned an unexpected content format.")
        parts = content.get("parts", [])
        if not isinstance(parts, list):
            raise ValueError("Gemini returned an unexpected parts format.")
        text = "".join(
            part.get("text", "")
            for part in parts
            if isinstance(part, dict)
            and isinstance(part.get("text", ""), str)
            and not part.get("thought")
        ).strip()
        if not text:
            raise ValueError("Gemini returned empty content.")
        return text

    def _call_gemini_with_retries(self, prompt: str) -> str:
        """Retry Gemini rate-limit and service-unavailable responses."""
        retry_delays = (2, 4, 8)
        for attempt in range(len(retry_delays) + 1):
            try:
                return self._call_gemini(prompt)
            except requests.exceptions.HTTPError as exc:
                response = exc.response
                if (
                    response is None
                    or response.status_code not in (429, 503)
                    or attempt == len(retry_delays)
                ):
                    raise
                time.sleep(retry_delays[attempt])
        raise RuntimeError("Gemini retry loop ended unexpectedly.")

    def _playbook_fallback(self, retrieval: RetrievalResult, log_line: str) -> str:
        """Deterministic playbook-grounded response when no live LLM API key is configured."""
        if retrieval.get("status") == "no match" or not retrieval.get("results"):
            return build_no_match_response(log_line)

        # Pick the best matching alert playbook chunk (prefer Alert chunks over Reference tables).
        top_chunk = None
        for item in retrieval["results"]:
            chunk = item["chunk"]
            if chunk["metadata"].get("severity") in (
                "Critical",
                "High",
                "Medium",
                "Low",
            ):
                top_chunk = chunk
                break

        if top_chunk is None:
            return (
                "Severity: Needs Review\n"
                "Analysis: Sirf reference guide match hui, koi specific alert playbook nahi mili. "
                f"Log reviewed: {log_line}\n"
                "Recommended Response: Analyst ko notify karke manual triage karwao.\n"
                "Do: Preserve the log and collect relevant user, host, and event context.\n"
                "Don't: Do not infer a severity or close the alert without review."
            )

        text = top_chunk["text"]
        severity = top_chunk["metadata"].get("severity", "Medium")
        analysis = (
            _extract_section(text, "Analysis")
            or f"Matched playbook: {top_chunk['heading']}."
        )
        recommended = (
            _extract_section(text, "Recommended Response")
            or "Follow the matched alert playbook and inform the SOC analyst."
        )
        do_steps = (
            _extract_section(text, "Do") or "Investigate and document the incident."
        )
        dont_steps = (
            _extract_section(text, "Don’t")
            or _extract_section(text, "Don't")
            or "Do not ignore without verification."
        )

        return (
            f"Severity: {severity}\n"
            f"Analysis: {analysis}\n"
            f"Recommended Response: {recommended}\n"
            f"Do: {do_steps}\n"
            f"Don't: {dont_steps}"
        )

    def generate(
        self,
        prompt: str,
        retrieval: RetrievalResult | None = None,
        log_line: str = "",
    ) -> str:
        """Generate a 5-field SOC triage response."""
        fallback_context: RetrievalResult = (
            retrieval
            if retrieval is not None
            else {
                "status": "no match",
                "best_score": 0.0,
                "threshold": 0.0,
                "results": [],
            }
        )

        if retrieval is not None and retrieval.get("status") == "no match":
            return build_no_match_response(log_line)

        if self.provider in ("gemini", "google") and self._has_real_key(
            self.gemini_api_key
        ):
            try:
                return self._call_gemini_with_retries(prompt)
            except (requests.RequestException, ValueError) as exc:
                reason = self._failure_reason(exc)
                logger.warning(
                    "Live Gemini request failed (%s); using playbook fallback.",
                    reason,
                )
                fallback = self._playbook_fallback(fallback_context, log_line)
                return f"{fallback}\n[Note: Live Gemini call failed ({reason}); used playbook fallback.]"

        if self.provider == "openai" and self._has_real_key(self.openai_api_key):
            try:
                return self._call_openai(prompt)
            except (requests.RequestException, ValueError) as exc:
                reason = self._failure_reason(exc)
                logger.warning(
                    "Live OpenAI request failed (%s); using playbook fallback.",
                    reason,
                )
                fallback = self._playbook_fallback(fallback_context, log_line)
                return f"{fallback}\n[Note: Live OpenAI call failed ({reason}); used playbook fallback.]"

        return self._playbook_fallback(fallback_context, log_line)

    @staticmethod
    def _failure_reason(error: Exception) -> str:
        """Describe an API failure without logging response bodies or credentials."""
        if isinstance(error, requests.HTTPError) and error.response is not None:
            return f"HTTP {error.response.status_code}"
        return type(error).__name__
