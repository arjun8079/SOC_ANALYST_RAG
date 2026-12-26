"""Persist and query a local FAISS index with JSON playbook metadata."""

from __future__ import annotations

import json
from pathlib import Path

import faiss

from src.config import load_config, resolve_config_path
from src.models import Chunk
from src.rag.embedder import HFEmbedder


class LocalVectorStore:
    """FAISS index (cosine similarity) + JSON chunk metadata."""

    def __init__(
        self,
        store_dir: str | Path | None = None,
        embedder: HFEmbedder | None = None,
    ) -> None:
        """Prepare a store pointing at its persisted artifacts."""
        config = load_config() if store_dir is None else {}
        self.store_dir = (
            Path(store_dir)
            if store_dir is not None
            else resolve_config_path(config, "vectorstore_dir", "vectorstore")
        )
        self.index_path = self.store_dir / "index.faiss"
        self.chunks_path = self.store_dir / "chunks_meta.json"
        self.embedder_path = self.store_dir / "embedder.json"
        self.embedder = embedder
        self.index: faiss.Index | None = None
        self.chunks: list[Chunk] = []

    def build(self, chunks: list[Chunk]) -> None:
        """Create a normalized inner-product index from playbook chunks."""
        if not chunks:
            raise ValueError("Cannot build a vector store without chunks.")

        embedder = self.embedder or HFEmbedder()
        vectors = embedder.fit_transform([c["text"] for c in chunks])
        if (
            vectors.ndim != 2
            or vectors.shape[0] != len(chunks)
            or vectors.shape[1] == 0
        ):
            raise ValueError("Embedder returned vectors with an invalid shape.")

        self.embedder = embedder
        # Vectors are normalized, so inner product equals cosine similarity.
        self.index = faiss.IndexFlatIP(vectors.shape[1])
        self.index.add(vectors)
        self.chunks = chunks

    def save(self) -> Path:
        """Write the FAISS index, chunks, and embedder metadata to disk."""
        if self.index is None or self.embedder is None:
            raise RuntimeError("No index to save. Call build() first.")
        self.store_dir.mkdir(parents=True, exist_ok=True)
        faiss.write_index(self.index, str(self.index_path))
        self.chunks_path.write_text(
            json.dumps(self.chunks, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        self.embedder.save(self.embedder_path)
        return self.store_dir

    def exists(self) -> bool:
        """Return whether all persisted vector-store artifacts are present."""
        return all(
            p.exists() for p in (self.index_path, self.chunks_path, self.embedder_path)
        )

    def load(self) -> "LocalVectorStore":
        """Load the persisted FAISS index, chunks, and embedder."""
        if not self.exists():
            raise FileNotFoundError(f"Vector store files missing in {self.store_dir}.")
        self.index = faiss.read_index(str(self.index_path))
        chunks = json.loads(self.chunks_path.read_text(encoding="utf-8"))
        if not isinstance(chunks, list):
            raise ValueError(f"Invalid chunk metadata in {self.chunks_path}.")
        self.chunks = chunks
        if self.index.ntotal != len(self.chunks):
            raise ValueError(
                "FAISS index and chunk metadata contain different item counts."
            )
        self.embedder = HFEmbedder.load(self.embedder_path)
        return self

    def search(self, query: str, top_k: int = 3) -> list[tuple[Chunk, float]]:
        """Return up to `top_k` chunks ranked by cosine similarity."""
        if isinstance(top_k, bool) or not isinstance(top_k, int) or top_k < 1:
            raise ValueError("top_k must be a positive integer.")
        if not query.strip():
            raise ValueError("Search query must not be empty.")

        index = self.index
        embedder = self.embedder
        if index is None or not self.chunks or embedder is None:
            raise RuntimeError("Vector store is empty. Call build() or load() first.")
        query_vector = embedder.embed_query(query)
        if query_vector.shape != (index.d,):
            raise ValueError(
                "Query embedding dimension does not match the FAISS index."
            )

        scores, ids = index.search(
            query_vector.reshape(1, -1),
            min(top_k, len(self.chunks)),
        )
        return [
            (self.chunks[int(index_id)], float(score))
            for score, index_id in zip(scores[0], ids[0])
            if index_id != -1
        ]


def build_and_save_vectorstore(
    chunks_path: str | Path | None = None,
    store_dir: str | Path | None = None,
) -> LocalVectorStore:
    """Build and persist a vector store from the generated chunks JSON file."""
    config = load_config() if chunks_path is None or store_dir is None else {}
    chunks_file = (
        Path(chunks_path)
        if chunks_path is not None
        else resolve_config_path(config, "chunks_path", "data/chunks/chunks.json")
    )
    if not chunks_file.is_file():
        raise FileNotFoundError(f"Chunk file not found: {chunks_file}")
    chunks = json.loads(chunks_file.read_text(encoding="utf-8"))
    if not isinstance(chunks, list) or any(
        not isinstance(chunk, dict) or not isinstance(chunk.get("text"), str)
        for chunk in chunks
    ):
        raise ValueError(f"Invalid chunk data in {chunks_file}.")

    target_store_dir = (
        Path(store_dir)
        if store_dir is not None
        else resolve_config_path(config, "vectorstore_dir", "vectorstore")
    )
    store = LocalVectorStore(store_dir=target_store_dir)
    store.build(chunks)
    store.save()
    return store
