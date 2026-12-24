"""A pasted Toolbox folder is checked with every subfolder in it, file by file (Toolbox 9,
ticket 03).

The Toolbox is one folder pasted whole, and 9 gives it subfolders (`core/`, `schedule/`, ...).
These tests make a small folder of their own, write the version.txt list a download would hold,
and check it with `checks.check_folder`; and build a folder with the export's `build_folder`,
whose hash list is what version.txt lists. Each file is named by its relative posix path, such
as "schedule/inner/x.py".
"""

from __future__ import annotations

from pathlib import Path

import pytest

import export_clean
import toolbox_registry
from sqlglot_composer.sql_builder import checks

PRODUCT = "sqlglot Composer"
IMPORTING = "pasted"

# A folder with a subfolder beside core/ and one inside it, each with its __init__.py.
FILES = {
    "__init__.py": "",
    "public.py": "X = 1\n",
    "core/__init__.py": "",
    "core/writing.py": "Y = 2\n",
    "schedule/__init__.py": "",
    "schedule/days.py": "Z = 3\n",
    "schedule/inner/__init__.py": "",
    "schedule/inner/steps.py": "W = 4\n",
}


def make_folder(at: Path, files: dict[str, str]) -> Path:
    """Write `files`, by their paths, into a new folder `at`, and return it."""
    for name, text in files.items():
        (at / name).parent.mkdir(parents=True, exist_ok=True)
        (at / name).write_text(text, encoding="utf-8", newline="\n")
    (at / checks.VERSION_FILE).write_text("listed below\n", encoding="utf-8")
    return at


def listed(files: dict[str, str]) -> checks.VersionFile:
    """The version.txt of a download holding `files`, each with its hash."""
    hashes = {name: checks.git_hash(text.encode()) for name, text in files.items()}
    return checks.VersionFile(PRODUCT, "9.0", "2026-12-20 10:00", hashes)


def check(folder: Path, version_file: checks.VersionFile) -> None:
    """Check `folder` as the Toolbox's __init__.py does."""
    checks.check_folder(str(folder), PRODUCT, version_file, IMPORTING)


def test_a_folder_matching_its_download_in_every_subfolder_passes(tmp_path, recwarn):
    folder = make_folder(tmp_path / "pasted", FILES)

    check(folder, listed(FILES))

    assert not [w for w in recwarn if issubclass(w.category, UserWarning)]


def test_a_stale_file_in_a_nested_subfolder_stops_as_an_extra_one(tmp_path):
    folder = make_folder(tmp_path / "pasted", {**FILES, "schedule/inner/old.py": "OLD = 0\n"})

    with pytest.raises(ImportError, match=r"schedule/inner/old\.py is in the pasted folder, "
                                          r"but not part of"):
        check(folder, listed(FILES))


def test_a_file_missing_from_a_nested_subfolder_stops(tmp_path):
    on_disk = {name: text for name, text in FILES.items() if name != "schedule/inner/steps.py"}
    folder = make_folder(tmp_path / "pasted", on_disk)

    with pytest.raises(ImportError, match=r"schedule/inner/steps\.py is missing"):
        check(folder, listed(FILES))


def test_a_changed_file_in_a_nested_subfolder_only_warns(tmp_path):
    folder = make_folder(tmp_path / "pasted", {**FILES, "schedule/inner/steps.py": "W = 5\n"})

    with pytest.warns(UserWarning, match=r"schedule/inner/steps\.py differs"):
        check(folder, listed(FILES))


def test_a_subfolder_without_its_init_file_stops(tmp_path):
    files = {name: text for name, text in FILES.items() if name != "schedule/inner/__init__.py"}
    folder = make_folder(tmp_path / "pasted", files)

    with pytest.raises(ImportError, match=r"schedule/inner.*__init__\.py"):
        check(folder, listed(files))


def source_folder(at: Path, files: dict[str, str], monkeypatch) -> Path:
    """A dev checkout at `at` whose Toolbox folder holds `files`, the registry listing each."""
    make_folder(at / "toolbox", files)
    monkeypatch.setattr(toolbox_registry, "PATHS",
                        (*files, toolbox_registry.VERSION_FILE))
    return at


def test_the_exports_hash_list_names_each_file_in_every_subfolder(tmp_path, monkeypatch):
    source = source_folder(tmp_path / "dev", FILES, monkeypatch)

    hashes = export_clean.build_folder(source, tmp_path / "clean", "toolbox")

    assert hashes == {name: checks.git_hash(text.encode()) for name, text in FILES.items()}


def test_the_export_refuses_a_subfolder_without_its_init_file(tmp_path, monkeypatch):
    files = {name: text for name, text in FILES.items() if name != "schedule/__init__.py"}
    source = source_folder(tmp_path / "dev", files, monkeypatch)

    with pytest.raises(export_clean.ExportRefused, match=r"schedule.*__init__\.py"):
        export_clean.build_folder(source, tmp_path / "clean", "toolbox")
