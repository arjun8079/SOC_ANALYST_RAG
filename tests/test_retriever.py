# Unit tests for vector store retrieval and relevance scoring.
import unittest
from unittest.mock import Mock

import numpy as np

from src.ingest.chunker import build_chunks
from src.rag.retriever import Retriever
from src.rag.vector_store import LocalVectorStore, build_and_save_vectorstore


class TestRetriever(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        build_chunks()
        cls.store = build_and_save_vectorstore()
        cls.retriever = Retriever(vector_store=cls.store, top_k=3)

    def test_returns_top_three_chunks(self) -> None:
        query = "user=priya.nair event=OUTBOUND_TRANSFER size=2.4GB host=LAPTOP-HR-07"
        result = self.retriever.retrieve(query)
        self.assertEqual(result["status"], "match")
        self.assertEqual(len(result["results"]), 3)
        top_alert = result["results"][0]["chunk"]["metadata"]["alert_type"]
        self.assertEqual(top_alert, "Suspicious Data Upload")

    def test_embeddings_are_normalized_float32(self) -> None:
        texts = [chunk["text"] for chunk in self.store.chunks[:2]]
        vectors = self.store.embedder.fit_transform(texts)

        self.assertEqual(vectors.dtype, np.float32)
        np.testing.assert_allclose(np.linalg.norm(vectors, axis=1), 1.0, atol=1e-6)

    def test_saved_faiss_store_reloads(self) -> None:
        loaded = LocalVectorStore(store_dir=self.store.store_dir).load()
        target_chunk = self.store.chunks[2]

        results = loaded.search(target_chunk["text"], top_k=1)

        self.assertEqual(results[0][0]["id"], target_chunk["id"])

    def test_no_match_below_threshold(self) -> None:
        query = "weather forecast tomorrow coffee mug banana pizza"
        result = self.retriever.retrieve(query)
        self.assertEqual(result["status"], "no match")
        self.assertLess(result["best_score"], result["threshold"])

    def test_score_equal_to_threshold_is_a_match(self) -> None:
        store = Mock()
        store.search.return_value = [(self.store.chunks[0], 0.5)]
        retriever = Retriever(vector_store=store, threshold=0.5)

        self.assertEqual(retriever.retrieve("threshold boundary")["status"], "match")

    def test_score_below_threshold_is_no_match(self) -> None:
        store = Mock()
        store.search.return_value = [(self.store.chunks[0], 0.49)]
        retriever = Retriever(vector_store=store, threshold=0.5)

        self.assertEqual(retriever.retrieve("below threshold")["status"], "no match")

    def test_search_rejects_non_positive_top_k(self) -> None:
        with self.assertRaisesRegex(ValueError, "positive integer"):
            self.store.search("event=LOGIN_FAILED", top_k=0)

    def test_retriever_rejects_threshold_outside_cosine_range(self) -> None:
        with self.assertRaisesRegex(ValueError, "between -1 and 1"):
            Retriever(vector_store=self.store, threshold=1.1)

    def test_vector_store_rejects_empty_chunks(self) -> None:
        store = LocalVectorStore(store_dir=self.store.store_dir)
        with self.assertRaisesRegex(ValueError, "without chunks"):
            store.build([])


if __name__ == "__main__":
    unittest.main()
