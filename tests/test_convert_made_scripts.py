"""Scripts made from fixed seeds: each converts to its own rows, or convert says why not.

Each seed makes a sequence of what a script does to its tables, one to three of them, in one
file or two: a table made, made for the session, dropped, emptied whole or one Partition at a
time, written, and read by another write. `converted_scripts.py` runs the script by the oracle
and the converted code beside it, twice, over tables that already hold rows. A script passes
three ways: the same rows; the same once a printed line about the difference is carried out; or
a refusal. A difference no line names fails, and so does a block of seeds with more than a third
refused.
"""

from __future__ import annotations

import contextlib
import io
import random
import re
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

import pytest
from conftest import project_on_the_path
from converted_scripts import Case, convert, silent_differences

from sqlglot_composer import Project

# Four blocks of seeds, so four workers share them. A few seeds make a short script another
# made: over 400 differ.
BLOCKS, IN_A_BLOCK = 4, 105
DAYS = ["2026-09-23", "2026-09-24"]
NAMES = ["team_x.stg", "team_x.minutes", "team_x.totals"]
SAME, NAMED, REFUSED, WRONG = "same rows", "a line names it", "refused", "wrong"


# --- A script made ---------------------------------------------------------------------------

@dataclass
class _Made:
    """One table of a made script: how it is made, and what the script has done to it so far."""

    name: str
    has_days: bool
    is_there_before: bool
    is_temporary: bool
    is_dropped_last: bool
    verb: str
    is_there: bool = False
    writes: int = 0
    readers: int = 0

    def create(self, extra: str = "") -> str:
        kind = "TEMPORARY TABLE" if self.is_temporary else "TABLE"
        days = " PARTITIONED BY (dt STRING)" if self.has_days else ""
        return f"CREATE {kind} {extra}{self.name} (job_id BIGINT, mins BIGINT){days};"


@dataclass
class _File:
    """One file of a made script: its lines, and the tables it fills or empties, and reads."""

    lines: list[str] = field(default_factory=list)
    changes: set[str] = field(default_factory=set)
    reads: set[str] = field(default_factory=set)


def _made_tables(rng: random.Random) -> list[_Made]:
    tables = []
    for name in NAMES[-rng.randint(1, 3):]:
        # The last table is what the script is for: it stays, and the others may only pass on.
        is_last = name == NAMES[-1]
        kind = "kept" if is_last else rng.choice(["kept", "kept", "temporary", "dropped last"])
        tables.append(_Made(
            name, has_days=kind != "temporary" and rng.random() < 0.6,
            is_there_before=kind == "kept" and rng.random() < 0.7,
            is_temporary=kind == "temporary", is_dropped_last=kind == "dropped last",
            verb=rng.choice(["INSERT OVERWRITE", "INSERT INTO"])))
    return tables


def _partition(table: _Made, day: str) -> str:
    return f" PARTITION (dt='{day}')" if table.has_days else ""


def _select(rng: random.Random, table: _Made, tables: list[_Made], file: _File,
            day: str, with_day: bool) -> str:
    """A SELECT of a source, or of a table the script filled before this one."""
    earlier = tables[:tables.index(table)]
    filled = [other for other in earlier if other.is_there and other.writes]
    columns = "job_id, mins, dt" if with_day else "job_id, mins"
    if with_day:
        filled = [other for other in filled if other.has_days]
    if filled and rng.random() < 0.7:
        read = rng.choice(filled)
        read.readers += 1
        file.reads.add(read.name)
        where = f" WHERE dt='{day}'" if read.has_days and rng.random() < 0.6 else ""
        return f"SELECT {columns} FROM {read.name}{where}"
    if table.has_days and not with_day and rng.random() < 0.08:
        return f"SELECT {columns} FROM {table.name} WHERE dt='2026-09-20'"
    but_one = f" AND job_id <> {rng.randint(71, 74)}" if rng.random() < 0.5 else ""
    return f"SELECT {columns} FROM raw.runs WHERE dt='{day}'{but_one}"


def _make_it(rng: random.Random, table: _Made, file: _File) -> None:
    """The table is there from here on: made new after a DROP, or only if it isn't there."""
    if table.is_temporary:
        file.lines.append(table.create())
    elif rng.random() < 0.5:
        file.lines += [f"DROP TABLE IF EXISTS {table.name};", table.create()]
        table.writes = 0
    elif not table.is_there_before or rng.random() < 0.5:
        file.lines.append(table.create("IF NOT EXISTS "))
    table.is_there = True


def _add_a_write(rng: random.Random, table: _Made, tables: list[_Made], file: _File) -> None:
    if table.has_days and rng.random() < 0.15:
        written = " PARTITION (dt)"
        query = _select(rng, table, tables, file, rng.choice(DAYS), with_day=True)
    else:
        day = rng.choice(DAYS)
        written = _partition(table, day)
        query = _select(rng, table, tables, file, day, with_day=False)
    verb = table.verb
    if rng.random() < 0.15:
        verb = rng.choice(["INSERT OVERWRITE", "INSERT INTO"])
    file.lines.append(f"{verb} TABLE {table.name}{written} {query};")
    file.changes.add(table.name)
    table.writes += 1


