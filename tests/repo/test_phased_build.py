"""The phased build (Build and CI, ticket 02): `.claude/workflows/phased-build.js` builds a
ticket by phases, each a fresh subagent handing back short JSON, so the coordinator reads only
the handbacks.

No test here runs the script, which spawns agents; these read its text for what a test can
hold: each agent type it names exists, each phase hands back JSON of the shape it says, the
seven phases run in order, a ticket gets at most 3 fix rounds, and the maintainer agents run on
the models the map settled (Q6) and are recorded under the names the ledger takes.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

import eval_runs

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / ".claude" / "workflows" / "phased-build.js"
AGENTS = ROOT / ".claude" / "agents"
TEXT = SCRIPT.read_text(encoding="utf-8")

# Each schema the script names, and the fields its handback must hold.
SCHEMAS = {
    "SUITE": ["passed", "summary", "failures"],
    "NOTE": ["summary", "outsideFiles"],
    "REVIEW": ["findings"],
    "READING": ["report", "stops"],
    "DONE": ["commit", "summary", "tests", "outsideFiles", "forUser"],
}
SEVEN_PHASES = ["tests", "implement", "nearby", "review", "reader", "whole", "finish"]
# The model each maintainer agent runs on (map Q6): the reviewers on Sonnet, the beginner
# reader on the newest Opus.
MODELS = {"review-standards": "sonnet", "review-spec": "sonnet", "beginner-reader": "opus"}


def options_of_each_agent_call() -> list[str]:
    """The options object of each agent() call in the script, as its text."""
    return re.findall(r"\{ label: [^\n]*agentType: '[\w-]+' \}", TEXT)


def object_text(name: str) -> str:
    """The text of the script's `const <name> = {...}`, braces matched."""
    start = TEXT.index(f"const {name} = {{")
    depth = 0
    for index in range(TEXT.index("{", start), len(TEXT)):
        depth += {"{": 1, "}": -1}.get(TEXT[index], 0)
        if depth == 0:
            return TEXT[start:index + 1]
    raise AssertionError(f"const {name}'s braces don't close")


def quoted_words(text: str) -> list[str]:
    """Each word in single quotes in `text`, in order."""
    return re.findall(r"'([\w-]+)'", text)


def test_every_agent_call_names_an_agent_type_that_exists() -> None:
    calls = options_of_each_agent_call()
    assert len(calls) == TEXT.count("agent(`"), "an agent() call's options aren't on one line"
    for options in calls:
        agent_type = re.search(r"agentType: '([\w-]+)'", options).group(1)
        assert (AGENTS / f"{agent_type}.md").is_file(), (
            f"the script spawns {agent_type!r}, which .claude/agents/ has no file for")


def test_every_agent_call_hands_back_json_of_a_named_schema() -> None:
    for options in options_of_each_agent_call():
        schema = re.search(r"schema: (\w+)", options)
        assert schema and schema.group(1) in SCHEMAS, f"{options} hands back no named schema"


@pytest.mark.parametrize("name", SCHEMAS)
def test_each_schema_requires_the_fields_its_handback_holds(name: str) -> None:
    schema = object_text(name)
    top_required = re.findall(r"^  required: \[([^\]]*)\]", schema, re.MULTILINE)
    assert len(top_required) == 1, f"{name} has no top-level required list"
    assert quoted_words(top_required[0]) == SCHEMAS[name]


def test_a_fixer_can_say_it_is_blocked() -> None:
    assert "blocked: { type: 'boolean'" in object_text("NOTE")


def test_the_seven_phases_run_in_order() -> None:
    phases = re.search(r"const PHASES = \[([^\]]*)\]", TEXT).group(1)
    assert quoted_words(phases) == SEVEN_PHASES
    stages = re.findall(r"runsPhase\(t, '(\w+)'\)", TEXT)
    assert list(dict.fromkeys(stages)) == SEVEN_PHASES[:-1], (
        "each phase but finish is skipped by `from:` where the build resumes later")


def test_each_progress_group_is_one_of_the_meta_phases() -> None:
    titles = re.findall(r"\{ title: '(\w+)'", object_text("meta"))
    used = set(re.findall(r"phase: '(\w+)'", TEXT)) | {"Nearby", "Whole"}
    assert used == set(titles)
    assert [title.lower() for title in titles] == SEVEN_PHASES


def test_a_ticket_gets_at_most_three_fix_rounds() -> None:
    assert re.search(r"^const MAX_FIX_ROUNDS = 3$", TEXT, re.MULTILINE)
    assert "stateOf(t).fixRounds >= MAX_FIX_ROUNDS" in TEXT
    assert "stateOf(t).blocked = true" in TEXT, "a blocked fixer stops the ticket's fixing"


@pytest.mark.parametrize("agent_type", MODELS)
def test_each_maintainer_agent_runs_on_its_model(agent_type: str) -> None:
    calls = [options for options in options_of_each_agent_call()
             if f"agentType: '{agent_type}'" in options]
    assert calls, f"the script never spawns {agent_type}"
    assert all(f"model: '{MODELS[agent_type]}'" in options for options in calls)


def test_each_maintainer_run_is_recorded_under_a_name_the_ledger_takes() -> None:
    recorded = re.findall(r"recordRun\(t, '([\w-]+)'", TEXT)
    assert sorted(recorded) == sorted(["code-review-standards", "code-review-spec",
                                       "beginner-reader"])
    assert set(recorded) <= set(eval_runs.MAINTAINER_AGENTS)


def test_the_whole_suite_runs_at_the_pin_and_at_the_newest_sqlglot_tested() -> None:
    assert "suiteUntilGreen(t, 'pin', 'pin')" in TEXT
    assert "suiteUntilGreen(t, 'newest', 'newest')" in TEXT
    assert "from sqlglot_composer.sql_builder.core.engine import _NEWEST_TESTED" in TEXT


def test_the_script_never_merges_or_pushes() -> None:
    assert not re.search(r"git (merge|push)\b", TEXT)
