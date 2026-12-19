"""Search claims for prior-art pairs and write a self-contained HTML report.

python -m obf.search --claims my_claims.txt --filed 2013-06-11 [--title 'Key escrow device']
python -m obf.search --app-id 13330607
python -m obf.search --from-run runs/eval/A-eval.json --app-id 13330607
python -m obf.search --from-run PP-pairs.requote.json --request PP-eval.json --app-id 13444483

Each takes [--out report.html]. The first two send one whole-corpus Savant request (identical
requests replay from runs/ at no cost) and also save the answer as runs/search/<id>.json, which
--from-run renders again. --from-run makes no API call. A stage 2 file (obf.requote) renders as
the pairs its second pass checked, each marked as blocking the claim or not; --request names the
eval file of the request that proposed those pairs, when the stage 2 file lacks its model,
corpus SHA-256, tokens and time.
"""

import argparse
import hashlib
import json
import re
from datetime import date
from pathlib import Path

from obf import Application, require
from obf.ingest import load_applications, load_corpus, load_truth
from obf.pack import pack
from obf.report import render
from obf.savant import EFFORTS, MODEL, audit, cost
from obf.verify import sources, verify

OUT = Path("runs/search")
NUMBERED = re.compile(r"\s*(\d+)\s*\.(?!\d)\s*")


def parse_claims(text: str) -> tuple[str, ...]:
    """Claims from text holding one claim per paragraph, numbered or not.

    Unnumbered paragraphs are numbered in order. If any paragraph starts with a number, every
    line that starts with one begins a claim, other lines continue the claim before them, and
    text before the first number (such as 'What is claimed is:') is dropped.
    """
    text = text.replace("\r\n", "\n").strip()
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    if not any(NUMBERED.match(p) for p in paragraphs):
        return tuple(f"{i}. {p}" for i, p in enumerate(paragraphs, 1))
    claims: list[str] = []
    for line in (line.strip() for line in text.splitlines()):
        number = NUMBERED.match(line)
        if number:
            claims.append(f"{number[1]}. {line[number.end():]}")
        elif line and claims:
            claims[-1] += "\n" + line
    return tuple(claims)


def from_claims(path: Path, filed: str, title: str) -> Application:
    """An application built from a claims file. `filed` is YYYY-MM-DD."""
    claims = parse_claims(Path(path).read_text(encoding="utf-8"))
    if not claims:
        raise SystemExit(f"No claims found in {path}")
    digest = hashlib.sha256("\n\n".join(claims).encode()).hexdigest()[:12]
    app = Application(
        app_id=f"claims-{digest}",
        publication="Claims under search",
        application_number="",
        title=title,
        abstract="",
        claims=claims,
        description_head="",
        split="",
        filing_date=date.fromisoformat(filed).strftime("%Y%m%d"),
    )
    try:
        app.claim1
    except ValueError as exc:
        raise SystemExit(f"Every claim in {path} is cancelled") from exc
    return app


def shipped(app_id: str) -> tuple[Application, dict]:
    """One of the shipped applications, and its publication and examiner pair for the record."""
    app = next((a for a in load_applications() if a.app_id == app_id), None)
    if app is None:
        raise SystemExit(f"No shipped application {app_id}")
    extra = {"publication": app.publication}
    truth = next((t for t in load_truth() if t.app_id == app_id), None)
    if truth:
        extra.update(truth=list(truth.refs), mail_dt=truth.mail_dt)
    return app, extra


def search(app: Application, extra: dict, effort: str) -> tuple[dict, dict]:
    """One whole-corpus request for `app`, checked: its eval-format record and report meta.

    The prompt cache key matches obf.eval's condition A, so the corpus prefix is shared.
    """
    patents = load_corpus()
    corpus_text, manifest = pack(patents)
    key = f"artpair-{manifest['sha256'][:16]}"
    result = audit(app, corpus_text, cache_key=key, condition="A", effort=effort)
    filed = {p.pn: p.filing_date for p in patents}
    number, claim = app.claim1
    record = {
        "app_id": app.app_id,
        "title": app.title,
        "filing_date": app.filing_date,
        "claim_number": number,
        "claim": claim,
        **extra,
        "claim1_elements": result["answer"]["claim1_elements"],
        "combinations": verify(
            result["answer"]["combinations"], sources(corpus_text), filed, app.filing_date
        ),
        "usage": result["usage"],
        "cost_usd": round(cost(result["usage"]), 6),
        "seconds": result["seconds"],
        "run": result["run"],
    }
    n = manifest["n_patents"]
    return record, meta_for(record, MODEL, manifest["sha256"], n, n)


def save(record: dict, meta: dict, effort: str) -> Path:
    """runs/search/<id>.json in the eval file format, so --from-run can render it again."""
    run = {"model": meta["model"], "effort": effort, "corpus_sha256": meta["sha256"]}
    path = OUT / f"{record['app_id']}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps({**run, "apps": [record]}, indent=1, ensure_ascii=False)
    path.write_text(text + "\n", encoding="utf-8")
    return path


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


