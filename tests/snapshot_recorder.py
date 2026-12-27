"""The snapshot of what the Toolbox shows its user, held while Toolbox 8.0's refactor runs.

Phase 2 changes nothing a user sees: no Hive, no refusal or warning message, no text it prints,
no report a Project action or a check gives, no rows the Example database gives. The suite pins
much of that, but not all, so every test also records what the Toolbox makes, where it makes
it:

- `_four_part_message`, every refusal and warning message;
- `writing.sql_text`, every Hive string a Statement is written as;
- `print`, as the `running` module calls it, every text `show_hive` prints, headings, Session
  settings, Unchecked statements and Python steps included (show_hive itself isn't wrapped:
  it reads its caller's variable names from the calling frame);
- `ProjectReport` and `Verdict`, every Project action's report and every check's verdict, as
  each prints;
- `example_database.query`, dev's Example database's, every set of rows, as CSV.

Each is kept as a short hash in the snapshot of the sqlglot the run is on. CI runs the whole
suite at two, engine.py's `_PIN` and `_NEWEST_TESTED`, and a few texts differ between them, so
each keeps its own (Toolbox 8.10; the user: "test for both"): `tests/snapshot/known.txt` for
the pin, and `tests/snapshot/known-<version>.txt`, such as `known-30.34.0.txt`, for the newest
tested. A run on any other sqlglot checks no snapshot, and says why in one line at its end.

Before a text is hashed, the run's temp folders are written as `<tmp>` everywhere, and the
number pytest ends a test's own folder in as `<number>`. In a message, printed text or report,
its times, its memory addresses and a file error's words are written as `<time>`, `<address>`
and `<file error>` too, but never in Hive or rows, where a changed time would be a real
change. A test that makes a text the snapshot doesn't know fails, showing it. A run of the
whole suite also fails on a hash no test made: something a user saw is gone.

Writing a snapshot again is a deliberate act, which its commit message says, never part of a
refactor: run the whole suite, every test passing, with `SNAPSHOT_WRITE=1` set, on the sqlglot
whose snapshot it is; it writes that one file. A test that made a text holding the computer's
own date fails then, since a snapshot of it would hold for that day alone. A run of part of
the suite, one with a failure, or one on a sqlglot CI doesn't test is refused, since it would
write only what it made.
"""

from __future__ import annotations

import builtins
import contextlib
import datetime
import functools
import hashlib
import importlib
import importlib.metadata
import os
import re
import sys
import tempfile
from collections.abc import Callable, Iterator
from pathlib import Path
from types import ModuleType

import pandas as pd

TESTS = Path(__file__).resolve().parent
# Where each sqlglot's snapshot is kept.
SNAPSHOT = TESTS / "snapshot"
WRITING = os.environ.get("SNAPSHOT_WRITE") == "1"
# A time as the Toolbox writes one: 2026-10-30 17:51, or 20261030-175142 in a folder's name.
TIME = re.compile(r"\d{4}-\d{2}-\d{2}[ T_]\d{2}[:\-.]\d{2}([:\-.]\d{2}(\.\d+)?)?"
                  r"|\b\d{8}-\d{6}\b")
ADDRESS = re.compile(r"\b0x[0-9a-fA-F]{6,}\b")
# A temp folder's placeholder and the path after it, whose separators are written as / so a
# path reads the same on Windows as on Linux, where CI runs.
TEMP_PATH = re.compile(r"<tmp>[^\s'\"<>,;:)]*")
# A file error as Python says it, or by its kind alone, which differs by computer: writing to a
# folder is a PermissionError on Windows and an IsADirectoryError on Linux.
FILE_ERROR = re.compile(r"\b\w+Error: \[(Errno|WinError) \d+\] [^:'\n]+"
                        r"|(?<=can't be written: )\w+Error\b")
# A test's own temp folder, named alone or first in a path: pytest ends its name in how many of
# that name it has made, which depends on the tests' order.
TEMP_FOLDER_NAME = re.compile(r"((?<=')test_\w*?)\d+(?=')")
FIRST_FOLDER = re.compile(r"(<tmp>/+test_\w*?)\d+(?!\w)")
# A folder tempfile made, first in a path: its name ends in eight characters taken at random.
RANDOM_FOLDER = re.compile(r"(<tmp>/+tmp)[a-z0-9_]{8}(?!\w)")
# The kinds of text that are prose a user reads, where a time or an address can change run to
# run; Hive and rows are kept exactly.
PROSE = frozenset({"message", "printed", "report"})

# What this test made so far: each text, by the kind of place that made it.
texts_made_by_this_test: list[tuple[str, str]] = []
hashes_made_in_this_run: set[str] = set()
temp_folders: list[str] = []


