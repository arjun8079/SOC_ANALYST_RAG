"""Generate local, normalized embeddings with a Hugging Face model."""

from __future__ import annotations

import importlib
import json
from collections.abc import Sequence
from pathlib import Path

# pandas must initialize before the ML native libraries on Windows/Python 3.14.
# isort: off
importlib.import_module("pandas")
import numpy as np  # noqa: E402
from numpy.typing import NDArray  # noqa: E402
from sentence_transformers import SentenceTransformer  # noqa: E402

# isort: on

from src.config import load_config  # noqa: E402

MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"


class HFEmbedder:
    """Create normalized embeddings with a local Sentence Transformers model."""

    def __init__(self, model_name: str | None = None) -> None:
        """Initialize the model, downloading it only if it is not cached locally."""
        if model_name is None:
            rag_config = load_config().get("rag", {})
            if not isinstance(rag_config, dict):
                raise ValueError("The 'rag' setting in config.json must be an object.")
            configured_model = rag_config.get("embedding_model", MODEL_NAME)
            if not isinstance(configured_model, str) or not configured_model.strip():
                raise ValueError("rag.embedding_model must be a non-empty string.")
            model_name = configured_model
        self.model_name = model_name
        self.model = SentenceTransformer(model_name)

    def fit_transform(self, texts: Sequence[str]) -> NDArray[np.float32]:
        """Encode a sequence of texts as normalized float32 vectors."""
        vectors = self.model.encode(list(texts), normalize_embeddings=True)
        return np.asarray(vectors, dtype=np.float32)

    def embed_query(self, query: str) -> NDArray[np.float32]:
        """Encode one query as a normalized float32 vector."""
        vector = self.model.encode([query], normalize_embeddings=True)[0]
        return np.asarray(vector, dtype=np.float32)

    def save(self, path: str | Path) -> Path:
        """Persist the model identifier needed to reload this embedder."""
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps({"model_name": self.model_name}), encoding="utf-8")
        return target

    @classmethod
    def load(cls, path: str | Path) -> "HFEmbedder":
        """Restore an embedder from its persisted model identifier."""
        target = Path(path)
        data = json.loads(target.read_text(encoding="utf-8"))
        if not isinstance(data, dict) or not isinstance(data.get("model_name"), str):
            raise ValueError(f"Invalid embedder metadata in {target}.")
        return cls(data["model_name"])
