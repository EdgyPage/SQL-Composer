Beginner reader report for ticket 02 of Toolbox 8.12, "A column with no name is a Decision"

Worktree: `.claude/worktrees/t812-02-columns`, change `git diff 1340eba0`.

**What I read.** The ticket adds no new public function, so the cheat sheet is unchanged. Two public docstrings changed: `project.convert` and `project.write_decisions`. I also read the new things a user sees:
- the COLUMN_NAMES block in a Table reference;
- the `columns:` lines that `check()` prints;
- the pasted `DECISIONS` lines;
- three refusals;
- what `write_decisions` prints;
- the compare.md heading.

To see them I ran three journeys with the worktree's .venv. Every file went into my scratchpad; nothing in the repo was written.
- (a) `project.convert` on the test's MINS query, then `check()`, three bad answers and one good answer;
- (b) the user's six-Staging case through `run_workflow("convert")`;
- (c) MINS through `run_workflow`, to see compare.md.

Every journey worked, and (b) and (c) compared equal. No Worked example changed.

## Stops

1. **decisions.py:117-118**, the COLUMN_NAMES comment: `# Each column this table's Hive gives no name, which Hive names _c0, _c1 and so on by its place`. In run (b), the Table reference and the pasted DECISIONS list the final's keys as `"_c1": "runs"  # proposed for c._c1`, then `"_c3"`, then `"_c2": "total_mins"  # proposed for c._c2`, then `_c5`, `_c6`.
   - Expected: "by its place" made me expect `_c2.._c6` in order. Instead the column at place 2 is keyed `_c1`, the one at place 4 is `_c2`, and `_c3` comes before `_c2`.
   - I only worked it out from `_hive_name` in converting.py: a bare column read such as `c._c1` keeps the name it reads, so its key is the name, not the place.
   - Nothing a user sees says this. Held me: **stuck**.

2. **decisions.py:436**, what `check()` prints: `columns: _c1, the column c._c1, which its Hive gives no name`.
   - `c._c1` plainly has a name, `_c1`, so "gives no name" read as false. It holds only in the sense that its name is Hive's made-up one, read from a Staging table.
   - Held me: **a reread**.

3. **The pasted DECISIONS in run (b)**: ten `"columns"` answers for a final with five unnamed columns. There are five Staging keys and five of the final's:
   ```
   "run_counts._c1": "count_run_id",
   "fail_counts._c1": "count_run_id",
   ...
   "_c1": "runs",  # proposed for c._c1
   ```
   I didn't know:
   - whether I had to name `run_counts._c1` "runs" as well;
   - whether two tables both proposed `count_run_id` would clash;
   - why I decide names for folded Staging tables I never see again.

   The written Hive (`c.count_run_id AS runs`) answered all three, but only after I ran it. Held me: **stuck**.

4. **The MINS case**: `"_c1": "sum_duration_mins"` and `"_c2": "count_run_id"`, with no `_c0`. I had to count from 0 and see that `job_id` takes place 0. Held me: **a moment**.

5. **The Table reference before answering**:
   - it shows `columns={"job_id": ..., "_c1": "bigint", "_c2": "bigint"}`, and the Aliases example `<alias> = mins._c1`, beside COLUMN_NAMES;
   - I wondered whether I should also edit the `"_c1"` in `columns=`.

   The comment's last line ("its name is written everywhere...") settled it. Held me: **a moment**.

6. **Two ways to keep a proposal**:
   - `check()` (decisions.py:436-438) says 'keep the name proposed, sum_duration_mins, with "proposed"'.
   - The pasted DECISIONS writes the name itself, `"_c1": "sum_duration_mins"`, "keep it, or write a name of your own" (decisions.py:1994).

   I checked that both are accepted. Held me: **a moment**.

