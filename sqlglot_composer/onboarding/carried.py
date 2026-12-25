"""What you recorded in a table's file, carried into the file `convert` writes in its place.

A file made again starts from the script alone. Your key=, your answers to Decisions and the
table's other settings aren't in a script, so `carry_over` copies each into the new file where
the new file still builds with it, and says what it copied, what it couldn't and where the old
file is. An edit of the logic is never copied: it says that there was one.
"""

from __future__ import annotations

import ast
import copy
import re
import warnings
from collections.abc import Callable
from dataclasses import dataclass, field

from . import converting
from .. import project, saved_tables
from ..core.run_values import stand_ins
from ..decision_types import TableKind, TableWrite
from ..project_files import table_stem
from ..project_shared import one_line_message
from ..running import to_hive
from ..sql_builder.core.shared import escaped_literal, in_words, python_literal
from .scripts import MOST_OPT_OUTS
from ..table_files import DecisionsRead, saved_table_call, values_named
from ..upgrade_files import CONVERSION, IN_DEV

# The Decision line you add to a table's file to say that it is right as it is.
SETTLED_BY = "RIGHT_AS_IT_IS"
# The SavedTable arguments that come from the script, so a change of yours isn't carried.
_FROM_THE_SCRIPT = ("name", "columns", "partitioned_by")
# The arguments that name columns: each is carried while the table still has them.
_NAMES_COLUMNS = ("key", "does_not_add_up", "bucketed_by", "sorted_by", "descriptions")
_TYPE_DECISION = re.compile(r"COLUMN_\d+_TYPE")
_NAME_DECISION = re.compile(r"COLUMN_\d+_NAME")
# What a Decision line for an unnamed column says it is for, as convert writes it.
_NAMES_WHAT = re.compile(r"Name the column for (?P<expression>.+?)\. Replace None with")


class CannotRead(Exception):
    """Why a table's file can't be read or its write() built, as the end of a sentence."""


@dataclass(frozen=True)
class LogicToday:
    """What a table's file does: its one write's Hive, whether it is kept whole as Hive, and
    each SET line sent before it. `why_not` says why it can't be read, "" where it can."""

    hive: str
    kept_whole: bool = False
    settings: tuple[str, ...] = ()
    why_not: str = ""

    def values_set(self) -> dict[str, str]:
        """Each value its SET lines give a variable."""
        given = {}
        for setting in self.settings:
            found = converting.variable_set(setting)
            if found is not None:
                given[found[0]] = found[1]
        return given


def logic_today(table: saved_tables.SavedTable) -> LogicToday:
    """Read a table's file by building its write()."""
    try:
        with stand_ins(), warnings.catch_warnings():
            warnings.simplefilter("ignore")
            writes = table._writes("write()")
            if len(writes) != 1:
                return LogicToday("", why_not="its write() isn't one INSERT")
            hive = to_hive(writes[0])
            settings = table._logic.session_settings
            lines = tuple(settings()._lines) if settings is not None else ()
    # Whatever stops the user's write(), project.check() names it in a line of its own.
    except Exception as error:  # noqa: BLE001
        return LogicToday("", why_not="its write() doesn't build: "
                          f"{one_line_message(error).rstrip('.')}")
    return LogicToday(hive, isinstance(writes[0], saved_tables.UncheckedStatement), lines)


@dataclass(frozen=True)
class _TableFile:
    """The Python of a table's file: its SavedTable(...) call and each name given a value."""

    text: str
    tree: ast.Module
    call: ast.Call
    decisions: dict[str, ast.expr]

    def arguments(self) -> dict[str, ast.expr]:
        """Each argument of its SavedTable(...), by name."""
        given = dict(zip(("name", "columns"), self.call.args))
        return given | {each.arg: each.value for each in self.call.keywords
                        if each.arg is not None}

    def value_of(self, node: ast.expr) -> object:
        """A value written out in the file, a Decision's name read as its answer. Raises
        ValueError for one that only running the file tells."""
        return ast.literal_eval(DecisionsRead(self.decisions).visit(copy.deepcopy(node)))

    def columns(self) -> dict[str, str]:
        """The table's columns with their types."""
        node = self.arguments().get("columns")
        value = self.value_of(node) if node is not None else {}
        return value if isinstance(value, dict) else {}

    def is_open(self, name: str) -> bool:
        """Whether a Decision line still waits for its answer."""
        return project.is_decision_open(self.tree, name, self.text)

    def types_answered(self) -> dict[str, str]:
        """The type you gave each column whose type was a Decision, by the column's name."""
        node = self.arguments().get("columns")
        if not isinstance(node, ast.Dict):
            return {}
        found = {}
        for column, kind in zip(node.keys, node.values, strict=True):
            decision = _decision_read(kind)
            if decision and not self.is_open(decision) and column is not None:
                found[str(self.value_of(column))] = str(self.value_of(kind))
        return found

    def written(self, node: ast.expr) -> str:
        """A value as the file writes it."""
        return ast.get_source_segment(self.text, node) or ast.unparse(node)


