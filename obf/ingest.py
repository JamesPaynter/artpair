"""Load the local data files: patent corpus, applications and examiner truth."""

import gzip
import html
import json
from dataclasses import fields
from pathlib import Path

from obf import Application, Patent, TruthRecord

DATA = Path("data")


def data_file(name: str) -> Path:
    """data/<name> if present, else the gzipped copy the repository ships."""
    plain = DATA / name
    packed = DATA / (name + ".gz")
    return packed if not plain.exists() and packed.exists() else plain


def _rows(path: Path) -> list[dict]:
    opener = gzip.open if Path(path).suffix == ".gz" else open
    with opener(path, "rt", encoding="utf-8") as stream:
        return [json.loads(line) for line in stream if line.strip()]


def load_corpus(path: Path | str | None = None) -> list[Patent]:
    """Granted patents. Text fields carry HTML entities such as &#39;, which are decoded."""
    patents = [
        Patent(
            pn=str(r["pn"]),
            kind=r["kind"],
            grant_date=str(r["grant_date"]),
            filing_date=str(r["filing_date"]),
            title=html.unescape(r["title"]),
            abstract=html.unescape(r["abstract"]),
            claims=tuple(html.unescape(c) for c in r["claims"]),
            description_head=html.unescape(r["description_head"]),
            cpc=tuple(r["cpc"]),
            examiner_cited=bool(r["examiner_cited"]),
        )
        for r in _rows(path or data_file("corpus.jsonl"))
    ]
    if len({p.pn for p in patents}) != len(patents):
        raise ValueError("Duplicate patent numbers in the corpus")
    return patents


def load_applications(path: Path | str | None = None) -> list[Application]:
    names = [f.name for f in fields(Application)]
    apps = []
    for row in _rows(path or data_file("apps.jsonl")):
        values = {k: row[k] for k in names}
        values.update(claims=tuple(row["claims"]), filing_date=str(row["filing_date"]))
        apps.append(Application(**values))
    return apps


def load_truth(path: Path | str | None = None) -> list[TruthRecord]:
    rows = json.loads(Path(path or DATA / "truth.json").read_text(encoding="utf-8"))
    return [
        TruthRecord(
            app_id=str(r["app_id"]),
            publication=r["publication"],
            mail_dt=r["mail_dt"],
            ifw_number=r["ifw_number"],
            filing_date=str(r["filing_date"]),
            refs=tuple(sorted(str(x) for x in r["refs"])),
            split=r["split"],
        )
        for r in rows
    ]
