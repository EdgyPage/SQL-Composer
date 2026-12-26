"""Scripts and their Conversions, run side by side: what `test_convert_events.py`,
`test_convert_work_scripts.py` and `test_convert_made_scripts.py` share.

`Case` holds the tables there before the script and the script's own files. `convert` turns it
into a Project's tables, and `differences` runs both: the oracle, `ByPlaceHive`, runs the
script, a session for each file, and the converted create() and write()s, each table after those
it reads. Both start from tables that hold the same rows, both run twice, and every row of every
table is compared.

A converted table may differ from its script's only where a printed line names it and what it
says is true. Two lines do, and each is carried out before the rows are compared again:

- the script empties Partitions write() keeps: the line shows the call to admin.drop_partitions
  to run before or after each write(), and it is run as printed; where it leaves a value to
  write, "...", the value the line names is written there, or, where it names none the script
  gives, the Partitions the script left empty are dropped in its place;
- the script empties the table after its last write: the line says it empties it and that
  "write() doesn't", and the table is emptied after the last write().

A case with `days` is run on one day, then the next: @DAY@ in its files is the day. convert is
given the first day's script, or, `tagged`, one with a Script tag in the day's place. Before
each run the converted files' day is changed where a user changes it, in the SET value or the
tag's answer; the lines convert printed stay as they were.
"""

from __future__ import annotations

import ast
import contextlib
import io
import itertools
import re
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

from sqlglot_checks.by_place_hive import ByPlaceHive, Held, Row, as_type

import sqlglot_composer
from sqlglot_composer import Project, Statement, admin, onboarding, run_execute

IN_PARTITIONS = {"dt": ["2026-09-20", "2026-09-23", "2026-09-24", "2026-09-25"],
                 "team": ["a", "b"], "mth": [8, 9], "month": ["2026-08", "2026-09"],
                 "country": ["US", "CA"]}
TAG = '<PARM="DAY"/>'


@dataclass
class Case:
    """The CREATE TABLEs of the tables that hold rows before the script runs, and the script's
    files, by name, in the order convert is given them. `ran_first` names a file that runs
    before the others, as they read what it writes. `written_in_turn` names the converted
    tables in the order they are written, where it isn't each after those it reads."""

    before: str
    files: dict[str, str]
    ran_first: str = ""
    days: tuple[str, ...] = ()
    tagged: bool = False
    written_in_turn: tuple[str, ...] = ()

    def in_the_order_run(self) -> list[str]:
        names = sorted(self.files, key=lambda name: name != self.ran_first)
        return [self.files[name] for name in names]

    def on_each_run(self) -> list[Case]:
        """The case as each of its two runs has it, its day written in."""
        return [self._with(day) for day in self.days] or [self, self]

    def as_converted(self) -> Case:
        """The case as convert is given it."""
        if self.tagged:
            return self._with(TAG)
        return self.on_each_run()[0]

    def _with(self, day: str) -> Case:
        return replace(self, files={name: text.replace("@DAY@", day)
                                    for name, text in self.files.items()})


def one_file(before: str, script: str, **more: Any) -> Case:
    return Case(before, {"given.hql": script}, **more)


def new_name(original: str) -> str:
    """The converted table's name: team_x.minutes becomes mart_dev.minutes_team_x."""
    database, table = original.split(".")
    return f"mart_dev.{table}_{database}"


def _with_rows(case: Case) -> ByPlaceHive:
    """A Hive that holds the tables there before the script, a row in each Partition."""
    hive = ByPlaceHive()
    sources = set(hive.tables)
    hive.execute(case.before)
    for name in set(hive.tables) - sources:
        held = hive.tables[name]
        parts = itertools.product(*(IN_PARTITIONS[column] for column in held.partitions))
        held.rows = [(*(as_type(9000 + 100 * place + number, kind)
                        for place, kind in enumerate(held.data.values())), *partition)
                     for number, partition in enumerate(parts)]
    return hive


def convert(case: Case, *, described: bool = True, database: str = "default",
            staging: dict[str, str] | None = None,
            overwrite: dict[str, str] | None = None) -> str:
    """Convert the case in the Project folder's admin/, and give back what convert printed.
    With `described`, DESCRIBE answers for the tables there before the script. `staging` and
    `overwrite` are the user's answers, as convert takes them."""
    case = case.as_converted()
    hive = _with_rows(case) if described else ByPlaceHive()
    printed = io.StringIO()
    with contextlib.redirect_stdout(printed):
        if list(case.files) == ["given.hql"]:
            onboarding.convert("minutes", case.files["given.hql"], query=hive.query,
                               database=database, staging=staging, overwrite=overwrite)
        else:
            for name, text in case.files.items():
                Path(name).write_text(text, encoding="utf-8")
            onboarding.convert("minutes", files=list(case.files), query=hive.query,
                               database=database, staging=staging, overwrite=overwrite)
    return printed.getvalue()


