"""Lineage: where each column comes from, and what changed of it.

graph.py draws one Statement's lineage; effective_logic.py works out what each column of a
Project really holds, lineage_state.py records it in admin/lineage/lineage_state.csv,
lineage_difference.py shows what changed of it, and project_lineage.py draws the Project's
tables and what reads each.

Each reads a Project's table files, `tables/<db>/<table>.py`, and builds its
Scheduled runs as of today, through the three calls here:

- record_lineage_state, which SavedTable.export() and each Project action already make for
  you, so you call it yourself only to record by hand;
- export_lineage_difference, a page of what changed;
- export_project_lineage, a page of the Project's tables and Scheduled runs.

Each reads only the Project's files and never reaches the warehouse.

Import these three calls from here; import everything else from the Toolbox's folder.
"""

from __future__ import annotations

from pathlib import Path

# Each call imports its modules when it runs: saved_tables.py imports this folder, for
# record_lineage_state, and effective_logic.py and project_lineage.py import saved_tables.py, as
# lineage_state.py and lineage_difference.py do through them, so importing them at the top
# here would import saved_tables.py before it has finished.


def record_lineage_state(root: Path, recorded_by: str, *, by_upgrade: bool = False
                         ) -> list[str]:
    """Record the Lineage state of the Project at `root`, from every one of its table files.
    `recorded_by` is any text saying who recorded it, such as "tables/mart_dev/job_days.py
    export()"; the Toolbox only writes it beside each row. Gives the lines saying what the
    recording found: the first recording, no change, or each table that changed.
    With by_upgrade=True the recording marks changes as the Toolbox's.

    Each file is imported afresh, as it is on disk now, whether the notebook has imported it
    or not. A file that doesn't import, or whose write() is refused, isn't recorded: its rows
    from before stand, and a line names it, with why."""
    # Not at the top: both import saved_tables.py, which imports this folder, as above.
    from ..project import files_read_afresh
    from .effective_logic import tables_logic
    from .lineage_state import record

    with files_read_afresh(root):
        logic = tables_logic(root)
    return record(root, logic, recorded_by, by_upgrade=by_upgrade)


def export_lineage_difference(root: Path, since: str | None = None,
                              tables: str | list[str] | None = None) -> list[str]:
    """Write what changed in the Lineage state of the Project at `root` as a page and its
    Markdown twin into admin/lineage/. `since` is where to compare from: a time, such as
    "2026-11-20", or a commit; left out, the recording before the newest. `tables` names the
    tables to show, each as "<db>.<table>", with the chains that reach them; left out, every
    table. When each changed Saved table was next written is read from the `sent` lines of
    admin/log.csv. Gives the lines saying what it wrote."""
    # Not at the top: both import saved_tables.py, which imports this folder, as above.
    from ..project import files_read_afresh
    from .effective_logic import tables_logic
    from .lineage_difference import read_log_sent, write_difference

    call = "export_lineage_difference()"
    with files_read_afresh(root):
        not_built = tables_logic(root).not_built
    lines, _ = write_difference(root, call, since, tables, not_built, sent=read_log_sent(root))
    return lines


def export_project_lineage(root: Path) -> list[str]:
    """Write the lineage of the Project at `root` into admin/lineage/, as a page and its
    Markdown twin, from its table files and Scheduled runs: each table a box, an arrow from a
    table to each Saved table whose write() reads it, and each Scheduled run with what it
    writes. project.export_project_lineage() calls this.
    A file that doesn't import, or whose write() is refused, is shown with why, never raised.
    The lines saying what it wrote."""
    # Not at the top: it imports saved_tables.py, which imports this folder, as above.
    from ..project import files_read_afresh
    from .project_lineage import files_lineage, table_files, write_project_lineage

    call = "export_project_lineage()"
    with files_read_afresh(root):  # a write() may import a Building block as it runs
        lineage = files_lineage(table_files(root), call)
    return write_project_lineage(root, call, lineage)
