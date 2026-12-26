# Unit tests for document chunking logic.
import json
import unittest
from pathlib import Path

from src.ingest.chunker import build_chunks


class TestChunker(unittest.TestCase):
    def setUp(self) -> None:
        self.root = Path(__file__).resolve().parents[1]
        self.chunks = build_chunks()

    def test_creates_exactly_seven_chunks(self) -> None:
        self.assertEqual(len(self.chunks), 7)

    def test_chunk_metadata_fields(self) -> None:
        for chunk in self.chunks:
            meta = chunk["metadata"]
            self.assertIn("alert_type", meta)
            self.assertIn("severity", meta)
            self.assertIn("page", meta)
            self.assertIsInstance(meta["page"], int)

    def test_expected_alert_severities(self) -> None:
        by_type = {
            c["metadata"]["alert_type"]: c["metadata"]["severity"] for c in self.chunks
        }
        self.assertEqual(by_type["Brute Force Login"], "High")
        self.assertEqual(by_type["Suspicious Data Upload"], "Critical")
        self.assertEqual(by_type["Encoded PowerShell Command"], "High")
        self.assertEqual(by_type["Phishing Email"], "Medium")
        self.assertEqual(by_type["Normal Login (False Alarm)"], "Low")

    def test_chunks_json_written(self) -> None:
        chunks_path = self.root / "data" / "chunks" / "chunks.json"
        self.assertTrue(chunks_path.exists())
        saved = json.loads(chunks_path.read_text(encoding="utf-8"))
        self.assertEqual(len(saved), 7)


if __name__ == "__main__":
    unittest.main()
