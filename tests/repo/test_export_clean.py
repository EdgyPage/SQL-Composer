"""The Clean-branch export, checked on `dev` without git: the same build `main` gets.

`tools/export_clean.py` builds the Clean tree in a folder. These tests build it into a
temporary folder and check what `main` would hold: the allowlist, the Toolbox's files as dev
holds them, its `version.txt` with each file's hash, the pages in `docs/` and the Example
projects' lineage pages beside them, the Copilot files, and the README with its lists of
how-tos and Templates and its cheat sheet; and that a Clean tree failing one of the export's
own checks is refused.
"""

from __future__ import annotations

import ast
import datetime
import doctest
import html
import re
import shutil
import subprocess
import sys
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

import ci_history  # noqa: E402
import export_clean  # noqa: E402
import toolbox_registry  # noqa: E402
from conftest import left_unchanged  # noqa: E402
from test_pointers import named_paths  # noqa: E402

import sqlglot_composer  # noqa: E402

WHEN = datetime.datetime(2026, 10, 2, 14, 5)
COMMIT = "0123456789abcdef0123456789abcdef01234567"
VERSION = sqlglot_composer.TOOLBOX_VERSION
VERSION_TEXT = f"sqlglot Composer {VERSION}, exported 2026-10-02 14:05"
STAMP = f"{VERSION_TEXT} - generated from dev, do not edit"
# What main's commit and the README say the tree is: the Toolbox, at its version and time.
SHIPPED = f"sqlglot Composer {VERSION}, exported 2026-10-02 14:05"


def dev_toolbox_files() -> list[str]:
    """Each file of dev's Toolbox folder by its path in it, such as
    "sql_builder/core/writing.py"."""
    folder = ROOT / "sqlglot_composer"
    return sorted(path.relative_to(folder).as_posix() for path in folder.rglob("*")
                  if path.is_file() and "__pycache__" not in path.parts)


# The Toolbox's folder, which the export ships.
FOLDERS = ["sqlglot_composer"]


@pytest.fixture(scope="module")
def clean_build(tmp_path_factory: pytest.TempPathFactory) -> Iterator[tuple[Path, str]]:
    """The Clean tree, built once for every test that only reads it, which run on one worker
    (tests/workers.py), and what the build says it shipped. Its folder is removed once the last
    of them is done. A test that spoils something on purpose builds its own."""
    folder = tmp_path_factory.mktemp("clean")
    shipped = export_clean.build(ROOT, folder, WHEN, COMMIT)
    yield folder, shipped
    shutil.rmtree(folder)


@pytest.fixture
def clean(clean_build: tuple[Path, str]) -> Iterator[Path]:
    """The shared Clean tree, which the test may only read: changing it fails the test."""
    with left_unchanged(clean_build[0]) as folder:
        yield folder


# What the export writes: the Toolbox's version file, and SQL Builder's inside it (ticket 65 of
# the toolbox-9 build).
VERSION_FILES = ("version.txt", "sql_builder/version.txt")


@pytest.mark.parametrize("name", [name for name in dev_toolbox_files()
                                  if name not in VERSION_FILES])
def test_each_toolbox_file_is_devs_own_word_for_word(clean: Path, name: str) -> None:
    """No stamp, no file list: an export changes only the files whose content changed."""
    exported, devs = clean / "sqlglot_composer" / name, ROOT / "sqlglot_composer" / name
    if name.endswith(".xlsx"):  # SQL Builder's empty workbook, which is no text
        assert exported.read_bytes() == devs.read_bytes()
    else:
        assert exported.read_text(encoding="utf-8") == devs.read_text(encoding="utf-8")


def test_the_version_file_says_when_and_from_which_commit(clean: Path) -> None:
    lines = (clean / "sqlglot_composer" / "version.txt").read_text(
        encoding="utf-8").splitlines()
    assert lines[:2] == [f"sqlglot Composer {VERSION}",
                         f"exported 2026-10-02 14:05 from dev commit {COMMIT}"]


def test_the_version_file_lists_every_other_file_with_its_git_hash(clean: Path) -> None:
    text = (clean / "sqlglot_composer" / "version.txt").read_text(encoding="utf-8")
    listed = dict(reversed(line.split("  ")) for line in text.splitlines()
                  if re.fullmatch(r"[0-9a-f]{40}  \S+", line))
    assert sorted(listed) == [name for name in dev_toolbox_files() if name != "version.txt"]
    for name, hashed in listed.items():
        exported = (clean / "sqlglot_composer" / name).read_bytes()
        assert export_clean.git_hash(exported) == hashed, name


def readme(clean: Path) -> str:
    return (clean / ".github" / "README.md").read_text(encoding="utf-8")


def test_the_readme_says_which_copy_it_came_with(clean: Path) -> None:
    text = readme(clean)
    assert text.splitlines()[0] == f"<!-- {SHIPPED} - generated from dev, do not edit -->"
    assert f"This is version {VERSION}, exported 2026-10-02 14:05." in text
    assert "<!-- VERSION -->" not in text and "<!-- CHEAT SHEET -->" not in text


def test_the_cheat_sheet_has_one_line_per_public_name(clean: Path) -> None:
    lines = [line for line in readme(clean).splitlines() if re.match(r"- `\w+` [-=] ", line)]
    named = [re.match(r"- `(\w+)`", line).group(1) for line in lines]
    assert named == list(sqlglot_composer.__all__)


