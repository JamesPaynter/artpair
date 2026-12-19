"""One table for all four arms: A and B (Savant), C and D (Codex), from eval-format files.

python scripts/arms_table.py [--dir results/2026-12-19] [--split eval] [--out <dir>/arms.md]
                             [--file A=results/2026-12-19/A-interim.json] [--common]

Reads <dir>/<arm>-<split>.json for each arm that exists, or the file given with --file. With
--common only the applications present in every file are counted, so arms run on different
subsets compare on the same applications. The rows are summary.md's rows from
obf.eval, with the context and cost rows adjusted for C and D, plus wall seconds per
application, retries, void runs and, for D, the median number of patent files opened. Every
cell is computed from the files. obf/eval.py is not edited.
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
    "A": "A: Savant, whole corpus",
    "B": "B: Savant, top 40 by retrieval",
    "C": "C: Codex model, same 40",
    "D": "D: Codex agent, corpus as files",
}
CODEX = ("C", "D")
CONTEXT_ROWS = ("Both truth refs in context", "At least one truth ref in context")
CONTEXT_KEYS = dict(zip(CONTEXT_ROWS, ("retrievable", "single_retrievable"), strict=True))


def _median(data: dict, key: str) -> str:
    values = [a[key] for a in data["apps"] if a.get(key) is not None]
    return f"{statistics.median(values):,.0f}" if values else "-"


def _total_seconds(data: dict) -> str:
    values = [a["seconds"] for a in data["apps"] if a.get("seconds") is not None]
    return f"{sum(values):,.0f}" if values else "-"


def _codex_only(fn: Callable[[dict], str]) -> Callable[[dict], str]:
    return lambda d: fn(d) if d["condition"] in CODEX else "-"


def _context(label: str) -> Callable[[dict], str]:
    key = CONTEXT_KEYS[label]
    return lambda d: _frac(d, key) if d["condition"] in ("B", "C") else "all"


def _cost(fn: Callable[[dict], str]) -> Callable[[dict], str]:
    return lambda d: "subscription, not comparable" if d["condition"] in CODEX else fn(d)


EXTRA = (
    ("Model", lambda d: str(d.get("model") or "-")),
    ("Out-of-context citations (dropped)", lambda d: str(d["metrics"].get("out_of_context", 0))),
    ("Wall seconds per application (median)", lambda d: _median(d, "seconds")),
    ("Wall seconds, all applications", _total_seconds),
    ("Runs retried after a time or rate limit", _codex_only(
        lambda d: str(sum(a.get("attempts", 1) > 1 for a in d["apps"])))),
    ("Runs void (named a path outside their folder)", _codex_only(
        lambda d: str(sum(bool(a.get("void")) for a in d["apps"])))),
    ("Patent files opened per application (median)", lambda d: (
        _median(d, "files_opened") if d["condition"] == "D" else "-")),
)  # fmt: skip


def rows() -> list[tuple[str, Callable[[dict], str]]]:
    """summary.md's rows in its order, adjusted for the Codex arms, then the extra rows."""
    out = []
    for label, cell in ROWS:
        if label in CONTEXT_ROWS:
            cell = _context(label)
        elif label == "Cost":
            cell = _cost(cell)
        out.append((label, cell))
    return out + list(EXTRA)


def compare(runs: dict[str, dict]) -> list[str]:
    """Plain-words comparison of the agent (D) with the whole-corpus arm (A), from the files."""
    if not {"A", "D"} <= runs.keys():
        return []
    lines = []
    for key, what in (("single_hit@3", "at least one of the examiner's two references"),
                      ("pair_hit@3", "the examiner's exact pair")):  # fmt: skip
        a, d = (sum(x[key] for x in runs[arm]["apps"]) for arm in "AD")
        na, nd = len(runs["A"]["apps"]), len(runs["D"]["apps"])
        word = "more often than" if d / nd > a / na else "less often than"
        word = "as often as" if d / nd == a / na else word
        lines.append(
            f"- In its top three, the Codex agent (D) found {what} for {d} of {nd} applications, "
            f"{word} the whole-corpus arm (A), {a} of {na}."
        )
    return lines


NOTES = [
    "- C and D ran on a ChatGPT subscription through the Codex CLI, so their dollar cost is not",
    "  comparable with Savant's. Wall time and tokens are reported instead.",
    "- Stage 2 quoting was not run on C or D. verified_rate here is the stage 1 figure for every arm.",
    "- Any model here may recall a granted patent and the art cited against it from training. The",
    "  out-of-context rule drops citations to patents that were not supplied, for every arm, and",
    "  Codex ran with the network off.",
    "- Files opened (D): distinct corpus/US<number>.txt files named in the commands the agent ran.",
    "  A search over the whole folder does not count as opening a file.",
    "- Void: a Codex run whose event log names a path outside its own folder is void and scored",
    "  as a miss.",
    "- Not run: a retrieval arm at arm A's cost, and a regular model at its own maximum context.",
]


def table(runs: dict[str, dict], split: str) -> str:
    """The markdown page: sources, the table, the comparison and the notes."""
    arms = [arm for arm in ARMS if arm in runs]
    lines = [f"# ArtPair arms, {split} split", "", "Generated by `scripts/arms_table.py` from:", ""]
    for arm in arms:
        d = runs[arm]
        lines.append(
            f"- {arm}: {d['_file']}, {d.get('model')} at effort {d.get('effort')}, corpus SHA-256 "
            f"{str(d.get('corpus_sha256'))[:16]}"
        )
    lines += ["", "| Metric | " + " | ".join(ARMS[a] for a in arms) + " |"]
    lines.append("| --- |" + " --- |" * len(arms))
    for label, cell in rows():
        lines.append(f"| {label} | " + " | ".join(cell(runs[a]) for a in arms) + " |")
    found = compare(runs)
    if found:
        lines += ["", "## In plain words", "", *found]
    return "\n".join(lines + ["", "## Notes", "", *NOTES]) + "\n"


def restrict(runs: dict[str, dict]) -> list[str]:
    """Keep only the applications present in every file, in place, and recompute metrics."""
    keep = set.intersection(*({a["app_id"] for a in d["apps"]} for d in runs.values()))
    for arm, d in runs.items():
        apps = [a for a in d["apps"] if a["app_id"] in keep]
        runs[arm] = {**d, "apps": apps, "metrics": metrics(apps, d["condition"])}
    return sorted(keep)


def load(args: argparse.Namespace) -> dict[str, dict]:
    """{arm: eval file} from <dir>/<arm>-<split>.json, or the paths given with --file."""
    paths = {arm: args.dir / f"{arm}-{args.split}.json" for arm in ARMS}
    for item in args.file or []:
        arm, _, path = item.partition("=")
        if arm not in ARMS or not path:
            raise SystemExit(f"--file takes ARM=PATH with ARM one of {', '.join(ARMS)}: {item}")
        paths[arm] = Path(path)
    return {
        arm: {**json.loads(path.read_text(encoding="utf-8")), "_file": str(path)}
        for arm, path in paths.items()
        if path.is_file()
    }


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
        scope = (
            f"Counted over the {len(keep)} applications present in every file: {', '.join(keep)}."
        )
    text = table(runs, args.split)
    if scope:
        text = text.replace("\n\n| Metric", f"\n\n{scope}\n\n| Metric", 1)
    out = args.out or args.dir / "arms.md"
    out.write_text(text, encoding="utf-8")
    print(f"Wrote {out} with arms {', '.join(runs)}")


if __name__ == "__main__":
    main()
