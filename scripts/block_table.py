"""Pairs that block the claim, per arm, from stage 2 files (*.requote.json from obf.requote).

python scripts/block_table.py --arm NAME FILE [--arm NAME FILE ...] [--common] [--top N]
                              [--reach B_FILE] [--out results/blocks.md]

--top N counts only each application's first N checked pairs, for a like-for-like comparison
when one arm returned more pairs than another. --pool adds one --reach row for several arms together, counting each
application's pair once. --reach takes the retriever arm's file
(`retrieved` per application) and splits each arm's blocking pairs by how many of their two
patents were among that application's 40: pairs with a patent outside could not have been
proposed by the retriever route.

A pair blocks the claim when stage 2 gave every claim element an exact quote, verified against
the patent text, from one of the pair's two patents: `verified_v2` is true on a combination
whose stage 2 call returned. A combination whose stage 2 call failed (`error_v2`) keeps its
stage 1 flags in the file, so it cannot block. Every cell is computed from the files.
Standard library only.
"""

import argparse
import json
import sys
from collections.abc import Callable, Sequence
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from compare_runs import frac, ids, load_run, mcnemar, restrict_arms, write  # noqa: E402

OUT = Path("results/blocks.md")
TOP = 3


LIMIT: list[int | None] = [None]  # --top: pairs per application, None for all
NOTE: list[str] = []  # --note: a sentence added after the counting rules
EXAMINER: dict[str, set[str]] = {}  # --truth: the examiner's two patents per application


def checked(record: dict) -> list[dict]:
    """The combinations stage 2 was asked about, in rank order, cut at --top."""
    combos = [c for c in record.get("combinations", []) if "verified_v2" in c]
    return sorted(combos, key=lambda c: c["rank"])[: LIMIT[0]]


def returned(record: dict) -> list[dict]:
    """Checked combinations whose stage 2 call came back."""
    return [c for c in checked(record) if "error_v2" not in c]


def blocks(combo: dict) -> bool:
    return combo.get("verified_v2") is True and "error_v2" not in combo


def blocked(record: dict) -> bool:
    """At least one blocking pair among the application's top three checked pairs."""
    return any(blocks(c) for c in checked(record)[:TOP])


def _elements(apps: list[dict]) -> str:
    combos = [c for a in apps for c in returned(a)]
    total = sum(len(c["element_map_v2"]) for c in combos)
    none = sum(c["not_disclosed"] for c in combos)
    return frac(total - none, total)


def _quotes(apps: list[dict]) -> str:
    given = [
        e
        for a in apps
        for c in returned(a)
        for e in c["element_map_v2"]
        if e["ref"].lower() != "none"
    ]
    return frac(sum(e["verified"] for e in given), len(given))


def _cost(apps: list[dict]) -> str:
    spent = sum(c.get("cost_usd_v2", 0) for a in apps for c in returned(a))
    return f"${spent:.2f}"


Cell = Callable[[list[dict]], str]
ROWS: tuple[tuple[str, Cell], ...] = (
    ("Applications", lambda apps: str(len(apps))),
    ("Applications with no pair to check", lambda apps: str(sum(not checked(a) for a in apps))),
    ("Pairs checked by stage 2", lambda apps: str(sum(len(checked(a)) for a in apps))),
    (
        "Stage 2 calls failed (cannot block)",
        lambda apps: str(sum(len(checked(a)) - len(returned(a)) for a in apps)),
    ),
    (
        "**Pairs that block the claim**",
        lambda apps: frac(
            sum(blocks(c) for a in apps for c in checked(a)), sum(len(checked(a)) for a in apps)
        ),
    ),
    (
        "**Applications with a blocking pair in their top 3**",
        lambda apps: frac(sum(blocked(a) for a in apps), len(apps)),
    ),
    ("Claim elements disclosed (returned calls)", _elements),
    ("Stage 2 quotes that verify", _quotes),
    ("Stage 2 cost", _cost),
)


