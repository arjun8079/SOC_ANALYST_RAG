"""Retrieve the most relevant playbook chunks for a query."""

from __future__ import annotations

import logging

from src.config import load_config, resolve_config_path
from src.models import RetrievalResult
from src.rag.vector_store import LocalVectorStore, build_and_save_vectorstore

logger = logging.getLogger(__name__)


class Retriever:
    """Retrieves top-k matching chunks and flags 'no match' below a score threshold."""

    def __init__(
        self,
        vector_store: LocalVectorStore | None = None,
        top_k: int | None = None,
        threshold: float | None = None,
    ) -> None:
        """Load retrieval settings and use or create a vector store."""
        config = load_config()
        rag_config = config.get("rag", {})
        if not isinstance(rag_config, dict):
            raise ValueError("The 'rag' setting in config.json must be an object.")
        configured_top_k = top_k if top_k is not None else rag_config.get("top_k", 3)
        if isinstance(configured_top_k, bool) or not isinstance(configured_top_k, int):
            raise ValueError("rag.top_k must be an integer.")
        if configured_top_k < 1:
            raise ValueError("rag.top_k must be greater than zero.")

        configured_threshold = (
            threshold
            if threshold is not None
            else rag_config.get("similarity_threshold", 0.3524)
        )
        if isinstance(configured_threshold, bool):
            raise ValueError("rag.similarity_threshold must be numeric.")
        try:
            configured_threshold = float(configured_threshold)
        except (TypeError, ValueError) as exc:
            raise ValueError("rag.similarity_threshold must be numeric.") from exc
        if not -1.0 <= configured_threshold <= 1.0:
            raise ValueError("rag.similarity_threshold must be between -1 and 1.")

        self.top_k = configured_top_k
        self.threshold = configured_threshold

        if vector_store is not None:
            self.store = vector_store
        else:
            store_dir = resolve_config_path(config, "vectorstore_dir", "vectorstore")
            store = LocalVectorStore(store_dir=store_dir)
            if store.exists():
                self.store = store.load()
            else:
                chunks_path = resolve_config_path(
                    config,
                    "chunks_path",
                    "data/chunks/chunks.json",
                )
                self.store = build_and_save_vectorstore(
                    chunks_path=chunks_path,
                    store_dir=store_dir,
                )

    def retrieve(self, query: str) -> RetrievalResult:
        """Retrieve top_k chunks for a query.

        Returns:
            {
                "status": "match" | "no match",
                "best_score": float,
                "threshold": float,
                "results": [
                    {"chunk": dict, "score": float},
                    ...
                ]
            }
        """
        pairs = self.store.search(query, top_k=self.top_k)
        best_score = round(pairs[0][1], 4) if pairs else 0.0

        results = [{"chunk": chunk, "score": round(score, 4)} for chunk, score in pairs]

        if not pairs or best_score < self.threshold:
            return {
                "status": "no match",
                "best_score": best_score,
                "threshold": self.threshold,
                "results": results,
            }

        return {
            "status": "match",
            "best_score": best_score,
            "threshold": self.threshold,
            "results": results,
        }


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    retriever = Retriever()
    sample = "event=OUTBOUND_TRANSFER size=2.4GB host=LAPTOP-HR-07 user=priya.nair"
    out = retriever.retrieve(sample)
    logger.info(
        "Status: %s | best_score=%s | threshold=%s",
        out["status"],
        out["best_score"],
        out["threshold"],
    )
    for item in out["results"]:
        meta = item["chunk"]["metadata"]
        logger.info(
            "  score=%s | %s (severity=%s, page=%s)",
            item["score"],
            item["chunk"]["heading"],
            meta["severity"],
            meta["page"],
        )
