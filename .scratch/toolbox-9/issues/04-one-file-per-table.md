# One file per table?

Type: grilling
Status: resolved
Blocked by: 01

## Question

Why are a table's Table reference (`references/<table>.py`: columns, types, Partitions, Key,
filters) and its Table notebook (`tables/<table>/<table>.ipynb`, its logic, and its `.hql`)
separate? A source table has a reference and no logic; a Saved table has both. Should 9 keep
one file per table holding both, a source table's file then only its description, or keep
them apart, and why? What else follows: the references Workflow, Decisions written into a
reference, lineage, the Reference sheet. Overturns or keeps ADR 0010.

## Answer

Grilled 2026-12-19 (the user: "folder per database, all else as you said").

- **One `.py` file per table** (Q1 c): its `Table(...)`, its Decisions and, for a Saved table,
  its logic functions. Other tables import it plainly, so `project.load`'s `exec` of a
  notebook cell goes: ADR 0010 is superseded (the build writes the new ADR). A source table's
  file is the `Table(...)` part alone.
- **A folder per Database** (Q2, revised after the user's worry that flat "will become an
  unmanageable mess"): `tables/<database>/<table>.py`, such as `tables/ops/job_events.py` and
  `tables/mart_dev/team_days.py`. Which tables are the user's is the folder (their Dev
  Database's); names lose the `<db>__` prefix; imports read as the warehouse,
  `from tables.ops.job_events import job_events`.
- **One shared workbench notebook** in `admin/` (Q3 b) to try any table by name: its Hive,
  its rows, its lineage. No notebook per table; the `.py` is the one file the user edits.
- **The `.hql` beside its `.py`** (Q4), for the user's own tables only; lineage pages in
  `admin/lineage/`.
- **No generated per-Database files** (Q5): `references/<db>.py` goes; plain imports do its job.
- **Decisions in the user's file** (Q6): Project actions rewrite only an `UPPER_CASE = ...`
  Decision line, such as `KIND = ...`; the rest of the file is the user's.

What a Saved table was, 2 folders and 4 to 5 files (`references/<t>.py`,
`tables/<t>/<t>.ipynb`, `.hql`, `lineage/`, and `references/<db>.py`), is 1 file and its `.hql`.

Left to ticket 07: the references Workflow, new_table and promote under this layout (promote
as `tables/mart_dev/` to the Prod Database's folder?), and the Reference sheet reading
`tables/`.
