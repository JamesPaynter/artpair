"""Offline tests for scripts/compare_runs.py: the 16 Dec run against itself, and fixture runs."""

import importlib.util
import io
import json
import re
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEC16 = ROOT / "results" / "2026-12-16"
spec = importlib.util.spec_from_file_location("compare_runs", ROOT / "scripts" / "compare_runs.py")
compare_runs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(compare_runs)

# The two fixture applications, tests/fixtures/apps.jsonl.
APP1, APP2 = "13915518", "14282150"


def app(app_id: str, single: int, pair: int = 0, seconds: float = 10.0, **extra) -> dict:
    """A scored record as obf.eval writes it."""
    return {
        "app_id": app_id,
        "single_hit@3": single,
        "pair_hit@3": pair,
        "n_combinations": 3,
        "n_verified": 2,
        "out_of_context": 0,
        "date_violations": 0,
        "usage": {"input_tokens": 1000, "cached_tokens": 600, "output_tokens": 200},
        "cost_usd": 0.01,
        "seconds": seconds,
        "retrieved": ["1", "2"],
        "retrievable": 0,
        "single_retrievable": single,
        **extra,
    }


def failed(app_id: str) -> dict:
    """A failed call: scored as a miss, with no usage, cost or seconds."""
    record = app(app_id, 0)
    for key in ("usage", "cost_usd", "seconds"):
        del record[key]
    return {**record, "error": "Two failed attempts", "n_combinations": 0, "n_verified": 0}


def write_run(folder: Path, sha: str, a: list[dict], b: list[dict]) -> None:
    folder.mkdir(parents=True)
    for arm, apps in (("A", a), ("B", b)):
        data = {"condition": arm, "corpus_sha256": sha, "apps": apps}
        (folder / f"{arm}-eval.json").write_text(json.dumps(data))


def run(*argv: str) -> str:
    with redirect_stdout(io.StringIO()):
        compare_runs.main(list(argv))
    return Path(argv[argv.index("--out") + 1]).read_text()