def _add_an_emptying(rng: random.Random, table: _Made, file: _File) -> None:
    file.changes.add(table.name)
    partition = _partition(table, rng.choice([*DAYS, "2026-09-20"]))
    if partition and rng.random() < 0.7:
        file.lines.append(rng.choice([
            f"TRUNCATE TABLE {table.name}{partition};",
            f"ALTER TABLE {table.name} DROP IF EXISTS{partition};"]))
    else:
        file.lines.append(f"TRUNCATE TABLE {table.name};")
        table.writes = 0


def _fill_file(rng: random.Random, tables: list[_Made], file: _File,
               filled: list[_Made]) -> None:
    """The steps of each table of `filled` in turn, those it reads from first, and sometimes
    all of them again."""
    for _ in range(rng.choice([1, 1, 1, 2])):
        for table in filled:
            if not table.is_there:
                _make_it(rng, table, file)
                file.changes.add(table.name)
            if rng.random() < 0.35:
                _add_an_emptying(rng, table, file)
            for _ in range(rng.choice([1, 1, 1, 2])):
                _add_a_write(rng, table, tables, file)
            if rng.random() < 0.1:
                _add_an_emptying(rng, table, file)


def _clear_up(rng: random.Random, tables: list[_Made], file: _File) -> None:
    for table in tables:
        if table.is_dropped_last:
            file.lines.append(f"DROP TABLE {table.name};")
            file.changes.add(table.name)
        elif table.readers and not table.is_temporary and rng.random() < 0.25:
            file.lines.append(f"TRUNCATE TABLE {table.name};")
            file.changes.add(table.name)


def _made_case(seed: int) -> Case:
    rng = random.Random(seed)
    tables = _made_tables(rng)
    before = "\n".join(table.create() for table in tables if table.is_there_before)
    first, second = _File(), _File()
    if rng.random() < 0.7:
        _fill_file(rng, tables, first, tables)
        _clear_up(rng, tables, first)
        return Case(before, {"given.hql": "\n".join(first.lines)})

    # The second file fills the same tables again, or only the last, from those the first fills.
    is_split = len(tables) > 1 and rng.random() < 0.6
    _fill_file(rng, tables, first, tables[:-1] if is_split else tables)
    for table in tables:
        # A temporary table goes with its session, and each file is a session.
        table.is_there = table.is_there and not table.is_temporary
        table.writes = 0 if table.is_temporary else table.writes
    _fill_file(rng, tables, second, tables[-1:] if is_split else tables)
    _clear_up(rng, tables, second)
    provider, reader = "\n".join(first.lines), "\n".join(second.lines)
    if second.reads and not second.changes & (first.changes | first.reads):
        # Only what it reads puts the first file first, so convert is given it last.
        return Case(before, {"a.hql": reader, "b.hql": provider}, ran_first="b.hql")
    return Case(before, {"a.hql": provider, "b.hql": reader})


# --- Each script run -------------------------------------------------------------------------

def test_the_seeds_make_over_400_scripts() -> None:
    assert len({str(_made_case(seed)) for seed in range(BLOCKS * IN_A_BLOCK)}) >= 400


def _run_in_a_project(folder: Path, monkeypatch: pytest.MonkeyPatch, case: Case
                      ) -> tuple[str, str]:
    """How the case ended, one of the four above, and what shows it."""
    folder.mkdir()
    monkeypatch.chdir(folder)
    with project_on_the_path(folder, ("tables",)):
        with contextlib.redirect_stdout(io.StringIO()):
            Project.start()
        monkeypatch.chdir(folder / "admin")
        Path("databases.py").write_text(
            'DEV = {"database": "mart_dev", "location_root": "/data/team/dev"}\n'
            'PROD = {"database": "mart_prod", "location_root": "/data/team/prod"}\n',
            encoding="utf-8")
        try:
            printed = convert(case)
        except ValueError as refusal:
            says = str(refusal)
            is_clear = re.search(r"\.hql line \d+", says) and "Usual fix:" in says
            return (REFUSED if is_clear else WRONG), says
        found, is_named = silent_differences(folder, case, printed)
        if found:
            return WRONG, "\n".join([*found, printed])
        return (NAMED if is_named else SAME), ""


def _shown(seed: int, case: Case, why: str) -> str:
    files = "\n".join(f"-- {name}\n{text}" for name, text in case.files.items())
    return f"seed {seed}, over\n{case.before}\n{files}\n{why}"


@pytest.mark.parametrize("block", range(BLOCKS))
def test_a_made_script_gives_its_rows_or_convert_says_why_not(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch, block: int,
        record_property: Callable[[str, object], None]) -> None:
    ended: Counter[str] = Counter({SAME: 0, NAMED: 0, REFUSED: 0, WRONG: 0})
    wrong, refused = [], []
    for seed in range(block * IN_A_BLOCK, (block + 1) * IN_A_BLOCK):
        case = _made_case(seed)
        try:
            how, why = _run_in_a_project(tmp_path / str(seed), monkeypatch, case)
        except Exception as error:  # any crash is this seed's fault, and the others still run
            how, why = WRONG, f"{type(error).__name__}: {error}"
        ended[how] += 1
        if how == WRONG:
            wrong.append(_shown(seed, case, why))
        if how == REFUSED:
            refused.append(_shown(seed, case, why))
    counts = ", ".join(f"{how}: {count}" for how, count in ended.items())
    print(counts)
    record_property("how the scripts ended", counts)

    assert not wrong, "\n\n".join([counts, *wrong[:3]])
    assert len(refused) * 3 <= IN_A_BLOCK, "\n\n".join([counts, *refused[:3]])
