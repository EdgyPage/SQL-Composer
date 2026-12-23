"""Reading the Toolbox's texts and the docs for a restart they ask for (toolbox-9-build
ticket 52).

The one rule: whatever 9 does with a table's file, it reads the file and what that imports as
they are on disk. So a text asks for a restart only after the Toolbox's own files changed, or
for a name the notebook itself imported and calls, and says which.
"""

from __future__ import annotations

import ast
import re

ASKS_FOR_A_RESTART = re.compile(
    r"\brestarts? (?:the|its|this|that|your|each|a|Python)\b|\bfresh session\b"
    r"|\breload the table\b|\bload the table again\b", re.IGNORECASE)
# The Toolbox's own files, or sqlglot's, changed.
AFTER_A_NEW_TOOLBOX = r"sqlglot|\bToolbox\b|\bdownload\b|\bupgrade\(\)"
# A name the notebook imported and calls in a cell of its own, such as job_days.fails.
FOR_A_NAME_YOU_IMPORTED = r"\byou (?:had )?imported\b|\bimported yourself\b|\bnew columns?\b"
GIVES_A_REASON = re.compile(f"{AFTER_A_NEW_TOOLBOX}|{FOR_A_NAME_YOU_IMPORTED}")
# These read each file as it is on disk, so no restart is ever for them.
NEEDS_NONE = re.compile(r"\bcheck\(query\)|\bcompare\b")


def needless_restarts(text: str) -> list[str]:
    """Each sentence of `text` that asks for a restart with no reason the rule allows."""
    # A list belongs to the line above it that ends in a colon.
    paragraphs = re.split(r"(?<!:)\n\s*\n", text)
    sentences = [sentence for paragraph in paragraphs  # a word of two may wrap
                 for sentence in re.split(r"(?<=\.)\s+", " ".join(paragraph.split()))]
    return [sentence for sentence in sentences if ASKS_FOR_A_RESTART.search(sentence)
            and (NEEDS_NONE.search(sentence) or not GIVES_A_REASON.search(sentence))]


def texts_in(code: str) -> list[str]:
    """Each text a module holds: its docstrings, and what it prints, refuses or writes. A value
    an f-string fills in is left out."""
    tree = ast.parse(code)
    parts = {id(part) for node in ast.walk(tree) if isinstance(node, ast.JoinedStr)
             for part in ast.walk(node) if part is not node}
    texts = []
    for node in ast.walk(tree):
        if id(node) in parts:
            continue
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            texts.append(node.value)
        elif isinstance(node, ast.JoinedStr):
            texts.append("".join(part.value for part in node.values
                                 if isinstance(part, ast.Constant)))
    return texts
