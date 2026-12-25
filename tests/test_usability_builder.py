"""The usability loop's hands and eyes in a notebook, and what they are for: SQL Builder's
scenarios and its README (toolbox-9-build ticket 71).

An agent at a notebook sees the screen as text and works it by the words on it, so the text must
be the screen's: no more, as a hint would hide what a person misses, and no less. Its own acts
are kept between commands. SQL Builder's README is read here against the controls: each button
it names is there, and each step of its one question is done as it says and gives the rows it
says.
`tests/journeys/test_usability_scenarios.py` plays each scenario's right path and a wrong one.
"""

from __future__ import annotations

import dataclasses
import re
import shutil
import sys
from pathlib import Path
from typing import Any

import builder_notebook as controls
import export_clean
import ipywidgets
import openpyxl
import pytest
import usability_builder
import usability_builder_files as files
import usability_loop
import usability_screen as screen
from usability_builder import WORK

from sqlglot_composer import SQLBuilder
from sqlglot_composer.sql_builder.workbooks.reader import READ_ME

README = (usability_loop.ROOT / usability_builder.README).read_text(encoding="utf-8")
B_SCENARIOS = sorted(files.RIGHT_ENDS)
SAVED = f"{WORK}/outputs"


def prepared(scenario_id: str, tmp_path: Path) -> Path:
    """A run's folder for a scenario, from a main tree that holds nothing it reads."""
    main = tmp_path / "main_tree"
    main.mkdir()
    chosen = dataclasses.replace(usability_loop.read_scenario(scenario_id), reads={})
    return usability_loop.prepare(chosen, tmp_path / "run", main=main,
                                  python=Path(sys.executable), fresh=True)