def lines_that_empty(printed: str, original: str) -> list[str]:
    """Each printed line that says the script empties the table, or some of its Partitions."""
    name = new_name(original)
    return [line for line in printed.splitlines()
            if name in line and re.search(r"\b(empties|drops)\b", line)]


def calls_printed(printed: str, dev: str, when: str) -> list[str]:
    """The Python convert shows under each line about a converted table, to run `when`,
    "before" its write() or "after"."""
    return [calls for _, calls in lines_with_calls(printed, dev, when)]


def lines_with_calls(printed: str, dev: str, when: str) -> list[tuple[str, str]]:
    """Each such line with the Python under it."""
    found, lines = [], printed.splitlines()
    for number, line in enumerate(lines):
        code = []
        for each in lines[number + 1:]:
            if not each.startswith("    "):
                break
            code.append(each.removeprefix("    "))
        is_before = "just before each write()" in line
        if line.startswith(f"{dev}: ") and code and is_before == (when == "before"):
            found.append((line, "\n".join(code)))
    return found


def with_values_written(line: str, calls: str, values: dict[str, str]) -> str:
    """`calls` with each "..." filled in with the value its line names, one for all or one for
    each in turn; as they were where the line names none of `values`."""
    named = re.findall(r"\$\{[^}]+\}|<PARM=\"\w+\"/>", line.partition('In place of "..."')[2])
    if not named or not set(named) <= set(values):
        return calls
    places = calls.count('"..."')
    if len(named) == 1:
        named *= places
    assert len(named) == places, f"{line}\n{calls}"
    for name in named:
        calls = calls.replace('"..."', f'"{values[name]}"', 1)
    return calls


def values_of(case: Case, day: str) -> dict[str, str]:
    """The value of each variable the script's SET lines give, and of its Script tag, each as
    the script may name it."""
    values = {TAG: day}
    for text in case.files.values():
        for space, name, value in re.findall(
                r"(?im)^\s*SET\s+(?:(hivevar|hiveconf):)?(\w+)\s*=\s*([^;\n]+?)\s*;", text):
            values[f"${{{(space or 'hiveconf').lower()}:{name}}}"] = value
            if space.lower() == "hivevar":
                values[f"${{{name}}}"] = value
    return values


def _drops_asked(calls: str, project: Project) -> list[Statement]:
    """The Statement of each admin.drop_partitions(table, where=...) in the lines convert
    shows, whose names their import must give."""
    [imported, assigned, *sends] = ast.parse(calls).body
    names = {name.name for name in imported.names}
    table = project.table(ast.literal_eval(assigned.value.args[0]))
    drops = []
    for send in sends:
        drop, execute = send.value.args
        assert (send.value.func.id, execute.id) == ("run_execute", "execute"), calls
        assert ast.unparse(drop.func) == "admin.drop_partitions", calls
        assert {"admin", "run_execute"} <= names, calls
        where = drop.keywords[0].value
        conditions = []
        for each in where.elts if isinstance(where, ast.List) else [where]:
            column, value = each.args
            assert each.func.id in names, calls
            function = getattr(sqlglot_composer, each.func.id)
            conditions.append(function(getattr(table, column.attr), ast.literal_eval(value)))
        drops.append(admin.drop_partitions(table, where=conditions))
    return drops


def code_of(project: Path, original: str) -> str:
    return _file_of(project, new_name(original)).read_text(encoding="utf-8")


def sent_by_write(project: Path, original: str) -> str:
    sent: list[str] = []
    Project(project).table(new_name(original)).write(sent.append)
    return ";\n".join(sent)


def _file_of(project: Path, name: str) -> Path:
    return project / f"tables/{name.replace('.', '/')}.py"


def answer_shown(code: str) -> str:
    """The date a Script tag's Decision line shows as its answer, quotes and all."""
    # Before the comment is the answer, once there is one.
    [line] = [line.partition("  # Decision: Script tag")[2] for line in code.splitlines()
              if "  # Decision: Script tag" in line]
    [shown] = re.findall(r"""\"('?)2026-09-24'?\"""", line)
    return f"{shown}{{day}}{shown}"


