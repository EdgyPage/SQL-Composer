"""sqlglot Composer stops on import when sqlglot is missing, out of range or
behaves differently."""

from __future__ import annotations

import sys

import pytest
import sqlglot

import sqlglot_composer
from conftest import PRODUCT, import_stop


def test_a_python_without_sqlglot_stops_the_import(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(sys.modules, "sqlglot", None)  # makes `import sqlglot` fail
    with pytest.raises(ImportError) as error:
        sqlglot_composer.engine.check_installed(PRODUCT)
    assert f"ImportError: {error.value}" == import_stop(
        what="sqlglot Composer needs sqlglot, and this Python can't import it.",
        why="sqlglot Composer writes every Statement as Hive through sqlglot, and reads the "
        "Hive back to check it, so it can't build anything without it.",
        fix="Install the sqlglot sqlglot Composer is tested on from a notebook cell with %pip "
        'install "sqlglot==30.23.0", then restart the kernel. '
        "If you can't install packages, "
        "ask whoever looks after your environment.",
    )


@pytest.mark.parametrize("version", ["30.18.9", "25.24.2", "31.0.0", "unknown"])
def test_a_sqlglot_outside_the_range_stops_the_import(monkeypatch: pytest.MonkeyPatch,
                                                       version: str) -> None:
    monkeypatch.setattr(sqlglot, "__version__", version)
    with pytest.raises(ImportError) as error:
        sqlglot_composer.engine.check_installed(PRODUCT)
    assert f"ImportError: {error.value}" == import_stop(
        what="sqlglot Composer needs sqlglot 30.19.0 or newer, below 31.0.0, and this Python "
        f"has sqlglot {version}.",
        why="sqlglot Composer works only with that range of sqlglot, and is tested on 30.23.0. "
        "Another sqlglot can write Hive differently, so a Statement could come out wrong "
        "without anything saying so.",
        fix="Install the sqlglot sqlglot Composer is tested on from a notebook cell with %pip "
        'install "sqlglot==30.23.0", then restart the kernel. '
        "If you can't install packages, "
        "ask whoever looks after your environment.",
    )


def test_a_sqlglot_that_behaves_differently_stops_the_import(
        monkeypatch: pytest.MonkeyPatch) -> None:
    from sqlglot import exp

    real = exp.convert
    monkeypatch.setattr(exp, "convert",
                        lambda value, *args, **kw: exp.Literal.string("changed")
                        if value == "O'Brien\\" else real(value, *args, **kw))
    with pytest.raises(ImportError) as error:
        sqlglot_composer.engine.check_installed(PRODUCT)
    assert f"ImportError: {error.value}" == import_stop(
        what=f"sqlglot {sqlglot.__version__} is in the supported range, but behaves "
        "differently: Hive string escaping has changed. Nothing has been built or sent.",
        why="sqlglot Composer relies on this behaviour to write Hive safely, so a Statement "
        "could come out wrong.",
        fix="Install again the sqlglot version that sqlglot Composer is tested on, "
        "from a notebook cell with "
        '%pip install --force-reinstall "sqlglot==30.23.0", then restart the kernel. '
        "If you can't install packages, "
        "ask whoever looks after your environment.",
    )


def test_a_newer_sqlglot_in_range_prints_a_note(
        monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    monkeypatch.setattr(sqlglot, "__version__", "30.34.1")
    sqlglot_composer.engine.check_installed(PRODUCT)
    assert capsys.readouterr().out == (
        "Note: sqlglot 30.34.1 is newer than any version sqlglot Composer was tested on "
        "(30.34.0). Its behaviour checks passed.\n")


@pytest.mark.parametrize("version", ["30.23.0", "30.24.0", "30.34.0"])
def test_a_sqlglot_ci_tests_on_or_below_prints_no_note(
        monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
        version: str) -> None:
    # Toolbox 8.10, ticket 01: CI runs the pin, 30.23.0, and 30.34.0.
    monkeypatch.setattr(sqlglot, "__version__", version)
    sqlglot_composer.engine.check_installed(PRODUCT)
    assert capsys.readouterr().out == ""