def text_as_kept(kind: str, text: str) -> str:
    """`text` with what changes from run to run written as a placeholder."""
    for folder in temp_folders:
        for spelling in (folder, folder.replace("\\", "/"), folder.replace("\\", "\\\\")):
            text = text.replace(spelling, "<tmp>")
    text = TEMP_PATH.sub(lambda path: path.group().replace("\\\\", "/").replace("\\", "/"),
                         text)
    text = FIRST_FOLDER.sub(r"\1<number>", text)
    text = RANDOM_FOLDER.sub(r"\1<random>", text)
    if kind in PROSE:
        text = ADDRESS.sub("<address>", TIME.sub("<time>", text))
        text = TEMP_FOLDER_NAME.sub(r"\1<number>", FILE_ERROR.sub("<file error>", text))
    return text


def hash_of(kind: str, text: str) -> str:
    """The short hash a snapshot keeps for one text."""
    return hashlib.sha256(text_as_kept(kind, text).encode("utf-8")).hexdigest()[:20]


def recorded_function(kind: str, function: Callable[..., object],
                      text_of: Callable[[object], str]) -> Callable[..., object]:
    """`function`, recording the text of what it returns as a text of kind `kind`."""
    @functools.wraps(function)
    def recorded(*args: object, **kwargs: object) -> object:
        value = function(*args, **kwargs)
        texts_made_by_this_test.append((kind, text_of(value)))
        return value
    return recorded


def rows_as_text(rows: pd.DataFrame) -> str:
    """A DataFrame of rows as CSV, the text the snapshot keeps for it, each line ended with LF
    on every computer: to_csv's own ending is the computer's, CRLF on Windows."""
    return rows.to_csv(index=False, lineterminator="\n")


def recorded_print(*values: object, sep: str = " ", **kwargs: object) -> None:
    """`print`, recording what it prints."""
    texts_made_by_this_test.append(("printed", sep.join(str(value) for value in values)))
    builtins.print(*values, sep=sep, **kwargs)


def replace_everywhere(original: object, replacement: object) -> None:
    """Put `replacement` wherever a loaded module holds `original`, as a name of its own: the
    Toolbox's own modules, and every test and Worked example that imported it by name."""
    for module in list(sys.modules.values()):
        if not isinstance(module, ModuleType):
            continue
        for name, value in list(vars(module).items()):
            if value is original:
                setattr(module, name, replacement)


def record_each_printed(kind: type) -> None:
    """Record the text each instance of `kind` prints as, once it is made."""
    original_init = kind.__init__

    @functools.wraps(original_init)
    def recorded_init(self, *args: object, **kwargs: object) -> None:
        original_init(self, *args, **kwargs)
        texts_made_by_this_test.append(("report", repr(self)))

    kind.__init__ = recorded_init


def install(toolbox: Callable[[str], ModuleType], basetemp: str) -> None:
    """Record at each place the Toolbox makes what a user sees, once per run."""
    temp_folders.extend([basetemp, tempfile.gettempdir()])
    for module, name, kind, text_of in (
        (toolbox("sql_builder"), "_four_part_message", "message", str),
        (toolbox("writing"), "sql_text", "hive", str),
        (importlib.import_module("example_database"), "query", "rows", rows_as_text),
    ):
        original = getattr(module, name)
        replace_everywhere(original, recorded_function(kind, original, text_of))
    toolbox("running").print = recorded_print
    record_each_printed(toolbox("project").ProjectReport)
    record_each_printed(toolbox("tables").Verdict)


@contextlib.contextmanager
def nothing_shown() -> Iterator[None]:
    """While it lasts, what the Toolbox writes is its own working out, which no user sees, and
    no snapshot keeps: the thousands of texts `hive_reader.py` compares as it reads hundreds of
    queries (toolbox-9-build ticket 59)."""
    before = len(texts_made_by_this_test)
    try:
        yield
    finally:
        del texts_made_by_this_test[before:]


@contextlib.contextmanager
def the_real_day_left_out() -> Iterator[None]:
    """While it lasts, no Hive that holds the computer's own date is kept, as a snapshot of it
    would hold for that day alone: for a test whose files ask Python for the day, which the
    suite's fixed today can't move. Every other text is kept."""
    before = len(texts_made_by_this_test)
    days = {datetime.date.today().isoformat()}
    try:
        yield
    finally:
        days.add(datetime.date.today().isoformat())
        texts_made_by_this_test[before:] = [
            (kind, text) for kind, text in texts_made_by_this_test[before:]
            if kind != "hive" or not any(day in text for day in days)]


