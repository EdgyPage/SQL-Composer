"""Decisions: what only you decide about one table, which its Table reference shows made or not.

Toolbox 8.1's tickets 02 and 03. A Decision is a line of a Table reference holding a TODO: or
a <...>: its location=, its key=, a column whose type a Conversion could only guess, or any
other <...>. You answer each in a Workflow's decisions cell, and project.write_decisions
writes each answer into its line; a line made already is kept.
"""

from __future__ import annotations

import ast
from collections.abc import Iterator
from pathlib import Path

import pytest
from conftest import forget_the_projects_modules, toolbox_module

import example_database
from sqlglot_composer import project, set_admin_log

decisions = toolbox_module("decisions")
REFERENCE = '''"""mart_dev.x - TODO: say in one line what one row is."""
from sqlglot_composer import Table

x = Table(
    "mart_dev.x",
    columns={
        "team": "string",  # TODO: guessed: nothing told its type
        "fails": "bigint",
    },
    key=None,  # TODO: the columns that pick out one row, such as key=["team"]
    location=None,  # TODO: its own folder, such as "/data/your_team/mart_dev.db/this_table"
    does_not_add_up=[],  # TODO: columns that are averages, ratios or distinct counts
)

# --- Aliases ------------------------------------------------------------------------------
#     <alias> = x.team
'''


def kinds(text: str) -> list[tuple[str, str]]:
    return [(each.kind, each.subject) for each in decisions.open_decisions(text, "mart_dev.x")]


def test_each_open_line_is_a_decision_of_its_kind() -> None:
    assert kinds(REFERENCE) == [(decisions.GUESSED_TYPE, "team"), (decisions.KEY, ""),
                                (decisions.LOCATION, "")]


def test_a_todo_that_is_no_decision_and_a_comment_wait_on_nothing() -> None:
    # does_not_add_up's TODO, the docstring's, and the Aliases' <alias> are none.
    assert all(kind != decisions.PLACEHOLDER for kind, _ in kinds(REFERENCE))


def test_a_docstring_todo_is_counted_once_as_waiting_on_nothing() -> None:
    text = ('"""mart_dev.z - TODO: say in one line what one row is."""\n'
            'z = Table(\n    "mart_dev.z",\n    key=["team"],\n)\n')
    assert decisions.todo_lines(text) == [
        (1, 'mart_dev.z - TODO: say in one line what one row is.')]


def test_each_todo_line_is_given_by_its_line_in_the_file() -> None:
    # Ticket 21: so write_decisions can name each, a docstring of many lines too.
    text = ('"""mart_dev.z - TODO: say in one line what one row is.\n\nMore.\n"""\n'
            'z = Table(\n    "mart_dev.z",\n    key=None,  # TODO: the columns\n'
            "    does_not_add_up=[],  # TODO: averages\n)\n")
    assert decisions.todo_lines(text) == [
        (1, 'mart_dev.z - TODO: say in one line what one row is.'),
        (8, "does_not_add_up=[],  # TODO: averages")]


def test_a_placeholder_names_itself_and_its_docstring_is_not_read() -> None:
    text = ('"""mart_dev.y - <COLUMN> and <COLUMN_TYPE>: a column."""\n'
            "y = Table(\n    columns={\n        <COLUMN>: <COLUMN_TYPE>,\n    },\n"
            "    location=<LOCATION>,\n)\n")
    assert kinds(text) == [(decisions.PLACEHOLDER, "<COLUMN>"), (decisions.LOCATION, "")]


def test_an_answer_is_written_into_each_open_line() -> None:
    answered = decisions.answered_text(REFERENCE, {
        "location": "/data/team/mart_dev.db/x", "key": ["team"], "types": {"team": "string"}},
        "references/mart_dev__x.py")
    assert answered.unwritten == []
    assert answered.written == ["types: team", "key", "location"]
    assert '    location="/data/team/mart_dev.db/x",' in answered.text
    assert '    key=["team"],' in answered.text
    assert '        "team": "string",\n' in answered.text
    assert kinds(answered.text) == []


