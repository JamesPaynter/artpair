"""Offline tests for the use-it path: the HTML report, claims parsing and obf.search.

Savant is replaced by a mock HTTP transport copied from test_smoke, so nothing here
touches the network.
"""

import gzip
import io
import json
import os
import re
import shutil
import tempfile
import unittest
from contextlib import contextmanager, redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

import httpx

from obf import Application, savant, search
from obf.ingest import load_corpus
from obf.pack import blocks, flat, pack_subset
from obf.report import match, render
from obf.verify import sources, verify

FIX = Path(__file__).resolve().parent / "fixtures"
PATENTS = {p.pn: p for p in load_corpus(FIX / "corpus.jsonl")}
# Application 13915518: claim 2 (claim 1 cancelled), filed 2013-06-11, truth 6009173 + 6381331.
ELEMENTS = [
    "A method for securing a data set, the method comprising:",
    "determining a number of portions of data into which to distribute the data set;",
    "appending redundancy data to each of the portions of data;",
]


def snippet(pn: str, n: int = 10) -> str:
    """n words of a fixture patent's claims, after the leading claim number."""
    return " ".join(" ".join(flat(c) for c in PATENTS[pn].claims).split()[1 : n + 1])


def combo(rank: int, ref_a: str, ref_b: str, *quotes: tuple[str, str]) -> dict:
    mapping = [{"element": e, "ref": r, "quote": q} for e, (r, q) in zip(ELEMENTS, quotes)]
    return {
        "rank": rank,
        "ref_a": ref_a,
        "ref_b": ref_b,
        "element_map": mapping,
        "motivation": "Both split data for storage.",
        "confidence": 0.6,
    }


ANSWER = {
    "claim1_elements": ELEMENTS,
    "combinations": [
        # Rank 1 is the examiner's pair with three real quotes.
        combo(
            1,
            "US6381331",
            "US6009173",
            ("US6381331", snippet("6381331")),
            ("US6009173", snippet("6009173")),
            ("US6381331", snippet("6381331", 6)),
        ),
        # Rank 2 has one invented quote.
        combo(
            2,
            "US6009173",
            "US6925182",
            ("US6009173", snippet("6009173")),
            ("US6925182", "a sentence found in no patent at all"),
            ("US6925182", snippet("6925182")),
        ),
        # Rank 3: the model left the element map empty.
        {**combo(3, "US6925182", "US7536012"), "element_map": []},
    ],
}


def record(answer: dict = ANSWER) -> dict:
    """An eval-format record for 13915518, verified against the fixture corpus."""
    filed = {pn: p.filing_date for pn, p in PATENTS.items()}
    sent = sources(pack_subset(PATENTS.values()))
    return {
        "app_id": "13915518",
        "publication": "US20130275768A1",
        "title": "Systems and methods for secure data sharing",
        "filing_date": "20130611",
        "claim_number": "2",
        "claim": "2. A method for securing a data set, the method comprising: ...",
        "truth": ["6009173", "6381331"],
        "mail_dt": "2014-01-02",
        "claim1_elements": answer["claim1_elements"],
        "combinations": verify(answer["combinations"], sent, filed, "20130611"),
        "usage": {"input_tokens": 1000, "cached_tokens": 600, "output_tokens": 200},
        "cost_usd": 0.000146,
        "seconds": 12.5,
        "run": "runs/savant/A-13915518-x",
    }


def meta(**extra) -> dict:
    refs = {pn: {"title": p.title, "filing_date": p.filing_date} for pn, p in PATENTS.items()}
    base = {
        "n_patents": 6,
        "sha256": "ab" * 32,
        "model": "subq-savant-1.4",
        "input_tokens": 1000,
        "seconds": 12.5,
        "cost_usd": 0.000146,
        "refs": refs,
    }
    return {**base, **extra}


def marks(page: str) -> tuple[int, int]:
    return page.count("class='mark checked'"), page.count("class='mark unchecked'")


