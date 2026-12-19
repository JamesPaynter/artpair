"""Codex arms C and D: one fresh `codex exec` per application, in a clean folder outside the repo.

python scripts/codex_arm.py --arm D --split eval --corpus corpus_deep.txt [--apps ID ...]
python scripts/codex_arm.py --arm C --split eval --corpus corpus_deep.txt --retrieved B-eval.json

Arm D gets the whole corpus as files (corpus/US<number>.txt, one block each) and searches it with
its own tools. Arm C gets the 40 blocks arm B sent, inside the prompt, and is told not to run
commands. Each application runs in /private/tmp/artpair-codex/<arm>/<app_id>/, which holds only
task.md and the patent text, read-only with the network off, with no user config, rules, memories,
hooks, apps, plugins, subagents or web search. The CLI writes the final message to answer.json in
that folder, constrained by obf.savant.SCHEMA.

The event log, stderr and meta.json go to runs/codex/<arm>-<app_id>/. Every log is audited for
paths outside the work folder (a run that touched one is void) and scanned for key-like strings,
which are redacted before the log is kept. A run that hits the time limit or a rate limit is
retried once. Finished applications are skipped on a rerun.
"""

import argparse
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from obf import Application  # noqa: E402
from obf.ingest import load_applications  # noqa: E402
from obf.pack import blocks  # noqa: E402
from obf.savant import SCHEMA, _validate, prompt  # noqa: E402

WORK = Path("/private/tmp/artpair-codex")
OUT = Path("runs/codex")
MODEL = "gpt-6.3-astra"
EFFORT = "max"
LIMIT_SECONDS = 20 * 60
JOBS = 5
ATTEMPTS = 2  # one run, plus one retry after the time limit or a rate limit

OLD_WHERE = "The corpus above holds granted US patents, each block starting with a"
NEW_WHERE = (
    "The folder corpus/ holds {n:,} granted US patents, one file per patent, named "
    "US<number>.txt, each starting with a"
)
OLD_QUOTE = "copied exactly from that reference's block in the corpus"
NEW_QUOTE = "copied exactly from that reference's file"
LINE = {
    "C": "Answer from this text only and do not run commands.",
    "D": "Search the files any way you like.",
}

FEATURES_OFF = (
    "apps",
    "plugins",
    "memories",
    "hooks",
    "goals",
    "browser_use",
    "browser_use_external",
    "computer_use",
    "in_app_browser",
    "image_generation",
)
ENV_KEEP = ("HOME", "CODEX_HOME", "USER", "LOGNAME", "LANG", "TMPDIR", "SHELL")
PATH = "/usr/bin:/bin:/usr/sbin:/sbin:/opt/homebrew/bin"

# Executables and devices a command may name without reading data outside its folder.
ALLOWED = ("/bin/", "/usr/bin/", "/usr/sbin/", "/sbin/", "/usr/local/bin/", "/opt/homebrew/bin/")
DEVICES = ("/dev/null", "/dev/stdin", "/dev/stdout", "/dev/stderr", "/dev/fd/")
PATHLIKE = re.compile(
    r"(?<![\w.:/])(/[^\s'\";|&<>()`]*|~[\w/.-]*|\$\{?HOME\}?|[\w./-]*\.\.[\w./-]*)"
)
# Strings that only appear when something outside the work folder was listed or read.
OUTSIDE = ("/Users/", "SubQ-Savant-Challenge", "truth.json", "auth.json")
# Top-level directories that exist on this machine: an absolute token under one is a real path.
# Top-level folders that make a path real. The macOS names are always included, so the audit
# and its tests behave the same on Linux, where / has no Users or private.
ROOTS = frozenset(os.listdir("/")) | {"Users", "private", "Volumes", "System", "Library",
                                      "Applications", "home", "etc", "var", "tmp", "opt"}
KEYLIKE = re.compile(
    r"\bsk-[A-Za-z0-9_-]{16,}|(?i:\bbearer\s+)[A-Za-z0-9._~+/=-]{20,}|\bgh[opsu]_[A-Za-z0-9]{20,}"
    r"|\bgithub_pat_[A-Za-z0-9_]{20,}|\bxox[abp]-[A-Za-z0-9-]{10,}|\bAKIA[0-9A-Z]{16}\b"
    r"|\beyJ[A-Za-z0-9_-]{20,}\.[A-Za-z0-9_-]{10,}"
    r"|(?i:\b(?:api[_-]?key|secret|access[_-]?token)\b\s*[:=]\s*[\"']?[A-Za-z0-9._-]{12,})"
)
RATE = re.compile(r"rate.?limit|usage limit|too many requests|\b429\b", re.IGNORECASE)
FILE = re.compile(r"US(\d+)\.txt")
NAMED = re.compile(r"corpus/US\d+\.txt")
FOLDER = re.compile(r"\bcorpus\b")


