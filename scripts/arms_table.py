"""One table for every arm: A, B, P, S (Savant) and C, D (Codex), from their result files.

python scripts/arms_table.py [--dir results/2026-12-19] [--split eval] [--out <dir>/arms.md]
                             [--file A=results/2026-12-19/A-interim.json] [--common]

Reads <dir>/<arm>-<split>.json for each arm that exists, or the file given with --file. With
--common only the applications present in every file are counted, so arms run on different
subsets compare on the same applications. The rows are summary.md's rows from obf.eval, with
the context, cost and effort rows adjusted per arm, plus wall seconds per application, retries,
void runs and, for D, patent files opened by name and commands over the whole folder. P (the
pick-only list from obf.pick) has no element maps or quotes, so only its hit, context, token
and cost rows are filled. Every cell is computed from the files. obf/eval.py is not edited.
"""

import argparse
import json
import statistics
import sys
from collections.abc import Callable
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from obf.eval import ROWS, _frac, metrics  # noqa: E402

DIR = Path("results/2026-12-19")
ARMS = {
    "A": "A: Savant one-shot, whole corpus",
    "B": "B: embedding retriever's 40, short request",
    "P": "P: Savant picks 40 from the whole corpus",
    "S": "S: Savant's 40 (P), short request",
    "C": "C: Codex model, B's 40",
    "D": "D: Codex agent, corpus as files",
}
SAVANT, CODEX = ("A", "B", "P", "S"), ("C", "D")
FORTY = ("B", "S", "C", "P")  # arms that were sent, or picked, a list of 40
CONTEXT_ROWS = ("Both truth refs in context", "At least one truth ref in context")
CONTEXT_KEYS = {
    "Both truth refs in context": {"P": "both@40", None: "retrievable"},
    "At least one truth ref in context": {"P": "any@40", None: "single_retrievable"},
}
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


def _tokens(data: dict) -> str:
    return f"{_sum(data, 'usage', 'input_tokens'):,} ({_sum(data, 'usage', 'cached_tokens'):,})"


def _pick_cost(data: dict) -> str:
    total, n = _sum(data, "cost_usd"), len(data["apps"])
    return f"${total:.2f} (${total / n:.3f}/app)" if n else "-"


PICK: dict[str, Cell] = {
    "Applications": lambda d: str(len(d["apps"])),
    "Failed calls (scored as misses)": lambda d: "not recorded",
    "pair_hit@3": lambda d: _frac(d, "pair_hit@3"),
    "single_hit@3": lambda d: _frac(d, "single_hit@3"),
    "verified_rate (combinations)": lambda d: "no quotes",
    "date_violations (dropped)": lambda d: f"{_sum(d, 'late_filed'):,}",
    "Input tokens (cached)": _tokens,
    "Output tokens": lambda d: f"{_sum(d, 'usage', 'output_tokens'):,}",
    "Cost": _pick_cost,
}


def cell(label: str, fn: Cell, data: dict) -> str:
    """One table cell: summary.md's function, adjusted for the arm."""
    arm = data["condition"]
    if label in CONTEXT_ROWS:
        keys = CONTEXT_KEYS[label]
        return _frac(data, keys.get(arm, keys[None])) if arm in FORTY else "all"
    if label == "Effort":
        return str(data.get("effort") or "-")
    if label == "Cost" and arm in CODEX:
        return "subscription, not comparable"
    if arm == "P":
        return PICK.get(label, lambda d: "-")(data)
    return fn(data)


def _codex(fn: Cell) -> Cell:
    return lambda d: fn(d) if d["condition"] in CODEX else "-"


def _agent(key: str) -> Cell:
    return lambda d: _median(d, key) if d["condition"] == "D" else "-"


def _out_of_context(d: dict) -> str:
    if d["condition"] == "P":
        return f"{_sum(d, 'out_of_corpus'):,}"
    return str(d["metrics"].get("out_of_context", 0))


EXTRA: tuple[tuple[str, Cell], ...] = (
    ("Model", lambda d: str(d.get("model") or "-")),
    ("Out-of-context citations (dropped)", _out_of_context),
    ("Wall seconds per application (median)", lambda d: _median(d, "seconds")),
    ("Wall seconds, all applications", lambda d: f"{_sum(d, 'seconds'):,.0f}"),
    ("Runs retried after a time or rate limit",
     _codex(lambda d: str(sum(a.get("attempts", 1) > 1 for a in d["apps"])))),
    ("Runs void (named a path outside their folder)",
     _codex(lambda d: str(sum(bool(a.get("void")) for a in d["apps"])))),
    ("Patent files opened by name per application (median)", _agent("files_opened")),
    ("Commands over the whole corpus folder per application (median)",
     _agent("folder_commands")),
)  # fmt: skip


def rows() -> list[tuple[str, Cell]]:
    """summary.md's rows in its order, adjusted per arm, then the extra rows."""
    adjusted = [(label, lambda d, label=label, fn=fn: cell(label, fn, d)) for label, fn in ROWS]
    return adjusted + list(EXTRA)


