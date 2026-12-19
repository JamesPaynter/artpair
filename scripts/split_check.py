"""What splitting the corpus into pieces breaks: blocking pairs, and the examiner's pairs.

python scripts/split_check.py [--arm NAME FILE ...] [--sizes 40 120 300 600] [--out FILE]

The corpus is sorted by patent number and cut into consecutive pieces of N patents; the last
piece holds the remainder. A pair survives a cut when both its patents fall in the same piece,
so a request holding only that piece could still return it.

For each --arm (a stage 2 file from obf.requote), the table counts that arm's pairs that block
the claim (every element quoted and verified, as scripts/block_table.py defines it) which
survive each cut. Below that, as context, the same count for the examiner's own pairs.
Run from the project directory.
"""

import argparse
import json
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from block_table import blocks  # noqa: E402

from obf.ingest import load_corpus, load_truth  # noqa: E402

SIZES = (40, 120, 300, 600)
OUT = Path("results/2026-12-19/split_check.md")


@dataclass(frozen=True)
class Row:
    size: int
    pieces: int
    last: int
    together: int
    pairs: int


def piece_index(order: Sequence[str], size: int) -> dict[str, int]:
    """{patent number: index of its piece} for consecutive pieces of `size` patents."""
    if size < 1:
        raise ValueError(f"Piece size must be positive, got {size}")
    return {pn: i // size for i, pn in enumerate(order)}


def check(order: Sequence[str], pairs: Sequence[tuple[str, str]], size: int) -> Row:
    """Count the pairs whose two references share a piece."""
    piece = piece_index(order, size)
    missing = sorted({pn for pair in pairs for pn in pair} - piece.keys())
    if missing:
        raise ValueError(f"References not in the corpus: {', '.join(missing)}")
    together = sum(piece[a] == piece[b] for a, b in pairs)
    pieces = -(-len(order) // size)
    last = len(order) - (pieces - 1) * size
    return Row(size, pieces, last, together, len(pairs))


def share(k: int, n: int) -> str:
    return f"{k}/{n} ({k / n:.0%})" if n else "-"


def table(rows: Sequence[Row], n_patents: int, split: str) -> list[str]:
    """The examiner's pairs, one row per piece size. Context only."""
    lines = [
        "## Context: the examiner's own pairs",
        "",
        f"For each of the {rows[0].pairs} {split} applications, the examiner cited two"
        " references. The last column counts the applications where both land in the same"
        " piece. This counts what a request could see, not what any arm found.",
        "",
        "| Patents per piece | Pieces | Patents in last piece | Both references in one piece |",
        "| --- | --- | --- | --- |",
    ]
    for r in rows:
        lines.append(f"| {r.size:,} | {r.pieces} | {r.last:,} | {share(r.together, r.pairs)} |")
    return lines


def blocking_pairs(path: Path) -> list[tuple[str, tuple[str, str]]]:
    """(app_id, pair) for every pair that blocks the claim in one stage 2 file."""
    if not path.is_file():
        raise SystemExit(f"Not there yet: {path}. Nothing was written.")
    data = json.loads(path.read_text(encoding="utf-8"))
    return [
        (a["app_id"], (c["ref_a"], c["ref_b"]))
        for a in data["apps"]
        for c in a.get("combinations", [])
        if blocks(c)
    ]


def arm_table(
    name: str, found: list[tuple[str, tuple[str, str]]], order: list[str], sizes: Sequence[int]
) -> list[str]:
    """One arm's blocking pairs that survive each cut, and the applications that keep one."""
    apps = sorted({app for app, _ in found})
    lines = [f"### {name}", ""]
    if not found:
        return lines + ["No pair from this arm blocks the claim, so there is nothing to split.", ""]
    lines += [
        f"{len(found)} blocking pair{'s' * (len(found) != 1)} across {len(apps)}"
        f" application{'s' * (len(apps) != 1)}.",
        "",
        "| Patents per piece | Pieces | Blocking pairs in one piece | Applications keeping a blocking pair |",
        "| --- | --- | --- | --- |",
    ]
    for size in sizes:
        row = check(order, [pair for _, pair in found], size)
        piece = piece_index(order, size)
        kept = {app for app, (a, b) in found if piece[a] == piece[b]}
        lines.append(
            f"| {size:,} | {row.pieces} | {share(row.together, row.pairs)} | {share(len(kept), len(apps))} |"
        )
    return lines + [""]


def run(sizes: Sequence[int], split: str, out: Path, arms: Sequence[tuple[str, Path]] = ()) -> str:
    """Write and return the report: blocking pairs per arm, then the examiner's pairs."""
    order = sorted((p.pn for p in load_corpus()), key=int)
    pairs = [t.refs for t in load_truth() if t.split == split]
    if not pairs:
        raise SystemExit(f"No applications in split {split!r}")
    all_sizes = (*sizes, len(order))
    lines = [
        "# Split check",
        "",
        "Generated by `python scripts/split_check.py` from `data/corpus.jsonl.gz`,"
        " `data/truth.json` and the stage 2 files listed below.",
        "",
        f"The {len(order):,} corpus patents are sorted by patent number and cut into"
        " consecutive pieces of N patents; the last piece holds the remainder. A pair survives"
        " a cut when both its patents fall in the same piece, so a request holding only that"
        " piece could still return it.",
        "",
        "## Pairs that block the claim",
        "",
        "A pair blocks the claim when stage 2 gave every claim element an exact quote, verified"
        " against the patent text, from one of its two patents (`scripts/block_table.py`)."
        " Only blocking pairs are counted here, so these tables are the same whether a failed"
        " stage 2 call is left out or counted as not blocking, and an application with no pair"
        " never enters them.",
        "",
        "Stage 2 files:",
        "",
        *([f"- {name}: `{path}`" for name, path in arms] or ["- none yet"]),
        "",
    ]
    for name, path in arms:
        lines += arm_table(name, blocking_pairs(path), order, all_sizes)
    lines += table([check(order, pairs, size) for size in all_sizes], len(order), split)
    text = "\n".join(lines) + "\n"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8")
    return text


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.partition("\n")[0])
    parser.add_argument("--sizes", type=int, nargs="+", default=list(SIZES))
    parser.add_argument("--split", default="eval")
    parser.add_argument("--out", type=Path, default=OUT)
    parser.add_argument(
        "--arm",
        nargs=2,
        action="append",
        default=[],
        metavar=("NAME", "FILE"),
        help="a stage 2 file (*.requote.json) whose blocking pairs to split",
    )
    args = parser.parse_args(argv)
    arms = [(name, Path(path)) for name, path in args.arm]
    print(run(args.sizes, args.split, args.out, arms), end="")
    print(f"-> {args.out}")


if __name__ == "__main__":
    main()
