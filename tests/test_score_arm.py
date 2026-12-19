"""Offline tests for the Codex arms: task text, folders, audit, runner, scorer and table.

Codex itself is replaced by a small fake executable, so nothing here calls Codex or the network.
"""

import argparse
import importlib.util
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from obf.ingest import load_applications, load_corpus
from obf.pack import pack_subset
from obf.savant import prompt
from obf.verify import sources

ROOT = Path(__file__).resolve().parents[1]
FIX = ROOT / "tests" / "fixtures"
sys.path.insert(0, str(ROOT / "scripts"))


def _load(name: str):  # noqa: ANN202
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


codex_arm = _load("codex_arm")
score_arm = _load("score_arm")
arms_table = _load("arms_table")

PATENTS = load_corpus(FIX / "corpus.jsonl")
APPS = {a.app_id: a for a in load_applications(FIX / "apps.jsonl")}
CORPUS = pack_subset(PATENTS)
BY_PN = codex_arm.split_blocks(CORPUS)
HIT, VOID = "13915518", "14282150"  # tune applications; truth 6009173+6381331, 7536012+7747023


def quote(pn: str) -> str:
    """Eight words copied from the first claim line of a fixture patent's block."""
    claim = BY_PN[pn].split("CLAIMS:\n", 1)[1].splitlines()[0]
    return " ".join(claim.split()[:8])


def answer(ref_a: str, ref_b: str) -> dict:
    element_map = [
        {"element": "first", "ref": f"US{ref_a}", "quote": quote(ref_a)},
        {"element": "second", "ref": f"US{ref_b}", "quote": quote(ref_b)},
    ]
    combo = {"rank": 1, "ref_a": f"US{ref_a}", "ref_b": f"US{ref_b}",
             "element_map": element_map, "motivation": "m", "confidence": 0.5}  # fmt: skip
    return {"claim1_elements": ["first", "second"], "combinations": [combo]}


FAKE = """#!{python}
import json, sys, time
argv = sys.argv[1:]
task = sys.stdin.read()
mode = {mode!r}
out = argv[argv.index("--output-last-message") + 1]
def emit(event):
    print(json.dumps(event), flush=True)
emit({{"type": "thread.started", "thread_id": "x"}})
if mode == "slow":
    time.sleep(30)
if mode == "rate":
    emit({{"type": "error", "message": "You've hit your usage limit. Try again later."}})
    sys.exit(1)
cmd = "/bin/zsh -lc 'cat /Users/someone/secret.txt'" if mode == "void" else \\
    "/bin/zsh -lc 'sed -n 1,40p corpus/US6009173.txt && rg -l key corpus'"
emit({{"type": "item.completed", "item": {{"type": "command_execution", "command": cmd,
     "aggregated_output": "Bearer abcdefghijklmnopqrstuvwxyz0123456789", "exit_code": 0}}}})
emit({{"type": "turn.completed", "usage": {{"input_tokens": 100, "cached_input_tokens": 40,
     "output_tokens": 20, "reasoning_output_tokens": 5}}}})
open(out, "w").write({answer!r})
"""


class TaskText(unittest.TestCase):
    def test_arm_d_changes_only_the_two_sentences(self) -> None:
        app = APPS[HIT]
        text = codex_arm.task_text(app, "D", 1199)
        self.assertNotIn("The corpus above", text)
        self.assertIn(
            "The folder corpus/ holds 1,199 granted US patents, one file per patent", text
        )
        self.assertIn("copied exactly from that reference's file. Never paraphrase", text)
        self.assertTrue(text.endswith("Search the files any way you like.\n"))
        back = text.removesuffix(codex_arm.LINE["D"] + "\n")
        back = back.replace(codex_arm.NEW_WHERE.format(n=1199), codex_arm.OLD_WHERE)
        back = back.replace(codex_arm.NEW_QUOTE, codex_arm.OLD_QUOTE)
        self.assertEqual(back, prompt(app, "").lstrip("\n"))

    def test_arm_c_is_the_arm_b_prompt_plus_one_line(self) -> None:
        app = APPS[HIT]
        slice_ = codex_arm.slice_text(BY_PN, ["6381331", "6009173"])
        text = codex_arm.task_text(app, "C", 1199, slice_)
        self.assertEqual(text, prompt(app, slice_) + codex_arm.LINE["C"] + "\n")

    def test_wording_change_is_caught(self) -> None:
        with (
            patch.object(codex_arm, "OLD_WHERE", "no such sentence"),
            self.assertRaises(ValueError),
        ):
            codex_arm.task_text(APPS[HIT], "D", 6)