def test_the_cheat_sheet_groups_names_by_file_with_their_first_lines(clean: Path) -> None:
    text = readme(clean)
    running = text.split("### `running.py`\n", 1)[1].split("###", 1)[0]
    assert ("Running: turn a Statement into Hive, send it, and set the load limit on rows"
            in running)
    assert "- `to_hive` - The Hive string for a Statement, ready to send.\n" in running
    constants = text.split("### `__init__.py`\n", 1)[1]
    assert (f"- `TOOLBOX_VERSION` = `{VERSION!r}` - the feature number, raised only when a big "
            "feature lands.\n") in constants
    assert text.index("### `tables.py`") < text.index("### `clauses.py`")
    admin = text.split("### `admin.py`\n", 1)[1].split("###", 1)[0]
    assert ("- `admin.drop_table` - Drop one of your Saved tables: the DROP TABLE IF EXISTS "
            "Statement.\n") in admin
    assert [line.split("`")[1] for line in admin.splitlines() if line.startswith("- `")] == [
        f"admin.{name}" for name in sqlglot_composer.admin.__all__]


def test_the_exported_toolbox_docstring_shows_a_true_version(clean: Path) -> None:
    init = (clean / "sqlglot_composer" / "__init__.py").read_text(encoding="utf-8")
    examples = doctest.DocTestParser().get_examples(ast.get_docstring(ast.parse(init)))
    shown = next(example.want for example in examples if example.source.strip() == "VERSION")
    exported = repr(VERSION_TEXT) + "\n"
    assert doctest.OutputChecker().check_output(shown, exported, doctest.ELLIPSIS), shown


def test_the_cheat_sheet_names_no_example_database(clean: Path) -> None:
    """The Example database is dev's alone (Toolbox 8.7, ticket 12): main's README lists no
    file or name of it."""
    assert "example_database" not in readme(clean).split("## Cheat sheet", 1)[-1]


# The folder main holds a copy of, to copy and edit, at the paths dev has it. Written out
# here, not taken from export_clean, so the tests say what main holds on their own.
COPIED = ["copilot"]
# The copies with no stamp: a Copilot file, counted character by character, and the
# workbooks.
UNSTAMPED = (".txt", ".xlsx")
# The copies that aren't text, the empty Formula workbook: main holds dev's bytes.
BINARY = (".xlsx",)
# The pages main's docs/ holds, which dev writes into docs/main/ (Toolbox 8.7, ticket 13).
PAGES = ["example_projects.html", "examples.html", "how_to.html", "workflows.html"]


def lineage_pages() -> list[str]:
    """Each Example project's lineage page, as main's docs/ holds it, beside the pages."""
    return sorted(f"docs/{path.relative_to(ROOT).as_posix()}"
                  for path in (ROOT / "example_projects").glob("*/**/lineage/*.html"))


def copied_files(folder: str) -> list[str]:
    """Each file of one of dev's COPIED folders, as a path inside it, such as
    "starter/README.md"."""
    return sorted(path.relative_to(ROOT / folder).as_posix()
                  for path in (ROOT / folder).rglob("*")
                  if path.is_file() and "__pycache__" not in path.parts)


# The nightly run, which checks out dev from main, as GitHub runs a schedule only from the
# default branch (Build and CI, ticket 05).
NIGHTLY = export_clean.NIGHTLY


def exported_files() -> list[str]:
    """Every file `main` holds, sorted: the README, the change notes, the license,
    requirements.txt, the Toolbox's files, the pages and the lineage pages they link, and the
    Copilot files."""
    toolbox = [f"{folder}/{path.relative_to(ROOT / folder).as_posix()}" for folder in FOLDERS
               for path in (ROOT / folder).rglob("*")
               if path.is_file() and "__pycache__" not in path.parts]
    copies = [f"{folder}/{relative}" for folder in COPIED for relative in copied_files(folder)]
    pages = [f"docs/{page}" for page in PAGES]
    return sorted([".github/README.md", NIGHTLY, "CHANGES.md", "LICENSE", "requirements.txt",
                   *toolbox, *copies, *pages, *lineage_pages()])


def test_the_clean_tree_holds_only_the_allowlist(clean: Path) -> None:
    held = sorted(path.relative_to(clean).as_posix() for path in clean.rglob("*")
                  if path.is_file())
    assert held == exported_files()


def test_anything_outside_the_allowlist_is_named() -> None:
    paths = ["sqlglot_composer/tables.py", ".github/README.md", "LICENSE", "requirements.txt",
             "README.md", "sqlglot_composer/notes/x.py", "tools/export_clean.py",
             ".github/workflows/dev.yml", NIGHTLY]
    assert export_clean.outside_allowlist(paths) == [
        "README.md", "sqlglot_composer/notes/x.py", "tools/export_clean.py",
        ".github/workflows/dev.yml",
    ]


def test_docs_holds_the_pages_and_the_lineage_pages_alone() -> None:
    paths = ["docs/how_to.html", "docs/notes.md", "docs/main/how_to.html",
             "docs/example_projects/starter/tables/t/lineage/x.html",
             "docs/example_projects/starter/tables/t/lineage/x.md",
             "docs/example_projects/starter/tables/t/t.ipynb",
             "example_projects/starter/README.md", "copilot/examples/a.xlsx"]
    assert export_clean.outside_allowlist(paths) == [
        "docs/notes.md", "docs/main/how_to.html",
        "docs/example_projects/starter/tables/t/lineage/x.md",
        "docs/example_projects/starter/tables/t/t.ipynb", "example_projects/starter/README.md"]


def test_main_holds_no_example_project_and_no_example_database(clean: Path) -> None:
    """Dev keeps both for its tests; main shows them as pages (Toolbox 8.7, tickets 12 and
    13)."""
    held = export_clean.files_in(clean)
    assert not [path for path in held if path.startswith(("example_projects/",
                                                          "example_database/"))]
    for path in held:
        # The change notes say what each version did, an import it once wrote among it.
        if path.endswith(BINARY) or path == "CHANGES.md":
            continue
        if path.endswith(".py"):
            assert not export_clean.example_database_imports(
                path, (clean / path).read_text(encoding="utf-8")), path
            continue
        text = (clean / path).read_text(encoding="utf-8")
        assert not re.search(r"\bimport example_database\b|\bfrom example_database\b", text), (
            path)