def _load(path: Path, app_id: str, needs: str) -> tuple[dict, dict]:
    """(run file, its record for app_id); stops when the record lacks the key `needs`."""
    run = json.loads(Path(path).read_text(encoding="utf-8"))
    record = next((a for a in run["apps"] if a["app_id"] == app_id), None)
    if record is None:
        raise SystemExit(f"Application {app_id} is not in {path}")
    if needs not in record:
        reason = record.get("error", "no answer recorded")
        raise SystemExit(f"Application {app_id} has no answer in {path}: {reason}")
    return run, record


def from_run(path: Path, app_id: str, request: Path | None = None) -> tuple[dict, dict]:
    """Record and meta for one application of a saved eval file. No API call.

    The SHA-256 and model come from the run file, tokens, time and cost from the record. A
    stage 2 file may lack them: `request` is then the eval file of the request that proposed
    the pairs, and the header facts (model, SHA-256, billed tokens, time, cost, patents sent)
    and the title come from it. A record with stage 2 results gets the blocking view.
    Titles and filing dates of cited patents come from the local corpus, which holds the
    same patents at every description depth.
    """
    run, record = _load(path, app_id, "combinations")
    source, facts = run, record
    if request:
        source, facts = _load(request, app_id, "usage")
        named = {k: facts[k] for k in ("title", "publication", "mail_dt") if k in facts}
        billed = {k: facts[k] for k in ("usage", "seconds", "cost_usd")}
        record = {**named, **record, **billed}
    model = source.get("model") or facts.get("model")
    sha256 = source.get("corpus_sha256") or facts.get("corpus_sha256")
    if not (model and sha256 and "usage" in record):
        raise SystemExit(
            f"{path} has no model, corpus SHA-256 or billed tokens for {app_id}:"
            " give the eval file of the request that proposed its pairs with --request"
        )
    size = len(load_corpus())
    sent = len(facts["retrieved"]) if "retrieved" in facts else size
    meta = meta_for(record, model, sha256, sent, size)
    checked = [c for c in record["combinations"] if "verified_v2" in c]
    if checked:
        billed = [c for c in checked if "usage_v2" in c]
        meta["blocking"] = True
        meta["second_pass"] = {
            "pairs": len(billed),
            "input_tokens": sum(c["usage_v2"]["input_tokens"] for c in billed),
            "seconds": sum(c["seconds_v2"] for c in billed),
            "cost_usd": sum(c["cost_usd_v2"] for c in billed),
        }
    return record, meta


def write(record: dict, meta: dict, out: Path | None) -> Path:
    """Write the report; by default to runs/search/<app_id>[-B][-checked].html."""
    arm = "-B" if "retrieved" in record else ""
    arm += "-checked" if meta.get("blocking") else ""
    path = out or OUT / f"{record['app_id']}{arm}.html"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(render(record, meta), encoding="utf-8")
    print(f"Wrote {path}")
    return path


def _day(value: str) -> str:
    """argparse type: a YYYY-MM-DD date."""
    try:
        return date.fromisoformat(value).isoformat()
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"{value!r} is not a YYYY-MM-DD date") from exc


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m obf.search", description=__doc__.splitlines()[0]
    )
    parser.add_argument("--claims", type=Path, help="text file, one claim per paragraph")
    parser.add_argument("--filed", type=_day, help="filing date of --claims, YYYY-MM-DD")
    parser.add_argument("--title", default="", help="title for --claims (optional)")
    parser.add_argument("--app-id", help="one of the shipped applications")
    parser.add_argument("--from-run", type=Path, help="saved eval file; renders without the API")
    parser.add_argument(
        "--request",
        type=Path,
        help="with --from-run on a stage 2 file: the eval file of the request whose pairs it"
        " checked, for the header",
    )
    parser.add_argument("--effort", choices=EFFORTS, default="high")
    parser.add_argument("--out", type=Path, help="report path (default runs/search/<id>.html)")
    return parser


def main(argv: list[str] | None = None) -> Path:
    parser = _parser()
    args = parser.parse_args(argv)
    if args.claims and (args.app_id or args.from_run):
        parser.error("--claims cannot be combined with --app-id or --from-run")
    if args.claims and not args.filed:
        parser.error("--claims needs --filed")
    if (args.filed or args.title) and not args.claims:
        parser.error("--filed and --title go with --claims")
    if not (args.claims or args.app_id):
        parser.error("give --claims, --app-id, or --from-run with --app-id")
    if args.request and not args.from_run:
        parser.error("--request goes with --from-run")
    for path in (args.claims, args.from_run, args.request):
        if path and not path.is_file():
            parser.error(f"no such file: {path}")
    if args.from_run:
        record, meta = from_run(args.from_run, args.app_id, args.request)
        return write(record, meta, args.out)
    require("SUBQ_API_KEY")
    if args.claims:
        app, extra = from_claims(args.claims, args.filed, args.title), {}
    else:
        app, extra = shipped(args.app_id)
    record, meta = search(app, extra, args.effort)
    print(f"Saved {save(record, meta, args.effort)}")
    return write(record, meta, args.out)


if __name__ == "__main__":
    main()
