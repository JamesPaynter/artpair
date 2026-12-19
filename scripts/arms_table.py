"""How each arm's run went: A, B, P, S (Savant) and C, D (Codex), from their result files.

python scripts/arms_table.py [--dir results/2026-12-19] [--split eval] [--out <dir>/arms.md]
                             [--file A=results/2026-12-19/A-interim.json] [--common] [--arms ABCD]

Reads <dir>/<arm>-<split>.json for each arm that exists, or the file given with --file. With
--common only the applications present in every file are counted. The rows are what was
measured for each run: valid answers, model, effort, wall time, tokens, cost and, for Codex,
retries, void runs, files opened by name and commands over the whole folder. The score (pairs
that block the claim) is not here: it is results/2026-12-19/blocks.md, from
scripts/block_table.py. Every cell is computed from the files.
"""

import argparse
import json
import statistics
from collections.abc import Callable
from pathlib import Path

DIR = Path("results/2026-12-19")
ARMS = {
    "A": "A: Savant one-shot, whole corpus",
    "B": "B: embedding retriever's 40, short request",
    "P": "P: Savant picks 40 from the whole corpus",
    "S": "S: Savant's 40 (P), short request",
    "C": "C: Codex model, B's 40",
    "D": "D: Codex agent, corpus as files",
}
CODEX = ("C", "D")
Cell = Callable[[dict], str]


def _sum(data: dict, *keys: str) -> float:
    total = 0
    for app in data["apps"]:
        value = app
        for key in keys:
            value = value.get(key, 0) if isinstance(value, dict) else 0
        total += value or 0
    return total


def _median(data: dict, key: str) -> str:
    values = [a[key] for a in data["apps"] if a.get(key) is not None]
    return f"{statistics.median(values):,.0f}" if values else "-"


def _valid(data: dict) -> str:
    """Applications with a usable answer. A failed pick-only call leaves no record at all."""
    n = len(data["apps"])
    if data["condition"] == "P":
        return f"{n} (failed calls not recorded)"
    if data["condition"] in CODEX:
        return f"{sum(a.get('status') == 'ok' for a in data['apps'])} of {n}"
    return f"{sum('error' not in a for a in data['apps'])} of {n}"


def _cost(data: dict) -> str:
    if data["condition"] in CODEX:
        return "subscription, not comparable"
    total, n = _sum(data, "cost_usd"), len(data["apps"])
    return f"${total:.2f} (${total / n:.3f}/app)" if n else "-"


def _codex(fn: Cell) -> Cell:
    return lambda d: fn(d) if d["condition"] in CODEX else "-"


def _agent(key: str) -> Cell:
    return lambda d: _median(d, key) if d["condition"] == "D" else "-"


ROWS: tuple[tuple[str, Cell], ...] = (
    ("Applications", lambda d: str(len(d["apps"]))),
    ("Valid answers", _valid),
    ("Model", lambda d: str(d.get("model") or "-")),
    ("Effort", lambda d: str(d.get("effort") or "-")),
    ("Wall seconds per application (median)", lambda d: _median(d, "seconds")),
    ("Wall seconds, all applications", lambda d: f"{_sum(d, 'seconds'):,.0f}"),
    ("Input tokens (cached)", lambda d: (
        f"{_sum(d, 'usage', 'input_tokens'):,} ({_sum(d, 'usage', 'cached_tokens'):,})")),
    ("Output tokens", lambda d: f"{_sum(d, 'usage', 'output_tokens'):,}"),
    ("Cost", _cost),
    ("Commands run per application (median)", _codex(lambda d: _median(d, "n_commands"))),
    ("Runs retried after a time or rate limit",
     _codex(lambda d: str(sum(a.get("attempts", 1) > 1 for a in d["apps"])))),
    ("Runs void (named a path outside their folder)",
     _codex(lambda d: str(sum(bool(a.get("void")) for a in d["apps"])))),
    ("Patent files opened by name per application (median)", _agent("files_opened")),
    ("Commands over the whole corpus folder per application (median)",
     _agent("folder_commands")),
)  # fmt: skip


LEAD = (
    "The score is pairs that block the claim, from the stage 2 check: see `blocks.md`, from"
    " `scripts/block_table.py`. This page only records how each arm's run went: valid answers,"
    " wall time, tokens, cost and, for the Codex arms, the isolation audit."
)