def test_main_docs_holds_each_page_as_dev_wrote_it(clean: Path) -> None:
    for page in PAGES:
        assert ((clean / "docs" / page).read_text(encoding="utf-8")
                == (ROOT / "docs" / "main" / page).read_text(encoding="utf-8")), page


def page_links(page: Path) -> list[str]:
    """Each link a page holds, to another file or a place on one, a page's href or a README's
    Markdown target: none to a place on the page itself."""
    text = page.read_text(encoding="utf-8")
    found = re.findall(r'href="([^"#][^"]*)"', text) + re.findall(r"\]\(([^)#\s][^)\s]*)\)",
                                                                     text)
    return [html.unescape(target) for target in found if "://" not in target]


def test_every_page_in_docs_is_reachable_from_the_readme(clean: Path) -> None:
    """Following links from the README, page to page, reaches every page main's docs/ holds,
    and each link lands on a file main holds, at a place that page has."""
    readme_path = clean / ".github" / "README.md"
    reached, waiting = set(), [readme_path]
    while waiting:
        page = waiting.pop()
        for target in page_links(page):
            file, _, place = target.partition("#")
            landed = (page.parent / file).resolve()
            assert landed.is_file(), f"{page.relative_to(clean)} links {target}"
            if place:
                assert f'id="{html.escape(place)}"' in landed.read_text(encoding="utf-8"), (
                    f"{page.relative_to(clean)} links {target}")
            if landed.suffix == ".html" and landed not in reached:
                reached.add(landed)
                waiting.append(landed)
    shipped = {(clean / path).resolve() for path in export_clean.files_in(clean)
               if path.startswith("docs/")}
    assert shipped - reached == set()


def test_a_toolbox_file_importing_what_work_lacks_is_refused(tmp_path: Path) -> None:
    source = dev_copy(tmp_path / "dev")
    writing = source / "sqlglot_composer" / "sql_builder" / "core" / "writing.py"
    writing.write_text(writing.read_text(encoding="utf-8") + "\nimport requests  # noqa\n",
                       encoding="utf-8")
    with pytest.raises(export_clean.ExportRefused,
                       match="sqlglot_composer/sql_builder/core/writing.py imports requests"):
        export_clean.build(source, tmp_path / "clean", WHEN, COMMIT)


DRIFT_TEXT = """\
# Drift

    - [ ] D3 | 1a2b3c4 | glossary | what drifted, and the line to change
    - [x] D2 | 1a2b3c4 | version | what drifted - closed by 9f8e7d6

## Items

- [x] D4 | 7646714 | standing-docs | closed - closed by 25b4bb8
- [ ] D5 | 0089c86 | glossary | `_check_sqlglot` says "safety check"

## Reviewed commits

- 0089c86: D5
"""


def test_only_open_items_under_the_items_heading_count() -> None:
    assert export_clean.open_drift_items(DRIFT_TEXT) == ["D5"]
    assert export_clean.open_drift_items(DRIFT_TEXT.replace("- [ ] D5", "- [x] D5")) == []


def test_a_drift_list_without_its_items_heading_is_refused() -> None:
    with pytest.raises(export_clean.ExportRefused, match="## Items"):
        export_clean.open_drift_items(DRIFT_TEXT.replace("## Items", "## Open"))


def git(repo: Path, *args: str) -> str:
    done = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True,
                          encoding="utf-8", check=True)
    return done.stdout.strip()


