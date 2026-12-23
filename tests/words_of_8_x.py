"""Reading a page for what Toolbox 8.x had and 9 has no more: its files, words and calls.
The docs tests read the README, the how-tos, main's pages and the glossary with it.
"""

from __future__ import annotations

import inspect
import re

from sqlglot_composer import Project

# A file, folder, setting or word of 8.x that 9 has no more.
OF_8_X = re.compile(
    r"\breferences/|\b(?:from|import) references\b|\badmin/workflows\b|\bregistry\.csv\b"
    r"|\badmin/(?:sent\.csv|admin_log\.md)|\brun_values\.json\b|\bSTART_FROM\b|\bSEED\b"
    r"|\b(?:Workflow|Table) notebooks?\b|\bTable folders?\b|\bTable references?\b"
    r"|\b(?:names|decisions|logic) cell\b")
IMPORTS_THE_OLD_MODULE = re.compile(r"\bfrom sqlglot_composer import [^\n]*\bproject\b")
PROJECT_CALL = re.compile(r"\bproject\.(\w+)\(")


def methods_of(kind: type) -> set[str]:
    """A class's own public methods, as its help lists them."""
    return {name for name, value in vars(kind).items()
            if not name.startswith("_") and inspect.isroutine(value)}


# A Project's calls, but start(): 9's is Project.start(), and project.start() was 8.x's.
CALLS_OF_9 = methods_of(Project) - {"start"}


def calls_not_of_9(text: str) -> set[str]:
    return set(PROJECT_CALL.findall(text)) - CALLS_OF_9


def check_teaches_nothing_of_8_x(text: str) -> None:
    flat = " ".join(text.split())  # a word of two may wrap
    assert sorted(set(OF_8_X.findall(flat))) == []
    assert sorted(calls_not_of_9(text)) == []
    assert IMPORTS_THE_OLD_MODULE.findall(text) == []
