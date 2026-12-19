"""Compare two runs of both arms, for example the shallow 16 Dec run against the deep 19 Dec run.

python scripts/compare_runs.py [--old results/2026-12-16] [--new results/2026-12-19]
                               [--out results/compare.md]
                               [--names "16 Dec, shallow" "19 Dec, deep"]

Each folder must hold A-eval.json and B-eval.json as obf.eval writes them. Every cell in the
output is computed from those files. Standard library only.
"""

import argparse
import json
import math
import statistics
from collections.abc import Callable, Sequence
from pathlib import Path

ARMS = {"A": "whole corpus", "B": "top 40 by retrieval"}
OLD = Path("results/2026-12-16")
NEW = Path("results/2026-12-19")
OUT = Path("results/compare.md")


def load_run(folder: Path) -> dict[str, dict]:
    """{arm: eval file} for one run folder. Stops with a message when a file is missing."""
    paths = {arm: folder / f"{arm}-eval.json" for arm in ARMS}
    missing = [str(p) for p in paths.values() if not p.is_file()]
    if missing:
        raise SystemExit(
            f"Not there yet: {', '.join(missing)}. Lane 1 copies A-eval.json and B-eval.json"
            f" into {folder}/ when the run finishes. Nothing was written."
        )
    return {arm: json.loads(path.read_text(encoding="utf-8")) for arm, path in paths.items()}


def frac(k: int, n: int) -> str:
    return f"{k}/{n} ({k / n:.0%})" if n else "-"


def total(apps: list[dict], key: str) -> int:
    return sum(a.get(key, 0) for a in apps)


def used(apps: list[dict], key: str) -> int:
    return sum(a.get("usage", {}).get(key, 0) for a in apps)


def mcnemar(b: int, c: int) -> float:
    """Exact two-sided McNemar p-value from the two discordant counts."""
    n = b + c
    if n == 0:
        return 1.0
    tail = sum(math.comb(n, i) for i in range(min(b, c) + 1)) / 2**n
    return min(1.0, 2 * tail)


def _cost(apps: list[dict]) -> str:
    spent = sum(a.get("cost_usd", 0) for a in apps)
    return f"${spent:.2f} (${spent / len(apps):.3f}/app)" if apps else "-"


def _seconds(apps: list[dict]) -> str:
    times = [a["seconds"] for a in apps if "seconds" in a]
    return f"{statistics.median(times):.0f}" if times else "-"


Cell = Callable[[list[dict]], str]
ROWS: tuple[tuple[str, Cell, str], ...] = (
    ("Applications", lambda apps: str(len(apps)), "AB"),
    ("Failed calls (scored as misses)", lambda apps: str(sum("error" in a for a in apps)), "AB"),
    ("single_hit@3", lambda apps: frac(total(apps, "single_hit@3"), len(apps)), "AB"),
    ("pair_hit@3", lambda apps: frac(total(apps, "pair_hit@3"), len(apps)), "AB"),
    (
        "At least one examiner reference in the 40 sent",
        lambda apps: frac(total(apps, "single_retrievable"), len(apps)),
        "B",
    ),
    (
        "Both examiner references in the 40 sent",
        lambda apps: frac(total(apps, "retrievable"), len(apps)),
        "B",
    ),
    (
        "verified_rate (combinations)",
        lambda apps: frac(total(apps, "n_verified"), total(apps, "n_combinations")),
        "AB",
    ),
    ("out_of_context (dropped)", lambda apps: str(total(apps, "out_of_context")), "AB"),
    ("date_violations (dropped)", lambda apps: str(total(apps, "date_violations")), "AB"),
    (
        "Billed input tokens (cached)",
        lambda apps: f"{used(apps, 'input_tokens'):,} ({used(apps, 'cached_tokens'):,})",
        "AB",
    ),
    ("Output tokens", lambda apps: f"{used(apps, 'output_tokens'):,}", "AB"),
    ("Cost", _cost, "AB"),
    ("Median seconds per call", _seconds, "AB"),
)


def ids(apps: Sequence[str]) -> str:
    return f"{len(apps)} ({', '.join(apps)})" if apps else "0"


def arm_table(arm: str, old: dict, new: dict, names: tuple[str, str]) -> list[str]:
    """One arm, old run against new run, one row per metric."""
    lines = [
        f"### {arm}: {ARMS[arm]}",
        "",
        f"| Metric | {names[0]} | {names[1]} |",
        "| --- | --- | --- |",
        f"| Corpus SHA-256 | `{old['corpus_sha256'][:8]}…` | `{new['corpus_sha256'][:8]}…` |",
    ]
    for label, cell, arms in ROWS:
        if arm in arms:
            lines.append(f"| {label} | {cell(old['apps'])} | {cell(new['apps'])} |")
    return lines + [""]


