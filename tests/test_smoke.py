"""Offline tests on six real patents, two real applications and their examiner pairs.

Savant is replaced by a mock HTTP transport and the embedder by a word-hashing stub, so
nothing here touches the network or downloads a model. Token counts are simulated.
"""

import gzip
import io
import json
import math
import os
import re
import shutil
import tempfile
import unittest
import zlib
from contextlib import contextmanager, redirect_stdout
from pathlib import Path
from unittest.mock import patch

import httpx
import numpy as np

from obf import retrieve as retriever
from obf import savant
from obf.eval import evaluate, main
from obf.ingest import data_file, load_applications, load_corpus, load_truth
from obf.pack import blocks, flat, pack, pack_subset
from obf.verify import ref_id, sources, verify

FIX = Path(__file__).resolve().parent / "fixtures"
PATENTS = {p.pn: p for p in load_corpus(FIX / "corpus.jsonl")}
APPS = {a.app_id: a for a in load_applications(FIX / "apps.jsonl")}
USAGE = {
    "input_tokens": 1000,
    "input_tokens_details": {"cached_tokens": 600},
    "output_tokens": 200,
    "output_tokens_details": {"reasoning_tokens": 150},
}


def snippet(pn: str, near: str = "", n: int = 10) -> str:
    """n words of a fixture patent's claims, starting at the first word containing `near`."""
    words = " ".join(flat(c) for c in PATENTS[pn].claims).split()[1:]
    start = next(i for i, w in enumerate(words) if near in w)
    return " ".join(words[start : start + n])


def combo(rank: int, ref_a: str, ref_b: str, *quotes: tuple[str, str]) -> dict:
    elements = [
        {"element": f"element {i}", "ref": r, "quote": q} for i, (r, q) in enumerate(quotes)
    ]
    return {
        "rank": rank,
        "ref_a": ref_a,
        "ref_b": ref_b,
        "element_map": elements,
        "motivation": "Both address key distribution.",
        "confidence": 0.5,
    }


ANSWERS = {
    # Truth 7536012 + 7747023, filed 2014-05-20. Rank 1 hits; rank 2 has an invented quote;
    # rank 3 cites 9471796, filed 2016, so it is dropped as a date violation.
    "14282150": [
        combo(
            1,
            "US7536012",
            "7,747,023 B2",
            ("US7536012", snippet("7536012")),
            ("US7747023", snippet("7747023")),
        ),
        combo(
            2,
            "US7536012",
            "US6925182",
            ("US7536012", snippet("7536012")),
            ("US6925182", "a sentence found in no patent at all"),
        ),
        combo(
            3,
            "US7747023",
            "US9471796",
            ("US7747023", snippet("7747023")),
            ("US9471796", snippet("9471796")),
        ),
    ],
    # Truth 6009173 + 6381331, filed 2013-06-11. Rank 1 misses, rank 2 hits. The 6925182 quote
    # spans a decoded &#39; entity and the curly quote marks are stripped before checking.
    "13915518": [
        combo(
            1,
            "US6009173",
            "US6925182",
            ("US6009173", snippet("6009173")),
            ("US6925182", snippet("6925182", "user's")),
        ),
        combo(
            2,
            "US6381331",
            "US6009173",
            ("US6381331", snippet("6381331")),
            ("US6009173", "“" + snippet("6009173", n=5) + "”"),
        ),
    ],
}


def sse(*events: dict) -> str:
    lines = [": keepalive", ""]
    for event in events:
        lines += [f"event: {event['type']}", "data: " + json.dumps(event), "", ": keepalive", ""]
    return "\n".join(lines + ["data: [DONE]", ""])


class FakeSubQ:
    """Mock Responses API. The first request for 14282150 fails mid-stream once."""

    def __init__(self) -> None:
        self.bodies: list[dict] = []
        self.fail = {"14282150"}

    def __call__(self, request: httpx.Request) -> httpx.Response:
        assert request.url == savant.URL
        assert request.headers["authorization"] == "Bearer test-key"
        body = json.loads(request.content)
        self.bodies.append(body)
        tail = body["input"].rpartition("=== APPLICATION ===")[2]
        app_id = next(a for a, app in APPS.items() if app.publication in tail)
        if app_id in self.fail:
            self.fail.discard(app_id)
            failed = {"type": "response.failed", "response": {"status": "failed", "error": {}}}
            return httpx.Response(200, text=sse(failed))
        answer = {"claim1_elements": ["first", "second"], "combinations": ANSWERS[app_id]}
        text = json.dumps(answer)
        message = {"type": "message", "content": [{"type": "output_text", "text": text}]}
        response = {
            "status": "completed",
            "output": [{"type": "reasoning"}, message],
            "usage": USAGE,
        }
        return httpx.Response(
            200,
            text=sse(
                {"type": "response.created", "response": {"status": "in_progress"}},
                {"type": "response.output_text.delta", "delta": text[:20]},
                {"type": "response.completed", "response": response},
            ),
        )