NOTES = [
    "- C and D ran on a ChatGPT subscription through the Codex CLI, so their dollar cost is not",
    "  comparable with Savant's. Wall time and tokens are reported instead.",
    "- C and D's pairs go through the same stage 2 check as Savant's (obf.requote, conditions C",
    "  and D); their blocking counts are in blocks.md.",
    "- Any model here may recall a granted patent and the art cited against it from training. The",
    "  out-of-context rule drops citations to patents that were not supplied, for every arm, and",
    "  Codex ran with the network off.",
    "- Files opened by name (D): distinct corpus/US<number>.txt files named in the commands the",
    "  agent ran. Commands over the whole folder (rg or grep over corpus/, ls, or a script that",
    "  globs corpus/*.txt) can read every file and are counted separately.",
    "- Void: a Codex run whose event log names a path outside its own folder is void and scored",
    "  as a miss. Every event log was also checked by hand.",
    "- Not run: a retrieval arm at arm A's cost, and a regular model at its own maximum context.",
]


def table(runs: dict[str, dict], split: str, scope: str = "") -> str:
    """The markdown page: sources, the table and the notes."""
    arms = [arm for arm in ARMS if arm in runs]
    lines = [f"# ArtPair arms, {split} split: how each run went", "", LEAD, ""]
    lines += ["Generated by `scripts/arms_table.py` from:", ""]
    for arm in arms:
        d = runs[arm]
        lines.append(
            f"- {arm}: {d['_file']}, {d.get('model')} at effort {d.get('effort') or '-'}"
            + (f", corpus SHA-256 {d['corpus_sha256'][:16]}" if d.get("corpus_sha256") else "")
        )
    lines += ["", scope] if scope else []
    lines += ["", "| Metric | " + " | ".join(ARMS[a] for a in arms) + " |"]
    lines.append("| --- |" + " --- |" * len(arms))
    for label, fn in ROWS:
        lines.append(f"| {label} | " + " | ".join(fn(runs[a]) for a in arms) + " |")
    return "\n".join(lines + ["", "## Notes", "", *NOTES]) + "\n"


def restrict(runs: dict[str, dict]) -> list[str]:
    """Keep only the applications present in every file, in place."""
    keep = set.intersection(*({a["app_id"] for a in d["apps"]} for d in runs.values()))
    for arm, d in runs.items():
        apps = [a for a in d["apps"] if a["app_id"] in keep]
        runs[arm] = {**d, "apps": apps}
    return sorted(keep)


def load(args: argparse.Namespace) -> dict[str, dict]:
    """{arm: result file} from <dir>/<arm>-<split>.json, or the paths given with --file."""
    unknown = set(args.arms) - set(ARMS)
    if unknown:
        raise SystemExit(f"--arms takes letters from {''.join(ARMS)}: {''.join(sorted(unknown))}")
    paths = {arm: args.dir / f"{arm}-{args.split}.json" for arm in ARMS if arm in args.arms}
    for item in args.file or []:
        arm, _, path = item.partition("=")
        if arm not in ARMS or not path:
            raise SystemExit(f"--file takes ARM=PATH with ARM one of {', '.join(ARMS)}: {item}")
        if arm in args.arms:
            paths[arm] = Path(path)
    runs = {}
    for arm, path in paths.items():
        if path.is_file():
            data = json.loads(path.read_text(encoding="utf-8"))
            runs[arm] = {**data, "condition": arm, "_file": str(path)}
    return runs


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--dir", type=Path, default=DIR)
    parser.add_argument("--split", default="eval")
    parser.add_argument("--file", action="append", help="ARM=PATH, another file for one arm")
    parser.add_argument(
        "--common", action="store_true", help="count only applications present in every file"
    )
    parser.add_argument("--arms", default="".join(ARMS), help="which arms, e.g. ABCD")
    parser.add_argument("--out", type=Path, help="default <dir>/arms.md")
    args = parser.parse_args(argv)
    runs = load(args)
    if not runs:
        raise SystemExit(f"No <arm>-{args.split}.json files in {args.dir}. Nothing was written.")
    scope = ""
    if args.common:
        keep = restrict(runs)
        if not keep:
            raise SystemExit("No application is in every file. Nothing was written.")
        scope = f"Counted over the {len(keep)} applications present in every file: "
        scope += ", ".join(keep) + "."
    out = args.out or args.dir / "arms.md"
    out.write_text(table(runs, args.split, scope), encoding="utf-8")
    print(f"Wrote {out} with arms {', '.join(runs)}")


if __name__ == "__main__":
    main()