def test_none_answers_a_key_that_none_names() -> None:
    answered = decisions.answered_text(REFERENCE, {"key": None}, "references/mart_dev__x.py")
    assert "    key=None,\n" in answered.text
    assert (decisions.KEY, "") not in kinds(answered.text)


def test_a_location_left_none_is_open_with_its_todo_taken_off() -> None:
    text = REFERENCE.replace(
        '    location=None,  # TODO: its own folder, such as "/data/your_team/mart_dev.db/'
        'this_table"', "    location=None,")
    assert (decisions.LOCATION, "") in kinds(text)


def test_a_line_made_already_is_kept_and_a_different_answer_named() -> None:
    todo = '    key=None,  # TODO: the columns that pick out one row, such as key=["team"]'
    made = REFERENCE.replace(todo, '    key=["fails"],')
    answered = decisions.answered_text(made, {"key": ["team"]}, "references/mart_dev__x.py")
    assert '    key=["fails"],' in answered.text
    assert answered.unwritten == [
        "key: kept as references/mart_dev__x.py holds it, made already; to change it, edit "
        'its key= line there (the decisions cell says ["team"])']


def test_a_type_for_a_column_not_guessed_is_named() -> None:
    answered = decisions.answered_text(REFERENCE, {"types": {"fails": "int"}},
                                       "references/mart_dev__x.py")
    assert answered.unwritten == [
        "types: fails's type wasn't a guess: references/mart_dev__x.py gives it already; to "
        "change it, edit its line there"]


# --- write_decisions, in a Project -----------------------------------------------------------


