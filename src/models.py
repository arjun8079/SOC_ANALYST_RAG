"""Typed data structures shared by ingestion, retrieval, and triage."""

from __future__ import annotations

from typing import Literal, TypedDict


class PageText(TypedDict):
    """Text extracted from one PDF page."""

    page: int
    text: str


class ChunkMetadata(TypedDict):
    """Metadata attached to a playbook chunk."""

    alert_type: str
    severity: str
    page: int


class Chunk(TypedDict):
    """A heading-based playbook chunk."""

    id: int
    heading: str
    text: str
    metadata: ChunkMetadata


class RetrievedChunk(TypedDict):
    """A playbook chunk paired with its similarity score."""

    chunk: Chunk
    score: float


class RetrievalResult(TypedDict):
    """Retriever status, score threshold, and ranked playbook chunks."""

    status: Literal["match", "no match"]
    best_score: float
    threshold: float
    results: list[RetrievedChunk]


class TriageResult(TypedDict):
    """Complete result returned for one log line."""

    log: str
    parsed: dict[str, str]
    query: str
    retrieval: RetrievalResult
    prompt: str
    severity: str
    response: str
