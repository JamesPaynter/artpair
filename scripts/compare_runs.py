"""Compare two runs of both arms, for example the shallow 16 Dec run against the deep 19 Dec run.

python scripts/compare_runs.py [--old results/2026-12-16] [--new results/2026-12-19]
                               [--new-a FILE] [--new-b FILE] [--common]
                               [--out results/compare.md]
                               [--names "16 Dec, shallow" "19 Dec, deep"]

python scripts/compare_runs.py --arm NAME FILE [--arm NAME FILE ...] [--common]
                               [--pipeline TARGET SEARCH] [--out FILE]

Two runs: each folder must hold A-eval.json and B-eval.json as obf.eval writes them, unless
--new-a or --new-b points an arm of the new run at another eval-format file, such as an
interim with fewer applications.

Arms: each --arm is one eval-format file, shown side by side on the same applications. An arm
whose records carry `retrieved` (the patents sent to the picker) gets "examiner references in
the 40 sent", computed from `truth` and `retrieved` exactly as obf.eval computes B's
retrievable and single_retrievable.

--common keeps only the applications present in every file. Every cell in the output is
computed from the files. Standard library only.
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


def load_run(paths: dict[str, Path]) -> dict[str, dict]:
    """{arm: eval file}. Stops with a message when a file is missing."""
    missing = [str(p) for p in paths.values() if not p.is_file()]
    if missing:
        raise SystemExit(
            f"Not there yet: {', '.join(missing)}. Lane 1 copies the eval files into results/"
            " when a run finishes. Nothing was written."
        )
    return {arm: json.loads(path.read_text(encoding="utf-8")) for arm, path in paths.items()}


def restrict(*runs: dict[str, dict]) -> list[str]:
    """Keep only the applications present in every file, in place. Returns their ids."""
    sets = [{a["app_id"] for a in run[arm]["apps"]} for run in runs for arm in ARMS]
    keep = set.intersection(*sets)
    for run in runs:
        for arm in ARMS:
            run[arm] = {**run[arm], "apps": [a for a in run[arm]["apps"] if a["app_id"] in keep]}
    return sorted(keep)


def coverage(old: dict, new: dict, names: tuple[str, str], scope: list[str] | None) -> str:
    """One sentence on which applications the counts cover."""
    if scope is not None:
        return f"With `--common`: only the {len(scope)} applications present in all four files."
    counts = {
        f"{name} {arm}": len(run[arm]["apps"])
        for run, name in ((old, names[0]), (new, names[1]))
        for arm in ARMS
    }
    if len(set(counts.values())) == 1:
        return f"All four files cover the same {next(iter(counts.values()))} applications."
    listed = ", ".join(f"{k} {v}" for k, v in counts.items())
    return (
        f"**The files cover different numbers of applications ({listed}).** Rates in one"
        " column are not comparable with the other. Rerun with `--common`."
    )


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


CELLS = {label: cell for label, cell, _ in ROWS}


def sent_slice(record: dict) -> list[str] | None:
    """The patents an arm put before its picker: `retrieved` (B, S) or the top 40 of `ranked`
    (P). None for a whole-corpus arm."""
    if "retrieved" in record:
        return record["retrieved"]
    if "ranked" in record:
        return record["ranked"][:40]
    return None


def in_sent(apps: list[dict], both: bool) -> str:
    """Examiner references among the 40 sent or picked, as obf.eval scores B."""
    slices = [sent_slice(a) for a in apps]
    if all(s is None for s in slices):
        return "whole corpus"
    k = 0
    for record, chosen in zip(apps, slices, strict=True):
        found = set(record["truth"]) & set(chosen or ())
        k += len(found) == len(set(record["truth"])) if both else bool(found)
    return frac(k, len(apps))


def needs(key: str, cell: Cell) -> Cell:
    """'-' for an arm whose records never carry `key`, instead of a misleading zero."""
    return lambda apps: cell(apps) if any(key in a for a in apps) else "-"


def _sum(key: str) -> Cell:
    return lambda apps: str(total(apps, key))


ARM_ROWS: tuple[tuple[str, Cell], ...] = (
    ("Applications", CELLS["Applications"]),
    ("Both examiner references in the 40 sent", lambda apps: in_sent(apps, True)),
    ("At least one examiner reference in the 40 sent", lambda apps: in_sent(apps, False)),
    ("single_hit@3", needs("single_hit@3", CELLS["single_hit@3"])),
    ("pair_hit@3", needs("pair_hit@3", CELLS["pair_hit@3"])),
    (
        "verified_rate (combinations)",
        needs("n_combinations", CELLS["verified_rate (combinations)"]),
    ),
    ("Failed calls (scored as misses)", CELLS["Failed calls (scored as misses)"]),
    ("out_of_context (dropped)", needs("out_of_context", _sum("out_of_context"))),
    ("date_violations (dropped)", needs("date_violations", _sum("date_violations"))),
    ("Picks outside the corpus (dropped)", needs("out_of_corpus", _sum("out_of_corpus"))),
    ("Late-filed picks (dropped)", needs("late_filed", _sum("late_filed"))),
    ("Billed input tokens (cached)", needs("usage", CELLS["Billed input tokens (cached)"])),
    ("Output tokens", needs("usage", CELLS["Output tokens"])),
    ("Cost", needs("cost_usd", _cost)),
    ("Median seconds per call", needs("seconds", _seconds)),
)


def ids(apps: Sequence[str]) -> str:
    return f"{len(apps)} ({', '.join(apps)})" if apps else "0"


def sha(data: dict) -> str:
    value = data.get("corpus_sha256")
    return f"`{value[:8]}…`" if value else "-"


def arm_table(arm: str, old: dict, new: dict, names: tuple[str, str]) -> list[str]:
    """One arm, old run against new run, one row per metric."""
    lines = [
        f"### {arm}: {ARMS[arm]}",
        "",
        f"| Metric | {names[0]} | {names[1]} |",
        "| --- | --- | --- |",
        f"| Corpus SHA-256 | {sha(old)} | {sha(new)} |",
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
    files: list[Path],
    names: tuple[str, str],
    scope: list[str] | None = None,
) -> str:
    """The whole comparison as Markdown."""
    lines = [
        "# Run comparison",
        "",
        "Generated by `python scripts/compare_runs.py` from "
        + ", ".join(f"`{f}`" for f in files)
        + ". Every cell is computed from those files.",
        "",
        coverage(old, new, names, scope),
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


def restrict_arms(arms: list[tuple[str, dict]]) -> list[str]:
    """Keep only the applications present in every arm's file, in place. Returns a line per
    application dropped, naming the arms that lack it (a failed pick call writes no record)."""
    sets = {name: {a["app_id"] for a in data["apps"]} for name, data in arms}
    keep = set.intersection(*sets.values())
    for i, (name, data) in enumerate(arms):
        arms[i] = (name, {**data, "apps": [a for a in data["apps"] if a["app_id"] in keep]})
    dropped = sorted(set.union(*sets.values()) - keep)
    return [
        f"- {x}: not in {', '.join(n for n, got in sets.items() if x not in got)}" for x in dropped
    ]


def grid_cell(record: dict | None) -> str:
    """One application under one arm: references in the 40, then what the picker found."""
    if record is None:
        return "-"
    found = "failed" if "error" in record else "miss"
    if record.get("pair_hit@3"):
        found = "pair"
    elif record.get("single_hit@3"):
        found = "ref"
    chosen = sent_slice(record)
    if chosen is None:
        return found
    return f"{len(set(record['truth']) & set(chosen))}/2 in 40, {found}"


def arm_tests(arms: list[tuple[str, dict]]) -> list[str]:
    """Exact McNemar test for each pair of arms, per application."""
    lines = []
    for i, (name_i, data_i) in enumerate(arms):
        for name_j, data_j in arms[i + 1 :]:
            a = {r["app_id"]: r for r in data_i["apps"]}
            b = {r["app_id"]: r for r in data_j["apps"]}
            common = sorted(a.keys() & b.keys())
            tests = [("single_hit@3", lambda r: bool(r.get("single_hit@3")))]
            if all(sent_slice(r) is not None for r in [*a.values(), *b.values()]):
                tests.append(
                    ("at least one in the 40", lambda r: bool(set(r["truth"]) & set(sent_slice(r))))
                )
            for label, test in tests:
                only_i = [x for x in common if test(a[x]) and not test(b[x])]
                only_j = [x for x in common if test(b[x]) and not test(a[x])]
                p = mcnemar(len(only_i), len(only_j))
                verdict = "cannot be told apart" if p >= 0.05 else "unlikely to be chance"
                lines.append(
                    f"- {label}, {name_i} against {name_j}: {name_i} only {ids(only_i)};"
                    f" {name_j} only {ids(only_j)}. p = {p:.2f}, {verdict} at n = {len(common)}."
                )
    return lines


def tag(name: str) -> str:
    """The short label before a colon: "S" for "S: picker on Savant's 40"."""
    return name.split(":")[0].strip()


def pipeline_rows(arms: list[tuple[str, dict]], target: str, search: str) -> list[str]:
    """Rows that add the search arm's call to the target arm's, application by application."""
    short = {tag(name): name for name, _ in arms}
    target, search = (short.get(x, x) for x in (target, search))
    data = dict(arms)
    if target not in data or search not in data:
        raise SystemExit(f"--pipeline {target} {search}: both must name an --arm")
    first = {r["app_id"]: r for r in data[search]["apps"]}
    joined = [(r, first[r["app_id"]]) for r in data[target]["apps"] if r["app_id"] in first]
    unmatched = len(data[target]["apps"]) - len(joined)
    tail = f" ({unmatched} without a {tag(search)} record, left out)" if unmatched else ""
    added = [
        {
            "usage": {
                k: used([t, s], k) for k in ("input_tokens", "cached_tokens", "output_tokens")
            },
            "cost_usd": t.get("cost_usd", 0) + s.get("cost_usd", 0),
            **(
                {"seconds": t["seconds"] + s["seconds"]}
                if "seconds" in t and "seconds" in s
                else {}
            ),
        }
        for t, s in joined
    ]
    labels = (
        ("Billed input tokens (cached)", CELLS["Billed input tokens (cached)"]),
        ("Cost", _cost),
        ("Seconds per application, median", _seconds),
    )
    lines = []
    for label, cell in labels:
        cells = [cell(added) + tail if name == target else "-" for name, _ in arms]
        lines.append(f"| {label}, {tag(search)} + {tag(target)} | " + " | ".join(cells) + " |")
    return lines


def arms_report(
    arms: list[tuple[str, dict]],
    files: list[Path],
    dropped: list[str] | None,
    pipeline: tuple[str, str] | None = None,
) -> str:
    """Several arms side by side on the same applications, with a per-application grid."""
    counts = {len(data["apps"]) for _, data in arms}
    names = [name for name, _ in arms]
    lines = [
        "# Arms compared",
        "",
        "Generated by `python scripts/compare_runs.py` from "
        + ", ".join(f"`{f}`" for f in files)
        + ". Every cell is computed from those files.",
        "",
        (
            f"**n = {next(iter(counts))}** applications, the same ones for every arm"
            if len(counts) == 1
            else "**The arms cover different numbers of applications.** Rerun with `--common`"
        )
        + (" (`--common`)." if dropped is not None else "."),
        "",
        *ARMS_NOTE,
        "",
        "| Metric | " + " | ".join(names) + " |",
        "| --- |" + " --- |" * len(arms),
    ]
    for label, cell in ARM_ROWS:
        lines.append(f"| {label} | " + " | ".join(cell(data["apps"]) for _, data in arms) + " |")
    if pipeline:
        lines += pipeline_rows(arms, *pipeline)
    if dropped:
        lines += ["", "Dropped by `--common`:", "", *dropped]
    return "\n".join(lines + grid(arms) + ["", "## Paired tests", "", *arm_tests(arms)]) + "\n"


ARMS_NOTE = (
    '"In the 40 sent": the examiner\'s references among the patents an arm put before its'
    " picker (`retrieved`, or the top 40 of a `ranked` list), scored as obf.eval scores"
    " retrieval. `single_hit@3`: an examiner reference in a top-three pair. `pair_hit@3`: the"
    " exact pair. For an arm with a `ranked` list, those two score the pairs its request named,"
    ' which carry no quotes. "-": the arm\'s records do not have that field. Each arm ran once'
    " at temperature 1.",
)


def grid(arms: list[tuple[str, dict]]) -> list[str]:
    """Per-application table: one row per application, one column per arm."""
    names = [name for name, _ in arms]
    by_arm = [{r["app_id"]: r for r in data["apps"]} for _, data in arms]
    lines = [
        "",
        "## Per application",
        "",
        "`k/2 in 40`: examiner references among the 40. `ref`: one in a top-three pair."
        " `pair`: the exact pair.",
        "",
        "| Application | Examiner pair | " + " | ".join(names) + " |",
        "| --- | --- |" + " --- |" * len(arms),
    ]
    for app_id in sorted(set().union(*by_arm)):
        truth = next(r[app_id]["truth"] for r in by_arm if app_id in r)
        cells = " | ".join(grid_cell(r.get(app_id)) for r in by_arm)
        lines.append(f"| {app_id} | {' + '.join(truth)} | {cells} |")
    return lines


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.partition("\n")[0])
    parser.add_argument("--old", type=Path, default=OLD)
    parser.add_argument("--new", type=Path, default=NEW)
    parser.add_argument("--new-a", type=Path, help="eval file for arm A of the new run")
    parser.add_argument("--new-b", type=Path, help="eval file for arm B of the new run")
    parser.add_argument(
        "--common", action="store_true", help="count only applications in all four files"
    )
    parser.add_argument(
        "--arm", nargs=2, action="append", metavar=("NAME", "FILE"), help="one arm's eval file"
    )
    parser.add_argument(
        "--pipeline",
        nargs=2,
        metavar=("TARGET", "SEARCH"),
        help="add arm SEARCH's call to arm TARGET's, per application (S P)",
    )
    parser.add_argument("--out", type=Path, default=OUT)
    parser.add_argument(
        "--names", nargs=2, metavar=("OLD", "NEW"), help="column names, default the folder names"
    )
    args = parser.parse_args(argv)
    if args.arm:
        files = [Path(f) for _, f in args.arm]
        loaded = load_run({str(i): f for i, f in enumerate(files)})
        arms = [(name, loaded[str(i)]) for i, (name, _) in enumerate(args.arm)]
        dropped = restrict_arms(arms) if args.common else None
        pipeline = tuple(args.pipeline) if args.pipeline else None
        write(arms_report(arms, files, dropped, pipeline), args.out)
        return
    old_files = {arm: args.old / f"{arm}-eval.json" for arm in ARMS}
    new_files = {
        "A": args.new_a or args.new / "A-eval.json",
        "B": args.new_b or args.new / "B-eval.json",
    }
    old, new = load_run(old_files), load_run(new_files)
    scope = restrict(old, new) if args.common else None
    names = tuple(args.names) if args.names else (args.old.name, args.new.name)
    files = [*old_files.values(), *new_files.values()]
    write(report(old, new, files, names, scope), args.out)


def write(text: str, out: Path) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8")
    print(text, end="")
    print(f"-> {out}")


if __name__ == "__main__":
    main()