@pytest.fixture
def repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A throwaway clone-alike: a v1 `main`, and `dev` checked out holding the Toolbox."""
    return make_repo(tmp_path, monkeypatch, dev_copy, autocrlf="false")


def make_repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, copy: Callable[..., Path],
              autocrlf: str) -> Path:
    """A v1 `main`, and `dev` checked out holding what `copy` puts in a folder."""
    for who in ("AUTHOR", "COMMITTER"):
        monkeypatch.setenv(f"GIT_{who}_NAME", "Test")
        monkeypatch.setenv(f"GIT_{who}_EMAIL", "test@example.com")
    folder = tmp_path / "repo"
    folder.mkdir()
    git(folder, "init", "-q", "-b", "main")
    git(folder, "config", "core.autocrlf", autocrlf)
    (folder / "README.md").write_text("v1\n")
    git(folder, "add", "-A")
    git(folder, "commit", "-q", "-m", "v1")
    git(folder, "checkout", "-q", "-b", "dev")
    git(folder, "rm", "-q", "README.md")
    copy(folder)
    (folder / ".scratch").mkdir()
    (folder / ".scratch" / "drift.md").write_text(DRIFT_TEXT.replace("- [ ] D5", "- [x] D5"))
    git(folder, "add", "-A")
    git(folder, "commit", "-q", "-m", "dev")
    record_nightly(folder)
    return folder


def record_nightly(folder: Path, newest: str = "success") -> None:
    """Commit, on dev, a nightly run of dev as it stands, whose newest job ended `newest`."""
    commit = git(folder, "rev-parse", "HEAD")
    rows = [dict(dict.fromkeys(ci_history.COLUMNS, ""), run="1", commit=commit, shard=shard,
                 date="2026-12-27T03:00:00Z", workflow="nightly", configuration=name,
                 conclusion=conclusion)
            for name, shard, conclusion in (("sqlglot 30.19.0", "1", "success"),
                                            ("sqlglot below 31", "1", newest))]
    (folder / "ci-history").mkdir(exist_ok=True)
    ci_history.write_runs(rows, folder / "ci-history" / "runs.csv")
    git(folder, "add", "-A")
    git(folder, "commit", "-q", "-m", "ci history")


def test_the_export_commits_the_clean_tree_on_top_of_main(repo: Path) -> None:
    old_main, dev = git(repo, "rev-parse", "main"), git(repo, "rev-parse", "dev")
    new_main = export_clean.export(repo, WHEN)
    assert git(repo, "rev-parse", "main") == new_main
    assert git(repo, "rev-parse", "main~1") == old_main
    held = git(repo, "ls-tree", "-r", "--name-only", "main").splitlines()
    assert held == exported_files()
    assert git(repo, "log", "-1", "--format=%s", "main") == SHIPPED
    assert dev in git(repo, "log", "-1", "--format=%b", "main")
    assert git(repo, "rev-parse", "--abbrev-ref", "HEAD") == "dev"
    assert git(repo, "rev-parse", "dev") == dev
    assert git(repo, "status", "--porcelain") == ""


def test_the_export_refuses_off_dev(repo: Path) -> None:
    git(repo, "checkout", "-q", "main")
    with pytest.raises(export_clean.ExportRefused, match="Check out dev"):
        export_clean.export(repo, WHEN)


def test_the_export_refuses_with_uncommitted_changes(repo: Path) -> None:
    (repo / "sqlglot_composer" / "tables.py").write_text("# half done\n")
    with pytest.raises(export_clean.ExportRefused, match="uncommitted"):
        export_clean.export(repo, WHEN)


def test_the_export_refuses_while_a_drift_item_is_open(repo: Path) -> None:
    old_main = git(repo, "rev-parse", "main")
    (repo / ".scratch" / "drift.md").write_text(DRIFT_TEXT)
    git(repo, "commit", "-q", "-am", "drift")
    with pytest.raises(export_clean.ExportRefused, match="D5"):
        export_clean.export(repo, WHEN)
    assert git(repo, "rev-parse", "main") == old_main


def test_the_export_refuses_what_no_nightly_tested(repo: Path) -> None:
    (repo / "CHANGES.md").write_text("changed since the nightly\n")
    git(repo, "commit", "-q", "-am", "a change")
    with pytest.raises(export_clean.ExportRefused, match="--ref dev"):
        export_clean.export(repo, WHEN)


def test_the_export_refuses_when_a_job_of_the_nightly_failed(repo: Path) -> None:
    record_nightly(repo, newest="failure")
    with pytest.raises(export_clean.ExportRefused, match="No nightly run that passed"):
        export_clean.export(repo, WHEN)


def test_a_nightly_of_a_commit_this_repo_lacks_tests_nothing(repo: Path) -> None:
    assert not export_clean.is_as_tested(repo, "0" * 40)


def dev_copy(folder: Path) -> Path:
    """A copy of what the build reads from `dev`, the Toolbox's folder, every folder main
    holds a copy of, the pages and the Example projects, to spoil on purpose."""
    for name in [*FOLDERS, *COPIED, "docs/main", "example_projects"]:
        shutil.copytree(ROOT / name, folder / name,
                        ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copy(ROOT / export_clean.README_TEMPLATE, folder / export_clean.README_TEMPLATE)
    for name in export_clean.AS_DEV_HOLDS:
        (folder / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / name, folder / name)
    shutil.copytree(ROOT / export_clean.HOW_TOS, folder / export_clean.HOW_TOS,
                    ignore=shutil.ignore_patterns("__pycache__"))
    return folder


@pytest.mark.parametrize("name", ["CHANGES.md", "LICENSE", "requirements.txt"])
def test_main_holds_devs_root_files_word_for_word(clean: Path, name: str) -> None:
    # Unstamped: GitHub reads the license as is, and pip reads requirements.txt as is.
    assert ((clean / name).read_text(encoding="utf-8")
            == (ROOT / name).read_text(encoding="utf-8"))


def test_main_holds_devs_nightly_workflow_word_for_word(clean: Path) -> None:
    # GitHub reads it as is: unstamped, as dev holds it.
    assert ((clean / NIGHTLY).read_text(encoding="utf-8")
            == (ROOT / NIGHTLY).read_text(encoding="utf-8"))


def test_main_holds_the_mit_no_attribution_license(clean: Path) -> None:
    assert (clean / "LICENSE").read_text(encoding="utf-8").startswith("MIT No Attribution\n")


@pytest.mark.parametrize("name", ["CHANGES.md", "LICENSE", "requirements.txt"])
def test_a_dev_without_a_root_file_is_refused(tmp_path: Path, name: str) -> None:
    source = dev_copy(tmp_path / "dev")
    (source / name).unlink()
    with pytest.raises(export_clean.ExportRefused, match=name):
        export_clean.build(source, tmp_path / "clean", WHEN, COMMIT)


def test_the_exported_copy_is_imported_and_says_it_was_exported(
        clean_build: tuple[Path, str]) -> None:
    assert clean_build[1] == SHIPPED


def test_a_toolbox_that_stops_on_import_is_refused(tmp_path: Path) -> None:
    source = dev_copy(tmp_path / "dev")
    public = source / "sqlglot_composer" / "public.py"
    public.write_text(public.read_text(encoding="utf-8")
                      + '\nraise ImportError("broken on purpose:\\n  its second line")\n',
                      encoding="utf-8")
    with pytest.raises(export_clean.ExportRefused) as refused:
        export_clean.build(source, tmp_path / "clean", WHEN, COMMIT)
    # The whole message, every line of it, not only its last line.
    assert str(refused.value) == (
        "The exported copy of sqlglot Composer doesn't import, so nothing was exported:\n"
        "ImportError: broken on purpose:\n  its second line")


@pytest.mark.parametrize("name", ["notes.txt", "old_module.py"])
def test_a_file_the_registry_doesnt_list_is_refused(tmp_path: Path, name: str) -> None:
    source = dev_copy(tmp_path / "dev")
    (source / "sqlglot_composer" / name).write_text("scratch\n")
    with pytest.raises(export_clean.ExportRefused, match=f"sqlglot_composer/{name}"):
        export_clean.build(source, tmp_path / "clean", WHEN, COMMIT)


@pytest.mark.parametrize("marker", ["<!-- CHEAT SHEET -->", "<!-- HOW-TOS -->"])
def test_a_readme_template_without_its_markers_is_refused(tmp_path: Path, marker: str) -> None:
    source = dev_copy(tmp_path / "dev")
    template = source / export_clean.README_TEMPLATE
    template.write_text(template.read_text(encoding="utf-8").replace(marker, ""),
                        encoding="utf-8")
    with pytest.raises(export_clean.ExportRefused, match=re.escape(marker)):
        export_clean.build(source, tmp_path / "clean", WHEN, COMMIT)


def section_of(text: str, heading: str) -> str:
    return text.split(f"\n## {heading}\n", 1)[1].split("\n## ", 1)[0]


def test_every_path_the_readme_names_is_on_main(clean: Path) -> None:
    """Each path the README names in backticks or as a link: from main's top folder, or, for
    a name inside a folder it has just named, such as `run_pipeline.py`, somewhere on main,
    or, for a file of an Example project, such as `building_blocks/runs_per_job.py`, on the
    Example projects page, which shows each by its path (Toolbox 8.7, ticket 13). A path inside
    a Project its steps make, such as `tables/ops/jobs.py`, is one the Example projects hold,
    made by the same calls. No Example project holds the folder remove() makes, nor 8.x's log,
    which the Update section names, nor SQL Builder's two folders, made beside the notebook that
    runs it."""
    held = export_clean.files_in(clean)
    examples = ROOT / "example_projects"
    started = [path.relative_to(examples).as_posix() for path in examples.rglob("*")
               if path.is_file()]
    shown = re.findall(r'<h3 id="\w+/([^"]+)">',
                       (clean / "docs" / "example_projects.html").read_text(encoding="utf-8"))
    on_main = [*held, *shown, *started, "admin/removed/",
               "admin/admin_log.md", "inputs/", "outputs/"]
    folders = {f"{folder}/" for path in on_main for folder in
               ("/".join(path.split("/")[:end]) for end in range(1, path.count("/") + 1))}
    # The README is .github/README.md: a path going up one folder starts at main's top.
    missing = [path for path in (named.split("#")[0].removeprefix("../")
                                 for named in named_paths(readme(clean)))
               if not (clean / path).exists()
               and not any(f"/{one}".endswith(f"/{path}") for one in [*on_main, *folders])]
    assert not missing


def how_to_groups() -> dict[str, list[tuple[int, str]]]:
    """Each group's how-tos, as (number, slug), read from the `For:` line of each how-to."""
    groups: dict[str, list[tuple[int, str]]] = {}
    for path in sorted((ROOT / export_clean.HOW_TOS).glob("[0-9][0-9]_*.py")):
        group = re.search(r"^For: (.+)$", path.read_text(encoding="utf-8"), re.MULTILINE)[1]
        groups.setdefault(group, []).append((int(path.stem[:2]), path.stem[3:]))
    return groups