def changes(arm: str, old: dict, new: dict, names: tuple[str, str]) -> list[str]:
    """Per-application hits gained and lost from the old run to the new one."""
    before = {a["app_id"]: a for a in old["apps"]}
    after = {a["app_id"]: a for a in new["apps"]}
    common = sorted(before.keys() & after.keys())
    lines = [f"### {arm}: {ARMS[arm]}", ""]
    for key in ("single_hit@3", "pair_hit@3"):
        gained = [x for x in common if not before[x][key] and after[x][key]]
        lost = [x for x in common if before[x][key] and not after[x][key]]
        p = mcnemar(len(gained), len(lost))
        lines.append(f"- {key}: gained {ids(gained)}; lost {ids(lost)}. Exact McNemar p = {p:.2f}.")
    if arm == "B":
        same = sum(set(before[x]["retrieved"]) == set(after[x]["retrieved"]) for x in common)
        lines.append(f"- The same 40 patents were sent in both runs for {frac(same, len(common))}.")
    for name, only in (
        (names[0], before.keys() - after.keys()),
        (names[1], after.keys() - before.keys()),
    ):
        if only:
            lines.append(f"- Only in {name}, not compared: {ids(sorted(only))}.")
    return lines + [""]


def overlap(run: dict[str, dict], name: str) -> list[str]:
    """Which arm found an examiner reference for which application, within one run."""
    hit = {arm: {a["app_id"] for a in run[arm]["apps"] if a["single_hit@3"]} for arm in ARMS}
    apps = {a["app_id"] for arm in ARMS for a in run[arm]["apps"]}
    a_only, b_only = sorted(hit["A"] - hit["B"]), sorted(hit["B"] - hit["A"])
    p = mcnemar(len(a_only), len(b_only))
    verdict = (
        f"At n={len(apps)} the arms cannot be told apart on this count."
        if p >= 0.05
        else "The difference is unlikely to be chance within this run, but each arm ran once."
    )
    return [
        f"### {name}",
        "",
        f"- Both arms: {ids(sorted(hit['A'] & hit['B']))}",
        f"- A only: {ids(a_only)}",
        f"- B only: {ids(b_only)}",
        f"- Neither: {len(apps - hit['A'] - hit['B'])}",
        f"- Exact McNemar test on the {len(a_only) + len(b_only)} applications where the arms"
        f" differ: p = {p:.2f}. {verdict}",
        "",
    ]


def report(
    old: dict[str, dict],
    new: dict[str, dict],
    folders: tuple[Path, Path],
    names: tuple[str, str] | None = None,
) -> str:
    """The whole comparison as Markdown. Column names default to the folder names."""
    names = names or (folders[0].name, folders[1].name)
    lines = [
        "# Run comparison",
        "",
        f"Generated by `python scripts/compare_runs.py` from `{folders[0]}/` and `{folders[1]}/`"
        " (A-eval.json and B-eval.json in each). Every cell is computed from those files.",
        "",
        "`single_hit@3`: an examiner reference is in a top-three pair. `pair_hit@3`: both are,"
        " as one pair. Hits do not require verified quotes. Each arm ran once per run at"
        " temperature 1, so there is no run-to-run variance. The p-values are exact McNemar"
        " tests on the applications that changed or differ; with 25 applications, close"
        " counts cannot separate two runs or two arms.",
        "",
        f"## Each arm, {names[0]} against {names[1]}",
        "",
    ]
    for arm in ARMS:
        lines += arm_table(arm, old[arm], new[arm], names)
    lines += [f"## Hits gained and lost, {names[0]} to {names[1]}", ""]
    for arm in ARMS:
        lines += changes(arm, old[arm], new[arm], names)
    lines += ["## A against B on single_hit@3, within each run", ""]
    for run, name in ((old, names[0]), (new, names[1])):
        lines += overlap(run, name)
    return "\n".join(lines).rstrip("\n") + "\n"


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.partition("\n")[0])
    parser.add_argument("--old", type=Path, default=OLD)
    parser.add_argument("--new", type=Path, default=NEW)
    parser.add_argument("--out", type=Path, default=OUT)
    parser.add_argument(
        "--names", nargs=2, metavar=("OLD", "NEW"), help="column names, default the folder names"
    )
    args = parser.parse_args(argv)
    old, new = load_run(args.old), load_run(args.new)
    text = report(old, new, (args.old, args.new), tuple(args.names) if args.names else None)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(text, encoding="utf-8")
    print(text, end="")
    print(f"-> {args.out}")


if __name__ == "__main__":
    main()