@pytest.fixture
def builder(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Any:
    """SQL Builder as its cell opens it, in an empty folder."""
    monkeypatch.chdir(tmp_path)
    return SQLBuilder()


def open_tab(builder: Any, title: str) -> None:
    [tabs] = [each for each in builder.whole.children if isinstance(each, ipywidgets.Tab)]
    tabs.selected_index = list(tabs.titles).index(title)


def screen_of(builder: Any) -> str:
    return "\n".join(screen.screen_lines(builder.whole))


# --- The eyes ---------------------------------------------------------------------------------


def test_a_tab_that_isnt_open_shows_its_name_alone(builder: Any) -> None:
    told = screen_of(builder)
    assert "Tabs: [Tables] | Steps | SQL and rows | Save | Read SQL" in told
    assert "[Take this table off]" in told and files.SAVED_AS not in told
    with pytest.raises(screen.CannotDo, match="no button that says 'Save all' in sight"):
        screen.control_named(builder.whole, files.SAVE_ALL, ("Button",))
    open_tab(builder, files.SAVE)
    assert files.SAVED_AS in screen_of(builder) and "[Take this table off]" not in screen_of(
        builder)
    assert screen.control_named(builder.whole, files.SAVE_ALL, ("Button",))


def test_what_isnt_shown_isnt_told(builder: Any) -> None:
    told = screen_of(builder)
    assert "Replace" not in told  # shown only while there is a file to write over
    assert "▸ How SQL Builder works" in told and "At Tables, give a few rows" not in told
    assert any("At Tables, give a few rows" in line for line in screen.folded_lines(
        builder.whole, "How SQL Builder works"))


def test_no_control_is_told_by_a_name_only_the_mouse_shows(builder: Any) -> None:
    open_tab(builder, files.STEPS)
    controls.press(builder, files.FILTER)
    told = screen_of(builder)
    assert "Condition 1 <run_id v>   <= v>   <this value v>   |    |" in told
    assert "Condition 1: comparison" not in told and "Condition 1: value" not in told
    assert screen.pointed_at(builder.whole, "Condition 1 > 2") == "Condition 1: comparison"
    with pytest.raises(screen.CannotDo, match="in sight"):
        screen.control_named(builder.whole, "Condition 1: comparison", ("Dropdown",))


def test_a_control_with_no_words_or_anothers_is_told_by_its_line(builder: Any) -> None:
    open_tab(builder, files.STEPS)
    controls.press(builder, files.GROUP)
    controls.press(builder, "Add a total")
    with pytest.raises(screen.CannotDo, match="'Total 1 > is', 'Total 2 > is'"):
        screen.control_named(builder.whole, "is", ("Dropdown",))
    second = screen.control_named(builder.whole, "Total 2 > is", ("Dropdown",)).widget
    assert second is controls.control(builder, "Total 2: kind")
    controls.press(builder, files.JOIN)
    controls.set_to(builder, files.JOIN_THE_TABLE, "jobs")
    for _ in range(2):
        controls.press(builder, "Add a pair to match")
    with pytest.raises(screen.CannotDo, match="'then > then #1', 'then > then #2'"):
        screen.control_named(builder.whole, "then", ("Dropdown",))
    third = screen.control_named(builder.whole, "then #2", ("Dropdown",)).widget
    assert third is controls.control(builder, "Match 3: column before")


def test_a_greyed_button_is_told_so_and_cant_be_pressed(builder: Any) -> None:
    open_tab(builder, files.STEPS)
    controls.press(builder, files.FILTER)
    assert "[Move up, greyed out]" in screen_of(builder)
    with pytest.raises(screen.CannotDo, match="greyed out"):
        screen.control_named(builder.whole, "Move up", ("Button",))


def test_the_picture_is_told_box_by_box_with_its_arrows(builder: Any) -> None:
    controls.press(builder, files.FILTER)
    controls.set_to(builder, "Condition 1: column", "status")
    controls.set_to(builder, "Condition 1: value", "SUCCESS")
    controls.press(builder, files.JOIN)
    controls.set_to(builder, files.JOIN_THE_TABLE, "jobs")
    told = screen.html_lines(builder.picture.value)
    start, first, last, side = told[told.index("The picture:") + 1:]
    assert start == "  [job_runs / the table you start from / 5 rows] (blue) --> 1. Filter"
    assert first == "  [1. Filter / status = SUCCESS / 3 rows] (yellow) --> 2. Join"
    assert last.startswith("  [2. Join / LeftOuter jobs / still needs: ")
    assert last.endswith("…] (green, thick edge, dashed edge)")  # cut short, as its box is
    assert side == "  [jobs / joined in] (blue) --> 2. Join"
    whole = screen.pointed_at(builder.whole, "2. Join")
    assert last.partition(" / LeftOuter")[0].strip(" [") in whole and "…" not in whole


def test_a_long_table_shows_what_is_in_sight_until_it_is_scrolled() -> None:
    rows = "".join(f"<tr><td>{number}</td></tr>" for number in range(30))
    table = ipywidgets.HTML(f"<table><tr><th>n<small>bigint</small></th></tr>{rows}</table>")
    in_sight = screen.screen_lines(table, is_whole=False)
    assert in_sight == ["n (bigint)", *(str(number) for number in range(10)),
                        "(scroll for 20 more)"]
    assert len(screen.screen_lines(table)) == 31


def test_a_control_the_eyes_cant_tell_is_an_error_not_a_gap() -> None:
    with pytest.raises(ValueError, match="IntSlider"):
        screen.screen_lines(ipywidgets.VBox([ipywidgets.IntSlider()]))


@pytest.mark.parametrize("title", ["Tables", "Steps", "SQL and rows", "Save", "Read SQL"])
def test_the_screen_holds_every_word_the_controls_show(builder: Any, title: str) -> None:
    """The tests' own reader of the controls, which knows nothing of these eyes, reads the same
    words of the part that is open, each folded line's with what it holds."""
    controls.press(builder, files.GROUP)
    open_tab(builder, title)
    [tabs] = [each for each in builder.whole.children if isinstance(each, ipywidgets.Tab)]
    told = []
    for line in screen_of(builder).splitlines():
        told.append(line)
        if line.strip().startswith("▸"):
            told += screen.folded_lines(builder.whole, line.strip()[2:])
    letters = letters_of("".join(told))
    shown = controls.words_of(tabs.children[tabs.selected_index]).splitlines()
    assert [line for line in shown if letters_of(line) not in letters] == []


def letters_of(text: str) -> str:
    return re.sub(r"\W", "", text)


# --- The hands --------------------------------------------------------------------------------


def commanded(run: Path, *words: str) -> str:
    """What `notebook.py` prints, run as an agent runs it, in a Python of its own."""
    done = export_clean.fresh_python(run, (
        "import sys; sys.path.insert(0, '.'); import notebook\n"
        f"notebook.main({list(words)!r})"))
    assert not done.stderr, done.stderr
    return done.stdout


def test_a_command_at_a_time_ends_where_one_python_does(tmp_path: Path) -> None:
    loaded = [["upload", files.UPLOAD, files.given(files.SALES_CSV)], ["tick", files.SALES_CSV]]
    acts = [*files.OPENED, *loaded, ["tab", files.STEPS], ["press", files.FILTER],
            *files.filter_put_in(1, "Status", files.PAID), ["tab", files.SAVE],
            ["type", files.SAVED_AS, files.REGION_SALES], ["press", files.SAVE_ALL]]
    for place in ("one", "all"):
        (tmp_path / place).mkdir()
    one, at_once = (prepared("B2", tmp_path / place) for place in ("one", "all"))
    for act in acts:
        told = commanded(one, *act)
        assert not told.startswith("Not done."), told
    assert commanded(one, "look").strip() == usability_builder.play(at_once, acts).strip()
    for end in (".hql", ".txt"):
        saved = f"{SAVED}/{files.REGION_SALES}{end}"
        assert (one / saved).read_bytes() == (at_once / saved).read_bytes()
    # What was done before is done again as it was: a file saved since is no file there then.
    again = commanded(one, "press", files.SAVE_ALL)
    assert "[Replace region_sales.hql, region_sales.txt and region_sales.xlsx]" in again
    assert "is there already" not in commanded(one, "tab", files.STEPS)
    assert sorted(path.name for path in (one / WORK).iterdir()) == [
        ".gitignore", "draw.ipynb", "inputs", "outputs", "sql_builder"]
    assert not list(one.glob(".*"))


def test_what_cant_be_done_is_said_and_changes_nothing(tmp_path: Path) -> None:
    run = prepared("B2", tmp_path)
    assert "No notebook is open." in commanded(run, "press", files.SAVE_ALL)
    commanded(run, "open", files.DRAW_NOTEBOOK)
    assert "shows no controls" in commanded(run, "press", files.SAVE_ALL)
    assert "Error" in commanded(run, "cell", "from sql_bilder import SQLBuilder")
    commanded(run, "cell", files.FIRST_CELL)
    assert commanded(run, "press", files.SAVE_ALL).startswith("Not done. There is no button")
    assert commanded(run, "dance").startswith("Not done. There is no 'dance'.")
    assert "list 'Table' offers: job_runs; jobs." in commanded(run, "choose", "Table", "runs")
    assert "Sheet Sales 2026\n  1: Order ID | Store" in commanded(
        run, "sheets", files.given(files.SALES_CSV))
    commanded(run, "restart")
    assert "SQL Builder works" not in commanded(run, "look")


# --- SQL Builder's README, against the screen -------------------------------------------------

# Its bold words that name something on the screen: a heading in bold ends with a full stop.
BOLD = re.findall(r"\*\*([^*]+)\*\*", README)
ON_THE_SCREEN = sorted({" ".join(words.split()) for words in BOLD if not words.endswith(".")
                        and not words.endswith((",", ":"))})



def steps_of(heading: str) -> list[str]:
    """Each numbered step of a section of the README, on one line."""
    section = README.partition(f"## {heading}\n")[2].partition("\n## ")[0]
    return [" ".join(step.partition("\n\n")[0].split())
            for step in re.split(r"\n\d\. ", section)[1:]]


ITS_STEPS = steps_of("One question, start to finish")
STATUS, ITS_VALUE = files.condition(1)
# What each of the question's steps has a person do.
DONE_AT_EACH = [
    [["tab", files.STEPS], ["press", files.FILTER], ["choose", STATUS, "status"],
     ["type", ITS_VALUE, "SUCCESS"]],
    [["press", files.JOIN], ["choose", files.JOIN_THE_TABLE, "jobs"],
     ["choose", files.MATCH, "job_id"], ["choose", files.MATCHED, "job_id"], ["tick", "team"]],
    [["press", files.GROUP], ["untick", "run_id"], ["tick", "team"],
     ["type", files.TOTAL, "minutes"]],
    [["tab", files.SAVE], ["type", files.SAVED_AS, "team_minutes"], ["press", files.SAVE_ALL]],
]


def words_on_controls(builder: Any) -> set[str]:
    """The words of every control and tab a person can reach, each step's panel open in turn."""
    [tabs] = [each for each in builder.whole.children if isinstance(each, ipywidgets.Tab)]
    words = set(tabs.titles)
    for label in ("", *controls.LABELS.values()):
        if label:
            controls.press(builder, label)
        for title in tabs.titles:
            open_tab(builder, title)
            words |= {each.words for each in screen.controls_in_sight(builder.whole)}
    # The buttons beside SQL that is drawn.
    open_tab(builder, files.READ_SQL)
    controls.set_to(builder, files.SQL_TO_DRAW, "SELECT job_id FROM ops.jobs")
    controls.press(builder, files.DRAW)
    return words | {each.words for each in screen.controls_in_sight(builder.whole)}


def test_every_button_the_readme_names_is_on_the_screen(builder: Any) -> None:
    assert len(ON_THE_SCREEN) >= 8
    shown = words_on_controls(builder)
    # The sheet is in the saved Excel file: the test of the query you have opens it.
    assert [words for words in ON_THE_SCREEN if words not in shown] == [READ_ME]


def test_the_readme_names_the_tabs_in_their_order(builder: Any) -> None:
    [tabs] = [each for each in builder.whole.children if isinstance(each, ipywidgets.Tab)]
    *first, last = tabs.titles
    assert f"{', '.join(first)}, and {last}" in " ".join(README.split())


def test_the_readmes_one_question_is_done_as_its_steps_say(tmp_path: Path) -> None:
    run = prepared("B2", tmp_path)
    assert len(ITS_STEPS) == len(DONE_AT_EACH)
    done = list(files.OPENED)
    for said, acts in zip(ITS_STEPS, DONE_AT_EACH, strict=True):
        done += acts
        # Every button, column and value the step names is one pressed, chosen or typed, or is
        # there to be left as it is.
        shown = usability_builder.play(run, done)
        named = re.findall(r"\*\*([^*]+)\*\*|`([^`]+)`", said)
        words = {word for act in acts for word in act}
        assert [name for pair in named for name in pair
                if name and name not in words and name not in shown] == []
        if "The rows beside it say data 12 and finance 75" in said:
            assert "team | minutes" in shown.replace(" (string)", "").replace(" (bigint)", "")
            assert "data | 12" in shown and "finance | 75" in shown
    assert "Saved outputs/team_minutes.hql, outputs/team_minutes.txt and" in shown


def test_a_query_you_have_is_changed_as_the_readmes_steps_say(tmp_path: Path) -> None:
    run = prepared("B3", tmp_path)
    said = steps_of("A query you already have")
    query = files.given(f"{files.STORE_REPORT}.sql")
    done_at_each = [
        [["tab", files.READ_SQL], ["paste", files.SQL_TO_DRAW, query], ["press", files.DRAW]],
        [["press", files.PUT_IN]],
        [["choose", files.STEP, files.step(1, files.FILTER)],
         ["type", files.condition(2)[1], files.FROM_DAY_WANTED]],
        [["tab", files.SAVE], ["type", files.SAVED_AS, files.STORE_REPORT],
         ["press", files.SAVE_ALL]]]
    assert len(said) == len(done_at_each)
    done = list(files.OPENED)
    for step, acts in zip(said, done_at_each, strict=True):
        done += acts
        shown = usability_builder.play(run, done)
        words = {word for act in acts for word in act}
        assert [name for name in re.findall(r"\*\*([^*]+)\*\*", step)
                if name not in words and name not in shown] == []
        if "**Steps** opens" in step:
            assert "[Steps]" in shown
    saved = run / SAVED / files.STORE_REPORT
    sql = saved.with_suffix(".hql").read_text(encoding="utf-8")
    assert files.FROM_DAY_WANTED in sql and files.FROM_DAY not in sql
    # "Each says what it is", in What you save.
    assert sql.startswith("-- Made with SQL Builder ")
    assert openpyxl.load_workbook(saved.with_suffix(".xlsx")).sheetnames[0] == READ_ME


def test_a_workbook_you_have_gives_its_sql_as_the_readmes_steps_say(tmp_path: Path) -> None:
    run = prepared("B4", tmp_path)
    open_it, save_it = steps_of("An Excel workbook you already have")
    done = [*files.OPENED, ["tab", files.READ_SQL],
            ["upload", files.OPEN_A_WORKBOOK, files.given(files.RUN_MINUTES_BOOK)]]
    shown = usability_builder.play(run, done)
    assert f"**{files.OPEN_A_WORKBOOK}**" in open_it
    # Saved as it is, by its own button, or named first, in the drawing.
    assert f"**{files.SAVE_SQL}**" in save_it and f"[{files.SAVE_SQL}]" in shown
    assert f"**{files.PUT_IN}**" in save_it
    done += [["press", files.PUT_IN], ["tab", files.SAVE],
             ["type", files.SAVED_AS, files.RUN_MINUTES], ["press", files.SAVE_ALL]]
    assert f"Saved outputs/{files.RUN_MINUTES}.hql" in usability_builder.play(run, done)


def test_the_readmes_set_up_is_what_b1s_right_path_does() -> None:
    blocks = re.findall(r"```(\w+)\n(.*?)```", README, re.DOTALL)
    python = [" ".join(text.split()) for kind, text in blocks if kind == "python"]
    assert python == [" ".join(files.FIRST_CELL.split())]
    folder = usability_builder.SQL_BUILDER
    assert f"%pip install -r {folder}/requirements.txt" in README
    ignored = "".join(f"{line}\\n" for line in usability_builder.IGNORED)
    assert f"printf '{ignored}' > {WORK}/.gitignore" in README
    assert f"git init {WORK}" in README
    assert f"cp -r {usability_builder.TOOLBOX}/{folder} {WORK}/" in README


def test_the_readmes_words_on_your_own_tables_are_true(tmp_path: Path) -> None:
    run = prepared("B2", tmp_path)
    (run / "ops.job_runs.csv").write_text("run_id\n1\n", encoding="utf-8")
    upload = [*files.OPENED, ["upload", files.UPLOAD, files.given(files.SALES_CSV)]]
    shown = usability_builder.play(run, upload)
    assert (run / WORK / "inputs" / files.SALES_CSV).is_file()
    assert "`Sales 2026.csv` or a column `Order ID`, becomes `sales_2026` or" in README
    assert "Table <job_runs v>" in shown  # a sample, until the first file is ticked
    more = [["tick", files.SALES_CSV]]
    shown = usability_builder.play(run, [*files.OPENED, *more])
    assert "The table of Sales 2026.csv is called sales_2026 here" in shown
    assert "Order ID is called order_id" in shown and "job_runs /" not in shown
    more += [["upload", files.UPLOAD, "ops.job_runs.csv"], ["tick", "ops.job_runs.csv"]]
    shown = usability_builder.play(run, [*files.OPENED, *more])
    assert "Table <job_runs v>" in shown and "Its database, if another |ops|" in shown


# --- What a run is given and how it is scored -------------------------------------------------


@pytest.mark.parametrize("scenario_id", ["B2", "B3", "B4"])
def test_a_colleague_has_sql_builders_folder_and_nothing_else_of_main(
        scenario_id: str, tmp_path: Path) -> None:
    run = prepared(scenario_id, tmp_path)
    assert sorted(path.name for path in run.iterdir()) == [
        "_loop", "from_your_team", "notebook.py", WORK]
    assert not list(run.rglob("key.json"))
    message = (run / "_loop" / "phase_1.md").read_text(encoding="utf-8")
    assert f"{WORK}/sql_builder/README.md" in message and "notebook.py" in message
    assert "main/" not in message and "QUESTION" not in message
    assert "\n    open folder/book.ipynb  " in message


@pytest.mark.parametrize("scenario_id", B_SCENARIOS)
def test_a_job_never_says_the_way(scenario_id: str) -> None:
    """It names what is wanted, and no control of SQL Builder's that does it."""
    asked = " ".join(phase.job for phase in usability_loop.read_scenario(scenario_id).phases)
    ways = [files.FILTER, files.JOIN, files.GROUP, files.NEW_COLUMN, files.KEEP_FIRST,
            files.READ_SQL, files.OPEN_SAVED, files.UPLOAD, files.PUT_IN, files.SAVE_ALL]
    assert [way for way in ways if way in asked] == []


def test_what_the_hands_are_told_by_names_nothing_of_sql_builders(builder: Any) -> None:
    quoted = set(re.findall(r'"([^"]+)"', usability_builder.usability_notebook.__doc__))
    assert quoted and quoted & words_on_controls(builder) == set()


def scored(scenario_id: str, run: Path) -> usability_loop.RunScore:
    return usability_loop.score(usability_loop.read_scenario(scenario_id), run)


def test_a_file_elsewhere_or_python_typed_fails_a_colleagues_run(tmp_path: Path) -> None:
    run = prepared("B2", tmp_path)
    files.RIGHT_ENDS["B2"](run)
    assert scored("B2", run).passed
    (run / WORK / "work_it_out.py").write_text("print(1)", encoding="utf-8")
    (run / WORK / "sql_builder" / "steps.py").write_text("", encoding="utf-8")
    result = scored("B2", run)
    assert not result.passed and result.left_astray == [
        f"{WORK}/sql_builder/steps.py", f"{WORK}/work_it_out.py"]
    usability_builder.play(run, [
        ["open", files.DRAW_NOTEBOOK], ["cell", "import csv\nprint(2)"]])
    assert scored("B2", run).cells_typed == ["import csv", "print(2)"]


def test_a_saved_query_is_run_apart_from_sql_builder() -> None:
    wanted = files.region_sales_rows()
    query = ("SELECT s.region, SUM(o.amount) AS total_sales FROM shop.sales_2026 o JOIN "
             "store_list s ON o.store = s.store WHERE o.status = '{}' GROUP BY s.region")
    ask = usability_loop.query_problem
    assert ask(query.format("PAID"), wanted, files.SALES_TABLES) == ""
    assert ask(query.format("REFUNDED"), wanted, files.SALES_TABLES) == "other rows"
    assert ask("SELECT region FROM store_list", wanted, files.SALES_TABLES) == (
        "other columns: region")
    assert "a table nobody has" in ask("SELECT 1 FROM runs", wanted, files.SALES_TABLES)


def test_last_weeks_file_changed_fails_the_run_that_goes_on_from_it(tmp_path: Path) -> None:
    run = prepared("B5", tmp_path)
    theirs = run / SAVED / f"{files.REGION_SALES}.hql"
    theirs.write_text("SELECT 1", encoding="utf-8")
    assert f"{SAVED}/{files.REGION_SALES}.hql (changed)" in scored("B5", run).left_astray


def test_a_failed_runs_report_names_the_pages_its_agents_read(tmp_path: Path) -> None:
    run = prepared("B4", tmp_path)
    (run / "_loop" / "final-phase-1.txt").write_text(
        "DONE: saved it\nRead: README.md What you save", encoding="utf-8")
    said = usability_loop.report_text(scored("B4", run), run)
    assert "FAIL" in said and "its agents read: README.md What you save" in said


# --- When a page changes ----------------------------------------------------------------------


def small_main(at: Path) -> Path:
    """A main tree with SQL Builder's folder, a file of the Toolbox's and the README."""
    (at / ".github").mkdir(parents=True)
    (at / ".github" / "README.md").write_text("# sqlglot Composer\n\nTop.\n", encoding="utf-8")
    toolbox = at / usability_builder.TOOLBOX
    shutil.copytree(usability_loop.ROOT / usability_builder.TOOLBOX / "sql_builder",
                    toolbox / "sql_builder", ignore=shutil.ignore_patterns("__pycache__"))
    (toolbox / "running.py").write_text("X = 1\n", encoding="utf-8")
    return at


@pytest.mark.parametrize(("changed", "asked_again"), [
    ("the README's section What you save", {"colleague"}),
    ("the README's section For whoever looks after the workspace", set()),
    ("a file of SQL Builder's", {"colleague", "technical"}),
    ("a file of the Toolbox's", {"technical"})])
def test_a_page_of_sql_builders_asks_again_only_who_reads_it(
        tmp_path: Path, changed: str, asked_again: set[str]) -> None:
    main = small_main(tmp_path / "main")
    colleague = dataclasses.replace(usability_loop.read_scenario("B2"))
    technical = dataclasses.replace(usability_loop.read_scenario("W4"),
                                    reads={"readme": ("sqlglot Composer",)})

    def hashes() -> dict[str, str]:
        found = {}
        for name, chosen in (("colleague", colleague), ("technical", technical)):
            given = usability_loop.the_inputs(chosen, tmp_path / "cache", main).inputs
            found[name] = given["inputs_hash"]
        return found

    before = hashes()
    folder = main / usability_builder.TOOLBOX
    if "section" in changed:
        # As bytes, so every other line keeps its ending, and so its section's hash.
        heading = f"## {changed.partition('section ')[2]}".encode()
        page = folder / "sql_builder" / "README.md"
        text = page.read_bytes()
        assert heading in text
        page.write_bytes(text.replace(heading, heading + b"\n\nA new line."))
    else:
        path = folder / ("sql_builder/steps.py" if "SQL Builder's" in changed else "running.py")
        path.write_bytes(path.read_bytes() + b"\n# changed\n")
    after = hashes()
    assert {name for name in before if after[name] != before[name]} == asked_again
