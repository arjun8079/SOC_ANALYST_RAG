"""Focused tests for security log field extraction."""

import unittest

from src.triage.log_parser import REQUIRED_FIELDS, parse_log_line


class TestParseLogLine(unittest.TestCase):
    def test_parses_timestamp_required_fields_and_extra_fields(self) -> None:
        parsed = parse_log_line(
            "2026-12-26 10:15:30 | Host=VPN-GATEWAY | user=analyst "
            "| event=LOGIN_FAILED | src_ip=192.0.2.14 | process=sshd "
            "| size=0 | parent=systemd"
        )

        self.assertEqual(parsed["timestamp"], "2026-12-26 10:15:30")
        self.assertEqual(parsed["host"], "VPN-GATEWAY")
        self.assertEqual(parsed["user"], "analyst")
        self.assertEqual(parsed["event"], "LOGIN_FAILED")
        self.assertEqual(parsed["src_ip"], "192.0.2.14")
        self.assertEqual(parsed["process"], "sshd")
        self.assertEqual(parsed["size"], "0")
        self.assertEqual(parsed["parent"], "systemd")

    def test_preserves_distinct_repeated_event_values(self) -> None:
        parsed = parse_log_line(
            "event=LOGIN_FAILED | event=LOGIN_SUCCESS | event=LOGIN_SUCCESS"
        )

        self.assertEqual(parsed["event"], "LOGIN_FAILED LOGIN_SUCCESS")

    def test_missing_core_fields_are_present_as_empty_strings(self) -> None:
        parsed = parse_log_line("status=paper_empty")

        self.assertTrue(all(parsed[field] == "" for field in REQUIRED_FIELDS))
        self.assertEqual(parsed["status"], "paper_empty")


if __name__ == "__main__":
    unittest.main()