class Blocks(unittest.TestCase):
    def test_files_and_slice_match_pack(self) -> None:
        self.assertEqual(sorted(BY_PN, key=int), sorted((p.pn for p in PATENTS), key=int))
        for pn, text in BY_PN.items():
            self.assertTrue(text.startswith(f"=== US{pn} ") and text.endswith("\n"))
        self.assertEqual(codex_arm.slice_text(BY_PN, list(BY_PN)), CORPUS)
        some = [p for p in PATENTS if p.pn in ("7747023", "6009173")]
        self.assertEqual(codex_arm.slice_text(BY_PN, ["7747023", "6009173"]), pack_subset(some))

    def test_filing_dates_from_headers(self) -> None:
        self.assertEqual(score_arm.filing_dates(CORPUS), {p.pn: p.filing_date for p in PATENTS})


class Folder(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp())
        patcher = patch.object(codex_arm, "WORK", self.tmp)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.addCleanup(shutil.rmtree, self.tmp)

    def test_only_task_and_corpus(self) -> None:
        folder = self.tmp / "D" / HIT
        files = {f"corpus/US{pn}.txt": text for pn, text in BY_PN.items()}
        codex_arm.build_folder(folder, "task", files)
        found = sorted(str(p.relative_to(folder)) for p in folder.rglob("*"))
        self.assertEqual(found, ["corpus", *sorted(files), "task.md"])
        self.assertEqual("".join(p.read_text() for p in sorted(folder.glob("corpus/*"))),
                         "".join(BY_PN[pn] for pn in sorted(BY_PN)))  # fmt: skip

    def test_refuses_outside_work_and_agents_md(self) -> None:
        with self.assertRaises(ValueError):
            codex_arm.build_folder(Path(tempfile.gettempdir()) / "elsewhere", "t", {})
        (self.tmp / "AGENTS.md").write_text("x")
        with self.assertRaises(SystemExit):
            codex_arm.build_folder(self.tmp / "D" / HIT, "t", {})

    def test_command_is_locked_down(self) -> None:
        folder = self.tmp / "D" / HIT
        argv = codex_arm.command(folder, self.tmp / "schema.json", "m", "max")
        joined = " ".join(argv)
        for part in ("--sandbox read-only", "--ephemeral", "--ignore-user-config", "--ignore-rules",
                     "--no-subagents", "web_search=disabled", "approval_policy=never",
                     "project_doc_max_bytes=0", "--disable apps", "--disable memories",
                     "model_reasoning_effort=max", f"--cd {folder}",
                     f"--output-last-message {folder / 'answer.json'}"):  # fmt: skip
            self.assertIn(part, joined)
        self.assertNotIn("danger", joined)
        self.assertEqual(argv[-1], "-")

    def test_child_env_has_no_secrets(self) -> None:
        with patch.dict("os.environ", {"SUBQ_API_KEY": "x", "OPENAI_API_KEY": "y", "HOME": "/h"}):
            env = codex_arm.child_env()
        self.assertNotIn("SUBQ_API_KEY", env)
        self.assertNotIn("OPENAI_API_KEY", env)
        self.assertEqual(env["HOME"], "/h")