def split_blocks(corpus_text: str) -> dict[str, str]:
    """{patent number: its block exactly as obf.pack.block wrote it, one trailing newline}."""
    return {pn: text.rstrip("\n") + "\n" for pn, text in blocks(corpus_text).items()}


def slice_text(by_pn: dict[str, str], pns: list[str]) -> str:
    """The text obf.pack.pack_subset gives for these patents: blocks in number order."""
    return "\n".join(by_pn[pn] for pn in sorted(pns, key=int))


def task_text(app: Application, arm: str, n_patents: int, slice_: str = "") -> str:
    """The arm B prompt for C; for D the application and task, pointing at corpus/ instead."""
    if arm == "C":
        return prompt(app, slice_) + LINE["C"] + "\n"
    text = prompt(app, "").lstrip("\n")
    for old, new in ((OLD_WHERE, NEW_WHERE.format(n=n_patents)), (OLD_QUOTE, NEW_QUOTE)):
        if text.count(old) != 1:
            raise ValueError(f"Task text no longer contains {old!r} exactly once")
        text = text.replace(old, new)
    return text + LINE["D"] + "\n"


def build_folder(folder: Path, task: str, files: dict[str, str]) -> None:
    """A fresh folder with task.md and the patent text, nothing else."""
    if WORK.resolve() not in folder.resolve().parents:
        raise ValueError(f"Refusing to build a work folder outside {WORK}: {folder}")
    if folder.exists():
        shutil.rmtree(folder)
    for parent in (folder, *folder.parents):
        if (parent / "AGENTS.md").exists():
            raise SystemExit(f"AGENTS.md found at {parent}; Codex would read it")
    folder.mkdir(parents=True)
    (folder / "task.md").write_text(task, encoding="utf-8")
    for name, text in files.items():
        (folder / name).parent.mkdir(exist_ok=True)
        (folder / name).write_text(text, encoding="utf-8")


def command(folder: Path, schema: Path, model: str, effort: str) -> list[str]:
    """The codex exec argument list. The prompt goes on stdin."""
    argv = ["codex", "exec", "--json", "--ephemeral", "--ignore-user-config", "--ignore-rules"]
    argv += ["--skip-git-repo-check", "--no-subagents", "--sandbox", "read-only"]
    for key in (
        "approval_policy=never",
        "web_search=disabled",
        "project_doc_max_bytes=0",
        "shell_environment_policy.inherit=core",
        f"model_reasoning_effort={effort}",
    ):
        argv += ["-c", key]
    for feature in FEATURES_OFF:
        argv += ["--disable", feature]
    argv += ["--model", model, "--cd", str(folder), "--output-schema", str(schema)]
    return argv + ["--output-last-message", str(folder / "answer.json"), "-"]


def child_env() -> dict[str, str]:
    """Only what the CLI needs: no API keys or tokens from this shell reach Codex."""
    env = {k: os.environ[k] for k in ENV_KEEP if k in os.environ}
    return {**env, "PATH": PATH}


def run_once(argv: list[str], task: str, run_dir: Path, attempt: int, limit: float) -> dict:
    """One codex exec. stdout (the JSONL event stream) goes to events-<n>.part."""
    part = run_dir / f"events-{attempt}.part"
    start = time.monotonic()
    with part.open("wb") as out, (run_dir / f"stderr-{attempt}.txt").open("wb") as err:
        proc = subprocess.Popen(
            argv, stdin=subprocess.PIPE, stdout=out, stderr=err, env=child_env(),
            cwd=WORK, start_new_session=True,
        )  # fmt: skip
        proc.stdin.write(task.encode("utf-8"))
        proc.stdin.close()
        try:
            code, timed_out = proc.wait(timeout=limit), False
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid, signal.SIGKILL)
            code, timed_out = proc.wait(), True
    return {"seconds": round(time.monotonic() - start, 1), "exit": code, "timed_out": timed_out}


def parse_events(text: str) -> dict:
    """Commands, token usage and errors from a codex exec --json event log."""
    commands, errors = [], []
    usage = {"input_tokens": 0, "cached_tokens": 0, "output_tokens": 0, "reasoning_tokens": 0}
    for line in text.splitlines():
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        item = event.get("item") or {}
        if event.get("type") == "item.completed" and item.get("type") == "command_execution":
            commands.append(item.get("command", ""))
        elif event.get("type") == "turn.completed":
            counts = event.get("usage") or {}
            usage["input_tokens"] += counts.get("input_tokens", 0)
            usage["cached_tokens"] += counts.get("cached_input_tokens", 0)
            usage["output_tokens"] += counts.get("output_tokens", 0)
            usage["reasoning_tokens"] += counts.get("reasoning_output_tokens", 0)
        elif event.get("type") in ("error", "turn.failed") or item.get("type") == "error":
            errors.append(json.dumps(event)[:500])
    return {"commands": commands, "usage": usage, "errors": errors}


