"""Fill the README's tables from files in the repo, so the README never holds a typed number.

python scripts/readme_tables.py            rewrite README.md in place
python scripts/readme_tables.py --check    exit 1 if README.md is out of date

In README.md, a block like this is replaced by the first table under that heading of that file:

    <!-- table: results/2026-12-19/blocking.md#blocking-pairs-that-survive-a-split -->
    (anything here is overwritten)
    <!-- /table -->

The part after # is the heading as GitHub writes its anchor: lower case, punctuation dropped,
spaces as hyphens. Text outside the markers is never touched. Run from the project directory.
"""

import argparse
import re
import sys
from pathlib import Path

BLOCK = re.compile(r"(<!-- table: (\S+?)#(\S+) -->\n)(.*?)(<!-- /table -->)", re.DOTALL)


def slug(heading: str) -> str:
    """GitHub's anchor for a heading."""
    text = re.sub(r"[^\w\- ]", "", heading.strip().lower())
    return text.replace(" ", "-")


def table(source: Path, anchor: str) -> str:
    """The first Markdown table under the heading whose anchor is `anchor`."""
    lines = source.read_text(encoding="utf-8").splitlines()
    inside, found = False, []
    for line in lines:
        if line.startswith("#"):
            if found:
                break
            inside = slug(line.lstrip("#")) == anchor
        elif inside and line.startswith("|"):
            found.append(line)
        elif found:
            break
    if not found:
        raise SystemExit(f"No table under #{anchor} in {source}")
    return "\n".join(found) + "\n"


def fill(readme: str, root: Path) -> str:
    return BLOCK.sub(lambda m: m.group(1) + table(root / m.group(2), m.group(3)) + m.group(5), readme)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--readme", type=Path, default=Path("README.md"))
    parser.add_argument("--check", action="store_true", help="only report whether it is up to date")
    args = parser.parse_args(argv)
    old = args.readme.read_text(encoding="utf-8")
    new = fill(old, args.readme.resolve().parent)
    blocks = len(BLOCK.findall(old))
    if args.check:
        if new != old:
            sys.exit(f"{args.readme} is out of date: run python scripts/readme_tables.py")
        print(f"{args.readme}: {blocks} table blocks, up to date")
        return
    args.readme.write_text(new, encoding="utf-8")
    print(f"{args.readme}: {blocks} table blocks filled")


if __name__ == "__main__":
    main()
