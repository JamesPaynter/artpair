"""One self-contained HTML report for one searched claim: no script, no external assets.

render(record, meta): `record` is one entry of `apps` in a runs/eval file. `meta` holds
n_patents, sha256, model, input_tokens (as billed), seconds, cost_usd, refs
({pn: {"title", "filing_date"}} for every cited patent) and optionally retrieved_from
(corpus size, when the request held only a retrieved slice). Every string is escaped:
patent text and model output are untrusted.
"""

import html
import re

from obf.pack import flat, iso

TOP = 3
NOTE = (
    "ArtPair is a search aid. It proposes candidate references for a person to read. "
    "It is not legal advice, and it misses references."
)
LEGEND = (
    "✓ Checked: the quote appears word for word in the patent text that was searched. "
    "✗ Not checked: it does not, so read the patent before relying on it."
)
STYLE = """
body{font:16px/1.5 Georgia,'Times New Roman',serif;color:#111;max-width:60rem;margin:2rem auto;
padding:0 1rem}
h1{font-size:1.6rem;margin:0 0 .25rem}h2{font-size:1.25rem;border-bottom:1px solid #999;
margin-top:2rem}h3{font-size:1.1rem;margin-bottom:.25rem}
.sub,.legend,.flags{color:#444}.note{border:1px solid #111;padding:.5rem .75rem}
dl.facts{display:grid;grid-template-columns:max-content 1fr;gap:.15rem 1rem}
dl.facts dt{font-weight:bold}dl.facts dd{margin:0}code{font-size:.85em;word-break:break-all}
.claim{white-space:pre-wrap}table{border-collapse:collapse;width:100%;font-size:.95rem}
th,td{border:1px solid #999;padding:.35rem .5rem;vertical-align:top;text-align:left}
tr{break-inside:avoid}.quote{font-style:italic}.mark{white-space:nowrap;font-weight:bold}
.checked{color:#11602b}.unchecked{color:#a3141c}.warn{color:#a3141c;font-weight:bold}
@media print{body{margin:0;max-width:none}a{color:inherit;text-decoration:none}
.checked,.unchecked,.warn{color:#000}}
"""


def esc(value: object) -> str:
    """HTML-escape any value, quotes included."""
    return html.escape(str(value), quote=True)


def _date(value: str) -> str:
    return iso(value) if len(value) == 8 and value.isdigit() else value


def _name(pn: str) -> str:
    """US number, linked to its public page when it is a plain patent number."""
    if not pn.isdigit():
        return esc(pn)
    return f'<a href="https://patents.google.com/patent/US{pn}">US{pn}</a>'


def _patent(pn: str, refs: dict, filed: str) -> str:
    info = refs.get(pn)
    if info is None:
        return f"{_name(pn)}: <span class=warn>not in the patents searched</span>"
    line = f"{_name(pn)}: {esc(info['title'])}, filed {esc(_date(info['filing_date']))}"
    if info["filing_date"] > filed:
        line += " <span class=warn>(filed after the claims, so not prior art)</span>"
    return line


def _header(record: dict, meta: dict) -> str:
    title = record.get("title") or "Untitled claims"
    sub = [esc(record["publication"])] if record.get("publication") else []
    sub += [f"claim {esc(record['claim_number'])}", f"filed {esc(_date(record['filing_date']))}"]
    searched = f"{meta['n_patents']:,} patents in one request"
    if meta.get("retrieved_from"):
        searched += (
            f", retrieved by embedding similarity from {meta['retrieved_from']:,}."
            " This is not the whole corpus"
        )
    facts = (
        ("Searched", esc(searched)),
        ("Tokens in", f"{meta['input_tokens']:,}, as billed by the API"),
        ("Model", esc(meta["model"])),
        ("Corpus SHA-256", f"<code>{esc(meta['sha256'])}</code>"),
        ("Time", f"{meta['seconds']:.0f} s"),
        ("Cost", f"US${meta['cost_usd']:.3f}"),
    )
    rows = "".join(f"<dt>{k}</dt><dd>{v}</dd>" for k, v in facts)
    return (
        f"<header><h1>Prior-art search: {esc(title)}</h1>"
        f"<p class=sub>{' · '.join(sub)}</p><dl class=facts>{rows}</dl></header>"
    )


def _claim(record: dict) -> str:
    items = "".join(f"<li>{esc(e)}</li>" for e in record["claim1_elements"])
    return (
        f"<section><h2>The claim</h2><p class=claim>{esc(record['claim'])}</p>"
        f"<h3>Its elements, as split by the model</h3><ol class=elements>{items}</ol></section>"
    )


def _keys(text: str) -> set[str]:
    """Normalised text; with a short label before a colon ('e1: ...'), the label and the rest."""
    norm = re.sub(r"[\s;:,.]+(?:and|or)?$", "", flat(text).lower())
    label, colon, rest = norm.partition(":")
    if colon and len(label) <= 12 and " " not in label:
        return {norm, label, rest.strip()}
    return {norm}


