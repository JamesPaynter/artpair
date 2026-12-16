"""Check each quote against the patent text the model was actually sent."""

import re

from obf.pack import blocks, flat


def ref_id(value: str) -> str:
    """'US7,536,012 B1', 'US7536012' and '7536012' all become '7536012'."""
    match = re.fullmatch(r"(?:US)?([\d,]+)(?:[AB]\d?)?", re.sub(r"[\s.-]", "", value.upper()))
    return match[1].replace(",", "").lstrip("0") if match else value.strip()


def sources(corpus_text: str) -> dict[str, str]:
    """{patent number: whitespace-normalised block text without its header line}."""
    return {pn: flat(text.partition("\n")[2]) for pn, text in blocks(corpus_text).items()}


def verify(
    combinations: list[dict], sent: dict[str, str], filed: dict[str, str], app_filed: str
) -> list[dict]:
    """Return combinations in rank order with refs normalised and two flags added.

    verified: both refs were sent and differ, and every quote is an exact substring
    (after whitespace normalisation) of the block of the pair reference it names.
    date_violation: a ref was filed after the application.
    """
    checked = []
    for combo in sorted(combinations, key=lambda c: c["rank"]):
        refs = (ref_id(combo["ref_a"]), ref_id(combo["ref_b"]))
        # The model may name the slot ("ref_a") instead of the patent number.
        alias = {"ref_a": refs[0], "a": refs[0], "ref_b": refs[1], "b": refs[1]}
        elements = []
        for item in combo["element_map"]:
            ref = alias.get(item["ref"].strip().lower(), None) or ref_id(item["ref"])
            quote = flat(item["quote"].strip().strip('"“”'))
            ok = ref in refs and 0 < len(quote.split()) <= 60 and quote in sent.get(ref, "")
            elements.append({**item, "ref": ref, "verified": ok})
        verified = (
            refs[0] != refs[1]
            and all(r in sent for r in refs)
            and bool(elements)
            and all(e["verified"] for e in elements)
        )
        late = any(filed.get(r, "") > app_filed for r in refs)
        checked.append(
            {
                **combo,
                "ref_a": refs[0],
                "ref_b": refs[1],
                "element_map": elements,
                "verified": verified,
                "in_context": all(r in sent for r in refs),
                "date_violation": late,
            }
        )
    return checked
