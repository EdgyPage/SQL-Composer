"""Reading one part of a Markdown doc, as the docs tests check what it says: a `## heading`
section, such as the README's Scheduled runs or CHANGES.md's 8.13, and a CONTEXT.md entry.
"""

from __future__ import annotations

import re
from pathlib import Path

CONTEXT = Path(__file__).resolve().parent.parent / "CONTEXT.md"


def markdown_section(path: Path, heading: str) -> str:
    """The `## heading` section of the Markdown file at `path`, up to the next `## `."""
    found = re.search(rf"^## {re.escape(heading)}\n(.*?)(?=^## |\Z)",
                      path.read_text(encoding="utf-8"), re.DOTALL | re.MULTILINE)
    assert found, f"{path.name} has no section {heading}"
    return found.group(1)


def context_entry(name: str) -> str:
    """`CONTEXT.md`'s entry for a term, from its bold name to the entry after it."""
    found = re.search(rf"^\*\*{re.escape(name)}\*\*:\n(.*?)(?=^\*\*|\Z)",
                      CONTEXT.read_text(encoding="utf-8"), re.DOTALL | re.MULTILINE)
    assert found, f"CONTEXT.md has no entry for {name}"
    return found.group(1)
