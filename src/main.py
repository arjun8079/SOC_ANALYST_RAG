"""Run the ingestion, vector-store build, and log-triage pipeline."""

from __future__ import annotations

import logging

from src.config import load_config, resolve_config_path
from src.ingest.chunker import build_chunks
from src.rag.retriever import Retriever
from src.rag.vector_store import build_and_save_vectorstore
from src.triage.analyst import SOCAnalyst, load_new_logs
from src.triage.log_parser import format_parsed_fields

logger = logging.getLogger(__name__)


def main() -> None:
    """Build the configured vector store and triage each configured input log."""
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    config = load_config()

    pdf_path = resolve_config_path(
        config,
        "pdf_path",
        "data/raw/AI SOC Analyst Fake Alerts.pdf",
    )
    chunks_path = resolve_config_path(config, "chunks_path", "data/chunks/chunks.json")
    vectorstore_dir = resolve_config_path(config, "vectorstore_dir", "vectorstore")
    new_logs_path = resolve_config_path(config, "new_logs_path", "new_logs.txt")

    logger.info("=== Step 1: Ingest ===")
    chunks = build_chunks(pdf_path=pdf_path, output_path=chunks_path)
    logger.info("Total chunks created: %d", len(chunks))

    logger.info("\n=== Step 2: Build Vector Store ===")
    store = build_and_save_vectorstore(
        chunks_path=chunks_path, store_dir=vectorstore_dir
    )
    logger.info(
        "Saved vector store with %d chunks to %s", len(store.chunks), store.store_dir
    )

    retriever = Retriever(vector_store=store)
    analyst = SOCAnalyst(retriever=retriever)
    logs = load_new_logs(new_logs_path)

    logger.info("\n=== Step 3-4: Triage (%d logs) ===", len(logs))
    for idx, log_line in enumerate(logs, start=1):
        result = analyst.triage_log(log_line)
        retrieval = result["retrieval"]
        logger.info("\n--- Log #%d ---", idx)
        logger.info("Parsed : %s", format_parsed_fields(result["parsed"]))
        logger.info(
            "Match  : %s (best_score=%s, threshold=%s)",
            retrieval["status"],
            retrieval["best_score"],
            retrieval["threshold"],
        )
        logger.info("%s", result["response"])


if __name__ == "__main__":
    main()
