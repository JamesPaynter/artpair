"""Offline tests for scripts/split_check.py on the six fixture patents and the shipped data."""

import importlib.util
import io
import json
import os
import re
import shutil
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIX = ROOT / "tests" / "fixtures"
spec = importlib.util.spec_from_file_location("split_check", ROOT / "scripts" / "split_check.py")
split_check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(split_check)

# Fixture order: 6009173 6381331 6925182 7536012 7747023 9471796.
ORDER = ["6009173", "6381331", "6925182", "7536012", "7747023", "9471796"]
PAIRS = [("6009173", "6381331"), ("7536012", "7747023")]


class SplitCheck(unittest.TestCase):
    def test_counts(self) -> None:
        counts = {size: split_check.check(ORDER, PAIRS, size).together for size in (1, 2, 3, 4, 6)}
        self.assertEqual(counts, {1: 0, 2: 1, 3: 2, 4: 1, 6: 2})
        row = split_check.check(ORDER, PAIRS, 4)
        self.assertEqual((row.pieces, row.last, row.pairs), (2, 2, 2))

    def test_bad_input(self) -> None:
        with self.assertRaises(ValueError):
            split_check.check(ORDER, [("6009173", "1234567")], 2)
        with self.assertRaises(ValueError):
            split_check.check(ORDER, PAIRS, 0)

    def test_fixture_run(self) -> None:
        cwd = os.getcwd()
        with tempfile.TemporaryDirectory() as tmp:
            os.chdir(tmp)
            try:
                Path("data").mkdir()
                for name in ("corpus.jsonl", "truth.json"):
                    shutil.copy(FIX / name, Path("data") / name)
                out = Path("out/split.md")
                with redirect_stdout(io.StringIO()):
                    split_check.main(["--split", "tune", "--sizes", "2", "3", "--out", str(out)])
                text = out.read_text()
            finally:
                os.chdir(cwd)
        self.assertIn("| 2 | 3 | 2 | 1/2 (50%) |", text)
        self.assertIn("| 3 | 2 | 3 | 2/2 (100%) |", text)
        self.assertIn("| 6 | 1 | 6 | 2/2 (100%) |", text)

    def test_blocking_pairs_per_arm(self) -> None:
        def combo(ref_a: str, ref_b: str, blocks: bool, **extra) -> dict:
            return {"rank": 1, "ref_a": ref_a, "ref_b": ref_b, "verified_v2": blocks, **extra}

        b = {
            "apps": [
                {"app_id": "100", "combinations": [combo("6009173", "6381331", True)]},
                {
                    "app_id": "200",
                    "combinations": [
                        combo("7536012", "7747023", True),
                        combo("6925182", "9471796", False),  # does not block
                        combo("6009173", "9471796", True, error_v2="failed"),  # cannot block
                    ],
                },
                {"app_id": "300", "error": "stage 1 call failed"},
            ]
        }
        none = {"apps": [{"app_id": "100", "combinations": [combo("6009173", "6381331", False)]}]}
        cwd = os.getcwd()
        with tempfile.TemporaryDirectory() as tmp:
            os.chdir(tmp)
            try:
                Path("data").mkdir()
                for name in ("corpus.jsonl", "truth.json"):
                    shutil.copy(FIX / name, Path("data") / name)
                Path("B.requote.json").write_text(json.dumps(b))
                Path("O.requote.json").write_text(json.dumps(none))
                with redirect_stdout(io.StringIO()):
                    split_check.main(
                        ["--split", "tune", "--sizes", "2", "3", "--out", "s.md"]
                        + [
                            "--arm",
                            "B: retriever",
                            "B.requote.json",
                            "--arm",
                            "O",
                            "O.requote.json",
                        ]
                    )
                text = Path("s.md").read_text()
                with self.assertRaises(SystemExit):
                    split_check.main(
                        ["--split", "tune", "--arm", "X", "none.json", "--out", "x.md"]
                    )
                self.assertFalse(Path("x.md").exists())
            finally:
                os.chdir(cwd)
        self.assertIn("- B: retriever: `B.requote.json`", text)
        self.assertIn("### B: retriever\n\n2 blocking pairs across 2 applications.", text)
        # Fixture order 6009173 6381331 6925182 | 7536012 7747023 9471796 at 3 per piece.
        self.assertIn("| 2 | 3 | 1/2 (50%) | 1/2 (50%) |", text)
        self.assertIn("| 3 | 2 | 2/2 (100%) | 2/2 (100%) |", text)
        self.assertIn("| 6 | 1 | 2/2 (100%) | 2/2 (100%) |", text)
        self.assertIn("### O\n\nNo pair from this arm blocks the claim", text)
        context = text.partition("## Context: the examiner's own pairs")[2]
        self.assertIn("| 2 | 3 | 2 | 1/2 (50%) |", context)

    def test_committed_table_reproduces(self) -> None:
        committed = (ROOT / split_check.OUT).read_text(encoding="utf-8")
        listed = committed.partition("Stage 2 files:")[2].partition("\n## ")[0]
        arms = [(m[1], Path(m[2])) for m in re.finditer(r"^- (.+): `(.+)`$", listed, re.M)]
        cwd = os.getcwd()
        os.chdir(ROOT)
        try:
            with tempfile.TemporaryDirectory() as tmp:
                text = split_check.run(split_check.SIZES, "eval", Path(tmp) / "split.md", arms)
        finally:
            os.chdir(cwd)
        self.assertEqual(text, committed)


if __name__ == "__main__":
    unittest.main()
