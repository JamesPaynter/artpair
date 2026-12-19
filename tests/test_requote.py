"""Offline tests for stage 2 quoting. Savant is a mock transport; nothing touches the network."""

import gzip
import importlib.util
import io
import json
import os
import shutil
import tempfile
import unittest
from contextlib import contextmanager, redirect_stdout
from pathlib import Path
from unittest.mock import patch

import httpx

from obf import requote, savant
from obf.ingest import load_corpus
from obf.pack import blocks, flat

FIX = Path(__file__).resolve().parent / "fixtures"
PATENTS = {p.pn: p for p in load_corpus(FIX / "corpus.jsonl")}
USAGE = {
    "input_tokens": 1000,
    "input_tokens_details": {"cached_tokens": 600},
    "output_tokens": 200,
    "output_tokens_details": {"reasoning_tokens": 150},
}
CUT = 5_000  # stands in for 120,000 so the fixtures can run past it


def deep(pn: str) -> str:
    """A sentence that appears only past the shipped 1,000-character description head."""
    return f"the controller rotates the user&#39;s key material every {pn} cycles"


def description(pn: str) -> str:
    """Full description: the shipped head, a deep passage, filler past the cut, a tail marker."""
    return f"{PATENTS[pn].description_head}\n\n{deep(pn)}.\n\n{'filler ' * 1000}\nTAIL-{pn}"


def quote(pn: str) -> str:
    return deep(pn).replace("&#39;", "'").partition("rotates ")[2]


def claim_words(pn: str, n: int = 10) -> str:
    return " ".join(" ".join(flat(c) for c in PATENTS[pn].claims).split()[1 : n + 1])


def combo(rank: int, ref_a: str, ref_b: str, verified: bool, late: bool = False) -> dict:
    """A stage 1 combination as obf.eval writes it."""
    return {
        "rank": rank,
        "ref_a": ref_a,
        "ref_b": ref_b,
        "element_map": [
            {"element": "e", "ref": ref_a, "quote": "a loose stage 1 quote", "verified": verified}
        ],
        "motivation": "Both address key distribution.",
        "confidence": 0.5,
        "verified": verified,
        "in_context": True,
        "date_violation": late,
    }


def record(app_id: str, filed: str, elements: list[str], *combos: dict) -> dict:
    return {
        "app_id": app_id,
        "publication": f"US{app_id}A1",
        "filing_date": filed,
        "claim_number": "1",
        "claim": "1. A method comprising: " + "; ".join(elements) + ".",
        "claim1_elements": elements,
        "truth": ["7536012", "7747023"],
        "pair_hit@1": 1,
        "combinations": list(combos),
    }


ELEMENTS = ["a first element", "a second element", "a third element"]
STAGE1 = {
    "split": "tune",
    "metrics": {"pair_hit@1": 0.5, "verified_rate": 0.25},
    "apps": [
        record(
            "14282150",
            "20140520",
            ELEMENTS,
            combo(1, "7536012", "7747023", False),
            combo(2, "7536012", "6925182", False),
            combo(3, "7747023", "9471796", False, late=True),
        ),
        record("13915518", "20130611", ELEMENTS[:2], combo(1, "6009173", "6925182", True)),
        {"app_id": "99999999", "error": "stage 1 call failed", "pair_hit@1": 0},
    ],
}

ANSWERS = {
    # Every quote is exact; the 7536012 one exists only in the deep description and spans a
    # decoded &#39; entity, and the 7747023 one is wrapped in curly quote marks.
    ("7536012", "7747023"): [
        {"element": ELEMENTS[0], "ref": "US7536012", "quote": quote("7536012")},
        {"element": ELEMENTS[1], "ref": "US7747023", "quote": claim_words("7747023")},
        {"element": ELEMENTS[2], "ref": "US7747023", "quote": "“" + quote("7747023") + "”"},
    ],
    # One exact quote, one invented, one element neither patent discloses.
    ("6925182", "7536012"): [
        {"element": ELEMENTS[0], "ref": "US7536012", "quote": quote("7536012")},
        {"element": ELEMENTS[1], "ref": "US6925182", "quote": "a sentence found in no patent"},
        {"element": ELEMENTS[2], "ref": "none", "quote": ""},
    ],
}


def sse(*events: dict) -> str:
    lines = [": keepalive", ""]
    for event in events:
        lines += [f"event: {event['type']}", "data: " + json.dumps(event), "", ": keepalive", ""]
    return "\n".join(lines + ["data: [DONE]", ""])


