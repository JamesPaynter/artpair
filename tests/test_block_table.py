"""Offline tests for scripts/block_table.py on stage 2 records as obf.requote writes them."""

import importlib.util
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("block_table", ROOT / "scripts" / "block_table.py")
block_table = importlib.util.module_from_spec(spec)
spec.loader.exec_module(block_table)


def element(ref: str, verified: bool) -> dict:
    return {"element": "e", "ref": ref, "quote": "" if ref == "none" else "q", "verified": verified}


def combo(rank: int, *elements: dict, error: bool = False, stage1: bool = False) -> dict:
    """A combination after stage 2. A failed call keeps the stage 1 flag as verified_v2."""
    if error:
        return {"rank": rank, "verified": stage1, "verified_v2": stage1, "error_v2": "Two failed"}
    return {
        "rank": rank,
        "verified": stage1,
        "element_map_v2": list(elements),
        "verified_v2": all(e["verified"] for e in elements),
        "not_disclosed": sum(e["ref"] == "none" for e in elements),
        "cost_usd_v2": 0.01,
    }


GOOD = (element("1", True), element("2", True))
ARM = [
    # Rank 2 blocks; rank 1 has an element neither patent discloses.
    {
        "app_id": "100",
        "combinations": [
            combo(2, *GOOD),
            combo(1, element("1", True), element("none", False)),
            {"rank": 3, "verified": True},  # never sent to stage 2 (late-filed or out of context)
        ],
    },
    # The stage 2 call failed. Its stage 1 flag was true, yet it cannot block.
    {"app_id": "200", "combinations": [combo(1, error=True, stage1=True)]},
    {"app_id": "300", "error": "stage 1 call failed"},
]
YARDSTICK = [
    {"app_id": "100", "combinations": [combo(1, element("1", True), element("2", False))]},
    {"app_id": "200", "combinations": [combo(1, *GOOD)]},
]