def match(elements: list[str], mapping: list[dict]) -> list[tuple[str, dict | None]]:
    """(claim element, map entry or None) in claim order, then any map entries left over.

    An entry matches by its text or label, else by position when the counts agree.
    """
    keys = [_keys(m.get("element", "")) for m in mapping]
    free = list(range(len(mapping)))
    rows = []
    for i, element in enumerate(elements):
        wanted = _keys(element)
        hit = next((j for j in free if keys[j] & wanted), None)
        if hit is None and len(mapping) == len(elements) and i in free:
            hit = i
        if hit is not None:
            free.remove(hit)
        rows.append((element, None if hit is None else mapping[hit]))
    return rows + [(mapping[j].get("element", ""), mapping[j]) for j in free]


def _ok(entry: dict | None) -> bool:
    """A quote counts as checked only when it is present and was found in the patent text."""
    return bool(entry and entry.get("verified") and entry.get("quote"))


def _row(element: str, entry: dict | None) -> str:
    ref = (entry or {}).get("ref", "")
    quote = (entry or {}).get("quote", "")
    if entry is None or not ref:
        where, text = "Not given", "The model gave no quote for this element"
    elif ref.lower() == "none":
        where, text = "Neither", "Found in neither patent"
    else:
        where, text = _name(ref), quote or "No quote given"
    mark = (
        "<td class='mark checked'>✓ Checked</td>"
        if _ok(entry)
        else "<td class='mark unchecked'>✗ Not checked</td>"
    )
    cells = f"<td>{esc(element)}</td><td>{where}</td><td class=quote>{esc(text)}</td>"
    return f"<tr>{cells}{mark}</tr>"


def _pair(n: int, combo: dict, record: dict, refs: dict) -> str:
    second = "element_map_v2" in combo
    mapping = combo["element_map_v2"] if second else combo["element_map"]
    rows = match(record["claim1_elements"], mapping)
    flags = [f"confidence {esc(combo.get('confidence', 'not given'))}"]
    flags.append(f"{sum(_ok(e) for _, e in rows)} of {len(rows)} quotes checked")
    if combo.get("date_violation"):
        flags.append("<span class=warn>a reference was filed after the claims</span>")
    if not combo.get("in_context", True):
        flags.append("<span class=warn>a reference was not in the patents searched</span>")
    a, b = esc(combo["ref_a"]), esc(combo["ref_b"])
    filed = record["filing_date"]
    source = (
        "<p class=legend>These quotes come from the second pass, which read both patents in full."
        "</p>"
        if second
        else ""
    )
    return (
        f"<section class=pair><h3>Pair {n}: US{a} + US{b}</h3>"
        f"<p class=flags>{' · '.join(flags)}</p>"
        f"<ul><li>Primary: {_patent(combo['ref_a'], refs, filed)}</li>"
        f"<li>Secondary: {_patent(combo['ref_b'], refs, filed)}</li></ul>{source}"
        "<table><thead><tr><th>Claim element</th><th>Disclosed in</th><th>Quote</th>"
        f"<th>Check</th></tr></thead><tbody>{''.join(_row(e, m) for e, m in rows)}</tbody></table>"
        f"<p><strong>Reason to combine:</strong> {esc(combo.get('motivation', ''))}</p></section>"
    )


def _pairs(record: dict, refs: dict) -> str:
    combos = sorted(record["combinations"], key=lambda c: c["rank"])[:TOP]
    if not combos:
        return "<section><h2>Proposed pairs</h2><p>The model proposed no pairs.</p></section>"
    body = "".join(_pair(n, c, record, refs) for n, c in enumerate(combos, 1))
    return (
        f"<section><h2>Proposed pairs, strongest first</h2><p class=legend>{esc(LEGEND)}</p>"
        f"{body}</section>"
    )


def _truth(record: dict, refs: dict) -> str:
    if not record.get("truth"):
        return ""
    combos = sorted(record["combinations"], key=lambda c: c["rank"])[:TOP]
    sent = set(record.get("retrieved", ()))
    items = []
    for pn in record["truth"]:
        found = [str(n) for n, c in enumerate(combos, 1) if pn in (c["ref_a"], c["ref_b"])]
        word = "pair" if len(found) == 1 else "pairs"
        status = f"proposed in {word} {', '.join(found)}" if found else "not proposed"
        if "retrieved" in record:
            status += "; in the patents sent" if pn in sent else "; not in the patents sent"
        patent = _patent(pn, refs, record["filing_date"])
        items.append(f"<li>{patent}: <strong>{status}</strong></li>")
    when = f" in the action mailed {esc(record['mail_dt'])}" if record.get("mail_dt") else ""
    return (
        "<section><h2>For comparison: the examiner's pair</h2>"
        f"<p>The examiner rejected this claim over these two references{when}. Someone searching"
        f" new claims would not have this.</p><ul>{''.join(items)}</ul></section>"
    )


def render(record: dict, meta: dict) -> str:
    """The whole report as one HTML document."""
    title = record.get("title") or "Untitled claims"
    return (
        "<!DOCTYPE html><html lang=en><head><meta charset=utf-8>"
        f"<title>ArtPair report: {esc(title)}</title><style>{STYLE}</style></head><body>"
        f"{_header(record, meta)}{_claim(record)}{_pairs(record, meta['refs'])}"
        f"<p class=note>{esc(NOTE)}</p>{_truth(record, meta['refs'])}</body></html>\n"
    )
