"""The Database settings: what admin/databases.py gives your Dev and Prod Databases.

read_database_settings is the one reader of that file. database_settings, which you import from
sqlglot_composer, gives your own code the settings of the Database it names.
"""

from __future__ import annotations

import ast
from pathlib import Path

from .core.refusals import refuse
from .core.shared import escaped_literal, in_words, python_literal, split_table_name
from .core.tables import FILE_FORMATS
from .decision_types import PLACEHOLDER_WORD
from .project_files import file_text, found_or_refused, working_folder
from .project_log import project_on_either_layout

# The file naming the user's two Databases.
DATABASES = Path("admin") / "databases.py"
# The two Databases admin/databases.py gives, and the setting each must hold, its name, and the
# two the Toolbox reads beside it: the folder each of its tables' files go under, and the file
# format of each new Saved table, ORC when it is left out.
DATABASE_NAMES = ("DEV", "PROD")
DATABASE_NAME = "database"
LOCATION_ROOT = "location_root"
STORED_AS = "stored_as"
# What a refusal of admin/databases.py says it should look like.
_SETTINGS_EXAMPLE = 'DEV = {"database": "mart_dev", "location_root": "/data/your_team/dev"}'


def read_database_settings(root: Path) -> dict[str, dict[str, str]]:
    """The Database settings admin/databases.py gives DEV and PROD, by name, each as written:
    "<DEV_DATABASE>" until the user fills it in. A name given as text alone, as 8.4 wrote
    them, such as DEV = "mart_dev", is read as {"database": "mart_dev"} (Toolbox 8.5). A
    Database it doesn't give is left out, and so is each when the file isn't Python. It
    refuses, naming it: a Database given as neither a dict nor text, a dict with no
    "database", a value that isn't text, a "stored_as" that is neither "ORC" nor "PARQUET",
    and a name given in one and not the other, "stored_as" apart."""
    text = file_text(root / DATABASES)
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return {}
    found: dict[str, dict[str, str]] = {}
    for node in tree.body:
        if (isinstance(node, ast.Assign) and len(node.targets) == 1
                and isinstance(node.targets[0], ast.Name)
                and node.targets[0].id in DATABASE_NAMES):
            found[node.targets[0].id] = _database_settings_of(node.targets[0].id, node.value)
    if len(found) == len(DATABASE_NAMES):
        _check_the_same_names_in_both(found)
    return found


def _database_settings_of(name: str, value: ast.expr) -> dict[str, str]:
    """One Database's settings, DEV's or PROD's, from the code that gives them: refused unless
    it is text alone, or a dict of text holding "database"."""
    try:
        given = ast.literal_eval(value)
    except ValueError:
        given = ast.unparse(value)
    if isinstance(given, str) and isinstance(value, ast.Constant):
        return {DATABASE_NAME: given}
    if not isinstance(given, dict):
        refuse(what=f"admin/databases.py: {name} is {given!r}, which is neither the Database's "
               "settings, a dict, nor its name.",
               why="The Workflows read each Database's settings from it: its name, and the "
               "folder its tables' files go under.",
               fix=f"Write it as a dict, such as {_SETTINGS_EXAMPLE}.", error=ValueError)
    for setting, each in given.items():
        if not isinstance(setting, str) or not isinstance(each, str):
            refuse(what=f"admin/databases.py: {name}[{escaped_literal(setting)}] is "
                   f"{each!r}, which isn't text.",
                   why="Each Database setting is text the Toolbox, or your code, writes "
                   "where it is needed, such as a folder's path or an account's name.",
                   fix=f"Write each setting's name and value in quotes, such as "
                   f"{_SETTINGS_EXAMPLE}.", error=ValueError)
    if DATABASE_NAME not in given:
        refuse(what=f'admin/databases.py: {name} has no "{DATABASE_NAME}".',
               why=f'"{DATABASE_NAME}" is the Database\'s name, which every Workflow reads.',
               fix=f"Add it, such as {_SETTINGS_EXAMPLE}.", error=ValueError)
    if STORED_AS in given and given[STORED_AS] not in FILE_FORMATS:
        formats = in_words([python_literal(each) for each in FILE_FORMATS], "or")
        refuse(what=f'admin/databases.py: {name}["{STORED_AS}"] is '
               f"{python_literal(given[STORED_AS])}, a file format the Toolbox doesn't write.",
               why="It is the format each new Saved table's file gives, which its CREATE TABLE "
               "says.",
               fix=f"Write {formats}, in capitals, or leave it out of DEV and PROD for ORC.",
               error=ValueError)
    return given


def _check_the_same_names_in_both(found: dict[str, dict[str, str]]) -> None:
    """Refuse a setting DEV gives and PROD doesn't, or PROD and not DEV, naming it, but for
    "stored_as", which is ORC where it is left out."""
    for name, other in (DATABASE_NAMES, DATABASE_NAMES[::-1]):
        # A promoted table keeps its own format, so stored_as is never swapped.
        missing = [setting for setting in found[name]
                   if setting not in found[other] and setting != STORED_AS]
        if missing:
            refuse(what=f'admin/databases.py: "{missing[0]}" is in {name} but not in '
                   f"{other}.",
                   why="Carrying a table from dev to prod swaps each of DEV's settings for "
                   "PROD's, name by name, so each needs its own value for it.",
                   fix=f'Add "{missing[0]}" to {other}, with its own value, or take it out of '
                   f"{name}.", error=ValueError)


def database_name(root: Path, which: str) -> str:
    """The name admin/databases.py gives DEV's or PROD's Database, `which`, as written, such
    as "<DEV_DATABASE>"; "" when it gives none."""
    return read_database_settings(root).get(which, {}).get(DATABASE_NAME, "")