7. **project.py:3999-4005**, the `convert` docstring: "A column its Hive gives no name, ..., in a staging table folded into it or in its own query, is a Decision of its table: COLUMN_NAMES, ... proposes a name for each, from the function and the column it reads, sum_duration_mins, or, where it writes a table whose columns are known, that table's column at its place, as Hive fills it by place."
   - It is one long sentence with five "its", and I had to sort out which "its" meant the column, the table or the query.
   - I also had to guess what "a table whose columns are known" means; the ticket says it is a CREATE or DESCRIBE.

   Held me: **a reread**.

8. **project.py:7365**, the `write_decisions` docstring: "where the compare step pairs each with the _c1 of the query it is compared with."
   - "the _c1" reads as one fixed column; it means each name's own `_cN` in the original query.
   - Only compare.md in run (c) made it clear ("its _c1 is total_mins and its _c2 is runs").

   Held me: **a reread**.

9. **No rule in the README or CONTEXT.md for "columns"**, so I looked it up:
   - docs/clean-branch-readme.md:834-900, step 4 "Answer each Decision", has a bullet for tags, Run values, Hivevars, all_tables, key, location, kind, seed and write, but none for `"columns"`.
   - CONTEXT.md:148-160, **Decision**, lists every kind but a column's name.

   I found the rule only in the Table reference comment. Held me: **a reread** (a lookup, and a stop by the rule).

10. **project.py:8114**, the refusal: `mart_dev.mins: columns: _c1: the name job_id is another column's beside it already: give another name`.
    - "beside it" means "in the same SELECT", but I had to reread it.
    - The rest of the refusal (What happened / Why / Usual fix) is clear.

    Held me: **a moment**.

11. **project.py:8106**, the refusal: `... is created in dev already, as admin/sent.csv records, with its columns as they are: drop it with admin.drop_table first to name them`.
    - `admin.drop_table` (admin.py:140) takes a `Table`, not a name, and returns a Statement I then have to run with `run_execute`.
    - The refusal says neither. It matches the existing `name:` refusal at project.py:8712.

    Held me: **a reread**.

12. **The table notebook after answering, run (c)**: the docstring of `converted()` (converting.py:173-178) still says "The query, as the Hive this Conversion was made from writes it". The logic now holds `AS(sum_of(r.duration_mins), "total_mins")`, which my original Hive never had. Held me: **a moment**.

13. **scan.md after answering, run (b)**: `Its Hive and the original's: The Statement's Hive and the original differ, once both are written out the same way: lines 1 to 17 match, and line 18 differs.`
    - Line 18 is `), job_teams AS (` against `), fail_counts AS (`, yet the compare passed.
    - The scan is rewritten here by the new `_write_table_with_columns_named` / `_scan_with_hive_compared`.
    - I could not tell whether the CTE order difference is new with this ticket or older.

    Held me: **a reread**.

14. **The proposal `"alert_counts._c2": "sum_severity"`**, for `SUM(CASE WHEN a.severity = 'HIGH' THEN 1 ELSE 0 END)`.
    - The name suggests adding up severities; the column counts HIGH alerts.
    - `_proposed_name` (converting.py:239-255) takes the function and the first column it reads.

    Held me: **a moment**.

**Not a stop, but worth knowing.** In run (b) the compare is against the original table, mart.job_day_health. Its compare.md names no `_cN` at all, because the both-names heading (project.py:9666-9672) applies only to a query compared alone. That matches the Done-when, which asks for both names only in that case.

## The three costliest stops

1. **Stop 1**: COLUMN_NAMES keys called "_c and its place" while the final's keys are `_c1, _c3, _c2, _c5, _c6`, keyed by the name a column reads (decisions.py:117-118, and the `check()` and DECISIONS lines). Stuck.
2. **Stop 3**: ten Decisions for five unnamed final columns. Staging keys and the final's keys are asked side by side, two Staging tables are proposed the same name, and nothing says the Staging names are only internal. Stuck.
3. **Stop 9**: no rule for `"columns"` in the README's step 4 (docs/clean-branch-readme.md:834-900) and no entry in CONTEXT.md's **Decision** (CONTEXT.md:148-160). The Table reference comment is the only place it is explained.