def _inside(path: str, folder: Path) -> bool:
    roots = (str(folder), str(folder).removeprefix("/private"))
    return any(path == r or path.startswith(r + "/") for r in roots)


def classify(token: str, folder: Path) -> str:
    """'ok', 'outside' (a real path outside the folder) or 'unclear' (e.g. a sed /pattern/)."""
    if token.startswith(("~", "$")):
        return "outside"
    if token.startswith("/"):
        if _inside(token, folder) or token.startswith(ALLOWED + DEVICES):
            return "ok"
        # A bare "/" or "//" is usually division or a split('/') in inline Python: reviewed, and
        # a listing of the root would still void the run through OUTSIDE in its output.
        top = token.split("/")[1]
        return "outside" if top in ROOTS else "unclear"
    # A relative path with "..": outside only if it escapes from both the folder and corpus/.
    escapes = [
        not _inside(os.path.normpath(base / token), folder) for base in (folder, folder / "corpus")
    ]
    return "outside" if all(escapes) else "ok"


def audit(text: str, commands: list[str], folder: Path) -> dict[str, list[str]]:
    """Tokens in commands naming a path outside the folder, plus outside-only strings anywhere
    in the log (both void the run), and path-like tokens that are not real paths (reviewed)."""
    found: dict[str, set[str]] = {"outside": set(), "unclear": set()}
    for cmd in commands:
        for token in PATHLIKE.findall(cmd.removeprefix("/bin/zsh -lc ")):
            kind = classify(token, folder)
            if kind != "ok":
                found[kind].add(token)
    found["outside"] |= {s for s in OUTSIDE if s in text}
    return {k: sorted(v) for k, v in found.items()}


def redact(text: str) -> tuple[str, int]:
    """The log with key-like strings replaced, and how many there were."""
    return KEYLIKE.subn("<redacted>", text)


def files_opened(commands: list[str]) -> list[str]:
    """Patent files a command names explicitly (cat, sed, head, rg on one file...), sorted."""
    return sorted({pn for cmd in commands for pn in FILE.findall(cmd)}, key=int)


def folder_commands(commands: list[str]) -> int:
    """Commands that work over the corpus folder rather than one named file: rg or grep over
    corpus/, ls, or a script that globs corpus/*.txt. Such a command can read every file."""
    return sum(bool(FOLDER.search(NAMED.sub("", cmd))) for cmd in commands)


def check_answer(path: Path) -> tuple[dict | None, str | None]:
    """The parsed answer, or why it is unusable. A failed validation is a failed run."""
    if not path.is_file() or not path.read_text(encoding="utf-8").strip():
        return None, "no answer.json"
    try:
        answer = json.loads(path.read_text(encoding="utf-8"))
        _validate(answer, SCHEMA)
    except ValueError as exc:
        return None, f"invalid answer.json: {exc}"
    return answer, None


def keep_log(run_dir: Path, attempt: int, folder: Path) -> dict:
    """Redact key-like strings, keep the log as events-<n>.jsonl, then parse and audit it."""
    part = run_dir / f"events-{attempt}.part"
    text, keys = redact(part.read_text(encoding="utf-8", errors="replace"))
    (run_dir / f"events-{attempt}.jsonl").write_text(text, encoding="utf-8")
    part.unlink()
    err_path = run_dir / f"stderr-{attempt}.txt"
    stderr, err_keys = redact(err_path.read_text(encoding="utf-8", errors="replace"))
    err_path.write_text(stderr, encoding="utf-8")
    parsed = parse_events(text)
    return {
        **parsed,
        "audit": audit(text + stderr, parsed["commands"], folder),
        "keys_redacted": keys + err_keys,
        "stderr_tail": stderr[-2000:],
    }


def outcome(attempts: list[dict], answer: dict | None) -> str:
    """ok, void, timeout, rate_limited or failed."""
    if any(a["audit"]["outside"] for a in attempts):
        return "void"
    if answer is not None:
        return "ok"
    last = attempts[-1]
    return "timeout" if last["timed_out"] else "rate_limited" if last["rate_limited"] else "failed"