def location_root(root: Path, database: str) -> str | None:
    """The folder admin/databases.py gives the tables of `database`, DEV's or PROD's by its
    name, to go under: None for any other Database, or one whose root isn't filled in."""
    for settings in read_database_settings(root).values():
        given = settings.get(LOCATION_ROOT, "")
        if settings[DATABASE_NAME] == database and given and not PLACEHOLDER_WORD.search(given):
            return given
    return None


def file_format_of(root: Path, database: str) -> str:
    """The file format admin/databases.py gives each new Saved table of `database`, DEV's or
    PROD's by its name, in capitals or not: "ORC" when it gives none."""
    for settings in read_database_settings(root).values():
        if settings[DATABASE_NAME].lower() == database.lower():
            return settings.get(STORED_AS, "ORC")
    return "ORC"


DATABASES_TEXT = '''"""databases - the settings of the two Databases you own: DEV, where
you build and check tables, and PROD, where tables other people rely on are written. Set each
once; the Workflows read them.

"database" is the Database's name, such as "mart_dev". "location_root" is the folder its
tables' files go under: a table with no folder of its own goes in
<location_root>/<database>.db/<table>, such as /data/your_team/dev/mart_dev.db/daily_runs.
"stored_as" is the file format of each new Saved table, "ORC" or "PARQUET", such as
"stored_as": "PARQUET": a Database without it stores its new tables as ORC. A table's own file
says its format, so changing this changes no table you have, and a promoted table keeps its
dev file's.
Any other setting is yours, such as "run_as", the account your connection runs as: give it
in both, each its own value, and database_settings("mart_dev") gives DEV's to your code.
"""

DEV = {"database": "<DEV_DATABASE>", "location_root": "<DEV_LOCATION_ROOT>"}
PROD = {"database": "<PROD_DATABASE>", "location_root": "<PROD_LOCATION_ROOT>"}
'''


def database_settings(name: str) -> dict[str, str]:
    """The Database settings of your Dev or Prod Database, by its name or a table's.

    >>> from sqlglot_composer import project
    >>> project.start()
    Started a Project in the folder you're working in: admin/, references/, building_blocks/,
    tables/, scheduled_runs/ and warehouse.py.
    Next: at the top of each notebook, fill in connect(...) with your connection.
    >>> from pathlib import Path
    >>> _ = Path("admin/databases.py").write_text(  # only to stand in for filling it in
    ...     'DEV = {"database": "mart_dev", "location_root": "/data/team/dev", '
    ...     '"run_as": "svc_team_dev"}\\n'
    ...     'PROD = {"database": "mart", "location_root": "/data/team/prod", '
    ...     '"run_as": "svc_team_prod"}\\n')
    >>> database_settings("mart.daily_runs")["run_as"]
    'svc_team_prod'
    >>> database_settings("mart_dev")
    {'database': 'mart_dev', 'location_root': '/data/team/dev', 'run_as': 'svc_team_dev'}

    `name` is a table's name, such as "mart.daily_runs", or a Database's, such as "mart_dev":
    it gives DEV's settings for your Dev Database, PROD's for your Prod Database, each a dict
    of text by name. Use it in your own code, such as a Building block or warehouse.py, for a
    value that differs between dev and prod: a setting of yours, such as "run_as", the
    account a connection runs as, is given in DEV and PROD both, each its own value, and the
    Toolbox carries it and never acts on it. "database" is the Database's name, and
    "location_root" the folder its tables' files go under, which the Workflows read, and
    "stored_as", when given, the file format of each new Saved table, "ORC" or "PARQUET". It
    reads admin/databases.py of the Project you're working in each time, and refuses a Database
    that is neither yours, such as ops, as admin/databases.py refuses a setting given in one
    and not the other.
    """
    call = f"database_settings({python_literal(name)})"
    root = found_or_refused(
        project_on_either_layout(working_folder()), call,
        "admin/log.csv, the file a Project is known by (before Toolbox 9, "
        "admin/registry.csv)",
        why="It reads the settings in the Project's admin/databases.py.",
        fix="Run it from a notebook or script in your Project, such as admin/workbench.ipynb. "
        "If you have no Project yet, make one with project_9.start().")
    database = split_table_name(name)[0] if "." in name else name
    settings = read_database_settings(root)
    for each in settings.values():
        if each[DATABASE_NAME] == database:
            return dict(each)
    dev, prod = (settings.get(which, {}).get(DATABASE_NAME, "<not given>")
                 for which in DATABASE_NAMES)
    refuse(
        what=f"{call}: {database} is neither your Dev Database, {dev}, nor your Prod "
        f"Database, {prod}.",
        why="admin/databases.py gives the settings of those two alone: any other Database is "
        "someone else's, whose settings the Project doesn't keep.",
        fix=f"Name a table in {dev} or {prod}, or one of the two, or fill in the Database's "
        'name as "database" in DEV or PROD in admin/databases.py.',
        error=ValueError,
    )


def dev_database(root: Path, call: str) -> str:
    """The Dev Database admin/databases.py names; refused until it is filled in."""
    dev = database_name(root, "DEV")
    if not dev or PLACEHOLDER_WORD.fullmatch(dev):
        refuse(
            what=f"{call}: DEV in admin/databases.py isn't filled in.",
            why="A Conversion makes each table a Saved table in your Dev Database, and a "
            "Promotion copies tables from it: the one DEV names.",
            fix="Write your Dev Database's name in admin/databases.py, as DEV's "
            '"database", such as DEV = {"database": "mart_dev", ...}, and save it.',
            error=ValueError,
        )
    return dev