def grid_cell(record: dict | None) -> str:
    if record is None:
        return "-"
    pairs = checked(record)
    if not pairs:
        return "no pair"
    failed = len(pairs) - len(returned(record))
    note = f", {failed} failed" if failed else ""
    return f"{sum(blocks(c) for c in pairs)}/{len(pairs)} block{note}"


def tests(arms: list[tuple[str, dict]]) -> list[str]:
    """Exact McNemar test per pair of arms on 'has a blocking pair in its top 3'."""
    lines = []
    for i, (name_i, data_i) in enumerate(arms):
        for name_j, data_j in arms[i + 1 :]:
            a = {r["app_id"]: r for r in data_i["apps"]}
            b = {r["app_id"]: r for r in data_j["apps"]}
            common = sorted(a.keys() & b.keys())
            only_i = [x for x in common if blocked(a[x]) and not blocked(b[x])]
            only_j = [x for x in common if blocked(b[x]) and not blocked(a[x])]
            p = mcnemar(len(only_i), len(only_j))
            verdict = "cannot be told apart" if p >= 0.05 else "unlikely to be chance"
            short_i, short_j = tag(name_i), tag(name_j)
            lines.append(
                f"- {short_i} against {short_j}: {short_i} only {ids(only_i)}; {short_j} only"
                f" {ids(only_j)}. {'p < 0.01' if p < 0.01 else f'p = {p:.2f}'}, {verdict} at n = {len(common)}."
            )
    return lines


def tag(name: str) -> str:
    return name.split(":")[0].strip()


def pooled(rows: list[tuple[str, list]], pool: Sequence[str]) -> tuple[str, list]:
    """One row for several arms together: each application's pair counted once."""
    unknown = set(pool) - {tag(name) for name, _ in rows}
    if unknown:
        raise SystemExit(f"--pool names no --arm: {', '.join(sorted(unknown))}")
    seen: dict = {}
    for name, pairs in rows:
        if tag(name) in pool:
            for app, c in pairs:
                seen.setdefault((app, frozenset((c["ref_a"], c["ref_b"]))), (app, c))
    return f"{' + '.join(pool)} together, distinct pairs", list(seen.values())


def reach(
    arms: list[tuple[str, dict]], retriever: dict, pool: Sequence[str] = (), short: bool = False
) -> list[str]:
    """Each arm's blocking pairs, by how many of their patents were in the retriever's 40."""
    forty = {r["app_id"]: set(r["retrieved"]) for r in retriever["apps"]}
    head = (
        ["Blocking pairs with a patent outside the retriever's 40 for the same application:"]
        if short
        else [
            "## Blocking pairs the retriever route can't reach",
            "",
            "For each blocking pair, how many of its two patents were among the 40 the embedding"
            " retriever returned for the same application (`retrieved`). A pair with a patent"
            " outside the 40 could not have been proposed by the retriever route.",
        ]
    )
    lines = [
        "",
        *head,
        "",
        "| Arm | Blocking pairs | Both in the 40 | One outside | Both outside | At least one outside |"
        + (" Contains an examiner patent |" if EXAMINER else ""),
        "| --- | --- | --- | --- | --- | --- |" + (" --- |" if EXAMINER else ""),
    ]
    rows = [
        (name, [(a["app_id"], c) for a in d["apps"] for c in checked(a) if blocks(c)])
        for name, d in arms
    ]
    if pool:
        rows.append(pooled(rows, pool))
    for name, pairs in rows:
        missing = sorted({app for app, _ in pairs if app not in forty})
        if missing:
            raise SystemExit(f"No retrieved 40 for {', '.join(missing)} in the --reach file")
        inside = [len({c["ref_a"], c["ref_b"]} & forty[app]) for app, c in pairs]
        n = len(pairs)
        counts = [inside.count(2), inside.count(1), inside.count(0)]
        cells = [frac(k, n) for k in (*counts, counts[1] + counts[2])]
        if EXAMINER:
            cited = [bool({c["ref_a"], c["ref_b"]} & EXAMINER.get(app, set())) for app, c in pairs]
            cells.append(frac(sum(cited), n))
        lines.append(f"| {name} | {n} | " + " | ".join(cells) + " |")
    return lines


