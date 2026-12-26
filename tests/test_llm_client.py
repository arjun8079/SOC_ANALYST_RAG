import unittest
from unittest.mock import Mock, call, patch

import requests

from src.llm.llm_client import LLMClient


def _http_error(status_code: int) -> requests.exceptions.HTTPError:
    response = requests.Response()
    response.status_code = status_code
    return requests.exceptions.HTTPError(response=response)


class TestGeminiRetries(unittest.TestCase):
    def test_retries_rate_limit_and_unavailable_then_uses_fallback(self) -> None:
        client = object.__new__(LLMClient)
        client.provider = "gemini"
        client.gemini_api_key = "test-key"
        client._call_gemini = Mock(
            side_effect=[
                _http_error(429),
                _http_error(503),
                _http_error(429),
                _http_error(503),
            ]
        )
        client._playbook_fallback = Mock(return_value="Severity: Medium")

        with patch("src.llm.llm_client.time.sleep") as sleep:
            response = client.generate("prompt", retrieval={}, log_line="log")

        self.assertEqual(client._call_gemini.call_count, 4)
        self.assertEqual(sleep.call_args_list, [call(2), call(4), call(8)])
        self.assertTrue(response.startswith("Severity: Medium\n[Note:"))
        self.assertIn("used playbook fallback.", response)


if __name__ == "__main__":
    unittest.main()
