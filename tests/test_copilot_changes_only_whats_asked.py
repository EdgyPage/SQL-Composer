"""Copilot changes only what's asked, briefly, and keeps what worked (Toolbox 8.12, ticket 05).

Three rules in the shared block `tools/copilot_sources/_always.txt`, so each file holding
`{always}` holds them: give back only the cells the change touches (map Q18); code first, then
at most three sentences (Q19), A12's step list apart; on a refusal or correction, change only
what it names and keep what the last reply met (Q20). They steer what Copilot hands back, not
how it thinks.
"""

from __future__ import annotations

from pathlib import Path

import copilot_files
import pytest
from test_copilot_writes_convertible_hive import one_line

ROOT = Path(__file__).resolve().parents[1]
COPILOT = ROOT / "copilot"
FILES = sorted(COPILOT.glob("*.txt"))

ONLY_WHATS_ASKED = (
    "- **Only what's asked**: give back only the cells the change touches; never rename, "
    "reorder or restyle what the request didn't name.")
BRIEF = ("- **Brief**: code first, then at most three sentences, only what to do or decide; "
         "A12 apart.")
KEEPS_WHAT_WORKED = (
    "- **Keeps what worked**: on a refusal or correction, change only what it names; recheck "
    "each Self-check line the last reply met.")
RULES = (ONLY_WHATS_ASKED, BRIEF, KEEPS_WHAT_WORKED)


def always() -> str:
    """The Always block, as its placeholder becomes it, on one line."""
    return one_line(copilot_files.block(copilot_files.ALWAYS))


def test_the_heading_says_the_block_holds_named_rules_beside_a1_to_a12() -> None:
    assert always().startswith("## Always: A1 to A12 and named rules ")


def test_only_whats_asked_gives_back_only_the_changed_cells_and_the_rest_as_it_was() -> None:
    assert ONLY_WHATS_ASKED in always()


def test_brief_puts_the_code_first_then_at_most_three_sentences() -> None:
    assert BRIEF in always()


def test_keeps_what_worked_changes_only_what_a_refusal_or_correction_names() -> None:
    assert KEEPS_WHAT_WORKED in always()


@pytest.mark.parametrize("path", FILES, ids=lambda path: path.name)
def test_each_file_holding_the_always_block_holds_the_three_rules(path: Path) -> None:
    text = one_line(path.read_text(encoding="utf-8"))
    if one_line(copilot_files.ALWAYS.read_text(encoding="utf-8")) not in text:
        pytest.skip("this file holds no Always block")
    for rule in RULES:
        assert rule in text, rule
