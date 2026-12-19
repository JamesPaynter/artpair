"""Pick-only request and the short request on the picked patents. Offline, mock transport."""

import io
import json
import unittest
from contextlib import redirect_stdout
from pathlib import Path

import httpx

from obf import pick
import test_smoke as smoke
from test_smoke import USAGE, FakeSubQ, fake_api, sse

PICKED = {
    "ranked": ["US7536012", "US0000001", "US9471796", "US 7,747,023 B2", "US7536012"],
    "pairs": [{"ref_a": "US7536012", "ref_b": "US7747023"}, {"ref_a": "US7536012", "ref_b": "US9471796"}],
}


class Pick(smoke.Smoke):
    def handler(self, api: FakeSubQ):
        def reply(request: httpx.Request) -> httpx.Response:
            body = json.loads(request.content)
            if body["text"]["format"]["name"] != "artpair_pick":
                return api(request)
            self.pick_bodies.append(body)
            text = json.dumps(PICKED)
            message = {"type": "message", "content": [{"type": "output_text", "text": text}]}
            done = {"status": "completed", "output": [message], "usage": USAGE}
            return httpx.Response(200, text=sse({"type": "response.completed", "response": done}))

        return reply

    def test_pairs_only(self) -> None:
        answer = {
            "pairs": [
                {"primary": "US6925182", "secondary": "US7536012"},
                {"primary": "US7747023", "secondary": "US7536012"},
                {"primary": "US7536012", "secondary": "US7747023"},
                {"primary": "US7536012", "secondary": "US0000001"},
                {"primary": "US7536012", "secondary": "US9471796"},
            ]
        }
        bodies = []

        def reply(request: httpx.Request) -> httpx.Response:
            bodies.append(json.loads(request.content))
            message = {"type": "message", "content": [{"type": "output_text", "text": json.dumps(answer)}]}
            done = {"status": "completed", "output": [message], "usage": USAGE}
            return httpx.Response(200, text=sse({"type": "response.completed", "response": done}))

        with fake_api(reply) as network, redirect_stdout(io.StringIO()) as out:
            pick.run("tune", pairs=True, limit=2)
            self.assertEqual(network.call_count, 2)
        self.assertIn("PP 14282150", out.getvalue())
        self.assertEqual(bodies[0]["text"]["format"]["name"], "artpair_pairs")
        self.assertIn("every such pair you can find, up to 30", bodies[0]["input"])
        hit = json.loads(Path("runs/pick/PP-14282150.json").read_text())
        # The repeat of pair 2 is dropped, 0000001 is not in the corpus, 9471796 was filed in 2016.
        self.assertEqual(hit["pairs"], [["6925182", "7536012"], ["7747023", "7536012"]])
        self.assertEqual((hit["exact_pair_rank"], hit["out_of_corpus"], hit["late_filed"]), (2, 1, 1))
        self.assertEqual(hit["truth_first_pair"], {"7536012": 1, "7747023": 2})
        self.assertEqual((hit["pair@1"], hit["pair@3"], hit["any@1"], hit["both@1"], hit["both@3"]), (0, 1, 1, 0, 1))
        self.assertFalse(list(Path("runs/pick").glob("P-*.json")))  # the short-request watcher ignores these
        table = Path("runs/eval/pick.md").read_text()
        self.assertIn("| the examiner's exact pair | 0/2 | 1/2 | 1/2 | 1/2 |", table)

    def test_pick_then_second(self) -> None:
        self.pick_bodies: list[dict] = []
        api = FakeSubQ()
        with fake_api(self.handler(api)) as network, redirect_stdout(io.StringIO()) as out:
            pick.run("tune", dry_run=True)
            self.assertEqual(network.call_count, 0)
            with self.assertLogs("obf", "WARNING"):
                pick.run("tune")
                self.assertEqual(network.call_count, 2)
                pick.run("tune")
                self.assertEqual(network.call_count, 2)  # replayed from the archive
                pick.second()
        self.assertIn("P 14282150", out.getvalue())
        body = self.pick_bodies[0]
        self.assertIn("Return patent numbers only", body["input"])
        self.assertEqual(body["text"]["format"]["schema"]["properties"]["ranked"]["maxItems"], 40)
        hit = json.loads(Path("runs/pick/P-14282150.json").read_text())
        # 0000001 is not in the corpus, 9471796 was filed in 2016, the repeat is dropped.
        self.assertEqual(hit["ranked"], ["7536012", "7747023"])
        self.assertEqual(hit["truth_ranks"], {"7536012": 1, "7747023": 2})
        self.assertEqual((hit["out_of_corpus"], hit["late_filed"]), (1, 1))
        self.assertEqual((hit["any@2"], hit["both@2"], hit["both@40"]), (1, 1, 1))
        self.assertEqual(hit["pairs"], [["7536012", "7747023"]])
        self.assertEqual((hit["single_hit@3"], hit["pair_hit@3"]), (1, 1))
        miss = json.loads(Path("runs/pick/P-13915518.json").read_text())
        self.assertEqual(miss["truth_ranks"], {"6009173": None, "6381331": None})
        self.assertEqual((miss["any@40"], miss["pair_hit@3"]), (0, 0))

        second = json.loads(Path("runs/pick/S-14282150.json").read_text())
        self.assertEqual(second["retrieved"], ["7536012", "7747023"])
        self.assertEqual((second["retrievable"], second["pair_hit@1"]), (1, 1))
        self.assertTrue(second["combinations"][0]["verified"])
        other = json.loads(Path("runs/pick/S-13915518.json").read_text())
        self.assertEqual(other["single_hit@3"], 0)  # its answer cites patents that were not sent
        table = Path("runs/eval/pick.md").read_text()
        self.assertIn("| both in the top 2 | 1/2 | - |", table)
        self.assertIn("| Exact examiner pair in the 3 pairs | 1/2 |", table)
        self.assertEqual(json.loads(Path("runs/eval/S-eval.json").read_text())["condition"], "S")


for name in [n for n in dir(smoke.Smoke) if n.startswith("test_")]:
    setattr(Pick, name, None)  # run only this file's test here, not the inherited ones

if __name__ == "__main__":
    unittest.main()