class HashEmbedder:
    """Deterministic bag-of-words vectors, standing in for fastembed."""

    def embed(self, texts: list[str]):
        for text in texts:
            vector = np.zeros(64)
            vector[0] = 1
            for word in re.findall(r"[a-z]+", text.lower()):
                vector[zlib.crc32(word.encode()) % 64] += 1
            yield vector


@contextmanager
def fake_api(handler):
    with (
        httpx.Client(transport=httpx.MockTransport(handler)) as client,
        patch("httpx.stream", side_effect=client.stream) as network,
        patch.dict(os.environ, {"SUBQ_API_KEY": "test-key"}),
    ):
        yield network


class Smoke(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.cwd = os.getcwd()
        os.chdir(self.tmp.name)
        Path("data").mkdir()
        for name in ("corpus.jsonl", "apps.jsonl"):  # the repository ships these gzipped
            with gzip.open(Path("data") / (name + ".gz"), "wb") as out:
                out.write((FIX / name).read_bytes())
        shutil.copy(FIX / "truth.json", "data/truth.json")

    def tearDown(self) -> None:
        os.chdir(self.cwd)
        self.tmp.cleanup()

    def test_loaders(self) -> None:
        self.assertEqual(data_file("corpus.jsonl"), Path("data/corpus.jsonl.gz"))
        patents = load_corpus()
        self.assertEqual({p.pn for p in patents}, set(PATENTS))
        self.assertEqual(patents, list(PATENTS.values()))
        p = PATENTS["7536012"]
        self.assertIsInstance(p.claims, tuple)
        self.assertEqual((p.kind, p.filing_date, p.examiner_cited), ("B1", "20040728", True))
        self.assertEqual(len(load_applications()), 2)
        truth = load_truth()
        self.assertEqual([t.refs for t in truth], [("6009173", "6381331"), ("7536012", "7747023")])
        self.assertEqual({t.split for t in truth}, {"tune"})
        shutil.copy(FIX / "corpus.jsonl", "data/corpus.jsonl")
        self.assertEqual(data_file("corpus.jsonl"), Path("data/corpus.jsonl"))

    def test_pack(self) -> None:
        patents = list(PATENTS.values())
        text, manifest = pack(patents)
        again, same = pack(patents[::-1])
        self.assertEqual(again, text)
        self.assertEqual(same, manifest)
        self.assertEqual(Path("runs/pack/corpus.txt").read_bytes(), text.encode())
        self.assertEqual(manifest["patent_order"], sorted(PATENTS, key=int))
        self.assertEqual(manifest["token_estimate"], math.ceil(len(text.encode()) / 5.24))
        self.assertEqual(manifest["n_patents"], 6)
        self.assertEqual(
            text.partition("\n")[0],
            "=== US6009173 A | filed 1997-01-31 | granted 1999-12-28"
            " | CPC H04L2209/80, H04L63/0428, H04L63/045 ===",
        )
        parts = blocks(text)
        self.assertEqual(list(parts), manifest["patent_order"])
        self.assertIn("\nTITLE: ", parts["6009173"])
        self.assertIn("\nCLAIMS:\n1. ", parts["6009173"])
        self.assertIn(
            "\n[claims truncated]\nDESCRIPTION (opening text):\n", parts["7536012"]
        )
        self.assertNotIn("&#39;", text)
        self.assertIn("user's", parts["6925182"])
        subset = pack_subset([PATENTS["9471796"], PATENTS["6381331"]])
        self.assertEqual(list(blocks(subset)), ["6381331", "9471796"])
        for pn, part in blocks(subset).items():
            self.assertEqual(part.rstrip("\n"), parts[pn].rstrip("\n"))

    def test_claim_split(self) -> None:
        self.assertEqual(APPS["13915518"].claim1[0], "2")  # published claim 1 was cancelled
        self.assertEqual(APPS["14282150"].claim1[0], "20")  # publication starts at claim 20
        self.assertEqual(
            retriever.elements(APPS["13915518"].claim1[1]),
            [
                "A method for securing a data set, the method comprising",
                "determining a number of portions of data into which to distribute the data set",
                "sequentially distributing substantially equal shares of data from the data set"
                " into each of the data portions, respectively",
                "appending redundancy data to each of the portions of data",
                "storing each of the data portions separately",
                "restoring the data set from a subset of the data portions",
            ],
        )

    def test_retrieve(self) -> None:
        patents = [PATENTS[pn] for pn in sorted(PATENTS, key=int)]
        counter = HashEmbedder()
        with patch.object(counter, "embed", wraps=counter.embed) as calls:
            first = retriever.corpus_vectors(patents, "abc", counter)
            self.assertEqual(calls.call_count, 1)
            np.testing.assert_array_equal(retriever.corpus_vectors(patents, "abc", counter), first)
            self.assertEqual(calls.call_count, 1)  # cache hit
            retriever.corpus_vectors(patents, "changed", counter)
            self.assertEqual(calls.call_count, 2)  # new corpus hash, new vectors
        self.assertTrue(Path("runs/retrieve/corpus_emb.npy").is_file())

        # Element queries favour patent 0, the whole-claim query patent 5 then patent 1.
        # Each query's top 1 forms the union {0, 5}; patent 1 scores above 0 but only pads.
        element, whole = (0.6, 0, 0, 0.55, 0, 0.58), (0, 0.7, 0, 0, 0, 0.714)

        class Preset:
            def embed(self, texts):
                return [
                    np.array(whole if i == len(texts) - 1 else element) for i in range(len(texts))
                ]

        app = APPS["13915518"]
        with patch.object(retriever, "PER_QUERY", 1), patch.object(retriever, "TOP", 2):
            pns, queries = retriever.retrieve(app, patents, np.eye(6), Preset())
        self.assertEqual(pns, [patents[5].pn, patents[0].pn])
        self.assertEqual(len(queries), 7)
        self.assertTrue(
            queries[-1].startswith("A method for securing a data set, the method comprising: ")
        )
        with patch.object(retriever, "PER_QUERY", 1), patch.object(retriever, "TOP", 3):
            pns, _ = retriever.retrieve(app, patents, np.eye(6), Preset())
        self.assertEqual(pns, [patents[5].pn, patents[0].pn, patents[1].pn])

    def test_verify(self) -> None:
        self.assertEqual(
            {ref_id(x) for x in ("US7536012", "US 7,536,012 B1", "7536012", "US07536012A")},
            {"7536012"},
        )
        text = pack_subset(PATENTS.values())
        filed = {pn: p.filing_date for pn, p in PATENTS.items()}
        checked = verify(ANSWERS["14282150"][::-1], sources(text), filed, "20140520")
        self.assertEqual([c["rank"] for c in checked], [1, 2, 3])
        self.assertEqual([c["verified"] for c in checked], [True, False, True])
        self.assertEqual([c["date_violation"] for c in checked], [False, False, True])
        self.assertEqual(checked[0]["ref_b"], "7747023")
        self.assertEqual([e["verified"] for e in checked[1]["element_map"]], [True, False])
        # A quote from a patent that was not sent does not verify.
        subset = sources(pack_subset([PATENTS["7536012"], PATENTS["6925182"]]))
        self.assertFalse(verify(ANSWERS["14282150"][:1], subset, filed, "20140520")[0]["verified"])

    def test_savant_request(self) -> None:
        app = APPS["13915518"]
        text, manifest = pack(list(PATENTS.values()))
        api = FakeSubQ()

        def flaky(request: httpx.Request) -> httpx.Response:
            if not api.bodies:
                api.bodies.append({})
                raise httpx.ReadTimeout("stream stalled", request=request)
            return api(request)

        with fake_api(flaky) as network, redirect_stdout(io.StringIO()):
            with patch.object(savant, "MAX_TOKENS", 100), self.assertRaises(SystemExit):
                savant.audit(app, text, cache_key="k", condition="A")
            with patch.object(savant, "MAX_BYTES", 1000), self.assertRaises(SystemExit):
                savant.audit(app, text, cache_key="k", condition="A")
            self.assertEqual(network.call_count, 0)
            with self.assertLogs("obf", "WARNING") as logs:
                result = savant.audit(app, text, cache_key="k", condition="A", effort="max")
            self.assertIn("ReadTimeout", logs.output[0])
            self.assertEqual(network.call_count, 2)  # dropped stream, then one retry
            self.assertEqual(
                savant.audit(app, text, cache_key="k", condition="A", effort="max"), result
            )
            self.assertEqual(network.call_count, 2)  # replayed from the archive
        body = api.bodies[-1]
        self.assertEqual(body["model"], "subq-savant-1.4")
        self.assertEqual(
            (body["temperature"], body["reasoning"], body["stream"]), (1, {"effort": "max"}, True)
        )
        self.assertEqual(body["prompt_cache_key"], "k")
        self.assertEqual(body["text"]["format"]["type"], "json_schema")
        self.assertTrue(body["text"]["format"]["strict"])
        self.assertEqual(
            body["text"]["format"]["schema"]["properties"]["combinations"]["maxItems"], 3
        )
        self.assertNotIn("max_output_tokens", body)
        self.assertTrue(
            body["input"].startswith(
                text + "\n\n=== APPLICATION ===\nUS20130275768A1 | filed 2013-06-11\n"
            )
        )
        self.assertIn("claim 2 of the application", body["input"])
        self.assertEqual(result["answer"]["combinations"], ANSWERS["13915518"])
        self.assertEqual(
            result["usage"],
            {
                "input_tokens": 1000,
                "cached_tokens": 600,
                "output_tokens": 200,
                "reasoning_tokens": 150,
            },
        )
        usage = json.loads((Path(result["run"]) / "usage.json").read_text())
        self.assertAlmostEqual(usage["cost_usd"], (400 * 0.10 + 600 * 0.01 + 200 * 0.50) / 1e6)
        self.assertTrue(result["run"].endswith("-retry"))

        def unauthorised(request: httpx.Request) -> httpx.Response:
            return httpx.Response(401, json={"error": "bad key"})

        with fake_api(unauthorised), self.assertRaises(SystemExit):
            savant.audit(app, text, cache_key="other", condition="A")

    def test_eval(self) -> None:
        api = FakeSubQ()
        with (
            fake_api(api) as network,
            patch.object(retriever, "load_embedder", return_value=HashEmbedder()),
            patch.object(retriever, "TOP", 4),
            redirect_stdout(io.StringIO()) as out,
        ):
            main(["--split", "tune", "--condition", "A", "--dry-run"])
            main(["--split", "tune", "--condition", "B", "--dry-run"])
            self.assertEqual(network.call_count, 0)
            self.assertFalse(Path("runs/eval").exists())
            self.assertIn("2 calls, ~", out.getvalue())
            with self.assertLogs("obf", "WARNING") as logs:
                a = evaluate("tune", "A")
            self.assertIn("without response.completed", logs.output[0])
            self.assertEqual(network.call_count, 3)  # one failed stream, retried once
            b = evaluate("tune", "B")
            self.assertEqual(network.call_count, 5)
            saved = Path("runs/eval/A-tune.json").read_bytes()
            evaluate("tune", "A")
            evaluate("tune", "B", limit=1)
            self.assertEqual(network.call_count, 5)  # reruns replay archived responses
            self.assertEqual(Path("runs/eval/A-tune.json").read_bytes(), saved)

        self.assertEqual(json.loads(saved)["metrics"], a["metrics"])
        self.assertEqual(
            {
                k: a["metrics"][k]
                for k in (
                    "applications",
                    "errors",
                    "pair_hit@1",
                    "pair_hit@3",
                    "single_hit@3",
                    "verified_rate",
                    "date_violations",
                )
            },
            {
                "applications": 2,
                "errors": 0,
                "pair_hit@1": 0.5,
                "pair_hit@3": 1.0,
                "single_hit@3": 1.0,
                "verified_rate": 0.75,
                "date_violations": 1,
            },
        )
        self.assertEqual(
            (
                a["metrics"]["input_tokens"],
                a["metrics"]["cached_tokens"],
                a["metrics"]["output_tokens"],
            ),
            (2000, 1200, 400),
        )
        first = {r["app_id"]: r for r in a["apps"]}["14282150"]
        self.assertEqual((first["claim_number"], first["pair_hit@1"]), ("20", 1))
        self.assertEqual([c["verified"] for c in first["combinations"]], [True, False, True])
        self.assertTrue(first["combinations"][2]["date_violation"])

        sha = json.loads(Path("runs/pack/manifest.json").read_text())["sha256"]
        self.assertEqual(
            {body["prompt_cache_key"] for body in api.bodies[:3]}, {f"artpair-{sha[:16]}"}
        )
        self.assertIn("retrievable", b["metrics"])
        for record, body in zip(b["apps"], api.bodies[3:], strict=True):
            retrieved = set(record["retrieved"])
            self.assertEqual(len(retrieved), 4)
            sent = body["input"].partition("\n\n=== APPLICATION ===")[0]
            self.assertEqual(set(blocks(sent)), retrieved)
            self.assertEqual(record["retrievable"], int(set(record["truth"]) <= retrieved))
            for c in record["combinations"]:
                if not {c["ref_a"], c["ref_b"]} <= retrieved:
                    self.assertFalse(c["verified"])

        summary = Path("runs/eval/summary.md").read_text()
        self.assertIn("| Metric | A: whole corpus | B: top-40 retrieval |", summary)
        self.assertIn("| pair_hit@1 | 1/2 (50%) |", summary)
        self.assertIn("| verified_rate (combinations) | 3/4 (75%) |", summary)


if __name__ == "__main__":
    unittest.main()