def test_the_readme_lists_each_how_to_by_its_number_in_its_group(clean: Path) -> None:
    section = section_of(readme(clean), "The how-tos")
    numbered = re.findall(r"^(\d+)\. \[(.+)\]\(\.\./docs/how_to\.html#(\w+)\)$",
                          section, re.MULTILINE)
    groups = how_to_groups()
    assert [(int(number), slug) for number, _, slug in numbered] == [
        how_to for how_tos in groups.values() for how_to in how_tos]
    assert numbered[0] == ("1", "Start a Project", "start_a_project")
    # Each group's heading, Getting started first, comes from the how-tos' own files.
    assert list(groups)[:1] == ["Getting started"]
    headings = [f"{group}, how-tos {how_tos[0][0]} to {how_tos[-1][0]}:\n\n{how_tos[0][0]}. ["
                for group, how_tos in groups.items()]
    at = [section.index(heading) for heading in headings]
    assert at == sorted(at)
    assert "<!--" not in section


def test_how_tos_out_of_number_order_are_refused(tmp_path: Path) -> None:
    folder = tmp_path / export_clean.HOW_TOS
    folder.mkdir(parents=True)
    for name, group in [("01_a", "Getting started"), ("02_b", "Intermediate"),
                        ("03_c", "Getting started")]:
        (folder / f"{name}.py").write_text(f'"""Title\n\nFor: {group}\n\nWords.\n"""\n',
                                             encoding="utf-8")
    with pytest.raises(export_clean.ExportRefused, match="numbered 1, 2, 3 and on"):
        export_clean.how_tos_text(tmp_path)


def test_the_export_ships_what_dev_committed_not_ignored_leftovers(repo: Path) -> None:
    # In copilot/, as the Toolbox's folder has a .gitignore of its own, which ignores no .log.
    (repo / ".gitignore").write_text("*.log\n")
    git(repo, "add", ".gitignore")
    git(repo, "commit", "-q", "-m", "ignore logs")
    record_nightly(repo)
    (repo / "copilot" / "run.log").write_text("left behind\n")
    export_clean.export(repo, WHEN)
    assert "copilot/run.log" not in git(repo, "ls-tree", "-r", "--name-only", "main")


# --- The Toolbox's folder in a Project's repository (toolbox-9-build ticket 91) ---------------