def second_pass(rec: dict) -> dict:
    """The record with stage 2 results as obf.requote writes them.

    Rank 1 does not block (an element in neither patent), rank 2 blocks, rank 3's call
    failed, and rank 4 was never checked.
    """
    rec = json.loads(json.dumps(rec))
    one, two, three = rec["combinations"]

    def quoted(combo: dict, verdict: bool, *entries: tuple[str, str, bool]) -> None:
        combo["element_map_v2"] = [
            {"element": e, "ref": r, "quote": q, "verified": ok}
            for e, (r, q, ok) in zip(ELEMENTS, entries)
        ]
        combo.update(verified_v2=verdict, not_disclosed=0, usage_v2={"input_tokens": 300})
        combo.update(cost_usd_v2=0.01, seconds_v2=20.0, run_v2="runs/savant/Q-A-x")

    quoted(one, False, ("6381331", "q1", True), ("none", "", False), ("6009173", "q3", True))
    bold = ("6009173", "<b>bold</b>", True)
    quoted(two, True, bold, ("6925182", "q", True), ("6925182", "q", True))
    three.update(element_map_v2=three["element_map"], verified_v2=False, not_disclosed=None)
    three["error_v2"] = "HTTP 500 <oops>"
    unchecked = {"rank": 4, "ref_a": "7536012", "ref_b": "7747023", "element_map": []}
    rec["combinations"].append(
        {**unchecked, "verified": False, "date_violation": False, "in_context": True}
    )
    return rec