class FakeSubQ:
    """Answers each pair from ANSWERS. Any other pair fails mid-stream."""

    def __init__(self) -> None:
        self.bodies: list[dict] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        assert request.url == savant.URL
        assert request.headers["authorization"] == "Bearer test-key"
        body = json.loads(request.content)
        self.bodies.append(body)
        pair = tuple(blocks(body["input"].partition("\n\n=== CLAIM ===")[0]))
        if pair not in ANSWERS:
            failed = {"type": "response.failed", "response": {"status": "failed", "error": {}}}
            return httpx.Response(200, text=sse(failed))
        text = json.dumps({"element_map": ANSWERS[pair]})
        message = {"type": "message", "content": [{"type": "output_text", "text": text}]}
        response = {"status": "completed", "output": [message], "usage": USAGE}
        return httpx.Response(200, text=sse({"type": "response.completed", "response": response}))


@contextmanager
def fake_api(handler):
    with (
        httpx.Client(transport=httpx.MockTransport(handler)) as client,
        patch("httpx.stream", side_effect=client.stream) as network,
        patch.dict(os.environ, {"SUBQ_API_KEY": "test-key"}),
    ):
        yield network


class Requote(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.cwd = os.getcwd()
        os.chdir(self.tmp.name)
        Path("data").mkdir()
        shutil.copy(FIX / "corpus.jsonl", "data/corpus.jsonl")
        with gzip.open("data/desc_full.jsonl.gz", "wt", encoding="utf-8") as out:
            for pn, p in PATENTS.items():
                row = {"publication_number": f"US-{pn}-{p.kind}", "description": description(pn)}
                out.write(json.dumps(row) + "\n")
        Path("runs/eval").mkdir(parents=True)
        for arm in "AB":
            data = {**STAGE1, "condition": arm}
            Path(f"runs/eval/{arm}-tune.json").write_text(json.dumps(data))
        self.cut = patch.object(requote, "CUT", CUT)
        self.cut.start()

    def tearDown(self) -> None:
        self.cut.stop()
        os.chdir(self.cwd)
        self.tmp.cleanup()

    def run_arm(self, arm: str) -> dict:
        with redirect_stdout(io.StringIO()), self.assertLogs("obf", "WARNING"):
            return requote.run("tune", arm)

    def test_request_holds_the_pair_in_full_and_nothing_else(self) -> None:
        api = FakeSubQ()
        with fake_api(api):
            self.run_arm("A")
        body = api.bodies[0]
        sent, _, tail = body["input"].partition("\n\n=== CLAIM ===\n")
        self.assertEqual(list(blocks(sent)), ["7536012", "7747023"])
        for pn, text in blocks(sent).items():
            self.assertIn(deep(pn).replace("&#39;", "'"), text)  # past the shipped head
            self.assertNotIn(f"TAIL-{pn}", text)  # cut at CUT characters
            for claim in PATENTS[pn].claims[:-1]:
                self.assertIn(flat(claim), text)
        others = set(PATENTS) - {"7536012", "7747023"}
        self.assertFalse(any(f"US{pn}" in body["input"] for pn in others))
        self.assertFalse(any(PATENTS[pn].title in body["input"] for pn in others))
        self.assertTrue(tail.startswith(STAGE1["apps"][0]["claim"] + "\n\n=== ELEMENTS ===\n"))
        self.assertIn("1. a first element\n2. a second element\n3. a third element", tail)
        self.assertEqual(body["model"], "subq-savant-1.4")
        self.assertEqual((body["stream"], body["reasoning"]), (True, {"effort": "high"}))
        fmt = body["text"]["format"]
        self.assertEqual((fmt["type"], fmt["strict"]), ("json_schema", True))
        self.assertEqual(fmt["schema"]["properties"]["element_map"]["maxItems"], 3)

    def test_quotes_failures_and_replay(self) -> None:
        api = FakeSubQ()
        with fake_api(api) as network:
            a = self.run_arm("A")
            self.assertEqual(network.call_count, 4)  # two answered, one failed twice
            saved = Path("runs/eval/A-tune.requote.json").read_bytes()
            self.run_arm("A")
            self.assertEqual(network.call_count, 4)  # the rerun replays the archive
            self.assertEqual(Path("runs/eval/A-tune.requote.json").read_bytes(), saved)
            b = self.run_arm("B")
        self.assertEqual(api.bodies[4]["input"], api.bodies[0]["input"])  # identical step

        first, second, late = a["apps"][0]["combinations"]
        # A correct quote verifies, including one only in the deep description.
        self.assertEqual([e["verified"] for e in first["element_map_v2"]], [True] * 3)
        self.assertEqual((first["verified_v2"], first["not_disclosed"]), (True, 0))
        self.assertEqual(first["element_map_v2"][0]["ref"], "7536012")
        self.assertEqual(first["usage_v2"]["input_tokens"], 1000)
        self.assertTrue(first["run_v2"].startswith("runs/savant/Q-A-14282150-r1-"))
        # An invented quote does not; "none" is counted.
        self.assertEqual([e["verified"] for e in second["element_map_v2"]], [True, False, False])
        self.assertEqual((second["verified_v2"], second["not_disclosed"]), (False, 1))
        # Date violations are not sent; nothing from stage 1 changes.
        self.assertNotIn("verified_v2", late)
        for before, after in zip(STAGE1["apps"][0]["combinations"], (first, second, late)):
            self.assertEqual({k: after[k] for k in before}, before)
        self.assertEqual((a["metrics"], a["apps"][0]["pair_hit@1"]), (STAGE1["metrics"], 1))
        # A failed call keeps stage 1 and is counted, not dropped.
        failed = a["apps"][1]["combinations"][0]
        self.assertIn("Two failed attempts", failed["error_v2"])
        self.assertEqual(failed["element_map_v2"], failed["element_map"])
        self.assertFalse(failed["verified_v2"])  # cannot block; stage 1 stays in "verified"
        self.assertTrue(failed["verified"])
        self.assertNotIn("combinations", a["apps"][2])

        m = a["metrics_v2"]
        self.assertEqual((m["combinations_checked"], m["failed"]), (3, 1))
        self.assertEqual((m["verified_rate_v1"], m["verified_rate_v2"]), (0.3333, 0.3333))
        self.assertEqual((m["quotes_given"], m["quotes_verified"], m["not_disclosed"]), (5, 4, 1))
        self.assertEqual((m["elements_disclosed_mean"], m["elements_mean"]), (2.5, 3.0))
        self.assertEqual(
            (m["input_tokens"], m["cached_tokens"], m["output_tokens"]), (2000, 1200, 400)
        )
        self.assertAlmostEqual(
            m["cost_usd"],
            round(
                2 * savant.cost({"input_tokens": 1000, "cached_tokens": 600, "output_tokens": 200}),
                4,
            ),
        )
        self.assertEqual(b["metrics_v2"], m)

        table = Path("runs/eval/requote.md").read_text()
        self.assertIn("| Metric | A: whole corpus | B: top-40 retrieval |", table)
        self.assertIn("| verified_rate before (stage 1) | 1/3 (33%) | 1/3 (33%) |", table)
        self.assertIn("| Pairs that block the claim (stage 2) | 1/3 (33%) | 1/3 (33%) |", table)

    def test_dry_run_and_missing_inputs(self) -> None:
        with patch("httpx.stream") as network, redirect_stdout(io.StringIO()) as out:
            requote.main(["--split", "tune", "--condition", "A", "--top", "1", "--dry-run"])
        self.assertEqual(network.call_count, 0)
        self.assertIn("2 calls, ~", out.getvalue())
        self.assertFalse(Path("runs/eval/A-tune.requote.json").exists())
        self.assertFalse(Path("runs/savant").exists())
        with self.assertRaises(SystemExit):
            requote.run("eval", "A", dry_run=True)  # no stage 1 file
        with self.assertRaises(SystemExit):
            requote.run("tune", "A", desc=Path("data/none.jsonl.gz"), dry_run=True)
        with patch.dict(os.environ, {"SUBQ_API_KEY": ""}), self.assertRaises(SystemExit):
            requote.run("tune", "A")

    def test_shards_then_one_replay(self) -> None:
        api = FakeSubQ()
        args = ["--split", "tune", "--condition", "A", "--shard"]
        with fake_api(api) as network, redirect_stdout(io.StringIO()):
            with self.assertLogs("obf", "WARNING"):
                requote.main(args + ["0/2"])  # r1 of 14282150, then the failing pair twice
            requote.main(args + ["1/2"])  # r2 of 14282150
            self.assertEqual(network.call_count, 4)
            self.assertFalse(Path("runs/eval/A-tune.requote.json").exists())
            with self.assertLogs("obf", "WARNING"):
                data = requote.run("tune", "A")
            self.assertEqual(network.call_count, 4)  # the unsharded run only replays
        m = data["metrics_v2"]
        self.assertEqual((m["combinations_checked"], m["failed"], m["verified_v2"]), (3, 1, 1))
        self.assertTrue(Path("runs/eval/A-tune.requote.json").exists())

    def test_interim_file_replays_in_the_final_run(self) -> None:
        interim = {**STAGE1, "apps": STAGE1["apps"][:1]}  # hand-made: no "condition" key
        with self.assertRaises(SystemExit):
            requote.run(source=Path("runs/eval/A-interim.json"), dry_run=True)  # not written yet
        Path("runs/eval/A-interim.json").write_text(json.dumps(interim))
        with redirect_stdout(io.StringIO()), self.assertRaises(SystemExit):
            requote.run(source=Path("runs/eval/A-interim.json"), dry_run=True)  # no arm named
        with redirect_stdout(io.StringIO()) as out:  # --condition names it
            requote.run(condition="A", source=Path("runs/eval/A-interim.json"), dry_run=True)
        self.assertIn("2 calls, ~", out.getvalue())
        interim["condition"] = "A"
        Path("runs/eval/A-interim.json").write_text(json.dumps(interim))
        api = FakeSubQ()
        with fake_api(api) as network, redirect_stdout(io.StringIO()):
            first = requote.run(source=Path("runs/eval/A-interim.json"))
            self.assertEqual(network.call_count, 2)
            with self.assertLogs("obf", "WARNING"):
                requote.run("tune", "A")
            self.assertEqual(network.call_count, 4)  # only the application not in the interim
            with self.assertRaises(SystemExit):
                requote.run("tune", "B", source=Path("runs/eval/A-interim.json"))
        self.assertEqual(first["metrics_v2"]["combinations_checked"], 2)
        self.assertTrue(Path("runs/eval/A-interim.requote.json").exists())

    def test_block_table_reads_this_output(self) -> None:
        path = FIX.parents[1] / "scripts" / "block_table.py"
        spec = importlib.util.spec_from_file_location("block_table", path)
        block_table = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(block_table)
        with fake_api(FakeSubQ()):
            data = self.run_arm("A")
        rows = {label: cell(data["apps"]) for label, cell in block_table.ROWS}
        self.assertEqual(rows["Pairs checked by stage 2"], "3")
        self.assertEqual(rows["Stage 2 calls failed (cannot block)"], "1")
        self.assertEqual(data["metrics_v2"]["verified_v2"], 1)  # the failed call cannot block
        self.assertEqual(rows["**Pairs that block the claim**"], "1/3 (33%)")
        self.assertEqual(rows["**Applications with a blocking pair in their top 3**"], "1/3 (33%)")
        self.assertEqual(rows["Claim elements disclosed (returned calls)"], "5/6 (83%)")
        self.assertEqual(rows["Stage 2 quotes that verify"], "4/5 (80%)")

    def test_other_arm_labels_keep_their_own_archive(self) -> None:
        data = {**STAGE1, "condition": "P", "apps": STAGE1["apps"][:1]}
        Path("runs/eval/P-tune.json").write_text(json.dumps(data))
        with fake_api(FakeSubQ()), redirect_stdout(io.StringIO()):
            result = requote.run("tune", "P")
        runs = {
            c["run_v2"].split("/")[2].rsplit("-", 1)[0]
            for c in result["apps"][0]["combinations"]
            if "run_v2" in c
        }
        self.assertEqual(runs, {"Q-P-14282150-r1", "Q-P-14282150-r2"})
        self.assertTrue(Path("runs/eval/P-tune.requote.json").exists())
        for bad in ("p", "A-B", "TOOLONGLABEL"):
            with self.assertRaises(SystemExit):
                requote.arm({"condition": bad}, None, Path("x.json"))

    def test_select(self) -> None:
        combos = [combo(1, "1", "2", True), combo(2, "1", "3", True), combo(3, "2", "3", True)]
        combos[0]["in_context"] = False
        self.assertEqual([c["rank"] for c in requote.select(combos[::-1], 1)], [2])
        self.assertEqual([c["rank"] for c in requote.select(combos, 3)], [2, 3])


if __name__ == "__main__":
    unittest.main()
