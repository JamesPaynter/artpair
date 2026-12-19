"""Search claims for prior-art pairs and write a self-contained HTML report.

python -m obf.search --from-run runs/eval/A-eval.json --app-id 13330607 [--out report.html]
"""

import argparse
import json
from pathlib import Path

from obf.ingest import load_corpus
from obf.report import render

OUT = Path("runs/search")


def meta_for(record: dict, model: str, sha256: str, n_patents: int, corpus_size: int) -> dict:
    """Report meta for one answered record. `corpus_size` > `n_patents` means a retrieved slice."""
    by_pn = {p.pn: p for p in load_corpus()}
    cited = {pn for c in record["combinations"] for pn in (c["ref_a"], c["ref_b"])}
    cited |= set(record.get("truth", ()))
    meta = {
        "n_patents": n_patents,
        "sha256": sha256,
        "model": model,
        "input_tokens": record["usage"]["input_tokens"],
        "seconds": record["seconds"],
        "cost_usd": record["cost_usd"],
        "refs": {
            pn: {"title": by_pn[pn].title, "filing_date": by_pn[pn].filing_date}
            for pn in sorted(cited)
            if pn in by_pn
        },
    }
    if corpus_size > n_patents:
        meta["retrieved_from"] = corpus_size
    return meta


def from_run(path: Path, app_id: str) -> tuple[dict, dict]:
    """Record and meta for one application of a saved eval file. No API call.

    The SHA-256 and model come from the run file, tokens, time and cost from the record.
    Titles and filing dates of cited patents come from the local corpus, which holds the
    same patents at every description depth.
    """
    run = json.loads(Path(path).read_text(encoding="utf-8"))
    record = next((a for a in run["apps"] if a["app_id"] == app_id), None)
    if record is None:
        raise SystemExit(f"Application {app_id} is not in {path}")
    if "combinations" not in record:
        reason = record.get("error", "no answer recorded")
        raise SystemExit(f"Application {app_id} has no answer in {path}: {reason}")
    size = len(load_corpus())
    sent = len(record["retrieved"]) if "retrieved" in record else size
    return record, meta_for(record, run["model"], run["corpus_sha256"], sent, size)


def write(record: dict, meta: dict, out: Path | None) -> Path:
    """Write the report; by default to runs/search/<app_id>[-B].html."""
    arm = "-B" if "retrieved" in record else ""
    path = out or OUT / f"{record['app_id']}{arm}.html"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(render(record, meta), encoding="utf-8")
    print(f"Wrote {path}")
    return path


def main(argv: list[str] | None = None) -> Path:
    parser = argparse.ArgumentParser(
        prog="python -m obf.search", description=__doc__.splitlines()[0]
    )
    parser.add_argument("--from-run", type=Path, help="saved eval file; renders without the API")
    parser.add_argument("--app-id", help="application in that file")
    parser.add_argument("--out", type=Path, help="report path (default runs/search/<id>.html)")
    args = parser.parse_args(argv)
    if not (args.from_run and args.app_id):
        parser.error("give --from-run with --app-id")
    record, meta = from_run(args.from_run, args.app_id)
    return write(record, meta, args.out)


if __name__ == "__main__":
    main()