class Report(unittest.TestCase):
    def test_every_element_and_marks(self) -> None:
        rec = record()
        page = render(rec, meta())
        for element in ELEMENTS:
            self.assertGreaterEqual(page.count(element), 4)  # the list, then a row per pair
        checked = [[e["verified"] for e in c["element_map"]] for c in rec["combinations"]]
        self.assertEqual(checked, [[True, True, True], [True, False, True], []])
        self.assertEqual(marks(page), (5, 4))  # pair 3 has three rows with no quote
        self.assertIn("3 of 3 quotes checked", page)
        self.assertIn("2 of 3 quotes checked", page)
        self.assertIn("0 of 3 quotes checked", page)
        self.assertIn("The model gave no quote for this element", page)
        self.assertIn("1,000, as billed by the API", page)
        self.assertIn("ab" * 32, page)
        self.assertIn("It is not legal advice, and it misses references.", page)
        self.assertNotIn("<script", page)
        self.assertNotIn("retrieved by embedding", page)

    def test_pairs_in_rank_order(self) -> None:
        rec = record()
        rec["combinations"] = rec["combinations"][::-1]
        page = render(rec, meta())
        heads = re.findall(r"<h3>Pair (\d): US(\d+) \+ US(\d+)</h3>", page)
        self.assertEqual(
            heads,
            [("1", "6381331", "6009173"), ("2", "6009173", "6925182"), ("3", "6925182", "7536012")],
        )

    def test_truth_section(self) -> None:
        page = render(record(), meta())
        self.assertIn("the examiner's pair", page)
        self.assertEqual(page.count("proposed in pairs 1, 2"), 1)  # 6009173
        self.assertEqual(page.count("proposed in pair 1<"), 1)  # 6381331
        rec = record()
        del rec["truth"]
        self.assertNotIn("the examiner's pair", render(rec, meta()))
        rec = {**record(), "retrieved": ["6009173", "9471796"]}
        page = render(rec, meta(n_patents=2, retrieved_from=6))
        self.assertIn("2 patents in one request, retrieved by embedding similarity from 6", page)
        self.assertIn("; in the patents sent", page)
        self.assertIn("; not in the patents sent", page)

    def test_escaping(self) -> None:
        hostile = '<script>alert(1)</script> & "quoted" <img src=x onerror=alert(2)>'
        rec = record()
        rec["title"] = hostile
        rec["claim"] = hostile
        rec["claim1_elements"] = [hostile] + ELEMENTS[1:]
        rec["combinations"][0]["motivation"] = "</table>" + hostile
        rec["combinations"][0]["element_map"][1]["quote"] = hostile
        rec["combinations"][1]["ref_b"] = '"><script>alert(3)</script>'
        refs = meta()["refs"]
        refs["6381331"] = {"title": hostile, "filing_date": "19990101"}
        page = render(rec, meta(refs=refs, model=hostile))
        self.assertNotIn("<script>", page)
        self.assertNotIn("<img", page)
        self.assertNotIn('"><', page)
        self.assertEqual(page.count("</table>"), 3)
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt; &amp; &quot;quoted&quot;", page)
        self.assertIn("&quot;&gt;&lt;script&gt;alert(3)", page)

    def test_late_and_missing_refs(self) -> None:
        rec = record()
        rec["combinations"][1]["ref_b"] = "9471796"  # filed 2016, after the claims
        rec["combinations"][1]["date_violation"] = True
        refs = meta()["refs"]
        del refs["6925182"]
        page = render(rec, meta(refs=refs))
        self.assertIn("filed after the claims, so not prior art", page)
        self.assertIn("a reference was filed after the claims", page)
        self.assertIn("US6925182</a>: <span class=warn>not in the patents searched", page)

    def test_match(self) -> None:
        claim = ["E1: a connector", "E2: a memory module", "a controller"]
        labelled = [{"element": "E2"}, {"element": "e1"}, {"element": "controller"}]
        rows = match(claim, labelled)
        self.assertEqual([m["element"] for _, m in rows], ["e1", "E2", "controller"])
        short = [{"element": "a memory module;"}, {"element": "something else"}]
        rows = match(claim, short)
        self.assertEqual([e for e, _ in rows], claim + ["something else"])
        found = [m and m["element"] for _, m in rows][:3]
        self.assertEqual(found, [None, "a memory module;", None])

    def test_second_pass_quotes(self) -> None:
        rec = record()
        first = rec["combinations"][0]
        entries = [("6381331", "second pass quote", True), ("none", "", False)]
        entries.append(("6009173", "not there", False))
        first["element_map_v2"] = [
            {"element": e, "ref": r, "quote": q, "verified": v}
            for e, (r, q, v) in zip(ELEMENTS, entries)
        ]
        page = render(rec, meta())
        self.assertEqual(page.count("These quotes come from the second pass"), 1)
        self.assertIn("second pass quote", page)
        self.assertIn("Found in neither patent", page)
        self.assertIn("1 of 3 quotes checked", page)
        self.assertNotIn(snippet("6381331", 6), page)  # stage 1 quotes for pair 1 are replaced

    def test_blocking_view(self) -> None:
        rec = second_pass(record())
        extra = {"pairs": 2, "input_tokens": 600, "seconds": 40.0, "cost_usd": 0.02}
        page = render(rec, meta(blocking=True, second_pass=extra))
        self.assertIn("1 of 3 checked pairs block the claim: pair 2.", page)
        self.assertIn("The request proposed 4 pairs.", page)
        self.assertIn("the other one was not checked and is not shown.", page)
        heads = re.findall(r"<h3>Pair (\d+):", page)
        self.assertEqual(heads, ["1", "2", "3"])  # rank order; rank 4 was not checked
        self.assertEqual(page.count("Blocks the claim."), 1)
        self.assertIn("Does not block:</strong> 1 of 3 elements has no checked quote", page)
        self.assertIn("Does not block: the second pass failed for this pair.", page)
        self.assertIn("every claim element is quoted from one of the two patents", page)
        self.assertIn("2 more requests, one per pair", page)
        self.assertIn("600 tokens in, as billed", page)
        # Model output and errors are escaped.
        self.assertIn("&lt;b&gt;bold&lt;/b&gt;", page)
        self.assertIn("HTTP 500 &lt;oops&gt;", page)
        self.assertNotIn("<b>bold", page)
        self.assertNotIn("<oops>", page)
        # No examiner comparison, though the record has the examiner's pair.
        self.assertNotIn("examiner", page)
        self.assertNotIn("proposed in pair", page)
        # Without the flag, the same record renders the first-pass view as before.
        plain = render(rec, meta())
        self.assertIn("Proposed pairs, strongest first", plain)
        self.assertIn("the examiner's pair", plain)
        self.assertNotIn("Blocks the claim", plain)


class Workdir(unittest.TestCase):
    """Run in a temporary directory holding the fixture data, as the repository ships it."""

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.cwd = os.getcwd()
        os.chdir(self.tmp.name)
        Path("data").mkdir()
        for name in ("corpus.jsonl", "apps.jsonl"):
            with gzip.open(Path("data") / (name + ".gz"), "wb") as out:
                out.write((FIX / name).read_bytes())
        shutil.copy(FIX / "truth.json", "data/truth.json")

    def tearDown(self) -> None:
        os.chdir(self.cwd)
        self.tmp.cleanup()