def compare(runs: dict[str, dict]) -> list[str]:
    """Plain-words comparison of each Codex arm with each Savant arm, from the files."""
    lines = []
    for mine in (arm for arm in CODEX if arm in runs):
        for key, what in (("single_hit@3", "at least one of the examiner's two references"),
                          ("pair_hit@3", "the examiner's exact pair")):  # fmt: skip
            mine_n, mine_k = len(runs[mine]["apps"]), sum(a[key] for a in runs[mine]["apps"])
            for other in (arm for arm in SAVANT if arm in runs):
                n, k = len(runs[other]["apps"]), sum(a[key] for a in runs[other]["apps"])
                rate, theirs = mine_k / mine_n, k / n
                word = "more often than" if rate > theirs else "less often than"
                word = "as often as" if rate == theirs else word
                lines.append(
                    f"- In its top three, {mine} found {what} for {mine_k} of {mine_n} "
                    f"applications, {word} {other} ({k} of {n})."
                )
    return lines


NOTES = [
    "- C and D ran on a ChatGPT subscription through the Codex CLI, so their dollar cost is not",
    "  comparable with Savant's. Wall time and tokens are reported instead.",
    "- Stage 2 quoting was not run on C or D. verified_rate here is the stage 1 figure for every arm.",
    "- P returns patent numbers only: its three pairs carry no element map or quotes, so it has no",
    "  verified_rate, and its context rows count the examiner's references in its 40 picks.",
    "- Any model here may recall a granted patent and the art cited against it from training. The",
    "  out-of-context rule drops citations to patents that were not supplied, for every arm, and",
    "  Codex ran with the network off.",
    "- Files opened by name (D): distinct corpus/US<number>.txt files named in the commands the",
    "  agent ran. Commands over the whole folder (rg or grep over corpus/, ls, or a script that",
    "  globs corpus/*.txt) can read every file and are counted separately.",
    "- Void: a Codex run whose event log names a path outside its own folder is void and scored",
    "  as a miss.",
    "- Not run: a retrieval arm at arm A's cost, and a regular model at its own maximum context.",
]


def table(runs: dict[str, dict], split: str, scope: str = "") -> str:
    """The markdown page: sources, the table, the comparison and the notes."""
    arms = [arm for arm in ARMS if arm in runs]
    lines = [f"# ArtPair arms, {split} split", "", "Generated by `scripts/arms_table.py` from:", ""]
    for arm in arms:
        d = runs[arm]
        lines.append(
            f"- {arm}: {d['_file']}, {d.get('model')} at effort {d.get('effort') or '-'}"
            + (f", corpus SHA-256 {d['corpus_sha256'][:16]}" if d.get("corpus_sha256") else "")
        )
    lines += ["", scope] if scope else []
    lines += ["", "| Metric | " + " | ".join(ARMS[a] for a in arms) + " |"]
    lines.append("| --- |" + " --- |" * len(arms))
    for label, fn in rows():
        lines.append(f"| {label} | " + " | ".join(fn(runs[a]) for a in arms) + " |")
    found = compare(runs)
    if found:
        lines += ["", "## In plain words", "", *found]
    return "\n".join(lines + ["", "## Notes", "", *NOTES]) + "\n"


def restrict(runs: dict[str, dict]) -> list[str]:
    """Keep only the applications present in every file, in place, and recompute metrics."""
    keep = set.intersection(*({a["app_id"] for a in d["apps"]} for d in runs.values()))
    for arm, d in runs.items():
        apps = [a for a in d["apps"] if a["app_id"] in keep]
        runs[arm] = {**d, "apps": apps}
        if arm != "P":
            runs[arm]["metrics"] = metrics(apps, d["condition"])
    return sorted(keep)


def load(args: argparse.Namespace) -> dict[str, dict]:
    """{arm: result file} from <dir>/<arm>-<split>.json, or the paths given with --file."""
    paths = {arm: args.dir / f"{arm}-{args.split}.json" for arm in ARMS}
    for item in args.file or []:
        arm, _, path = item.partition("=")
        if arm not in ARMS or not path:
            raise SystemExit(f"--file takes ARM=PATH with ARM one of {', '.join(ARMS)}: {item}")
        paths[arm] = Path(path)
    runs = {}
    for arm, path in paths.items():
        if path.is_file():
            data = json.loads(path.read_text(encoding="utf-8"))
            runs[arm] = {**data, "condition": arm, "_file": str(path)}
            if arm != "P" and "metrics" not in data:
                runs[arm]["metrics"] = metrics(data["apps"], arm)
    return runs


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--dir", type=Path, default=DIR)
    parser.add_argument("--split", default="eval")
    parser.add_argument("--file", action="append", help="ARM=PATH, another file for one arm")
    parser.add_argument(
        "--common", action="store_true", help="count only applications present in every file"
    )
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
