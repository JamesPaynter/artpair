"""A 429 waits and resends without using up an attempt. Offline, mock transport."""

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx

import obf

LIMIT = (
    '{"error":{"message":"Rate limit reached for subq-savant-1.4 on tokens per min (TPM): '
    'Limit 5,500,000, Used 3,847,389, Requested 3,846,973. Please try again in 21s."}}'
)
DONE = 'data: {"type": "response.completed", "response": {"status": "completed"}}\n\n'


class RateLimit(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.cwd = os.getcwd()
        os.chdir(self.tmp.name)

    def tearDown(self) -> None:
        os.chdir(self.cwd)
        self.tmp.cleanup()

    def run_post(self, replies: list[httpx.Response]) -> tuple[Path, list[float], int]:
        calls = []

        def handler(request: httpx.Request) -> httpx.Response:
            calls.append(request)
            return replies[min(len(calls), len(replies)) - 1]

        sleeps: list[float] = []
        with (
            httpx.Client(transport=httpx.MockTransport(handler)) as client,
            patch("httpx.stream", side_effect=client.stream),
            patch("time.sleep", side_effect=sleeps.append),
            self.assertLogs("obf", "WARNING"),
        ):
            try:
                path = obf.post(
                    "https://api.example/v1/responses", {}, b"{}", label="savant/T-1",
                    timeout=httpx.Timeout(5),
                )
            except RuntimeError:
                path = Path("failed")
        return path, sleeps, len(calls)

    def test_waits_then_succeeds_on_first_attempt(self) -> None:
        limited = httpx.Response(429, text=LIMIT)
        path, sleeps, calls = self.run_post([limited, limited, httpx.Response(200, text=DONE)])
        self.assertEqual(calls, 3)
        self.assertEqual(len(sleeps), 2)
        self.assertTrue(all(22 <= s <= 29 for s in sleeps))  # 21 s asked plus a 1 to 8 s spread
        self.assertFalse(path.parent.name.endswith("-retry"))
        self.assertEqual(json.loads(path.read_text())["status"], 200)

    def test_gives_up_after_the_wait_budget(self) -> None:
        with patch.object(obf, "RATE_WAITS", 2):
            path, sleeps, calls = self.run_post([httpx.Response(429, text=LIMIT)])
        self.assertEqual(path, Path("failed"))
        self.assertEqual(calls, 6)  # two attempts, each sent once and resent twice
        self.assertEqual(len(sleeps), 4)

    def test_wait_without_a_stated_time(self) -> None:
        self.assertTrue(31 <= obf._rate_wait("rate limited") <= 38)
        self.assertTrue(4 <= obf._rate_wait("Please try again in 3.5s") <= 11.5)


if __name__ == "__main__":
    unittest.main()