def save_run(path: Path, *records: dict) -> Path:
    run = {"split": "tune", "condition": "A", "model": "subq-savant-1.4"}
    run.update(corpus_sha256="cd" * 32, corpus_token_estimate=2843299, apps=list(records))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(run), encoding="utf-8")
    return path


class FromRun(Workdir):
    def test_renders_without_network(self) -> None:
        path = save_run(Path("runs/eval/A-tune.json"), record())
        with patch("httpx.stream") as network, redirect_stdout(io.StringIO()):
            out = search.main(["--from-run", str(path), "--app-id", "13915518"])
        self.assertEqual(network.call_count, 0)
        self.assertEqual(out, Path("runs/search/13915518.html"))
        page = out.read_text(encoding="utf-8")
        self.assertEqual(page, render(record(), search.from_run(path, "13915518")[1]))
        self.assertIn("6 patents in one request", page)
        self.assertIn("cd" * 32, page)  # the run's SHA-256, not the local corpus's
        self.assertIn("1,000, as billed by the API", page)  # billed, not corpus_token_estimate
        self.assertNotIn("2,843,299", page)
        self.assertIn("Information sending system", page)  # 6381331's title, from the corpus
        for element in ELEMENTS:
            self.assertIn(element, page)
        self.assertEqual(marks(page), (5, 4))

    def test_arm_b_and_out(self) -> None:
        rec = {**record(), "retrieved": ["6009173", "6925182", "7536012", "7747023"]}
        path = save_run(Path("B-tune.json"), rec)
        with redirect_stdout(io.StringIO()):
            first = search.main(["--from-run", str(path), "--app-id", "13915518"])
            self.assertEqual(first, Path("runs/search/13915518-B.html"))
            out = search.main(
                ["--from-run", str(path), "--app-id", "13915518", "--out", "demo/r.html"]
            )
        page = out.read_text(encoding="utf-8")
        self.assertIn("4 patents in one request, retrieved by embedding similarity from 6", page)
        self.assertIn("not in the patents sent", page)

    def test_stage2_file_with_request(self) -> None:
        # A stage 2 file as obf.requote wrote it for the pairs-only request: no model,
        # SHA-256, title, tokens or time.
        rec = second_pass(record())
        for key in ("publication", "title", "mail_dt", "usage", "cost_usd", "seconds", "run"):
            del rec[key]
        stage2 = Path("PP-pairs.requote.json")
        stage2.write_text(json.dumps({"split": "eval", "condition": "A", "apps": [rec]}))
        asked = {
            "app_id": "13915518",
            "publication": "US20130275768A1",
            "title": "Secure <data> sharing",
            "usage": {"input_tokens": 3836565, "cached_tokens": 3836288, "output_tokens": 13296},
            "cost_usd": 0.045039,
            "seconds": 188.822,
            "corpus_sha256": "ef" * 32,
        }
        failed = {"app_id": "14282150", "error": "Two failed attempts"}
        request = Path("PP-eval.json")
        request.write_text(json.dumps({"condition": "PP", "model": "m-1", "apps": [asked, failed]}))
        with self.assertRaisesRegex(SystemExit, "--request"):
            search.from_run(stage2, "13915518")
        args = ["--from-run", str(stage2), "--request", str(request), "--app-id", "13915518"]
        with patch("httpx.stream") as network, redirect_stdout(io.StringIO()):
            out = search.main(args)
        self.assertEqual(network.call_count, 0)
        self.assertEqual(out, Path("runs/search/13915518-checked.html"))
        page = out.read_text(encoding="utf-8")
        self.assertIn("6 patents in one request", page)  # the whole local corpus
        self.assertIn("3,836,565, as billed by the API", page)
        self.assertIn("ef" * 32, page)
        self.assertIn("<dd>m-1</dd>", page)
        self.assertIn("<dd>189 s</dd>", page)
        self.assertIn("Secure &lt;data&gt; sharing", page)  # the title, from the request
        self.assertIn("1 of 3 checked pairs block the claim: pair 2.", page)
        self.assertIn("2 more requests", page)  # the failed call was not billed
        self.assertNotIn("examiner", page)
        other = save_run(Path("B.json"), {**rec, "app_id": "99"}, {**rec, "app_id": "14282150"})
        with self.assertRaisesRegex(SystemExit, "Application 99 is not in PP-eval.json"):
            search.from_run(other, "99", request)
        with self.assertRaisesRegex(SystemExit, "Two failed attempts"):
            search.from_run(other, "14282150", request)

    def test_refuses_missing_or_failed(self) -> None:
        failed = {"app_id": "14282150", "error": "Two failed attempts"}
        path = save_run(Path("A.json"), record(), failed)
        with self.assertRaisesRegex(SystemExit, "not in"):
            search.from_run(path, "99999999")
        with self.assertRaisesRegex(SystemExit, "Two failed attempts"):
            search.from_run(path, "14282150")
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            search.main(["--from-run", str(path)])