def _table_file(text: str, short: str) -> _TableFile:
    """A table's file read, never run. Raises CannotRead."""
    try:
        tree = ast.parse(text)
    except (SyntaxError, ValueError) as error:
        raise CannotRead(f"it isn't Python: {one_line_message(error).rstrip('.')}") from error
    call = saved_table_call(tree, short)
    if call is None:
        raise CannotRead(f"it has no {short} = SavedTable(...)")
    decisions = dict(values_named(tree))
    decisions |= {name: value for name, _, value in project.decision_lines(tree)}
    return _TableFile(text, tree, call, decisions)


def _decision_read(node: ast.expr) -> str:
    """The Decision a value such as COLUMN_2_TYPE or "string" reads; "" for none."""
    if isinstance(node, ast.BoolOp) and isinstance(node.values[0], ast.Name):
        return node.values[0].id
    return ""


@dataclass
class FileBefore:
    """A table's file as it was before a Conversion writes another in its place: its text,
    what its write() did, and the Hive the older Conversion made it from, "" where none is
    kept."""

    name: str
    text: str
    logic: LogicToday
    made_from: str = ""


def file_before(opened: project.Project, name: str) -> FileBefore:
    """Read a table's file before it moves to admin/removed/."""
    text = (opened.root / project.table_file_path(name)).read_text(encoding="utf-8-sig")
    try:
        table = opened.table(name)
        logic = LogicToday("", why_not="it doesn't define a Saved table")
        if isinstance(table, saved_tables.SavedTable):
            logic = logic_today(table)
    except Exception as error:  # noqa: BLE001
        logic = LogicToday("", why_not=f"it doesn't import: "
                           f"{one_line_message(error).rstrip('.')}")
    kept = sorted((opened.root / "admin" / "removed").glob(
        f"*-upgrade_9.0/tables/{table_stem(name)}/{CONVERSION}/{IN_DEV}"))
    made_from = kept[-1].read_text(encoding="utf-8") if kept else ""
    return FileBefore(name, text, logic, made_from)


@dataclass
class Carried:
    """What became of what you recorded: the file's text now, what was copied and what wasn't,
    each in words, and each opt-out what was copied needed."""

    text: str
    copied: list[str] = field(default_factory=list)
    left: list[str] = field(default_factory=list)
    opt_outs: list[str] = field(default_factory=list)
    has_key: bool = False


