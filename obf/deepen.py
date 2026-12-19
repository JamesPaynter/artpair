"""Rebuild the corpus with deeper descriptions, sized to fill Savant's window.

python -m obf.deepen --desc data/desc_full.jsonl.gz [--target-tokens 3850000]

Reads the shipped data/corpus.jsonl.gz (claims capped at 10,000 characters) and a JSONL of
full description text keyed by publication_number, one row per patent. Every patent gets the
same description cut. The cut is the largest number of characters that keeps the packed
corpus at or under the token target, found by bisection. Nothing about the examiner's
citations enters the choice, so the cut cannot favour the answer.

Writes data/corpus.jsonl, which the loaders prefer over the shipped .gz, and
data/corpus_deep.json with the cut, size and SHA-256.
"""

import argparse
import gzip
import hashlib
import json
import re
from dataclasses import replace
from pathlib import Path

from obf import Patent
from obf.ingest import DATA, _rows, load_corpus
from obf.pack import estimate, pack_subset

SHIPPED = DATA / "corpus.jsonl.gz"
OUT = DATA / "corpus.jsonl"
META = DATA / "corpus_deep.json"
LOW, HIGH = 1_000, 200_000


def load_descriptions(path: Path | str) -> dict[str, str]:
    """{patent number: full description} from rows of publication_number + description."""
    found = {}
    for row in _rows(Path(path)):
        number = re.fullmatch(r"US-0*(\d+)-[AB]\d?", row["publication_number"])
        if not number:
            raise ValueError(f"Unexpected publication number {row['publication_number']!r}")
        if not (row.get("description") or "").strip():
            raise ValueError(f"No description text for {row['publication_number']}")
        found[number[1]] = row["description"]
    return found


def deepen(patents: list[Patent], descriptions: dict[str, str], cut: int) -> list[Patent]:
    missing = [p.pn for p in patents if p.pn not in descriptions]
    if missing:
        raise ValueError(f"{len(missing)} patents have no description row, e.g. {missing[:3]}")
    return [replace(p, description_head=descriptions[p.pn][:cut]) for p in patents]


def fit(patents: list[Patent], descriptions: dict[str, str], target_tokens: int) -> int:
    """Largest uniform cut whose packed corpus estimates at or under target_tokens."""
    low, high = LOW, HIGH
    if estimate(pack_subset(deepen(patents, descriptions, low))) > target_tokens:
        raise SystemExit(f"Even a {low:,}-character cut exceeds {target_tokens:,} tokens")
    while high - low > 50:
        mid = (low + high) // 2
        if estimate(pack_subset(deepen(patents, descriptions, mid))) <= target_tokens:
            low = mid
        else:
            high = mid
    return low


def write(patents: list[Patent], out: Path = OUT) -> None:
    with out.open("w", encoding="utf-8") as stream:
        for p in patents:
            row = {
                "pn": p.pn,
                "kind": p.kind,
                "grant_date": p.grant_date,
                "filing_date": p.filing_date,
                "title": p.title,
                "abstract": p.abstract,
                "claims": list(p.claims),
                "description_head": p.description_head,
                "cpc": list(p.cpc),
                "examiner_cited": p.examiner_cited,
            }
            stream.write(json.dumps(row, ensure_ascii=False) + "\n")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="python -m obf.deepen", description=__doc__.splitlines()[0])
    parser.add_argument("--desc", required=True, help="JSONL(.gz) of publication_number, description")
    parser.add_argument("--target-tokens", type=int, default=3_850_000)
    parser.add_argument("--cut", type=int, default=0, help="fixed cut in characters, skips the fit")
    args = parser.parse_args(argv)
    patents = load_corpus(SHIPPED)
    descriptions = load_descriptions(args.desc)
    cut = args.cut or fit(patents, descriptions, args.target_tokens)
    deep = deepen(patents, descriptions, cut)
    write(deep)
    # Reload through the normal loader so the reported size is what the eval will send.
    text = pack_subset(load_corpus(OUT))
    data = text.encode("utf-8")
    meta = {
        "n_patents": len(deep),
        "description_cut_chars": cut,
        "shortest_description_chars": min(len(d) for d in descriptions.values()),
        "bytes": len(data),
        "token_estimate": estimate(text),
        "sha256": hashlib.sha256(data).hexdigest(),
        "source_corpus_sha256": hashlib.sha256(gzip.decompress(SHIPPED.read_bytes())).hexdigest(),
    }
    META.write_text(json.dumps(meta, indent=1) + "\n")
    print(json.dumps(meta, indent=1))
    print(f"Wrote {OUT} and {META}")


if __name__ == "__main__":
    main()
