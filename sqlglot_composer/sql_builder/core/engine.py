"""What sqlglot Composer, and SQL Builder alone, run on: the sqlglot they need.

The folder's `__init__.py` calls `check_installed()` as soon as it knows the folder is whole,
before it imports any other file. This file imports sqlglot only inside its
functions, so it can be imported to check sqlglot before sqlglot is trusted.
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, NoReturn

from .. import _stop as _core_stop

if TYPE_CHECKING:
    # Only for hints: sqlglot is imported inside the functions, once it is checked.
    from sqlglot import exp


def _stop_import(what: str, why: str, fix: str) -> NoReturn:
    """Stop the Toolbox's import, named by its own folder, with the four-part message.

    Not refusals.refuse, whose message isn't headed by the folder's name, as every import stop
    is."""
    _core_stop(what, why, fix, folder=__name__.split(".")[0])


# The supported range: 30.19.0, where the executor dev's Example database runs on first counts
# COUNT(DISTINCT ...) right, up to (not including) 31. CI runs the whole suite at the pin,
# _PIN, the sqlglot requirements.txt installs and a fix names, and at _NEWEST_TESTED, above
# which a note is printed (Toolbox 8.10, ticket 01).
_LOWEST = (30, 19, 0)
_BELOW = (31, 0, 0)
_PIN = (30, 23, 0)
_NEWEST_TESTED = (30, 34, 0)


# --- sqlglot --------------------------------------------------------------------------------


def _dotted(numbers: tuple[int, ...]) -> str:
    return ".".join(str(n) for n in numbers)


def _numbers(text: str) -> tuple[int, ...] | None:
    found = re.match(r"(\d+)\.(\d+)\.(\d+)", text)
    return tuple(int(n) for n in found.groups()) if found else None


_NO_INSTALLING = "If you can't install packages, ask whoever looks after your environment."


def _install_tested(product: str) -> str:
    """The fix where sqlglot is missing or out of the range: the one `product` is tested on."""
    return (f"Install the sqlglot {product} is tested on from a notebook cell with %pip "
            f'install "sqlglot=={_dotted(_PIN)}", then restart the kernel. {_NO_INSTALLING}')


def check_installed(product: str) -> None:
    """Refuse a sqlglot outside the supported range, or one that behaves differently. `product`
    is what is being imported, "sqlglot Composer" or, copied out alone, "SQL Builder"."""
    try:
        import sqlglot
    except ImportError:
        sqlglot = None
    if sqlglot is None:
        _stop_import(
            what=f"{product} needs sqlglot, and this Python can't import it.",
            why=f"{product} writes every Statement as Hive through sqlglot, and reads "
            "the Hive back to check it, so it can't build anything without it.",
            fix=_install_tested(product),
        )
    found = getattr(sqlglot, "__version__", "unknown")
    version = _numbers(found)
    if version is None or not _LOWEST <= version < _BELOW:
        _stop_import(
            what=f"{product} needs sqlglot {_dotted(_LOWEST)} or newer, below "
            f"{_dotted(_BELOW)}, and this Python has sqlglot {found}.",
            why=f"{product} works only with that range of sqlglot, and is tested on "
            f"{_dotted(_PIN)}. Another sqlglot can write Hive differently, so a "
            "Statement could come out wrong without anything saying so.",
            fix=_install_tested(product),
        )
    problems = _sqlglot_behaviour()
    if problems:
        _stop_import(
            what=f"sqlglot {found} is in the supported range, but behaves differently: "
            + "; ".join(problems) + ". Nothing has been built or sent.",
            why=f"{product} relies on this behaviour to write Hive safely, so a "
            "Statement could come out wrong.",
            fix=f"Install again the sqlglot version that {product} is tested on, from "
            "a notebook cell with %pip install --force-reinstall "
            f'"sqlglot=={_dotted(_PIN)}", then restart the kernel. '
            f"{_NO_INSTALLING}",
        )
    if version > _NEWEST_TESTED:
        print(f"Note: sqlglot {found} is newer than any version {product} was tested on "
              f"({_dotted(_NEWEST_TESTED)}). Its behaviour checks passed.")


def sort_array_class() -> type[exp.Func]:
    """The sqlglot class Hive's SORT_ARRAY reads as: SortArray up to sqlglot 30.23.0, and from
    30.24.0, which took SortArray out, ArraySort, which also says where its NULLs go (sqlglot's
    commit 094509a). Asked of what sqlglot holds, never of its version number, and asked here
    alone: each file that touches SORT_ARRAY calls this."""
    from sqlglot import exp

    return getattr(exp, "SortArray", exp.ArraySort)


def _sqlglot_behaviour() -> list[str]:
    from sqlglot import exp
    from sqlglot.errors import OptimizeError, UnsupportedError
    from sqlglot.optimizer.qualify import qualify

    # Written the way the Toolbox writes, now that the sqlglot it needs is known to be here.
    from .trees import Node
    from .writing import sql_text, to_sqlglot

    def written(tree: exp.Expression) -> str:
        try:
            return sql_text(tree)
        except UnsupportedError:
            return ""  # a sqlglot that can no longer write it behaves differently too

    problems = []
    if written(exp.convert("O'Brien\\")) != "'O\\'Brien\\\\'":
        problems.append("Hive string escaping has changed")
    table = exp.table_("t", db="db")
    table.set("partition", exp.Partition(
        expressions=[exp.column("dt").eq(exp.Literal.string("2026-01-01"))]))
    insert = exp.Insert(this=table, expression=exp.select("a").from_("s"), overwrite=True)
    if "PARTITION(dt = '2026-01-01')" not in written(insert):
        problems.append("INSERT OVERWRITE drops its PARTITION")
    if written(to_sqlglot(Node("Drop", target=Node("Table", db="db", name="t")))) != (
            "DROP TABLE IF EXISTS db.t"):
        problems.append("DROP TABLE drops its table name")
    try:
        qualify(exp.select("nope").from_("t"), schema={"t": {"a": "INT"}}, dialect="hive")
        problems.append("qualify no longer refuses an unknown column")
    except OptimizeError:
        pass
    return problems