class BlockTable(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def arm(self, name: str, apps: list[dict]) -> str:
        path = self.dir / f"{name}.requote.json"
        path.write_text(json.dumps({"apps": apps}))
        return str(path)

    def run_table(self, *argv: str) -> str:
        out = self.dir / "blocks.md"
        with redirect_stdout(io.StringIO()):
            block_table.main([*argv, "--out", str(out)])
        return out.read_text()

    def test_counts(self) -> None:
        rows = {label: cell(ARM) for label, cell in block_table.ROWS}
        self.assertEqual(rows["Applications"], "3")
        self.assertEqual(rows["Applications with no pair to check"], "1")
        self.assertEqual(rows["Pairs checked by stage 2"], "3")
        self.assertEqual(rows["Stage 2 calls failed (cannot block)"], "1")
        self.assertEqual(rows["**Pairs that block the claim**"], "1/3 (33%)")
        self.assertEqual(rows["**Applications with a blocking pair in their top 3**"], "1/3 (33%)")
        self.assertEqual(rows["Claim elements disclosed (returned calls)"], "3/4 (75%)")
        self.assertEqual(rows["Stage 2 quotes that verify"], "3/3 (100%)")
        self.assertEqual(rows["Stage 2 cost"], "$0.02")
        self.assertEqual(
            [block_table.grid_cell(r) for r in ARM], ["1/2 block", "0/1 block, 1 failed", "no pair"]
        )

    def test_top_three_only(self) -> None:
        record = {"app_id": "1", "combinations": [combo(r, element("1", False)) for r in (1, 2, 3)]}
        record["combinations"].append(combo(4, *GOOD))
        self.assertFalse(block_table.blocked(record))  # the blocking pair is fourth
        record["combinations"][0] = combo(1, *GOOD)
        self.assertTrue(block_table.blocked(record))

    def test_report_with_common(self) -> None:
        args = ["--arm", "B", self.arm("B", ARM), "--arm", "O", self.arm("O", YARDSTICK)]
        mixed = self.run_table(*args)
        self.assertIn("**The arms cover different numbers of applications.**", mixed)
        text = self.run_table(*args, "--common")
        self.assertIn("**n = 2** applications, the same ones for every arm (`--common`).", text)
        self.assertIn("- 300: not in O", text)
        self.assertIn("| **Pairs that block the claim** | 1/3 (33%) | 1/2 (50%) |", text)
        self.assertIn("| 200 | 0/1 block, 1 failed | 1/1 block |", text)
        self.assertIn(
            "- B against O: B only 1 (100); O only 1 (200). p = 1.00, cannot be told apart"
            " at n = 2.",
            text,
        )

    def test_top_reach_and_pool(self) -> None:
        def pair(rank: int, a: str, b: str, ok: bool) -> dict:
            return {
                **combo(rank, *((GOOD) if ok else (element("1", False),))),
                "ref_a": a,
                "ref_b": b,
            }

        retriever = self.dir / "B-eval.json"
        retriever.write_text(json.dumps({"apps": [{"app_id": "1", "retrieved": ["10", "11"]}]}))
        savant = [
            {
                "app_id": "1",
                "combinations": [
                    pair(1, "10", "11", True),  # both in the 40
                    pair(2, "10", "99", True),  # one outside
                    pair(3, "98", "99", False),  # does not block
                    pair(4, "97", "98", True),  # both outside, fourth
                ],
            }
        ]
        other = [
            {"app_id": "1", "combinations": [pair(1, "11", "10", True), pair(2, "96", "95", True)]}
        ]
        args = ["--arm", "PP: pairs", self.arm("PP", savant), "--arm", "A", self.arm("A", other)]
        args += ["--reach", str(retriever), "--pool", "PP", "A"]
        top = self.run_table(*args, "--top", "3")
        self.assertIn("Each application's first 3 checked pairs only (`--top 3`).", top)
        self.assertIn("| PP: pairs | 2 | 1/2 (50%) | 1/2 (50%) | 0/2 (0%) | 1/2 (50%) |", top)
        every = self.run_table(*args)
        self.assertIn("All checked pairs of each application.", every)
        self.assertIn("| PP: pairs | 3 | 1/3 (33%) | 1/3 (33%) | 1/3 (33%) | 2/3 (67%) |", every)
        # 10+11 is found by both arms and counted once: 4 distinct pairs.
        self.assertIn(
            "| PP + A together, distinct pairs | 4 | 1/4 (25%) | 1/4 (25%) | 2/4 (50%) | 3/4 (75%) |",
            every,
        )
        truth = self.dir / "truth.json"
        truth.write_text(json.dumps([{"app_id": "1", "refs": ["99", "5"]}]))
        cited = self.run_table(*args, "--truth", str(truth))
        self.assertIn(
            "| PP: pairs | 3 | 1/3 (33%) | 1/3 (33%) | 1/3 (33%) | 2/3 (67%) | 1/3 (33%) |", cited
        )
        self.assertIn("Contains an examiner patent |", cited)
        with self.assertRaises(SystemExit):
            block_table.main([*args, "--pool", "X", "--out", str(self.dir / "x.md")])

    def test_each_route_beside_the_others(self) -> None:
        args = [
            "--arm",
            "B: retriever",
            self.arm("B", ARM),
            "--arm",
            "O: examiner",
            self.arm("O", YARDSTICK),
        ]
        text = self.run_table(*args, "--top", "3", "--each", "B", "--against", "O")
        self.assertIn("an application in the file with no pair to check stays in", text)
        self.assertIn("A pair whose stage 2 call failed counts as checked and not blocking.", text)
        self.assertIn("- B: all 1 paired tests say the arms cannot be told apart at this n.", text)
        self.assertIn("## B against O\n\n**n = 2** applications.", text)
        self.assertIn("| **Pairs that block the claim** | 1/3 (33%) | 1/2 (50%) |", text)
        self.assertIn("- B against O: B only 1 (100); O only 1 (200).", text)  # short labels
        self.assertIn("Left out: 1 applications not in every file.", text)
        noted = self.run_table(*args, "--each", "B", "--against", "O", "--note", "Lane 1 differs.")
        self.assertIn("counts as checked and not blocking. Lane 1 differs.", noted)
        self.assertNotIn("Lane 1 differs.", self.run_table(*args))
        both = self.run_table(*args, "--top", "3", "--each", "B+O", "--against", "B")
        self.assertIn("## B against O (and B)", both)
        self.assertIn("- B against O: ", both)
        with self.assertRaises(SystemExit):
            block_table.main([*args, "--each", "X", "--against", "O", "--out", str(self.dir / "x")])

    def test_missing_file(self) -> None:
        with self.assertRaises(SystemExit) as stop:
            block_table.main(["--arm", "B", str(self.dir / "none.json")])
        self.assertIn("Not there yet", str(stop.exception.code))


if __name__ == "__main__":
    unittest.main()