def sse(*events: dict) -> str:
    lines = [": keepalive", ""]
    for event in events:
        lines += [f"event: {event['type']}", "data: " + json.dumps(event), "", ": keepalive", ""]
    return "\n".join(lines + ["data: [DONE]", ""])


class FakeSavant:
    """Mock Responses API that answers every request with ANSWER."""

    def __init__(self) -> None:
        self.bodies: list[dict] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        assert request.url == savant.URL
        assert request.headers["authorization"] == "Bearer test-key"
        self.bodies.append(json.loads(request.content))
        text = json.dumps(ANSWER)
        message = {"type": "message", "content": [{"type": "output_text", "text": text}]}
        usage = {"input_tokens": 1000, "input_tokens_details": {"cached_tokens": 600}}
        usage["output_tokens"] = 200
        response = {"status": "completed", "output": [message], "usage": usage}
        return httpx.Response(200, text=sse({"type": "response.completed", "response": response}))


@contextmanager
def fake_api(handler):
    with (
        httpx.Client(transport=httpx.MockTransport(handler)) as client,
        patch("httpx.stream", side_effect=client.stream) as network,
        patch.dict(os.environ, {"SUBQ_API_KEY": "test-key"}),
    ):
        yield network


CLAIMS = """What is claimed is:

1. (Cancelled)

2. A method for securing a data set, the method comprising:
determining a number of portions of data into which to distribute the data set; and
appending redundancy data to each of the portions of data.

3. The method of claim 2, wherein the portions are stored separately.
"""