def run_app(job: dict) -> dict:
    """Build the folder, run Codex (one retry after a time or rate limit), keep meta.json."""
    run_dir, folder = OUT / f"{job['arm']}-{job['app_id']}", job["folder"]
    if (run_dir / "meta.json").exists():
        return json.loads((run_dir / "meta.json").read_text(encoding="utf-8"))
    run_dir.mkdir(parents=True, exist_ok=True)
    build_folder(folder, job["task"], job["files"])
    attempts, answer = [], None
    for attempt in range(1, ATTEMPTS + 1):
        (folder / "answer.json").unlink(missing_ok=True)
        timing = run_once(job["argv"], job["task"], run_dir, attempt, job["limit"])
        log = keep_log(run_dir, attempt, folder)
        answer, problem = check_answer(folder / "answer.json")
        limited = answer is None and bool(RATE.search(" ".join(log["errors"]) + log["stderr_tail"]))
        attempts.append({**timing, **log, "rate_limited": limited, "problem": problem})
        if not (timing["timed_out"] or limited):
            break
    if answer is not None:
        shutil.copy(folder / "answer.json", run_dir / "answer.json")
    status, last = outcome(attempts, answer), attempts[-1]
    meta = {
        **{k: job[k] for k in ("arm", "app_id", "model", "effort", "cli_version", "limit")},
        "argv": job["argv"],
        "folder": str(folder),
        "status": status,
        "attempts": len(attempts),
        "seconds": last["seconds"],
        "seconds_all_attempts": round(sum(a["seconds"] for a in attempts), 1),
        "usage": last["usage"],
        "n_commands": len(last["commands"]),
        "files_opened": files_opened(last["commands"]),
        "folder_commands": folder_commands(last["commands"]),
        "audit": {
            k: sorted({t for a in attempts for t in a["audit"][k]}) for k in ("outside", "unclear")
        },
        "keys_redacted": sum(a["keys_redacted"] for a in attempts),
        "attempt_log": [
            {k: a[k] for k in ("seconds", "exit", "timed_out", "rate_limited", "problem", "errors")}
            for a in attempts
        ],
    }
    (run_dir / "meta.json").write_text(json.dumps(meta, indent=1) + "\n", encoding="utf-8")
    return meta


def jobs_for(args: argparse.Namespace, by_pn: dict[str, str], version: str) -> list[dict]:
    """One job per application of the split. The truth file is never read here."""
    apps = [a for a in load_applications() if a.split == args.split]
    if args.apps:
        apps = [a for a in apps if a.app_id in set(args.apps)]
    retrieved = {}
    if args.arm == "C":
        data = json.loads(Path(args.retrieved).read_text(encoding="utf-8"))
        retrieved = {r["app_id"]: r["retrieved"] for r in data["apps"]}
    schema = WORK / "schema.json"
    jobs = []
    for app in apps:
        folder = WORK / args.arm / app.app_id
        if args.arm == "D":
            files = {f"corpus/US{pn}.txt": text for pn, text in by_pn.items()}
            task = task_text(app, "D", len(by_pn))
        else:
            slice_ = slice_text(by_pn, retrieved[app.app_id])
            files, task = {"slice.txt": slice_}, task_text(app, "C", len(by_pn), slice_)
        jobs.append({
            "arm": args.arm, "app_id": app.app_id, "folder": folder, "task": task,
            "files": files, "model": args.model, "effort": args.effort, "cli_version": version,
            "limit": args.limit_seconds, "argv": command(folder, schema, args.model, args.effort),
        })  # fmt: skip
    return jobs


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--arm", choices=("C", "D"), required=True)
    parser.add_argument("--split", default="eval", choices=("tune", "eval", "holdout"))
    parser.add_argument("--corpus", required=True, help="packed corpus text, e.g. corpus_deep.txt")
    parser.add_argument("--retrieved", help="arm C: eval file whose apps[].retrieved are the 40")
    parser.add_argument("--apps", nargs="*", help="only these application ids")
    parser.add_argument("--jobs", type=int, default=JOBS)
    parser.add_argument("--model", default=MODEL)
    parser.add_argument("--effort", default=EFFORT)
    parser.add_argument("--limit-seconds", type=float, default=LIMIT_SECONDS)
    args = parser.parse_args(argv)
    if args.arm == "C" and not args.retrieved:
        parser.error("--retrieved is required for arm C")
    by_pn = split_blocks(Path(args.corpus).read_text(encoding="utf-8"))
    version = subprocess.run(["codex", "--version"], capture_output=True, text=True).stdout.strip()
    WORK.mkdir(parents=True, exist_ok=True)
    (WORK / "schema.json").write_text(json.dumps(SCHEMA, indent=1) + "\n", encoding="utf-8")
    jobs = jobs_for(args, by_pn, version)
    print(f"{version}, {args.model} at effort {args.effort}: arm {args.arm}, {len(jobs)} apps, "
          f"{len(by_pn)} patents, {args.jobs} at a time", flush=True)  # fmt: skip
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        for meta in pool.map(run_app, jobs):
            print(
                f"{meta['arm']} {meta['app_id']} {meta['status']} {meta['seconds']}s "
                f"attempts={meta['attempts']} commands={meta['n_commands']} "
                f"files={len(meta['files_opened'])} outside={meta['audit']['outside']} "
                f"unclear={meta['audit']['unclear']} keys_redacted={meta['keys_redacted']}",
                flush=True,
            )


if __name__ == "__main__":
    main()