def report(
    arms: list[tuple[str, dict]],
    files: list[Path],
    dropped: list[str] | None,
    retriever: dict | None = None,
    pool: Sequence[str] = (),
) -> str:
    counts = {len(data["apps"]) for _, data in arms}
    n = (
        f"**n = {next(iter(counts))}** applications, the same ones for every arm"
        if len(counts) == 1
        else "**The arms cover different numbers of applications.** Rerun with `--common`"
    )
    lines = [
        "# Pairs that block the claim",
        "",
        "Generated by `python scripts/block_table.py` from "
        + ", ".join(f"`{f}`" for f in files)
        + ". Every cell is computed from those files.",
        "",
        n + (" (`--common`)." if dropped is not None else "."),
        "",
        (
            f"Each application's first {LIMIT[0]} checked pairs only (`--top {LIMIT[0]}`)."
            if LIMIT[0]
            else "All checked pairs of each application."
        ),
        "",
        "A pair blocks the claim when stage 2 (`obf.requote`) gave every claim element an exact"
        " quote, verified against the patent text, from one of the pair's two patents. A pair"
        " whose stage 2 call failed cannot block. Each arm ran once at temperature 1. "
        + " ".join([RULES, *NOTE]),
        "",
        *metric_table(arms),
    ]
    if dropped:
        lines += ["", "Dropped by `--common`:", "", *dropped]
    if retriever is not None:
        lines += reach(arms, retriever, pool)
    paired = tests(arms)
    head = [
        "",
        "## Paired tests",
        "",
        "Exact McNemar, on having a blocking pair in the top 3. " + uncorrected(len(paired)),
        "",
    ]
    return "\n".join(lines + grid(arms) + head + paired) + "\n"


def uncorrected(n: int) -> str:
    """The caveat for n paired tests read one at a time."""
    return (
        f"Each p is for its own test and is not corrected for the {n} tests in this file;"
        " at that many tests, one or two p values under 0.05 can come from chance alone."
    )


def grid(arms: list[tuple[str, dict]]) -> list[str]:
    by_arm = [{r["app_id"]: r for r in data["apps"]} for _, data in arms]
    lines = [
        "",
        "## Per application",
        "",
        "`k/m block`: k of the m pairs stage 2 checked block the claim.",
        "",
        "| Application | " + " | ".join(name for name, _ in arms) + " |",
        "| --- |" + " --- |" * len(arms),
    ]
    for app_id in sorted(set().union(*by_arm)):
        lines.append(f"| {app_id} | " + " | ".join(grid_cell(r.get(app_id)) for r in by_arm) + " |")
    return lines


RULES = (
    "Counting rules: an application in the file with no pair to check stays in and has no"
    " blocking pair. A pair whose stage 2 call failed counts as checked and not blocking."
)


def metric_table(arms: list[tuple[str, dict]]) -> list[str]:
    return [
        "| Metric | " + " | ".join(name for name, _ in arms) + " |",
        "| --- |" + " --- |" * len(arms),
        *(
            f"| {label} | " + " | ".join(cell(d["apps"]) for _, d in arms) + " |"
            for label, cell in ROWS
        ),
    ]