@pytest.fixture
def started(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    set_admin_log()
    monkeypatch.chdir(tmp_path)
    project.start()
    project.add_references("ops.job_runs", query=example_database.query)
    yield tmp_path
    forget_the_projects_modules()


def test_write_decisions_writes_each_answer_and_says_what_is_left(started: Path) -> None:
    report = repr(project.write_decisions({"ops.job_runs": {"key": None}}))
    # Ticket 21: each TODO line left is named, by its line, so no one has to look for it.
    # Toolbox 8.5, ticket 08: no Key, so no first line is proposed from it.
    assert report == ('Wrote 1 answer into references/ops__job_runs.py.\n'
                      'ops.job_runs: 1 TODO line left in references/ops__job_runs.py, which '
                      'waits on nothing: fill it in when you like.\n'
                      '  line 1: ops.job_runs - TODO: say in one line what one row is.\n'
                      'Each Decision of ops.job_runs is made.')
    reference = (started / "references" / "ops__job_runs.py").read_text(encoding="utf-8")
    assert '    key=None,\n' in reference


# --- An answer that matches nothing (Toolbox 8.3, ticket 04) ---------------------------------


@pytest.mark.parametrize("answers, said", [
    ({"ops.job_run": {"key": None}},
     "ops.job_run: no table of the Project has that name; did you mean ops.job_runs?"),
    # Hive sets a name's case aside, and so does the name it may have meant.
    ({"OPS.JOB_RUN": {"key": None}}, "; did you mean ops.job_runs?"),
    ({"ops.job_runs": {"keys": ["run_id"]}},
     "ops.job_runs: 'keys' is no kind of answer; the decisions cell answers location, key, "
     "types, columns, tags, name, sources, pivot_filters, kind, write, version, seed, keep, "
     "original and partition; "
     "did you mean key?"),
    ({"ops.job_runs": {"tag": {"X": "1"}}}, "; did you mean tags?"),
    ({"ops.job_runs": {"types": {"run_idd": "bigint"}}},
     "ops.job_runs: types: run_idd is no column of ops.job_runs; did you mean run_id?"),
    ({"ops.job_runs": {"types": {"amount": "bigint"}}},
     "ops.job_runs: types: amount is no column of ops.job_runs; its columns are run_id, "),
    ({"ops.job_runs": {"types": "bigint"}},
     "ops.job_runs: types: give a dict of each answer by its name, such as "
     "{\"fails\": \"bigint\"}, not 'bigint'"),
    ({"ops.job_runs": {"tags": "'2026-10-31'"}},
     "ops.job_runs: tags: give a dict of each answer by its name, such as "
     "{\"PERIOD_END\": \"'2026-10-31'\"}, not \"'2026-10-31'\""),
    ({"ops.job_runs": {"tags": {"PERIOD_ED": "1"}}},
     "ops.job_runs: tags: PERIOD_ED: ops.job_runs holds no Script tag, so none can be "
     "answered"),
], ids=["table", "table in upper case", "kind", "tag for tags", "column", "column far off",
        "types not a dict", "tags not a dict", "tag of a table with none"])
def test_an_answer_that_matches_nothing_is_refused_writing_nothing(
        started: Path, answers: dict, said: str) -> None:
    reference = started / "references" / "ops__job_runs.py"
    before = reference.read_text(encoding="utf-8")
    # A right answer beside the wrong one, which isn't written either.
    with_key = {**answers,
                "ops.job_runs": {"key": ["run_id"], **answers.get("ops.job_runs", {})}}
    with pytest.raises(ValueError, match="wrote nothing: 1 mistake in the decisions cell, "
                       "each an answer that matches no Decision") as refused:
        project.write_decisions(with_key)
    assert said in str(refused.value)
    assert reference.read_text(encoding="utf-8") == before


def test_each_answer_that_matches_nothing_is_named_at_once(started: Path) -> None:
    with pytest.raises(ValueError, match="2 mistakes in the decisions cell"):
        project.write_decisions({"ops.nothing": {}, "ops.job_runs": {"owner": "me"}})


def test_a_tag_answered_already_is_a_match_for_its_new_answer(started: Path) -> None:
    reference = started / "references" / "ops__job_runs.py"
    reference.write_text(reference.read_text(encoding="utf-8").replace(
        "# --- Aliases", 'TAGS = {\n    "END": "\'2026-10-31\'",  # bare. Answer it ...\n}\n\n'
        "# --- Aliases"), encoding="utf-8")
    said = repr(project.write_decisions({"ops.job_runs": {"tags": {"END": "'2026-09-30'"}}}))
    assert "tags: END is '2026-09-30' now, in place of '2026-10-31'" in said


def test_a_decisions_cell_not_by_table_is_refused(started: Path) -> None:
    with pytest.raises(TypeError, match="which isn't an answer per table"):
        project.write_decisions({"ops.job_runs": ["run_id"]})


# --- Script tags (Toolbox 8.3, ticket 03) ----------------------------------------------------

TAGGED = REFERENCE.replace("# --- Aliases", '''# What each Script tag stands for, as Hive.
TAGS = {
    "PERIOD_END": "<PARM=\\"PERIOD_END\\"/>",  # bare, at daily.hql, line 4. Answer it ...
    "team_2": "<PARM=\\"team_2\\"/>",  # inside quotes. Answer it with no quotes.
}

# --- Aliases''')


def test_a_tag_holding_itself_is_an_open_decision_naming_where_it_stands() -> None:
    tags = [each for each in decisions.open_decisions(TAGGED, "mart_dev.x")
            if each.kind == decisions.TAG]
    assert [(each.subject, each.where, each.quoted) for each in tags] == [
        ("PERIOD_END", "daily.hql, line 4", False), ("team_2", "", True)]
    assert tags[0].question() == (
        "tags: PERIOD_END, bare at daily.hql, line 4: the value with its own quotes, such as "
        "\"'2026-10-31'\", or a number, such as \"5\"")
    assert tags[1].question() == ("tags: team_2, inside quotes: the value with no quotes, "
                                  'such as "failed"')


def test_a_tag_answered_is_written_into_its_line_its_comment_kept() -> None:
    answered = decisions.answered_text(TAGGED, {"tags": {"PERIOD_END": "'2026-10-31'"}},
                                       "references/mart_dev__x.py")
    assert ('    "PERIOD_END": "\'2026-10-31\'",  # bare, at daily.hql, line 4. Answer it'
            in answered.text)
    assert answered.written == ["tags: PERIOD_END"]
    assert answered.changed == []
    assert ("tag", "PERIOD_END") not in kinds(answered.text)
    assert ("tag", "team_2") in kinds(answered.text)


def test_a_tag_answered_again_is_written_over_the_old_value_and_said() -> None:
    first = decisions.answered_text(TAGGED, {"tags": {"PERIOD_END": "'2026-10-31'"}}, "r.py")
    again = decisions.answered_text(first.text, {"tags": {"PERIOD_END": "'2026-09-30'"}},
                                    "r.py")
    assert "'2026-09-30'" in again.text
    assert "'2026-10-31'" not in again.text
    assert again.written == ["tags: PERIOD_END"]
    assert again.changed == ["tags: PERIOD_END is '2026-09-30' now, in place of '2026-10-31'"]


@pytest.mark.parametrize("tags, said", [
    ({"PERIOD_END": 5}, "tags: PERIOD_END is given 5, a Python int: give the Hive as Python "
     "text"),
    ({"PERIOD_END": " "}, "tags: PERIOD_END is given empty text"),
    ({"PERIOD_END": "2026-10-31"}, "tags: PERIOD_END stands bare, so a date needs its own "
     "quotes, or Hive reads it as a subtraction: answer \"'2026-10-31'\""),
    ({"team_2": "'nobody'"}, "tags: team_2 stands inside quotes already, so its answer has "
     'none of its own: write "nobody", without the single quotes'),
], ids=["number", "blank", "bare date", "quoted twice"])
def test_a_tag_answer_in_a_form_that_cant_stand_there_is_named(tags: dict, said: str) -> None:
    answered = decisions.answered_text(TAGGED, {"tags": tags}, "r.py")
    assert answered.written == []
    (unwritten,) = answered.unwritten
    assert unwritten.startswith(said)
    assert [kind for kind, _ in kinds(answered.text)].count("tag") == 2


def test_tags_that_arent_a_dict_write_nothing_here_as_write_decisions_refuses_them() -> None:
    answered = decisions.answered_text(TAGGED, {"tags": "'2026-10-31'"}, "r.py")
    assert answered.written == []
    assert answered.text == TAGGED


def test_a_tag_is_answered_by_its_name_under_tags() -> None:
    (tag,) = [each for each in decisions.open_decisions(TAGGED, "mart_dev.x")
              if each.subject == "team_2"]
    assert decisions.is_answered(tag, {"tags": {"team_2": "nobody"}})
    assert not decisions.is_answered(tag, {"tags": {"PERIOD_END": "x"}})
    assert not decisions.is_answered(tag, {"types": {"team_2": "x"}})


# --- DECISIONS printed to paste (Toolbox 8.3, ticket 05) -------------------------------------


def test_the_open_decisions_print_as_decisions_to_paste() -> None:
    lines = decisions.paste_lines(decisions.open_decisions(TAGGED, "mart_dev.x"))
    assert lines == [
        "DECISIONS = {",
        '    "mart_dev.x": {',
        '        "location": "<FILL IN>",  # its folder, such as '
        '"/data/your_team/mart_dev.db/x"',
        '        "key": "<FILL IN>",  # a list, such as ["job_id", "dt"], or None when no '
        "columns name one row",
        '        "types": {',
        '            "team": "string",  # guessed: its type, if not string, such as "bigint"',
        "        },",
        '        "tags": {',
        '            "PERIOD_END": "<FILL IN>",  # bare at daily.hql, line 4: the value with '
        'its own quotes, such as "\'2026-10-31\'", or a number, such as "5"',
        '            "team_2": "<FILL IN>",  # inside quotes: the value with no quotes, such '
        'as "failed"',
        "        },",
        "    },",
        "}"]
    pasted = ast.literal_eval("\n".join(lines).removeprefix("DECISIONS = "))
    assert pasted["mart_dev.x"]["tags"] == {"PERIOD_END": "<FILL IN>", "team_2": "<FILL IN>"}


THEN = ("in the decisions cell in its place, then run the step's cell that writes the answers "
        "again")


def test_a_fill_in_pasted_and_left_is_no_answer() -> None:
    answer = {"location": "<FILL IN>", "key": "<FILL IN>", "types": {"team": "<FILL IN>"},
              "tags": {"PERIOD_END": "<FILL IN>"}}
    for decision in decisions.open_decisions(TAGGED, "mart_dev.x"):
        assert not decisions.is_answered(decision, answer)
    answered = decisions.answered_text(TAGGED, answer, "r.py")
    assert answered.written == []
    assert answered.text == TAGGED
    assert answered.unwritten == [
        f"location is still <FILL IN>: write its answer {THEN}",
        f"key is still <FILL IN>: write its answer {THEN}",
        f"types: team is still <FILL IN>: write its type {THEN}",
        f"tags: PERIOD_END is still <FILL IN>: write its answer {THEN}"]


def test_what_is_left_of_a_fill_in_is_no_answer_either() -> None:
    answer = {"tags": {"PERIOD_END": "FILL IN", "team_2": "<fill in>"}}
    answered = decisions.answered_text(TAGGED, answer, "r.py")
    assert answered.written == []
    assert answered.text == TAGGED


def test_a_tag_of_a_table_with_tags_names_them_when_none_is_close(started: Path) -> None:
    reference = started / "references" / "ops__job_runs.py"
    reference.write_text(reference.read_text(encoding="utf-8").replace(
        "# --- Aliases", 'TAGS = {\n    "END": "\'2026-10-31\'",  # bare. Answer it ...\n}\n\n'
        "# --- Aliases"), encoding="utf-8")
    with pytest.raises(ValueError, match="tags: RUN_DAY is no Script tag of ops.job_runs; its "
                       "Script tags are END"):
        project.write_decisions({"ops.job_runs": {"tags": {"RUN_DAY": "'2026-10-31'"}}})


# --- Rebuilt or History: each table's kind (Toolbox 8.10, ticket 04) -------------------------

SELECTED = "SELECT r.job_id, COUNT(*) AS runs FROM ops.job_runs r"
# Each write a script may make of mart.t, and the kind proposed for it from what the write
# does to the rows already there, with why; None where the write doesn't say.
WRITES = {
    "drop, create and insert": (
        "DROP TABLE IF EXISTS mart.t;\nCREATE TABLE mart.t (job_id BIGINT, runs BIGINT);\n"
        f"INSERT INTO TABLE mart.t\n{SELECTED} GROUP BY r.job_id;\n",
        "rebuilt", "its script drops it first, then writes it whole"),
    "overwrite with no partition": (
        f"INSERT OVERWRITE TABLE mart.t\n{SELECTED} GROUP BY r.job_id;\n",
        "rebuilt", "its INSERT OVERWRITE names no Partition, so it replaces the whole table"),
    "overwrite of one partition": (
        "INSERT OVERWRITE TABLE mart.t PARTITION (dt = '2026-09-24')\n"
        f"{SELECTED} WHERE r.dt = '2026-09-24' GROUP BY r.job_id;\n",
        "history",
        "its INSERT OVERWRITE replaces each Partition it writes, keeping the others"),
    "insert into": (
        f"INSERT INTO TABLE mart.t\n{SELECTED} GROUP BY r.job_id;\n",
        "history", "its INSERT INTO adds rows to the ones it holds"),
    "reads itself": (
        "INSERT INTO TABLE mart.t\nSELECT r.job_id, COUNT(*) AS runs FROM ops.job_runs r\n"
        "LEFT JOIN mart.t s ON s.job_id = r.job_id WHERE s.job_id IS NULL GROUP BY r.job_id;\n",
        "history", "its write reads its own table, adding to the rows it holds"),
    "dynamic overwrite": (
        "INSERT OVERWRITE TABLE mart.t PARTITION (dt)\n"
        "SELECT r.job_id, COUNT(*) AS runs, r.dt FROM ops.job_runs r\n"
        "GROUP BY r.job_id, r.dt;\n",
        None, "its INSERT OVERWRITE fills dt from its rows' own values, PARTITION (dt), so it "
        "may replace every Partition or only some"),
}


def _converted_kind_line(root: Path, script: str) -> str:
    """The KIND line of the one table convert makes of `script`."""
    (root / "t.hql").write_text(script, encoding="utf-8")
    project.convert("t", files=["t.hql"], query=example_database.query, database="ops")
    reference = (root / "references" / "mart_dev__t_mart.py").read_text(encoding="utf-8")
    (line,) = [line for line in reference.split("\n") if line.startswith("KIND = ")]
    return line


@pytest.fixture
def placed(started: Path) -> Path:
    """A Project whose Dev Database places each table under its location_root."""
    databases = started / "admin" / "databases.py"
    databases.write_text(databases.read_text(encoding="utf-8")
                         .replace('"<DEV_DATABASE>"', '"mart_dev"')
                         .replace('"<DEV_LOCATION_ROOT>"', '"/data/team"'), encoding="utf-8")
    return started


@pytest.mark.parametrize("write", list(WRITES))
def test_each_write_proposes_its_tables_kind_saying_why(placed: Path, write: str) -> None:
    script, proposed, why = WRITES[write]
    line = _converted_kind_line(placed, script)
    said = repr(project.check())
    if proposed is None:
        assert line == f"KIND = None  # TODO: nothing proposed: {why}"
        assert ("mart_dev.t_mart: kind: Rebuilt or History table, nothing proposed, as "
                f"{why}: answer") in said
        assert ('        "kind": "<FILL IN>",  # "rebuilt" or "history": nothing proposed'
                in said)
    else:
        assert line == f'KIND = "{proposed}"  # TODO: proposed {proposed}: {why}'
        assert (f"mart_dev.t_mart: kind: proposed a {proposed.capitalize()} table, as {why}: "
                'accept it with "proposed"') in said
        assert f'        "kind": "{proposed}",  # proposed, as {why}' in said


def test_a_proposed_kind_is_open_until_accepted_then_read_as_answered(placed: Path) -> None:
    _converted_kind_line(placed, WRITES["overwrite of one partition"][0])
    reference = placed / "references" / "mart_dev__t_mart.py"
    assert decisions.table_kind(reference.read_text(encoding="utf-8")) is None
    project.write_decisions({"mart_dev.t_mart": {"kind": "proposed"}})
    text = reference.read_text(encoding="utf-8")
    assert ('KIND = "history"  # answered, accepting the proposed history: its INSERT '
            "OVERWRITE replaces each Partition it writes, keeping the others") in text
    assert decisions.table_kind(text) == decisions.TableKind.HISTORY
    assert not decisions.open_decisions(text, "mart_dev.t_mart", (decisions.TABLE_KIND,))
    # Answering again changes it, and check() never lists the answered line as # proposed.
    project.write_decisions({"mart_dev.t_mart": {"kind": "rebuilt"}})
    text = reference.read_text(encoding="utf-8")
    assert decisions.table_kind(text) == "rebuilt"
    # An answer that isn't the proposal says so, so the comment reads as one state (ticket 16).
    assert 'KIND = "rebuilt"  # answered, in place of the proposed history: ' in text
    assert "KIND = " not in repr(project.check())


@pytest.mark.parametrize("kind, said", [
    ("daily", "mart_dev.t_mart: kind: 'daily' is no kind of table: answer \"rebuilt\", "
     "\"history\" or \"proposed\""),
    ("proposed", "mart_dev.t_mart: kind: nothing was proposed for mart_dev.t_mart, so there "
     "is nothing to accept: answer \"rebuilt\" or \"history\""),
], ids=["no kind", "nothing proposed"])
def test_a_kind_that_cant_be_written_is_refused(placed: Path, kind: str, said: str) -> None:
    _converted_kind_line(placed, WRITES["dynamic overwrite"][0])
    with pytest.raises(ValueError, match="wrote nothing") as refused:
        project.write_decisions({"mart_dev.t_mart": {"kind": kind}})
    assert said in str(refused.value)


def test_a_table_with_no_kind_line_has_no_kind_to_answer(started: Path) -> None:
    # A Table reference the references Workflow added has no kind: no write of yours makes it.
    with pytest.raises(ValueError, match="ops.job_runs: kind: ops.job_runs has no kind to "
                       "decide"):
        project.write_decisions({"ops.job_runs": {"kind": "rebuilt"}})