def write_the_day(project: Path, case: Case, day: str) -> None:
    """Change each converted file's day where the user does: its SET value, or the answer of
    the Script tag, written as its Decision line shows."""
    for path in (project / "tables/mart_dev").glob("*.py"):
        code = path.read_text(encoding="utf-8")
        if case.tagged and "  # Decision: Script tag" in code:
            answer = answer_shown(code).format(day=day)
            code = re.sub(r"(?m)^(\w+) = \S+(?=  # Decision: Script tag)",
                          lambda found, answer=answer: f'{found[1]} = "{answer}"', code)
        for other in case.days:
            code = re.sub(rf'("(?:hivevar:|hiveconf:)?\w+": "){other}"',
                          lambda found: f'{found[1]}{day}"', code)
        path.write_text(code, encoding="utf-8")


def _tables_made(project: Path) -> list[str]:
    """Each converted table that has a write(), after those its write() reads."""
    files = sorted((project / "tables/mart_dev").glob("*.py"))
    names = [f"mart_dev.{file.stem}" for file in files
             if "def write(" in file.read_text(encoding="utf-8")]
    reads = {}
    for name in names:
        sent: list[str] = []
        Project(project).table(name).write(sent.append)
        reads[name] = {read for read in re.findall(r"mart_dev\.\w+", " ".join(sent))
                       if read in names and read != name}
    placed: list[str] = []
    while len(placed) < len(names):
        ready = [name for name in names if name not in placed and reads[name] <= {*placed}]
        assert ready, f"The converted tables read each other in a loop: {reads}"
        placed += ready
    return placed


class BothRuns:
    """The script and its Conversion, over tables that start with the same rows."""

    def __init__(self, project: Path, case: Case, *, other_columns: bool = False) -> None:
        """With `other_columns`, the converted tables may have other columns than the script's,
        as an older convert gave them: each starts with no rows."""
        self.project = project
        self.case = case
        self.day = ""
        self.script_ran = _with_rows(case)
        self.sources = set(ByPlaceHive().tables)
        # What the converted code reads: the sources, and each table there before the script,
        # which no converted code ever writes.
        self.ours = ByPlaceHive()
        opened = Project(project)
        self.tables = {name: opened.table(name)
                       for name in case.written_in_turn or _tables_made(project)}
        for name, held in self.script_ran.tables.items():
            dev = new_name(name)
            if name in self.sources:
                continue
            self.ours.tables[name] = Held(held.data, held.partitions, list(held.rows))
            if dev not in self.tables:
                continue
            with contextlib.redirect_stdout(io.StringIO()):
                self._create(dev)
            made = self.ours.tables[dev]
            if other_columns:
                continue
            assert list(made.columns) == list(held.columns), (
                f"{dev} has the columns {list(made.columns)}, not {list(held.columns)}")
            assert list(made.partitions) == list(held.partitions), (
                f"{dev} has the Partition columns {list(made.partitions)}")
            made.rows = list(held.rows)

    def _create(self, dev: str) -> None:
        """Send a converted table's CREATE: its write(), where the script only makes it."""
        if "def create(" in _file_of(self.project, dev).read_text(encoding="utf-8"):
            self.tables[dev].create(self.ours.execute)
        else:
            self.tables[dev].write(self.ours.execute)

    def _drop_partitions(self, dev: str) -> None:
        """Drop each Partition the script left with no rows. A table with none has none to
        drop."""
        made = self.ours.tables[dev]
        if not made.partitions:
            return
        filled = set()
        for name in self.originals():
            if new_name(name) == dev:
                held = self.script_ran.tables[name]
                filled = {held.partition_of(row) for row in held.rows}
        made.rows = [row for row in made.rows if made.partition_of(row) in filled]

    def originals(self) -> list[str]:
        return [name for name in self.script_ran.tables if name not in self.sources]

    def _run_calls(self, dev: str, printed: str, when: str) -> None:
        """Run the calls printed for a converted table to run `when`, "before" its write() or
        "after"."""
        for line, printed_calls in lines_with_calls(printed, dev, when):
            calls = with_values_written(line, printed_calls, values_of(self.case, self.day))
            if '"..."' in calls:
                self._drop_partitions(dev)
            else:
                for drop in _drops_asked(calls, Project(self.project)):
                    run_execute(drop, self.ours.execute)

    def on(self, case: Case, day: str) -> None:
        """Take up one run's own script, and its day."""
        self.case, self.day = case, day
        if day:
            write_the_day(self.project, case, day)
            opened = Project(self.project)
            self.tables = {name: opened.table(name) for name in self.tables}

    def run_once(self, carried_out: dict[str, str], printed: str) -> None:
        for script in self.case.in_the_order_run():
            self.script_ran.new_session()
            self.script_ran.execute(script)
        self.script_ran.new_session()
        for dev, table in self.tables.items():
            with contextlib.redirect_stdout(io.StringIO()):
                self._create(dev)
                if carried_out.get(dev) == "calls run":
                    self._run_calls(dev, printed, "before")
                self.ours.new_session()
                table.write(self.ours.execute)
        for dev, how in carried_out.items():
            if how == "calls run":
                with contextlib.redirect_stdout(io.StringIO()):
                    self._run_calls(dev, printed, "after")
            if how == "emptied after":
                self.ours.tables[dev].rows = []

    def _is_only_read(self, name: str) -> bool:
        """Whether no statement of the script writes, makes or empties a table."""
        written = re.escape(name).replace(r"default\.", r"(?:default\.)?")
        changes = re.compile(rf"\b(?:TABLE|INTO|VIEW)\s+(?:IF\s+(?:NOT\s+)?EXISTS\s+)?"
                             rf"{written}\b", re.IGNORECASE)
        return not any(changes.search(script) for script in self.case.files.values())

    def what_differs(self, printed: str) -> list[str]:
        found = []
        for name in self.originals():
            dev = new_name(name)
            if dev not in self.ours.tables:
                if self._is_only_read(name):
                    continue
                if dev not in printed and name not in printed:
                    found.append(f"{name} has no converted table, and no line says so")
                continue
            script_rows = _in_words(self.script_ran.tables[name].rows)
            our_rows = _in_words(self.ours.tables[dev].rows)
            if script_rows != our_rows:
                found.append(f"{name}: the script leaves {script_rows}\n  and {dev} holds "
                             f"{our_rows}")
        return found