def each_report(
    arms: list[tuple[str, dict]],
    files: list[Path],
    each: Sequence[str],
    against: Sequence[str],
    retriever: dict | None = None,
) -> str:
    """One same-applications table per item of `each` ("PP", or "PP+D" for two routes),
    beside the arms in `against`."""
    by_tag = {tag(name): (name, data) for name, data in arms}
    unknown = ({x for item in each for x in item.split("+")} | set(against)) - by_tag.keys()
    if unknown:
        raise SystemExit(f"--each/--against name no --arm: {', '.join(sorted(unknown))}")
    lines = [
        "# Pairs that block the claim, each route on its own applications",
        "",
        "Generated by `python scripts/block_table.py` from "
        + ", ".join(f"`{f}`" for f in files)
        + ". Every cell is computed from those files.",
        "",
        "Each section puts the routes it names beside " + " and ".join(against) + " on only the"
        " applications present in all of their files (`--common`), and counts "
        + (f"each application's first {LIMIT[0]} checked pairs." if LIMIT[0] else "all pairs.")
        + " A pair blocks the claim when stage 2 gave every claim element an exact quote,"
        " verified against the patent text, from one of its two patents. "
        + " ".join([RULES, *NOTE]),
        "",
        "Paired tests (exact McNemar, on having a blocking pair in the top 3), per section:",
        "",
    ]
    sections: list[str] = []
    for route in each:
        first, *more = route.split("+")
        group = [by_tag[x] for x in (first, *more, *against)]
        dropped = restrict_arms(group)
        paired = tests(group)
        rest = " and ".join(against)
        lines.append(f"- {' against '.join([first, *more])}: {summary(paired)}")
        sections += [
            f"## {first} against "
            + (f"{', '.join(more)} (and {', '.join(against)})" if more else rest),
            "",
            f"**n = {len(group[0][1]['apps'])}** applications.",
            "",
            *metric_table(group),
            "",
            "Paired tests, on having a blocking pair in the top 3:",
            "",
            *paired,
            "",
        ]
        if retriever is not None:
            sections += [*reach(group, retriever, short=True)[1:], ""]
        if dropped:
            sections += [f"Left out: {len(dropped)} applications not in every file.", ""]
    count = sum(line.startswith("- ") and " against " in line for line in sections)
    lines += ["", uncorrected(count)]
    return "\n".join([*lines, "", *sections]).rstrip("\n") + "\n"


def summary(paired: list[str]) -> str:
    """One plain line for a section's paired tests."""
    apart = sum("cannot be told apart" in line for line in paired)
    if apart == len(paired):
        return f"all {len(paired)} paired tests say the arms cannot be told apart at this n."
    low = [
        line[2:].split(":")[0] + " (" + "p " + line.split(". p ")[1].split(",")[0] + ")"
        for line in paired
        if "cannot be told apart" not in line
    ]
    return f"p under 0.05 for {', '.join(low)}; the other {apart} cannot be told apart at this n."


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.partition("\n")[0])
    parser.add_argument("--arm", nargs=2, action="append", required=True, metavar=("NAME", "FILE"))
    parser.add_argument("--common", action="store_true", help="only applications in every file")
    parser.add_argument("--top", type=int, help="only each application's first N checked pairs")
    parser.add_argument("--reach", type=Path, help="the retriever arm's file, with `retrieved`")
    parser.add_argument(
        "--pool", nargs="+", default=[], metavar="ARM", help="arms (labels before ':') to pool"
    )
    parser.add_argument("--each", nargs="+", default=[], metavar="ARM", help="one table per arm")
    parser.add_argument("--against", nargs="+", default=[], metavar="ARM", help="beside --each")
    parser.add_argument("--note", help="a sentence added after the counting rules")
    parser.add_argument("--truth", type=Path, help="data/truth.json, for the examiner column")
    parser.add_argument("--out", type=Path, default=OUT)
    args = parser.parse_args(argv)
    if args.top is not None and args.top < 1:
        parser.error("--top must be at least 1")
    LIMIT[0] = args.top
    NOTE[:] = [args.note] if args.note else []
    EXAMINER.clear()
    if args.truth:
        truth = json.loads(args.truth.read_text(encoding="utf-8"))
        EXAMINER.update({t["app_id"]: set(map(str, t["refs"])) for t in truth})
    files = [Path(f) for _, f in args.arm]
    loaded = load_run({str(i): f for i, f in enumerate(files)})
    arms = [(name, loaded[str(i)]) for i, (name, _) in enumerate(args.arm)]
    if args.each:
        retriever = load_run({"r": args.reach})["r"] if args.reach else None
        write(each_report(arms, files, args.each, args.against, retriever), args.out)
        return
    dropped = restrict_arms(arms) if args.common else None
    retriever = load_run({"r": args.reach})["r"] if args.reach else None
    write(report(arms, files, dropped, retriever, args.pool), args.out)


if __name__ == "__main__":
    main()
