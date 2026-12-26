# End-to-end tests for log parsing, triage logic, and analyst recommendations.
import unittest
from unittest.mock import Mock

from src.ingest.chunker import build_chunks
from src.models import RetrievalResult
from src.rag.retriever import Retriever
from src.rag.vector_store import build_and_save_vectorstore
from src.triage.analyst import SOCAnalyst

REQUIRED_OUTPUT_LABELS = (
    "Severity:",
    "Analysis:",
    "Recommended Response:",
    "Do:",
    "Don't:",
)


class TestTriage(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        build_chunks()
        store = build_and_save_vectorstore()
        retriever = Retriever(vector_store=store, top_k=3)
        cls.analyst = SOCAnalyst(retriever=retriever)

    def _assert_five_field_format(self, text: str) -> None:
        for label in REQUIRED_OUTPUT_LABELS:
            self.assertIn(label, text, f"Missing '{label}' in response:\n{text}")

    def test_all_five_playbook_logs_severity(self) -> None:
        cases = [
            (
                "2026-12-20 02:12:48 | user=rahul.sharma | event=LOGIN_FAILED | src_ip=185.220.101.45 | host=vpn-gateway | event=LOGIN_SUCCESS",
                "High",
            ),
            (
                "2026-12-21 14:30:05 | host=LAPTOP-HR-07 | user=priya.nair | event=OUTBOUND_TRANSFER | dest_ip=91.214.124.10 | dest_country=Unknown | size=2.4GB | protocol=HTTPS",
                "Critical",
            ),
            (
                "2026-12-22 11:15:42 | host=LAPTOP-FIN-03 | user=amit.verma | event=PROCESS_CREATED | process=powershell.exe | args=-enc JABjAGwAaQBlAG4AdAAgAD0AIABOAGUAdwAtAE8AYgBqAGUAYwB0AA== | parent=winword.exe",
                "High",
            ),
            (
                "2026-12-23 09:41:22 | user=neha.gupta | event=EMAIL_RECEIVED | from=hr-support@c0mpany-payroll.com | subject=Urgent: Verify your salary account | link=http://c0mpany-payroll.com/login | attachment=none",
                "Medium",
            ),
            (
                "2026-12-24 10:05:30 | user=suresh.kumar | event=LOGIN_SUCCESS | src_ip=203.0.113.25 | host=office-wifi | time=working hours",
                "Low",
            ),
        ]

        for log_line, expected_severity in cases:
            with self.subTest(expected=expected_severity, log=log_line[:40]):
                result = self.analyst.triage_log(log_line)
                self.assertEqual(result["severity"], expected_severity)
                self._assert_five_field_format(result["response"])

    def test_unknown_log_requires_review(self) -> None:
        log_line = "2026-12-25 18:00:00 | user=guest.sensor | event=PRINTER_JAM | host=FLOOR2-PRINTER | status=paper_empty"
        result = self.analyst.triage_log(log_line)
        self.assertEqual(result["retrieval"]["status"], "no match")
        self.assertEqual(result["severity"], "Needs Review")
        self.assertTrue(result["response"].startswith("Severity: Needs Review\n"))
        self._assert_five_field_format(result["response"])

    def test_no_match_does_not_call_llm_or_assign_a_severity(self) -> None:
        retrieval: RetrievalResult = {
            "status": "no match",
            "best_score": 0.1,
            "threshold": 0.3524,
            "results": [],
        }
        retriever = Mock()
        retriever.retrieve.return_value = retrieval
        llm_client = Mock()
        llm_client.generate.return_value = "Severity: Critical"
        analyst = SOCAnalyst(retriever=retriever, llm_client=llm_client)

        result = analyst.triage_log("event=PRINTER_JAM host=FLOOR2-PRINTER")

        self.assertEqual(result["severity"], "Needs Review")
        self.assertEqual(result["prompt"], "")
        self.assertIn("Do not infer a severity", result["response"])
        llm_client.generate.assert_not_called()
        self._assert_five_field_format(result["response"])


if __name__ == "__main__":
    unittest.main()
