"""Copilot changes only what's asked, briefly, and keeps what worked (Toolbox 8.12, ticket 05).

Three named rules in the shared block `tools/copilot_sources/_steering.txt`: give back each
touched cell or script whole, other lines unchanged (map Q18); any A12 part, then code, then at
most 3 sentences besides steps (Q19); on a refusal or correction, change only what's named and
recheck each Self-check line the last reply met (Q20). The Always block ends with it, so each
file holding `{always}` holds them, and every other file but 00 places it with `{steering}`.
They steer what Copilot hands back, not how it thinks. These tests hold the rules' words in
place; whether Copilot follows them is for the evaluation's arm C rounds
(`docs/copilot-eval.md`).
"""

from __future__ import annotations

from pathlib import Path

import copilot_files
import pytest
from test_copilot_writes_convertible_hive import one_line

ROOT = Path(__file__).resolve().parents[1]
COPILOT = ROOT / "copilot"
START_HERE = "00_start_here.txt"
FILES = sorted(path for path in COPILOT.glob("*.txt") if path.name != START_HERE)

ONLY_WHATS_ASKED = (
    "- **Only what's asked**: give back each touched cell or script whole, other lines "
    "unchanged; rename or reorder nothing.")
BRIEF = (
    "- **Brief**: any A12 part, then a file's Output, else code and at most 3 sentences "
    "besides steps.")
KEEPS_WHAT_WORKED = (
    "- **Keeps what worked**: on a refusal or correction, change only what's named; recheck "
    "each Self-check line your last reply met.")
RULES = (ONLY_WHATS_ASKED, BRIEF, KEEPS_WHAT_WORKED)


def always() -> str:
    """The Always block, as its placeholder becomes it, on one line."""
    return one_line(copilot_files.block(copilot_files.ALWAYS))


def test_the_heading_says_the_named_rules_sit_between_a10_and_a11() -> None:
    assert always().startswith("## Always: A1 to A10, named rules, A11, A12 ")


def test_the_steering_block_is_the_three_rules_one_line_each() -> None:
    assert copilot_files.block(copilot_files.STEERING).splitlines() == list(RULES)


def test_the_always_block_ends_with_the_steering_block() -> None:
    assert always().endswith(one_line(copilot_files.block(copilot_files.STEERING)))


def test_the_always_block_holds_the_whole_only_whats_asked_rule() -> None:
    assert ONLY_WHATS_ASKED in always()


def test_the_always_block_holds_the_whole_brief_rule() -> None:
    assert BRIEF in always()


def test_the_always_block_holds_the_whole_keeps_what_worked_rule() -> None:
    assert KEEPS_WHAT_WORKED in always()


@pytest.mark.parametrize("path", FILES, ids=lambda path: path.name)
def test_each_file_but_start_here_holds_the_three_rules_once(path: Path) -> None:
    text = path.read_text(encoding="utf-8")
    for rule in RULES:
        assert text.count(rule) == 1, rule