class _Carrier:
    """Copies what the file before holds into the new one, each thing alone, keeping it only
    where the new file still builds. `builds` writes a text into the table's file and raises
    what stops its Hive, and `logic_now` reads what that file does."""

    def __init__(self, before: FileBefore, text: str, logic_now: Callable[[], LogicToday],
                 keeps_newest: bool, workbook_decisions: str,
                 builds: Callable[[str], None]) -> None:
        short = before.name.rpartition(".")[2]
        self.short = short
        self.before = before
        self.old = _table_file(before.text, short)
        self.carried = Carried(text)
        self.logic_now = logic_now
        self.keeps_newest = keeps_newest
        self.workbook_decisions = workbook_decisions
        self.builds = builds

    @property
    def new(self) -> _TableFile:
        return _table_file(self.carried.text, self.short)

    def copy_all(self) -> Carried:
        """Copy each thing that still applies."""
        self._answer_types()
        self._answer_names()
        self._copy_arguments()
        self._copy_answers()
        self._copy_kind()
        self._copy_write()
        self._copy_settled()
        self._say_columns_left()
        self._say_aliases_left()
        self._say_logic_left()
        return self.carried

    def _try(self, text: str, what: str) -> bool:
        """Take a text with one thing more in it, if its file still builds, with the opt-outs
        convert adds for what it can't prove, as for a Key you gave."""
        opt_outs = []
        for _ in range(MOST_OPT_OUTS):
            why = self._why_not_built(text)
            changed = converting.with_opt_out(text, str(why)) if why is not None else None
            if changed is None:
                break
            text, added = changed
            opt_outs.append(added)
        if why is not None:
            self.builds(self.carried.text)
            self.carried.left.append(f"{what}, as the new file doesn't build with it: "
                                     f"{one_line_message(why).rstrip('.')}")
            return False
        self.carried.text = text
        self.carried.copied.append(what)
        self.carried.opt_outs += opt_outs
        return True

    def _why_not_built(self, text: str) -> Exception | None:
        """The error that stops the file with this text; None where it builds."""
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                self.builds(text)
        # The engine refuses with an error of any type.
        except Exception as error:  # noqa: BLE001
            return error
        return None

    def _answer(self, name: str, written: str, what: str = "") -> bool:
        """Answer a Decision line of the new file."""
        return self._try(_with_value(self.carried.text, self.new.decisions[name], written),
                         what or f"{name} = {written}")

    # --- The table's settings ---

    def _copy_arguments(self) -> None:
        """Each argument of SavedTable(...) but those the script gives."""
        given, ours = self.old.arguments(), self.new.arguments()
        for name, node in given.items():
            if name in _FROM_THE_SCRIPT:
                continue
            what = f"{name}={self.old.written(node)}"
            try:
                value = self.old.value_of(node)
            except ValueError:
                self.carried.left.append(f"{' '.join(what.split())}, as its value isn't "
                                         "written out")
                continue
            now = self.new.value_of(ours[name]) if name in ours else None
            if not value or value == now:
                continue
            if name in _NAMES_COLUMNS:
                columns = self.new.columns()
                gone = [each for each in value if each not in columns]
                if gone:
                    self.carried.left.append(f"{' '.join(what.split())}, as the new file has "
                                             f"no column {in_words(gone, 'or')}")
                    continue
            if name == "properties" and isinstance(now, dict):
                value = value | now
            text = _with_argument(self.carried.text, self.new, name, self._written(value))
            is_carried = self._try(text, f"{name}={self._written(value)}")
            self.carried.has_key |= is_carried and name == "key"

    def _written(self, value: object) -> str:
        """A value as the new file writes it: a column a Decision names, by the Decision."""
        by_name = {}
        node = self.new.arguments().get("columns")
        if isinstance(node, ast.Dict):
            for column in node.keys:
                if column is not None and not isinstance(column, ast.Constant):
                    by_name[self.new.value_of(column)] = self.new.written(column)
        if isinstance(value, (list, tuple)):
            return f"[{', '.join(by_name.get(each, _literal(each)) for each in value)}]"
        if isinstance(value, dict):
            pairs = [f"{by_name.get(name, _literal(name))}: {_literal(each)}"
                     for name, each in value.items()]
            return f"{{{', '.join(pairs)}}}"
        return _literal(value)

    def _say_columns_left(self) -> None:
        """Say which columns and types of the file before the script doesn't give."""
        try:
            before, now = self.old.columns(), self.new.columns()
        except ValueError:
            return
        differ = [f"{name} {kind}" for name, kind in before.items()
                  if now and kind and (name not in now or now[name] != kind)]
        if differ:
            self.carried.left.append(f"the columns {in_words(differ)}, as your script gives "
                                     "the table's columns")

    # --- The answers ---

    def _answer_types(self) -> None:
        """The type of a column the script leaves open, by the column's name, as its Decision's
        number may be another now."""
        node = self.new.arguments().get("columns")
        try:
            answered = self.old.types_answered()
        except ValueError:
            return
        for column, kind in zip(node.keys, node.values) if isinstance(node, ast.Dict) else ():
            decision = _decision_read(kind)
            if not decision or column is None or not self.new.is_open(decision):
                continue
            name = str(self.new.value_of(column))
            if name in answered:
                self._answer(decision, python_literal(answered[name]),
                             f"{decision} = {python_literal(answered[name])}, for {name}")

    def _answer_names(self) -> None:
        """The name of a column that has none in the script, where it is of the same value."""
        for name, value in self.old.decisions.items():
            if not _NAME_DECISION.fullmatch(name) or self.old.is_open(name):
                continue
            if name in self.new.decisions and self.new.is_open(name):
                asked = [_NAMES_WHAT.search(_line_of(each, name)) for each in (self.old,
                                                                               self.new)]
                if all(asked) and asked[0]["expression"] == asked[1]["expression"]:
                    self._answer(name, self.old.written(value))
                    continue
            self.carried.left.append(f"{name} = {self.old.written(value)}, as the new file "
                                     "doesn't ask that of the same column")

    def _copy_answers(self) -> None:
        """Each other Decision: a Script tag's answer, a Pivot filter's, and those of a query
        kept as Hive, which are of that very Hive."""
        by_type = {_decision_read(each) for each in _types_of(self.old)}
        # Those of a query kept as Hive come last, as its Hive holds the answers of the others.
        in_order = sorted(self.old.decisions.items(), key=_is_of_kept_hive)
        for name, value in in_order:
            if (not project.DECISION_NAME.fullmatch(name) or name in by_type
                    or name in ("KIND", "WRITE", SETTLED_BY) or _NAME_DECISION.fullmatch(name)
                    or _TYPE_DECISION.fullmatch(name) or self.old.is_open(name)
                    or f"\n{name} = " in f"\n{self.workbook_decisions}"):
                continue
            waits = name in self.new.decisions and self.new.is_open(name)
            what = f"{name} = {' '.join(self.old.written(value).split())}"
            if not waits:
                if name in self.new.decisions and name not in ("TAGS", "HIVE_SETTINGS"):
                    self._say_other_answer(name, what)
                continue
            if _is_of_kept_hive((name, value)) and not self._does_the_same():
                self.carried.left.append(f"{what}, as the new file's Hive is another")
            elif not _is_written_out(value):
                self.carried.left.append(f"{what}, as it calls code of the file before: copy "
                                         "that code too")
            else:
                self._answer(name, self.old.written(value))

    def _say_other_answer(self, name: str, what: str) -> None:
        old, new = self.old.decisions[name], self.new.decisions[name]
        if ast.dump(old) != ast.dump(new):
            self.carried.left.append(f"{what}, as the new file has {name} = "
                                     f"{' '.join(self.new.written(new).split())}")

    def _copy_kind(self) -> None:
        self._copy_kind_or_write("KIND", [each.value for each in TableKind])

    def _copy_write(self) -> None:
        fits = [each.value for each in TableWrite]
        if self.keeps_newest:
            fits = [TableWrite.NEWEST_VERSION.value]
        self._copy_kind_or_write("WRITE", fits)

    def _copy_kind_or_write(self, name: str, fits: list[str]) -> None:
        """KIND and WRITE say what write() does, so yours is copied only where the new file
        leaves the question open and write() can be what you answered."""
        old, new = self.old.decisions.get(name), self.new.decisions.get(name)
        if not isinstance(old, ast.Constant) or old.value is None or self.old.is_open(name):
            return
        if new is None or isinstance(new, ast.Constant) and new.value == old.value:
            return
        what = f"{name} = {python_literal(old.value)}"
        if not self.new.is_open(name):
            self.carried.left.append(f"{what}, as the new write() is "
                                     f"{name} = {self.new.written(new)}")
        elif old.value not in fits:
            self.carried.left.append(f"{what}, as the new write() asks for {name} = "
                                     f"{in_words(list(map(python_literal, fits)), 'or')}")
        else:
            self._answer(name, python_literal(old.value))

    def _copy_settled(self) -> None:
        """RIGHT_AS_IT_IS was said of the file before, so it holds for one that writes the same
        rows."""
        value = self.old.decisions.get(SETTLED_BY)
        if not isinstance(value, ast.Constant) or value.value is not True:
            return
        what = f"{SETTLED_BY} = True"
        if not self._does_the_same():
            self.carried.left.append(f"{what}, as you said it of the write() before, and the "
                                     "new one does something else")
            return
        after = self.new.decisions.get("WRITE") or self.new.decisions.get("KIND")
        lines = self.carried.text.splitlines(keepends=True)
        place = after.end_lineno if after is not None else self.new.call.end_lineno
        lines.insert(place, f"{what}\n")
        self._try("".join(lines), what)

    # --- What is only said ---

    def _say_aliases_left(self) -> None:
        """The Aliases of the table's own columns, which other files may import."""
        names = []
        for name, value in self.old.decisions.items():
            reads = [each for each in ast.walk(value)
                     if isinstance(each, ast.Name) and each.id == self.short]
            if reads and name not in self.new.decisions:
                names.append(name)
        if names:
            self.carried.left.append(f"your Aliases {in_words(names)}, which other files may "
                                     "import")

    def _say_logic_left(self) -> None:
        """Say that you had changed the logic, or that it isn't known whether you had."""
        before = self.before.logic
        if before.why_not:
            self.carried.left.append("any change of yours to its logic, which couldn't be "
                                     f"told, as {before.why_not}")
            return
        if self._does_the_same():
            return
        made_from = self.before.made_from
        if not made_from or not _same_write(before, _logic_of(made_from)):
            self.carried.left.append("the logic of the file before, which the new write() "
                                     "doesn't have: if you had changed it, copy your change")

    def _does_the_same(self) -> bool:
        return not self.before.logic.why_not and _same_write(
            self.before.logic, self.logic_now())