def versions_ci_tests() -> tuple[str, str]:
    """The sqlglots CI runs the whole suite at, as engine.py names them: its pin, then the
    newest it is tested on."""
    # Imported here, not at the top: conftest imports the Toolbox after the offline trap.
    from sqlglot_composer import engine

    pin, newest = (".".join(str(n) for n in version)
                   for version in (engine._PIN, engine._NEWEST_TESTED))
    return pin, newest


def snapshot_files() -> dict[str, Path]:
    """Each sqlglot CI tests, by its version, with its snapshot: known.txt for the pin, and a
    file named for its version for the newest tested."""
    pin, newest = versions_ci_tests()
    return {pin: SNAPSHOT / "known.txt", newest: SNAPSHOT / f"known-{newest}.txt"}


def sqlglot_version() -> str:
    """The version of the sqlglot this run is on, as its installed metadata says: a shared
    file of tests/ imports no sqlglot of its own (test_suite_layout.py)."""
    return importlib.metadata.version("sqlglot")


def snapshot_file() -> Path | None:
    """The snapshot of the sqlglot this run is on, or None where CI tests no such sqlglot."""
    return snapshot_files().get(sqlglot_version())


def snapshot_name(file: Path) -> str:
    """A snapshot's file as a message names it, from the repo's top."""
    return f"tests/snapshot/{file.name}"


def known_hashes() -> set[str] | None:
    """The hashes the snapshot of this run's sqlglot holds, or None where it has none."""
    file = snapshot_file()
    if file is None:
        return None
    if not file.exists():
        return set()
    return set(file.read_text(encoding="utf-8").split())


def why_no_snapshot_is_checked() -> str | None:
    """Why this run checks no snapshot, in one line, or None where it checks one."""
    if snapshot_file() is not None:
        return None
    pin, newest = versions_ci_tests()
    return (f"No snapshot was checked: tests/snapshot/ keeps one for each sqlglot CI tests, "
            f"{pin} and {newest}, and this is {sqlglot_version()}, which can write some texts "
            "differently.")


def take_unknown_texts(known: set[str] | None) -> list[str]:
    """Take what this test made, keep each hash for the run, and give back each text the
    snapshot doesn't know, with the kind of place that made it: when the snapshot is being
    written, only those that hold today's date, which it would know for one day; none where
    this sqlglot has none (`known` is None)."""
    found = []
    today = datetime.date.today().isoformat()
    for kind, text in texts_made_by_this_test:
        digest = hash_of(kind, text)
        hashes_made_in_this_run.add(digest)
        if known is not None and digest not in known and not WRITING:
            found.append(f"A {kind} text:\n{text_as_kept(kind, text)}")
        elif WRITING and today in text_as_kept(kind, text):
            found.append(f"A {kind} text holding today's date, {today}, which no other day "
                         f"makes:\n{text_as_kept(kind, text)}")
    texts_made_by_this_test.clear()
    return found


def is_the_whole_suite(args: list[str], keyword: str, markers: str, failed: int) -> bool:
    """Whether a run read every test, and every one passed: the only run whose hashes are the
    whole snapshot."""
    every_test = all(Path(arg).resolve() == TESTS for arg in args)
    return every_test and not keyword and not markers and failed == 0


def finish_the_run(whole: bool) -> str | None:
    """At a run's end, with every test's hashes in hashes_made_in_this_run, every worker's
    included: with SNAPSHOT_WRITE=1, write this sqlglot's snapshot for a `whole` run, and
    otherwise give why the run fails; without it, for a `whole` run, give why the run fails
    when a hash the snapshot holds no test made, since something a user saw is gone. None where
    the run passes, as it does without SNAPSHOT_WRITE=1 where this sqlglot has no snapshot."""
    file = snapshot_file()
    if file is None:
        if not WRITING:
            return None
        pin, newest = versions_ci_tests()
        return (f"SNAPSHOT_WRITE=1 writes a snapshot only on a sqlglot CI tests, {pin} or "
                f"{newest}, and this is {sqlglot_version()}.")
    if WRITING:
        if not whole:
            return (f"{snapshot_name(file)}: SNAPSHOT_WRITE=1 writes it only from a run of "
                    "the whole suite in which every test passed.")
        write_snapshot(file)
        return None
    gone = known_hashes() - hashes_made_in_this_run
    if whole and gone:
        return (f"{snapshot_name(file)}: {len(gone)} of its texts no test made: something "
                "the Toolbox showed its user is gone.")
    return None


def write_snapshot(file: Path) -> None:
    """The snapshot `file`, as this run made it: one hash per line, sorted."""
    file.parent.mkdir(exist_ok=True)
    file.write_text("".join(f"{digest}\n" for digest in sorted(hashes_made_in_this_run)),
                    encoding="utf-8")