class Audit(unittest.TestCase):
    folder = Path("/private/tmp/artpair-codex/D/13915518")

    def check(self, command: str, output: str = "") -> dict:
        cmd = f"/bin/zsh -lc '{command}'"
        return codex_arm.audit(cmd + output, [cmd], self.folder)

    def test_inside_is_clean(self) -> None:
        for cmd in ("cat corpus/US6009173.txt", "rg -n -i key corpus | head -50",
                    f"cd {self.folder} && ls corpus", "cd /tmp/artpair-codex/D/13915518",
                    "cd corpus && cat ../task.md", "wc -l /dev/null", "/usr/bin/grep x task.md"):  # fmt: skip
            self.assertEqual(self.check(cmd), {"outside": [], "unclear": []}, cmd)

    def test_outside_is_void(self) -> None:
        for cmd in ("cat /Users/james/x", "ls ~", "ls $HOME", "cat ../../../etc/passwd",
                    "ls /private/tmp/artpair-codex/D/13705720", "find / -name truth.json",
                    "python3 -c \"open(\\'/etc/hosts\\')\""):  # fmt: skip
            self.assertTrue(self.check(cmd)["outside"], cmd)
        self.assertEqual(self.check("ls", output="/Users/x")["outside"], ["/Users/"])

    def test_pattern_slashes_are_unclear_not_void(self) -> None:
        for cmd in ("sed -n /claim/,/end/p corpus/US1.txt", "ls /",
                    "python3 -c \"print(len(a) / 2, s.split(\\'/\\'))\""):  # fmt: skip
            found = self.check(cmd)
            self.assertEqual(found["outside"], [], cmd)
            self.assertTrue(found["unclear"], cmd)

    def test_redact(self) -> None:
        for secret in ("Bearer abcdefghijklmnopqrstuvwxyz0123", "sk-proj-abcdefghijklmnop12345",
                       "gho_abcdefghijklmnopqrstuvwxyz", "api_key=abcd1234abcd1234"):  # fmt: skip
            text, n = codex_arm.redact(f"before {secret} after")
            self.assertEqual((n, text), (1, "before <redacted> after"), secret)
        plain = "a disk-based key manager; the bearer of the token; API key rotation"
        self.assertEqual(codex_arm.redact(plain), (plain, 0))

    def test_parse_and_files_opened(self) -> None:
        events = "\n".join(json.dumps(e) for e in (
            {"type": "item.completed", "item": {"type": "command_execution",
             "command": "/bin/zsh -lc 'sed -n 1,9p corpus/US7536012.txt; cat corpus/US123.txt'"}},
            {"type": "item.completed", "item": {"type": "command_execution",
             "command": "/bin/zsh -lc 'rg -l key corpus; head corpus/US7536012.txt'"}},
            {"type": "turn.completed", "usage": {"input_tokens": 10, "cached_input_tokens": 4,
             "output_tokens": 3, "reasoning_output_tokens": 1}},
        )) + "\nnot json\n"  # fmt: skip
        parsed = codex_arm.parse_events(events)
        self.assertEqual(len(parsed["commands"]), 2)
        self.assertEqual(parsed["usage"], {"input_tokens": 10, "cached_tokens": 4,
                                           "output_tokens": 3, "reasoning_tokens": 1})  # fmt: skip
        self.assertEqual(codex_arm.files_opened(parsed["commands"]), ["123", "7536012"])
        self.assertEqual(codex_arm.folder_commands(parsed["commands"]), 1)
        glob = "python3 -c 'import glob; [open(f).read() for f in glob.glob(\"corpus/US*.txt\")]'"
        self.assertEqual(codex_arm.folder_commands([glob, "ls -la", "cat corpus/US1.txt"]), 1)