def carry_over(before: FileBefore, text: str, logic_now: Callable[[], LogicToday], *,
               keeps_newest: bool, workbook_decisions: str, builds: Callable[[str], None]
               ) -> Carried:
    """Copy into `text`, the file convert wrote, what you had recorded in the file before.
    `builds` writes a text into the table's file and raises whatever stops its Hive, and
    `logic_now` reads what the file does then."""
    try:
        carrier = _Carrier(before, text, logic_now, keeps_newest, workbook_decisions, builds)
        return carrier.copy_all()
    except (CannotRead, ValueError) as why:
        return Carried(text, left=[f"anything you had recorded in it, which couldn't be read: "
                                   f"{one_line_message(why).rstrip('.')}"])


def lines_of(name: str, carried: Carried, before: FileBefore, moved_to: str) -> list[str]:
    """What convert prints of what you had recorded, and where the file before is."""
    lines = []
    if carried.copied:
        lines.append(f"{name}: carried over from the file before: "
                     f"{'; '.join(carried.copied)}.")
    if carried.left:
        lines.append(f"{name}: not carried over: {'; '.join(carried.left)}.")
    if carried.text != before.text:
        lines.append(f"{name}: the file before is {moved_to}. Copy from it any other line you "
                     "wrote, such as a comment.")
    return lines