def _in_words(rows: list[Row]) -> list[tuple[str, ...]]:
    return sorted(tuple(str(value) for value in row) for row in rows)


def _differs(project: Path, case: Case, printed: str, carried_out: dict[str, str]) -> list[str]:
    if case.days:
        write_the_day(project, case, case.days[0])
    both = BothRuns(project, case)
    days = case.days or ("", "")
    for run, day, on_the_day in zip(("first", "second"), days, case.on_each_run(), strict=True):
        both.on(on_the_day, day)
        both.run_once(carried_out, printed)
        found = both.what_differs(printed)
        if found:
            return [f"After the {run} run, {each}" for each in found]
    return []


def differences(project: Path, case: Case) -> list[str]:
    """Each table whose rows differ from its script's after a run, nothing printed counted."""
    return _differs(project, case, "", {})


def silent_differences(project: Path, case: Case, printed: str) -> tuple[list[str], bool]:
    """Each table whose rows differ from its script's though no printed line accounts for it,
    after what the lines ask was carried out; and whether a line was needed to account for
    one."""
    plain = _differs(project, case, printed, {})
    if not plain:
        return [], False
    ways = _ways_to_carry_out(project, printed)
    for chosen in itertools.product(*ways.values()):
        carried_out = dict(zip(ways, chosen, strict=True))
        if not carried_out:
            continue
        left = _differs(project, case, printed, carried_out)
        if not left:
            return [], True
        plain = [f"With {carried_out}, as the printed lines ask:", *left]
    return plain, False


def differences_with_the_calls_run(project: Path, case: Case, printed: str) -> list[str]:
    """Each table whose rows differ from its script's once the calls convert shows are run with
    each write(), needed or not."""
    shown = {f"mart_dev.{path.stem}": "calls run"
             for path in (project / "tables/mart_dev").glob("*.py")
             if lines_with_calls(printed, f"mart_dev.{path.stem}", "before")}
    assert shown, f"No call to run with each write():\n{printed}"
    return _differs(project, case, printed, shown)


def _ways_to_carry_out(project: Path, printed: str) -> dict[str, list[str]]:
    """What each printed line that says the script empties a table may ask, by table."""
    ways: dict[str, list[str]] = {}
    for file in sorted((project / "tables/mart_dev").glob("*.py")):
        name = f"mart_dev.{file.stem}"
        lines = " ".join(line for line in printed.splitlines()
                         if name in line and re.search(r"\b(empties|drops)\b", line))
        asked = []
        if "admin.drop_partitions" in lines:
            asked.append("calls run")
        if "write() doesn't" in lines:
            asked.append("emptied after")
        if asked:
            ways[name] = asked
    return ways


def rows_after(case: Case) -> dict[str, list[tuple[str, ...]]]:
    """The rows each table of the script holds after two runs of it."""
    hive = _with_rows(case)
    for on_the_day in case.on_each_run():
        for script in on_the_day.in_the_order_run():
            hive.new_session()
            hive.execute(script)
    hive.new_session()
    return {name: _in_words(held.rows) for name, held in hive.tables.items()}