class CompareRuns(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_16_dec_against_itself(self) -> None:
        out = str(self.dir / "compare.md")
        text = run("--old", str(DEC16), "--new", str(DEC16), "--out", out)
        for row in (
            "All four files cover the same 25 applications.",
            "| single_hit@3 | 7/25 (28%) | 7/25 (28%) |",
            "| single_hit@3 | 4/25 (16%) | 4/25 (16%) |",
            "| verified_rate (combinations) | 26/53 (49%) | 26/53 (49%) |",
            "| At least one examiner reference in the 40 sent | 6/25 (24%) | 6/25 (24%) |",
            "| out_of_context (dropped) | 5 | 5 |",
            "| Corpus SHA-256 | `41365c3e…` | `41365c3e…` |",
        ):
            self.assertIn(row, text)
        self.assertEqual(text.count("gained 0; lost 0. Exact McNemar p = 1.00."), 4)
        self.assertIn("same 40 patents were sent in both runs for 25/25 (100%)", text)
        self.assertIn("- Both arms: 2 (13091343, 14200812)", text)
        self.assertIn("- A only: 5 (13330607, 13677451, 13791462, 14307594, 14557635)", text)
        self.assertIn("p = 0.45. At n=25 the arms cannot be told apart on this count.", text)
        # Every row shared with obf.eval's summary gives the same value for each arm.
        summary = (DEC16 / "summary.md").read_text().partition("## eval")[2]
        shared = {
            "Failed calls (scored as misses)": "Failed calls (scored as misses)",
            "pair_hit@3": "pair_hit@3",
            "single_hit@3": "single_hit@3",
            "verified_rate (combinations)": "verified_rate (combinations)",
            "date_violations (dropped)": "date_violations (dropped)",
            "Billed input tokens (cached)": "Input tokens (cached)",
            "Output tokens": "Output tokens",
            "Cost": "Cost",
        }
        for ours, theirs in shared.items():
            a, b = re.search(
                rf"^\| {re.escape(theirs)} \| (.*?) \| (.*?) \|$", summary, re.M
            ).groups()
            for arm, value in (("A", a), ("B", b)):
                section = text.partition(f"### {arm}: ")[2]
                self.assertIn(f"| {ours} | {value} | {value} |", section, (ours, arm))

    def test_fixture_runs(self) -> None:
        old, new, out = self.dir / "old", self.dir / "new", str(self.dir / "out" / "c.md")
        write_run(old, "a" * 64, [app(APP1, 0), app(APP2, 1)], [app(APP1, 1), app(APP2, 1)])
        write_run(
            new,
            "b" * 64,
            [app(APP1, 1, pair=1, seconds=30), app(APP2, 1, seconds=50), app("99999999", 1)],
            [app(APP1, 1, retrieved=["1", "3"]), failed(APP2)],
        )
        text = run("--old", str(old), "--new", str(new), "--out", out)
        a, b = text.split("### B: ")[1:3]
        self.assertIn("| Applications | 2 | 3 |", text)
        self.assertIn("| Median seconds per call | 10 | 30 |", text)
        self.assertIn(f"- single_hit@3: gained 1 ({APP1}); lost 0. Exact McNemar p = 1.00.", text)
        self.assertIn(f"- pair_hit@3: gained 1 ({APP1}); lost 0.", text)
        self.assertIn("- Only in new, not compared: 1 (99999999).", text)
        self.assertIn(f"- single_hit@3: gained 0; lost 1 ({APP2}).", text)
        self.assertIn("same 40 patents were sent in both runs for 1/2 (50%)", text)
        self.assertIn("| Failed calls (scored as misses) | 0 | 1 |", a)  # B table
        self.assertIn("| Billed input tokens (cached) | 2,000 (1,200) | 1,000 (600) |", a)
        self.assertIn("| Median seconds per call | 10 | 10 |", a)
        self.assertIn("| Cost | $0.02 ($0.010/app) | $0.01 ($0.005/app) |", a)
        self.assertIn("| Corpus SHA-256 | `aaaaaaaa…` | `bbbbbbbb…` |", text)
        named = run(
            "--old",
            str(old),
            "--new",
            str(new),
            "--out",
            out,
            "--names",
            "16 Dec, shallow",
            "19 Dec, deep",
        )
        self.assertIn("| Metric | 16 Dec, shallow | 19 Dec, deep |", named)
        self.assertIn("### 19 Dec, deep\n\n- Both arms: 1 (13915518)", named)
        self.assertNotIn("| Both examiner references", text.partition("### B: ")[0])
        self.assertIn("### new\n\n- Both arms: 1 (13915518)\n- A only: 2 (14282150, 99999999)", b)

    def test_interim_file_and_common(self) -> None:
        old, new, out = self.dir / "old", self.dir / "new", str(self.dir / "c.md")
        write_run(old, "a" * 64, [app(APP1, 0), app(APP2, 1)], [app(APP1, 1), app(APP2, 1)])
        write_run(new, "b" * 64, [app(APP1, 1), app(APP2, 1)], [app(APP1, 1), app(APP2, 0)])
        interim = self.dir / "A-interim.json"
        interim.write_text(json.dumps({"condition": "A", "apps": [app(APP1, 1)]}))  # no SHA
        args = ["--old", str(old), "--new", str(new), "--new-a", str(interim), "--out", out]
        mixed = run(*args)
        self.assertIn("**The files cover different numbers of applications", mixed)
        self.assertIn("new A 1", mixed)
        self.assertIn(f"`{interim}`", mixed)
        self.assertIn("| Corpus SHA-256 | `aaaaaaaa…` | - |", mixed)
        same = run(*args, "--common")
        self.assertIn("With `--common`: only the 1 applications present in all four files.", same)
        self.assertIn("| Applications | 1 | 1 |", same)
        self.assertIn("| single_hit@3 | 0/1 (0%) | 1/1 (100%) |", same)
        self.assertNotIn(APP2, same.partition("## Hits gained")[2])

    def test_missing_run_exits_with_a_message(self) -> None:
        out = self.dir / "compare.md"
        with self.assertRaises(SystemExit) as stop:
            compare_runs.main(
                ["--old", str(DEC16), "--new", str(self.dir / "none"), "--out", str(out)]
            )
        self.assertIn("Not there yet", str(stop.exception.code))
        self.assertIn("A-eval.json", str(stop.exception.code))
        self.assertFalse(out.exists())

    def test_mcnemar(self) -> None:
        self.assertEqual(compare_runs.mcnemar(0, 0), 1.0)
        self.assertAlmostEqual(compare_runs.mcnemar(5, 2), 58 / 128)
        self.assertAlmostEqual(compare_runs.mcnemar(0, 10), 2 / 1024)
        self.assertEqual(compare_runs.mcnemar(3, 3), 1.0)


if __name__ == "__main__":
    unittest.main()