# --- Reading and changing the Python ----------------------------------------------------------


def _literal(value: object) -> str:
    return escaped_literal(value) if isinstance(value, str) else python_literal(value)


def _is_of_kept_hive(decision: tuple[str, ast.expr]) -> bool:
    """Whether a Decision, its name and its value, is of a query kept as Hive."""
    return decision[0] in ("REVIEWED", "COLUMNS")


def _is_written_out(node: ast.expr) -> bool:
    try:
        ast.literal_eval(node)
    except ValueError:
        return False
    return True


def _types_of(file: _TableFile) -> list[ast.expr]:
    node = file.arguments().get("columns")
    return node.values if isinstance(node, ast.Dict) else []


def _line_of(file: _TableFile, name: str) -> str:
    """A Decision's line, its comment with it."""
    return file.text.splitlines()[file.decisions[name].lineno - 1]


def _with_value(text: str, node: ast.expr, written: str) -> str:
    """A file's text with one value of it written anew."""
    data = text.encode("utf-8")
    lines = data.splitlines(keepends=True)
    start = sum(map(len, lines[:node.lineno - 1])) + node.col_offset
    end = sum(map(len, lines[:node.end_lineno - 1])) + node.end_col_offset
    return (data[:start] + written.encode("utf-8") + data[end:]).decode("utf-8")


def _with_argument(text: str, file: _TableFile, name: str, written: str) -> str:
    """A file's text with an argument of its SavedTable(...) given a value: in its place, or
    on a line of its own after the columns and Partitions."""
    given = file.arguments()
    if name in given:
        return _with_value(text, given[name], written)
    last = given.get("partitioned_by", given["columns"])
    lines = text.splitlines(keepends=True)
    lines.insert(last.end_lineno, f"    {name}={written},\n")
    return "".join(lines)


# --- Whether two writes do the same -----------------------------------------------------------


def _logic_of(hive: str) -> LogicToday:
    """What Hive text with one INSERT does, its SET lines apart."""
    settings = [text for _, text in converting.split_statements(hive)
                if re.match(r"\s*SET\b", text, re.IGNORECASE)]
    return LogicToday(hive, settings=tuple(settings))


def _same_write(one: LogicToday, other: LogicToday) -> bool:
    """Whether two writes are the same INSERT, however it is laid out and whatever each names
    its CTEs, with the same SET values."""
    return (one.values_set() == other.values_set()
            and converting.what_is_saved(one.hive) == converting.what_is_saved(other.hive))
