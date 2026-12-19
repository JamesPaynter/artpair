"""One self-contained HTML report for one searched claim: no script, no external assets.

render(record, meta): `record` is one entry of `apps` in a runs/eval file. `meta` holds
n_patents, sha256, model, input_tokens (as billed), seconds, cost_usd, refs
({pn: {"title", "filing_date"}} for every cited patent) and optionally retrieved_from
(corpus size, when the request held only a retrieved slice). Every string is escaped:
patent text and model output are untrusted.

With meta["blocking"] true (a record from a stage 2 file, obf.requote), the pairs section lists
every pair the second pass checked, in rank order, each marked as blocking the claim or not,
and the examiner comparison is left out. meta["second_pass"] ({pairs, input_tokens, seconds,
cost_usd}, summed over the second-pass requests) adds a line to the header.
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
BLOCKS = (
    "A pair blocks the claim when every claim element is quoted from one of the two patents "
    "and every quote is checked against the patent text, found word for word in the patent "
    "it names."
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
.verdict{border-left:4px solid #999;padding:.1rem .6rem}.verdict.blocks{border-color:#11602b}
.blocks strong{color:#11602b}
@media print{body{margin:0;max-width:none}a{color:inherit;text-decoration:none}
.checked,.unchecked,.warn,.blocks strong{color:#000}.verdict.blocks{border-left-width:8px}}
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
    second = meta.get("second_pass")
    if second and second["pairs"]:
        facts += (
            (
                "Second pass",
                f"{second['pairs']:,} more requests, one per pair, each reading the pair's two"
                f" patents in full: {second['input_tokens']:,} tokens in, as billed;"
                f" {second['seconds']:.0f} s; US${second['cost_usd']:.3f}",
            ),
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


def blocks(combo: dict) -> bool:
    """Stage 2's verdict: every claim element quoted from the pair, every quote checked.

    True only when the second pass ran without error (lane 2's verified_v2 and no error_v2).
    """
    return combo.get("verified_v2") is True and "error_v2" not in combo


def _verdict(combo: dict, rows: list) -> str:
    if "error_v2" in combo:
        return (
            "<p class=verdict><strong>Does not block: the second pass failed for this pair."
            "</strong> The rows below are the first pass's quotes."
            f" Error: {esc(combo['error_v2'])}</p>"
        )
    n, k = len(rows), sum(_ok(e) for _, e in rows)
    if blocks(combo):
        return (
            "<p class='verdict blocks'><strong>Blocks the claim.</strong>"
            f" All {n} elements are quoted from the pair, and every quote is checked.</p>"
        )
    if k < n:
        why = f"{n - k} of {n} elements {'has' if n - k == 1 else 'have'} no checked quote"
    else:
        why = "the quotes check, but the pair is not two different patents from those searched"
    return f"<p class=verdict><strong>Does not block:</strong> {why}.</p>"


def _pair(n: int, combo: dict, record: dict, refs: dict, blocking: bool = False) -> str:
    second = "element_map_v2" in combo
    mapping = combo["element_map_v2"] if second else combo["element_map"]
    rows = match(record["claim1_elements"], mapping)
    flags = []
    if not blocking or "confidence" in combo:
        flags.append(f"confidence {esc(combo.get('confidence', 'not given'))}")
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
        if second and not blocking
        else ""
    )
    verdict = _verdict(combo, rows) if blocking else ""
    reason = combo.get("motivation", "")
    motivation = (
        f"<p><strong>Reason to combine:</strong> {esc(reason)}</p>"
        if reason or not blocking
        else ""
    )
    return (
        f"<section class=pair><h3>Pair {esc(n)}: US{a} + US{b}</h3>{verdict}"
        f"<p class=flags>{' · '.join(flags)}</p>"
        f"<ul><li>Primary: {_patent(combo['ref_a'], refs, filed)}</li>"
        f"<li>Secondary: {_patent(combo['ref_b'], refs, filed)}</li></ul>{source}"
        "<table><thead><tr><th>Claim element</th><th>Disclosed in</th><th>Quote</th>"
        f"<th>Check</th></tr></thead><tbody>{''.join(_row(e, m) for e, m in rows)}</tbody></table>"
        f"{motivation}</section>"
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


def _numbers(items: list[str]) -> str:
    """'pair 2', or 'pairs 2, 6 and 8'."""
    if len(items) == 1:
        return f"pair {items[0]}"
    return f"pairs {', '.join(items[:-1])} and {items[-1]}"


def _checked(record: dict, refs: dict) -> str:
    """Every pair the second pass checked, in rank order, each marked as blocking or not."""
    combos = sorted(
        (c for c in record["combinations"] if "verified_v2" in c), key=lambda c: c["rank"]
    )
    head = "<section><h2>Pairs checked in the second pass, in the model's order</h2>"
    if not combos:
        return f"{head}<p>The second pass checked no pairs for this claim.</p></section>"
    hits = [esc(c["rank"]) for c in combos if blocks(c)]
    count = f"{len(hits)} of {len(combos)} checked pairs block the claim"
    count += f": {_numbers(hits)}." if hits else "."
    total, rest = len(record["combinations"]), len(record["combinations"]) - len(combos)
    others = (
        "the other one was not checked and is not shown"
        if rest == 1
        else f"the other {rest} were not checked and are not shown"
    )
    scope = (
        f" The request proposed {total} pairs. The second pass checked the {len(combos)} below;"
        f" {others}."
        if rest
        else ""
    )
    body = "".join(_pair(c["rank"], c, record, refs, blocking=True) for c in combos)
    return (
        f"{head}<p class=summary><strong>{count}</strong>{scope}</p>"
        f"<p class=legend>{esc(BLOCKS)} The second pass is one more request per pair: it reads"
        " the pair's two patents in full and quotes every element again.</p>"
        f"<p class=legend>{esc(LEGEND)}</p>{body}</section>"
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
    refs = meta["refs"]
    if meta.get("blocking"):
        pairs, truth = _checked(record, refs), ""
    else:
        pairs, truth = _pairs(record, refs), _truth(record, refs)
    return (
        "<!DOCTYPE html><html lang=en><head><meta charset=utf-8>"
        f"<title>ArtPair report: {esc(title)}</title><style>{STYLE}</style></head><body>"
        f"{_header(record, meta)}{_claim(record)}{pairs}"
        f"<p class=note>{esc(NOTE)}</p>{truth}</body></html>\n"
    )