@pytest.fixture
def project_repo(clean: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A Project's repository that holds the exported Toolbox folder and a compiled file of
    it, with nothing committed yet."""
    for who in ("AUTHOR", "COMMITTER"):
        monkeypatch.setenv(f"GIT_{who}_NAME", "Test")
        monkeypatch.setenv(f"GIT_{who}_EMAIL", "test@example.com")
    folder = tmp_path / "project"
    shutil.copytree(clean / "sqlglot_composer", folder / "sqlglot_composer")
    compiled = folder / "sqlglot_composer" / "__pycache__" / "admin.cpython-313.pyc"
    compiled.parent.mkdir()
    compiled.write_bytes(b"")
    git(folder, "init", "-q")
    return folder


def clone_of(folder: Path, *add: str) -> Path:
    """What a scheduler gets once `git add` with `add` is committed: a fresh clone."""
    git(folder, "add", *add)
    git(folder, "commit", "-q", "-m", "the upgraded Project")
    clone = folder.with_name("clone_" + git(folder, "rev-list", "--count", "HEAD"))
    git(folder.parent, "clone", "-q", str(folder), str(clone))
    return clone


# Lines of a data team's .gitignore, each of which leaves out a file or a folder of 9.0's.
IGNORED = {"workbooks": "*.xlsx\n", "a folder's name": "lineage/\n",
           "many": "*.xlsx\nlineage/\n*.md\nschedule/\ncore/\n*.txt\nLICENSE\n*.pyc\n"}


@pytest.mark.parametrize("ignored", IGNORED.values(), ids=IGNORED)
def test_a_line_of_a_projects_gitignore_leaves_no_file_of_the_toolbox_out_of_a_clone(
        project_repo: Path, clean: Path, ignored: str) -> None:
    (project_repo / ".gitignore").write_text(ignored)

    clone = clone_of(project_repo, "-A")

    assert export_clean.files_in(clone / "sqlglot_composer") == (
        export_clean.files_in(clean / "sqlglot_composer"))
    imported = export_clean.fresh_python(clone, "import sqlglot_composer")
    assert (imported.returncode, imported.stderr) == (0, "")


def test_a_clone_a_gitignore_left_a_file_out_of_says_how_to_commit_it(
        project_repo: Path) -> None:
    # Someone copied the folder without its hidden file, so the Project's own lines hold in it.
    (project_repo / "sqlglot_composer" / ".gitignore").unlink(missing_ok=True)
    (project_repo / ".gitignore").write_text("*.xlsx\n__pycache__/\n")
    clone = clone_of(project_repo, "-A")

    stopped = export_clean.fresh_python(clone, "import sqlglot_composer")

    assert stopped.returncode != 0
    said = " ".join(stopped.stderr.split())
    assert "a line of your .gitignore may have left it out of the commit" in said
    left_out = "sqlglot_composer/sql_builder/empty.xlsx"
    assert f"git add -f {left_out}" in said
    clone = clone_of(project_repo, "-f", left_out)
    imported = export_clean.fresh_python(clone, "import sqlglot_composer")
    assert (imported.returncode, imported.stderr) == (0, "")


def test_the_export_refuses_while_main_is_checked_out_in_a_worktree(repo: Path) -> None:
    git(repo, "worktree", "add", "-q", str(repo.parent / "elsewhere"), "main")
    with pytest.raises(export_clean.ExportRefused, match="worktree"):
        export_clean.export(repo, WHEN)


def _main_commit(repo: Path) -> str:
    """The commit `main` points at, or "" where there is no local `main`, as in CI's
    checkout."""
    return git(repo, "for-each-ref", "--format=%(objectname)", "refs/heads/main")


def test_preview_builds_into_a_folder_and_commits_nothing(
        tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    main_before = _main_commit(ROOT)
    assert export_clean.main(["--preview", str(tmp_path / "preview")]) == 0
    assert (tmp_path / "preview" / ".github" / "README.md").is_file()
    assert sorted(path.name for path in (tmp_path / "preview").iterdir()) == [
        ".github", "CHANGES.md", "LICENSE", "copilot", "docs", "requirements.txt",
        "sqlglot_composer"]
    assert "Nothing was committed" in capsys.readouterr().out
    assert _main_commit(ROOT) == main_before


# --- The Toolbox's folder and the copies ------------------------------------------------------


def test_the_copies_are_stamped_to_copy(clean: Path) -> None:
    """With the version alone, so an export changes them only when the version changes."""
    stamp = f"sqlglot Composer {VERSION} - copy it, then edit your copy"
    for folder in COPIED:
        for relative in copied_files(folder):
            if relative.endswith(UNSTAMPED):
                continue
            first = (clean / folder / relative).read_text(encoding="utf-8").split("\n")[0]
            assert first in (f"# {stamp}", f"<!-- {stamp} -->"), f"{folder}/{relative}"


def test_below_the_stamp_each_copy_is_devs_own(clean: Path) -> None:
    for folder in COPIED:
        for relative in copied_files(folder):
            if relative.endswith(BINARY):
                assert ((clean / folder / relative).read_bytes()
                        == (ROOT / folder / relative).read_bytes()), relative
                continue
            exported = (clean / folder / relative).read_text(encoding="utf-8")
            if not relative.endswith(UNSTAMPED):
                exported = exported.split("\n", 1)[1]
            assert exported == (ROOT / folder / relative).read_text(encoding="utf-8"), relative


def test_main_writes_a_workbooks_text_with_nothing_but_python(clean: Path,
                                                              tmp_path: Path) -> None:
    """Main ships the workbook reader in the Toolbox's folder and the script that loads it by
    the folder's path (Toolbox 8.9, ticket 01). Run from main's tree in a fresh Python where
    neither sqlglot nor the Toolbox can be imported, the script still writes its text."""
    reader = toolbox_registry.WORKBOOK_READER
    assert (clean / toolbox_registry.FOLDER / reader).is_file()
    assert (clean / toolbox_registry.WORKBOOK_READER_LOADED_BY).is_file()
    fixture = ROOT / "tests" / "fixtures" / "workbook_text" / "01_query_table_formula"
    shutil.copy(fixture.with_suffix(".xlsx"), tmp_path / "costs.xlsx")
    done = export_clean.fresh_python(
        tmp_path, "import sys; sys.modules['sqlglot'] = None; "
        "sys.modules['sqlglot_composer'] = None; import workbook_text; "
        "sys.exit(workbook_text.main(['costs.xlsx']))",
        path=str(clean / "copilot"))
    assert (done.returncode, done.stderr) == (0, "")
    assert (tmp_path / "costs.txt").read_text(encoding="utf-8") == (
        fixture.with_suffix(".txt").read_text(encoding="utf-8"))


def test_the_workbook_script_needs_only_the_workbooks_folder_beside_it(tmp_path: Path) -> None:
    """ADR 0016: the reader works alone. Only copilot/workbook_text.py and the Toolbox's
    workbooks/ are copied, with nothing else of the Toolbox."""
    script = tmp_path / toolbox_registry.WORKBOOK_READER_LOADED_BY
    script.parent.mkdir()
    shutil.copy(ROOT / toolbox_registry.WORKBOOK_READER_LOADED_BY, script)
    workbooks = Path(toolbox_registry.FOLDER) / toolbox_registry.WORKBOOKS
    shutil.copytree(ROOT / workbooks, tmp_path / workbooks,
                    ignore=shutil.ignore_patterns("__pycache__"))
    fixture = ROOT / "tests" / "fixtures" / "workbook_text" / "01_query_table_formula"
    shutil.copy(fixture.with_suffix(".xlsx"), tmp_path / "costs.xlsx")
    done = export_clean.fresh_python(
        tmp_path, "import sys; sys.modules['sqlglot'] = None; import workbook_text; "
        "sys.exit(workbook_text.main(['costs.xlsx']))", path=str(script.parent))
    assert (done.returncode, done.stderr) == (0, "")
    assert (tmp_path / "costs.txt").read_text(encoding="utf-8") == (
        fixture.with_suffix(".txt").read_text(encoding="utf-8"))


def _range_of(folder: str) -> dict[str, str]:
    """A folder's engine.py's version constants, such as {"_LOWEST": "30.19.0"}."""
    text = (ROOT / folder / "sql_builder" / "core" / "engine.py").read_text(encoding="utf-8")
    return {name: ".".join(numbers.replace(" ", "").split(","))
            for name, numbers in re.findall(r"^(_\w+) = \(([\d, ]+)\)$", text, re.MULTILINE)}


def _short(version: str) -> str:
    """A version without its trailing zeros, such as "31" for 31.0.0 and "4.1" for 4.1.0."""
    parts = version.split(".")
    while len(parts) > 1 and parts[-1] == "0":
        parts.pop()
    return ".".join(parts)


def test_the_readme_says_what_the_toolbox_needs_as_its_engine_checks_it() -> None:
    template = " ".join(
        (ROOT / export_clean.README_TEMPLATE).read_text(encoding="utf-8").split())
    sql = _range_of("sqlglot_composer")
    python = re.search(r"^_PYTHON_NEEDED = \((\d+), (\d+)\)$",
                       (ROOT / "sqlglot_composer" / "sql_builder" / "checks.py").read_text(
                           encoding="utf-8"),
                       re.MULTILINE).groups()
    assert f"The Toolbox needs Python {'.'.join(python)} or newer" in template
    assert (f"any sqlglot from {sql['_LOWEST']} up to (not including) "
            f"{_short(sql['_BELOW'])}.") in template


def test_the_toolbox_is_exported_from_a_checkout_that_writes_crlf(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """git archive writes CRLF under core.autocrlf, which a fresh Windows install sets."""
    repo = make_repo(tmp_path, monkeypatch, dev_copy, autocrlf="true")
    export_clean.export(repo, WHEN)
    assert git(repo, "ls-tree", "-r", "--name-only", "main").splitlines() == exported_files()


def without_sqlglot_composer(folder: Path) -> Path:
    """What the build reads from a `dev` whose commit lacks sqlglot Composer's folder."""
    dev_copy(folder)
    shutil.rmtree(folder / "sqlglot_composer")
    return folder


def test_a_commit_without_the_toolbox_is_refused(tmp_path: Path,
                                                  monkeypatch: pytest.MonkeyPatch) -> None:
    repo = make_repo(tmp_path, monkeypatch, without_sqlglot_composer, autocrlf="false")
    with pytest.raises(export_clean.ExportRefused, match="The export ships sqlglot_composer, "
                       "but this commit doesn't have it. Commit the folder on dev."):
        export_clean.export(repo, WHEN)


@pytest.mark.parametrize("folder", ["example_projects", "docs/main"])
def test_a_commit_without_the_pages_or_the_example_projects_is_refused(
        tmp_path: Path, folder: str) -> None:
    source = dev_copy(tmp_path / "dev")
    shutil.rmtree(source / folder)
    with pytest.raises(export_clean.ExportRefused, match=re.escape(
            f"this commit doesn't have {folder}. Commit it on dev.")):
        export_clean.build(source, tmp_path / "clean", WHEN, COMMIT)


def test_a_page_the_registry_doesnt_list_is_refused(tmp_path: Path) -> None:
    source = dev_copy(tmp_path / "dev")
    (source / "docs" / "main" / "notes.html").write_text("<p>x</p>\n", encoding="utf-8")
    with pytest.raises(export_clean.ExportRefused, match=re.escape(
            "docs/main/ holds notes.html, but tools/toolbox_registry.py's PAGES doesn't list "
            "it.")):
        export_clean.build(source, tmp_path / "clean", WHEN, COMMIT)


def test_a_page_that_imports_the_example_database_is_refused(tmp_path: Path) -> None:
    source = dev_copy(tmp_path / "dev")
    spoil(source / "docs" / "main" / "how_to.html", "<!doctype html>",
          "<!doctype html>\n<pre>import example_database</pre>")
    with pytest.raises(export_clean.ExportRefused, match=re.escape(
            "The Clean tree imports the Example database, which main doesn't hold, at "
            "docs/how_to.html:2.")):
        export_clean.build(source, tmp_path / "clean", WHEN, COMMIT)


@pytest.mark.parametrize("held", [None, "", "sqlglot Composer\n", "Other Composer 7.2\n",
                                  "sqlglot Composer 7.2\nexported 2026-10-02 14:05\n"])
def test_a_dev_version_file_that_isnt_one_line_naming_the_version_is_refused(
        tmp_path: Path, held: str | None) -> None:
    source = dev_copy(tmp_path / "dev")
    path = source / "sqlglot_composer" / "version.txt"
    if held is None:
        path.unlink()
    else:
        path.write_text(held, encoding="utf-8")
    with pytest.raises(export_clean.ExportRefused) as refused:
        export_clean.build(source, tmp_path / "clean", WHEN, COMMIT)
    assert str(refused.value) == (
        "sqlglot_composer/version.txt must hold one line on dev, the Toolbox and its version, "
        'such as "sqlglot Composer 7.2": the export adds the rest. Put it back, and commit.')


def spoil(path: Path, old: str, new: str) -> None:
    text = path.read_text(encoding="utf-8")
    assert text.count(old) == 1, f"{path.name} no longer holds {old!r}"
    path.write_text(text.replace(old, new), encoding="utf-8")


def test_a_folder_that_imports_only_beside_something_else_is_refused(tmp_path: Path) -> None:
    folder = tmp_path / "clean" / "sqlglot_composer"
    folder.mkdir(parents=True)
    (folder / "__init__.py").write_text("import beside\n", encoding="utf-8")
    (tmp_path / "clean" / "beside.py").write_text("x = 1\n", encoding="utf-8")
    with pytest.raises(export_clean.ExportRefused) as refused:
        export_clean.check_imports_alone(tmp_path / "clean")
    assert str(refused.value).startswith(
        "sqlglot_composer, copied on its own, doesn't import, so nothing was exported:\n"
        "ModuleNotFoundError: No module named 'beside'")


NETWORK_REFUSAL = ("The Clean tree holds something that could reach the network, but the "
                   "Toolbox, its Templates, its pages and its Copilot files reach "
                   "nothing but the user's query and execute. tools/offline_policy.py found, "
                   "as main would "
                   "hold it, line 1 being the export's stamp where the file has one:\n")


def test_a_copilot_script_that_imports_a_network_client_is_refused(tmp_path: Path) -> None:
    source = dev_copy(tmp_path / "dev")
    spoil(source / "copilot" / "count_characters.py",
          '"""Count the characters', 'import requests\n"""Count the characters')
    with pytest.raises(export_clean.ExportRefused) as refused:
        export_clean.build(source, tmp_path / "clean", WHEN, COMMIT)
    # Line 2 on main: the export's stamp is line 1.
    assert str(refused.value).startswith(
        NETWORK_REFUSAL + "  copilot/count_characters.py:2 network: import requests\n")


@pytest.mark.parametrize(("on_dev", "on_main"), [
    ("docs/main/how_to.html", "docs/how_to.html"),
    ("example_projects/starter/tables/mart_dev/lineage/"
     "20260925-060000-team_day.html",
     "docs/example_projects/starter/tables/mart_dev/lineage/"
     "20260925-060000-team_day.html"),
])
def test_a_page_that_loads_a_script_from_the_internet_is_refused(
        tmp_path: Path, on_dev: str, on_main: str) -> None:
    source = dev_copy(tmp_path / "dev")
    spoil(source / on_dev,
          "<!doctype html>", '<!doctype html><script src="https://example.com/x.js"></script>')
    with pytest.raises(export_clean.ExportRefused) as refused:
        export_clean.build(source, tmp_path / "clean", WHEN, COMMIT)
    # Line 1: a page ships unstamped.
    assert str(refused.value).startswith(NETWORK_REFUSAL + f"  {on_main}:1 page reference: ")
    assert '<script src="https://example.com/x.js">' in str(refused.value)


def test_a_readme_that_embeds_a_picture_from_the_internet_is_refused(tmp_path: Path) -> None:
    source = dev_copy(tmp_path / "dev")
    spoil(source / export_clean.README_TEMPLATE, "# sqlglot Composer\n",
          '# sqlglot Composer\n<img src="https://example.com/x.png">\n')
    with pytest.raises(export_clean.ExportRefused) as refused:
        export_clean.build(source, tmp_path / "clean", WHEN, COMMIT)
    assert str(refused.value).startswith(
        NETWORK_REFUSAL
        + '  .github/README.md:3 page reference: <img src="https://example.com/x.png">\n')


def test_the_allowlist_takes_only_the_exported_folders() -> None:
    paths = ["composer_core/tables.py", "sqlglot_composer/writing.py",
             "other_composer/writing.py", ".github/README.md"]
    assert export_clean.outside_allowlist(paths) == ["composer_core/tables.py",
                                                     "other_composer/writing.py"]