class Claims(unittest.TestCase):
    def test_numbered(self) -> None:
        claims = search.parse_claims(CLAIMS.replace("\n", "\r\n"))
        self.assertEqual([c.split(".")[0] for c in claims], ["1", "2", "3"])
        self.assertEqual(claims[0], "1. (Cancelled)")
        self.assertEqual(
            claims[1].splitlines(),
            [
                "2. A method for securing a data set, the method comprising:",
                "determining a number of portions of data into which to distribute the data set;"
                " and",
                "appending redundancy data to each of the portions of data.",
            ],
        )
        tight = search.parse_claims("1. A device.\n2) not a number\n2. The device of claim 1.")
        self.assertEqual(tight, ("1. A device.\n2) not a number", "2. The device of claim 1."))

    def test_unnumbered(self) -> None:
        second = "The device of the first claim, made of 1.5 mm steel."
        text = f"A device comprising\na lever.\n\n\n{second}"
        self.assertEqual(
            search.parse_claims(text), ("1. A device comprising\na lever.", f"2. {second}")
        )
        self.assertEqual(search.parse_claims("  \n\n "), ())

    def test_cancelled_first_claim(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "claims.txt"
            path.write_text(CLAIMS, encoding="utf-8")
            app = search.from_claims(path, "2013-06-11", "")
            self.assertIsInstance(app, Application)
            self.assertEqual(app.claim1[0], "2")
            self.assertEqual(app.filing_date, "20130611")
            path.write_text("1. (Canceled)\n\n2. (cancelled)", encoding="utf-8")
            with self.assertRaisesRegex(SystemExit, "cancelled"):
                search.from_claims(path, "2013-06-11", "")
            path.write_text("\n", encoding="utf-8")
            with self.assertRaisesRegex(SystemExit, "No claims"):
                search.from_claims(path, "2013-06-11", "")


class Live(Workdir):
    def test_claims_sends_one_request(self) -> None:
        Path("claims.txt").write_text(CLAIMS, encoding="utf-8")
        api = FakeSavant()
        args = ["--claims", "claims.txt", "--filed", "2013-06-11", "--title", "Data <splitting>"]
        with fake_api(api) as network, redirect_stdout(io.StringIO()):
            out = search.main(args + ["--out", "report.html"])
            self.assertEqual(network.call_count, 1)
            self.assertEqual(len(api.bodies), 1)
            search.main(args)  # an identical request replays the archive
            self.assertEqual(network.call_count, 1)
        body = api.bodies[0]["input"]
        sent = body.partition("\n\n=== APPLICATION ===\n")
        self.assertEqual(len(blocks(sent[0])), 6)  # the whole fixture corpus
        self.assertTrue(sent[2].startswith("Claims under search | filed 2013-06-11\n"))
        self.assertIn("TITLE: Data <splitting>\n", sent[2])
        self.assertIn("CLAIMS:\n1. (Cancelled)\n2. A method for securing", sent[2])
        self.assertIn("claim 2 of the application", sent[2])
        page = out.read_text(encoding="utf-8")
        self.assertIn("Prior-art search: Data &lt;splitting&gt;", page)
        self.assertIn("claim 2 · filed 2013-06-11", page)
        self.assertIn("6 patents in one request", page)
        self.assertIn("1,000, as billed by the API", page)
        self.assertNotIn("the examiner's pair", page)
        self.assertEqual(marks(page), (5, 4))

    def test_app_id(self) -> None:
        api = FakeSavant()
        with fake_api(api) as network, redirect_stdout(io.StringIO()):
            out = search.main(["--app-id", "13915518"])
            self.assertEqual(network.call_count, 1)
        self.assertEqual(out, Path("runs/search/13915518.html"))
        page = out.read_text(encoding="utf-8")
        self.assertIn("US20130275768A1 · claim 2 · filed 2013-06-11", page)
        self.assertIn("proposed in pair 1<", page)
        saved = Path("runs/search/13915518.json")
        with patch("httpx.stream") as network, redirect_stdout(io.StringIO()):
            args = ["--from-run", str(saved), "--app-id", "13915518", "--out", "b.html"]
            again = search.main(args)
        self.assertEqual(network.call_count, 0)
        self.assertEqual(again.read_text(encoding="utf-8"), page)

    def test_bad_arguments(self) -> None:
        bad = (
            ["--claims", "c.txt"],
            ["--claims", "c.txt", "--filed", "11/06/2013"],
            ["--claims", "c.txt", "--filed", "2013-06-11", "--app-id", "13915518"],
            ["--app-id", "13915518", "--filed", "2013-06-11"],
            ["--from-run", "A.json"],
            ["--request", "A.json", "--app-id", "13915518"],
            [],
        )
        for args in bad:
            with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                search.main(args)
        with patch.dict(os.environ, {"SUBQ_API_KEY": ""}), self.assertRaisesRegex(
            SystemExit, "SUBQ_API_KEY"
        ):
            search.main(["--app-id", "13915518"])
        with fake_api(FakeSavant()), self.assertRaisesRegex(SystemExit, "No shipped"):
            search.main(["--app-id", "99999999"])

    def test_missing_files(self) -> None:
        run = str(save_run(Path("A.json"), record()))
        missing = (
            ["--from-run", "missing.json", "--app-id", "13915518"],
            ["--claims", "missing.txt", "--filed", "2013-06-11"],
            ["--from-run", run, "--request", "missing.json", "--app-id", "13915518"],
        )
        for args in missing:
            err = io.StringIO()
            with fake_api(FakeSavant()) as network, redirect_stderr(err):
                with self.assertRaises(SystemExit):
                    search.main(args)
            self.assertIn("no such file: missing.", err.getvalue())
            self.assertEqual(network.call_count, 0)


if __name__ == "__main__":
    unittest.main()