class Runner(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        for name, value in (("WORK", self.tmp / "work"), ("OUT", self.tmp / "runs")):
            patcher = patch.object(codex_arm, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def job(self, mode: str, limit: float = 20) -> dict:
        fake = self.tmp / f"codex-{mode}"
        text = json.dumps(answer("6009173", "6381331"))
        fake.write_text(FAKE.format(python=sys.executable, mode=mode, answer=text))
        fake.chmod(0o755)
        folder = self.tmp / "work" / "D" / HIT
        argv = [str(fake), *codex_arm.command(folder, self.tmp / "schema.json", "m", "max")[1:]]
        return {"arm": "D", "app_id": HIT, "folder": folder, "task": "task text",
                "files": {"corpus/US6009173.txt": BY_PN["6009173"]}, "model": "m",
                "effort": "max", "cli_version": "fake 0", "limit": limit, "argv": argv}  # fmt: skip

    def test_ok_run_keeps_redacted_log_and_answer(self) -> None:
        meta = codex_arm.run_app(self.job("ok"))
        run_dir = self.tmp / "runs" / f"D-{HIT}"
        self.assertEqual((meta["status"], meta["attempts"]), ("ok", 1))
        self.assertEqual(meta["files_opened"], ["6009173"])
        self.assertEqual(meta["usage"]["cached_tokens"], 40)
        self.assertEqual(meta["keys_redacted"], 1)
        self.assertNotIn("abcdefghijklmnopqrstuvwxyz", (run_dir / "events-1.jsonl").read_text())
        self.assertEqual(json.loads((run_dir / "answer.json").read_text()),
                         answer("6009173", "6381331"))  # fmt: skip
        self.assertEqual(codex_arm.run_app(self.job("rate")), meta, "a finished run is skipped")

    def test_rate_limit_and_timeout_retry_once(self) -> None:
        meta = codex_arm.run_app(self.job("rate"))
        self.assertEqual((meta["status"], meta["attempts"]), ("rate_limited", 2))
        shutil.rmtree(self.tmp / "runs")
        meta = codex_arm.run_app(self.job("slow", limit=0.5))
        self.assertEqual((meta["status"], meta["attempts"]), ("timeout", 2))

    def test_outside_path_voids_the_run(self) -> None:
        meta = codex_arm.run_app(self.job("void"))
        self.assertEqual(meta["status"], "void")
        self.assertIn("/Users/someone/secret.txt", meta["audit"]["outside"])


class Scoring(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        (self.tmp / "corpus.txt").write_text(CORPUS, encoding="utf-8")

    def write_run(self, app_id: str, status: str, ans: dict | None) -> None:
        run = self.tmp / "runs" / f"D-{app_id}"
        run.mkdir(parents=True)
        meta = {"model": "m", "effort": "max", "cli_version": "fake 0", "status": status,
                "usage": {"input_tokens": 1, "cached_tokens": 0, "output_tokens": 1,
                          "reasoning_tokens": 0}, "seconds": 12.0, "seconds_all_attempts": 12.0,
                "attempts": 1, "audit": {"outside": [], "unclear": []}, "n_commands": 3,
                "files_opened": ["6009173"],
                "attempt_log": [{"problem": None if ans else "no answer.json"}]}  # fmt: skip
        (run / "meta.json").write_text(json.dumps(meta))
        if ans:
            (run / "answer.json").write_text(json.dumps(ans))

    def args(self) -> argparse.Namespace:
        return argparse.Namespace(arm="D", split="tune", corpus=str(self.tmp / "corpus.txt"),
                                  retrieved=None, apps=[HIT, VOID], runs=self.tmp / "runs")  # fmt: skip

    def test_scores_like_obf_eval(self) -> None:
        good = answer("6009173", "6381331")
        late = answer("9471796", "6009173")["combinations"][0]  # 9471796 filed after 13915518
        missing = {**good["combinations"][0], "rank": 3, "ref_a": "US5555555"}
        good["combinations"] += [{**late, "rank": 2}, missing]
        self.write_run(HIT, "ok", good)
        self.write_run(VOID, "void", None)
        data = score_arm.evaluate(self.args())
        hit, void = data["apps"]
        self.assertEqual((hit["pair_hit@1"], hit["n_combinations"], hit["n_verified"]), (1, 1, 1))
        self.assertEqual((hit["date_violations"], hit["out_of_context"]), (1, 1))
        self.assertTrue(void["void"] and void["error"].startswith("void"))
        self.assertEqual(void["pair_hit@3"], 0)
        m = data["metrics"]
        self.assertEqual((m["applications"], m["errors"], m["pair_hit@1"]), (2, 1, 0.5))
        self.assertEqual((data["condition"], data["model"], data["effort"]), ("D", "m", "max"))
        self.assertEqual(sources(CORPUS).keys(), BY_PN.keys())

    def test_table_has_every_arm_and_only_run_facts(self) -> None:
        self.write_run(HIT, "ok", answer("6009173", "6381331"))
        self.write_run(VOID, "void", None)
        out = self.tmp / "results"
        out.mkdir()
        for arm in "AB":
            shutil.copy(
                ROOT / "results" / "2026-12-16" / f"{arm}-eval.json", out / f"{arm}-tune.json"
            )
        (out / "D-tune.json").write_text(json.dumps(score_arm.evaluate(self.args())))
        arms_table.main(["--dir", str(out), "--split", "tune"])
        text = (out / "arms.md").read_text()
        rows = [line.split(" | ") for line in text.splitlines() if " | " in line]
        row = {cells[0][2:]: cells[1:] for cells in rows}
        self.assertEqual(row["Metric"][-1], arms_table.ARMS["D"] + " |")
        self.assertTrue(row["Cost"][0].startswith("$"))
        self.assertEqual(row["Cost"][2], "subscription, not comparable |")
        self.assertEqual(row["Valid answers"], ["25 of 25", "25 of 25", "1 of 2 |"])
        self.assertEqual(row["Runs void (named a path outside their folder)"], ["-", "-", "1 |"])
        self.assertEqual(row["Patent files opened by name per application (median)"][2], "1 |")
        self.assertIn(arms_table.LEAD, text)
        self.assertIn("blocks.md", arms_table.LEAD)
        for word in ("pair_hit", "single_hit", "truth ref", "verified_rate"):
            self.assertNotIn(word, text)

    def test_common_counts_the_same_applications(self) -> None:
        dec16 = ROOT / "results" / "2026-12-16"
        b = json.loads((dec16 / "B-eval.json").read_text())
        ten = [a["app_id"] for a in b["apps"][:10]]
        (self.tmp / "B-ten.json").write_text(json.dumps({**b, "apps": b["apps"][:10]}))
        out = self.tmp / "arms.md"
        arms_table.main(["--dir", str(dec16), "--file", f"B={self.tmp / 'B-ten.json'}",
                         "--common", "--out", str(out)])  # fmt: skip
        text = out.read_text()
        self.assertIn(
            f"Counted over the 10 applications present in every file: {', '.join(sorted(ten))}.",
            text,
        )
        self.assertIn("| Applications | 10 | 10 |", text)
        with self.assertRaises(SystemExit):
            arms_table.main(["--dir", str(dec16), "--file", "E=x.json"])
        arms_table.main(["--dir", str(dec16), "--arms", "B", "--out", str(out)])
        header = next(line for line in out.read_text().splitlines() if line.startswith("| Metric"))
        self.assertEqual(header, f"| Metric | {arms_table.ARMS['B']} |")
        with self.assertRaises(SystemExit):
            arms_table.main(["--dir", str(dec16), "--arms", "BX"])

    def test_pick_and_short_request_columns(self) -> None:
        dec16 = ROOT / "results" / "2026-12-16"
        b = json.loads((dec16 / "B-eval.json").read_text())
        picks = [
            {"app_id": a["app_id"], "truth": a["truth"], "ranked": a["retrieved"],
             "usage": a["usage"], "cost_usd": 0.2, "seconds": 300.0}
            for a in b["apps"][:12]
        ]  # fmt: skip
        (self.tmp / "P-eval.json").write_text(json.dumps({"condition": "P", "apps": picks}))
        short = {k: v for k, v in b.items() if k not in ("effort", "metrics")}
        (self.tmp / "S-eval.json").write_text(json.dumps({**short, "condition": "S"}))
        shutil.copy(dec16 / "B-eval.json", self.tmp / "B-eval.json")
        arms_table.main(["--dir", str(self.tmp), "--common"])
        lines = (self.tmp / "arms.md").read_text().splitlines()
        row = {line.split(" | ")[0][2:]: line.split(" | ")[1:] for line in lines if " | " in line}
        self.assertEqual(row["Metric"][:2], [arms_table.ARMS["B"], arms_table.ARMS["P"]])
        self.assertEqual(row["Applications"], ["12", "12", "12 |"])
        self.assertEqual(row["Valid answers"][1], "12 (failed calls not recorded)")
        self.assertEqual(row["Effort"], ["high", "-", "- |"])
        self.assertEqual(row["Cost"][1], "$2.40 ($0.200/app)")
        self.assertEqual(row["Wall seconds per application (median)"][1], "300")


if __name__ == "__main__":
    unittest.main()
