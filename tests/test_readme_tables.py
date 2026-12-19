"""README table blocks are filled from repo files and nothing else is touched."""

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import readme_tables  # noqa: E402

SOURCE = """# Results

## Blocking pairs that survive a split

Some text.

| Pieces | Kept |
| --- | --- |
| 30 | 3/54 |

After the table.

| Other | Table |
| --- | --- |

## First 3 pairs per claim, all 25 claims

| Route | Blocking |
| --- | --- |
| PP | 22 / 61 |
"""

README = """# Title

Typed text stays.

<!-- table: results/blocking.md#blocking-pairs-that-survive-a-split -->
| stale | numbers |
<!-- /table -->

Between.

<!-- table: results/blocking.md#first-3-pairs-per-claim-all-25-claims -->
<!-- /table -->
"""


class ReadmeTables(unittest.TestCase):
    def test_fill_and_check(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "results").mkdir()
            (root / "results" / "blocking.md").write_text(SOURCE)
            readme = root / "README.md"
            readme.write_text(README)
            with self.assertRaises(SystemExit):
                readme_tables.main(["--readme", str(readme), "--check"])
            readme_tables.main(["--readme", str(readme)])
            text = readme.read_text()
            self.assertIn("| 30 | 3/54 |\n<!-- /table -->", text)
            self.assertIn("| PP | 22 / 61 |\n<!-- /table -->", text)
            self.assertNotIn("stale", text)
            self.assertNotIn("| Other | Table |", text)  # only the first table under the heading
            self.assertIn("Typed text stays.\n", text)
            self.assertIn("\nBetween.\n", text)
            readme_tables.main(["--readme", str(readme), "--check"])  # now up to date
            self.assertEqual(readme_tables.fill(text, root), text)

    def test_missing_table_stops(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "results").mkdir()
            (root / "results" / "blocking.md").write_text("# Nothing here\n")
            with self.assertRaises(SystemExit):
                readme_tables.fill(README, root)


if __name__ == "__main__":
    unittest.main()
