Beginner reader report: ticket 19, "A table drawn as shapes"
Worktree: .claude/worktrees/t9-19-drawn (diff against e9e0be0b)

What I read: what the diff shows a user. That is the `sqlglot_composer.lineage` module docstring and its new public call `export_table_drawing`, the refusals it raises, the side-panel and Markdown text `table_drawing_part` writes, and the `write_lineage` docstring. To see a real run, I put the test's six table files into a scratch Project in my scratchpad (outside the repo) and ran `export_table_drawing` on `mart_dev.team_minutes`, `mart_dev.every_event` and `mart_dev.hand_written`. I also ran `team_minutes.lineage()`, a source table (`ops.jobs`), a missing table and a name with no Database. I changed no repo file.

The README (docs/clean-branch-readme.md), the Copilot files and CHANGES.md never mention the new call, the `.drawing.json` file or "the builder". The docstring is the only place a beginner meets any of them.

## Stops

1. sqlglot_composer/lineage/__init__.py:12 and :77: "one Saved table's steps as the builder's shapes"
   - Expected: "the builder" to be a word I could look up.
   - What confused me: CONTEXT.md has no entry for it. Its only hit is CONTEXT.md:347, under Clause function: "_Avoid_: builder, chain, method". So the glossary tells me not to use the very word this docstring relies on. "Shape" isn't defined either. I only found what the builder is by searching the code: sqlglot_composer/builder_page.py, a page each Project keeps as admin/builder.html.
   - Cost: stuck.

2. sqlglot_composer/lineage/__init__.py:77-78: "into tables/<db>/<table>.drawing.json beside its file, the file the builder opens"
   - Expected: the builder page to have a way to open this file.
   - What confused me: builder_page.py's docstring says the page writes a Formula workbook and that "a page from disk can load nothing beside it". It has no open control, and nothing in it reads `drawing.json`. Also, the builder's own shape kinds are pick, new_column, filter, group, join and stack. The drawing's kinds are table, derived, join, stack and output. So "the builder's shapes" matches only two of them. I couldn't tell whether this promise is for a later ticket or true today.
   - Cost: stuck.

3. sqlglot_composer/lineage/__init__.py:79: "each join and each stack a shape, the table it saves the last, joined by arrows"
   - Expected: "the last" to mean listed last.
   - What confused me: I had to reread to see that "the last" means last along the arrows. In the file the run wrote, the Saved table is shape `s0`, the first shape. The side panel and the Markdown twin also list "Saved: `mart_dev.team_minutes`" first, then the Derived table, then the tables it reads. That is the reverse of the order the docstring describes.
   - Cost: a reread.

4. sqlglot_composer/lineage/__init__.py:8-15: "through the four calls here: record_lineage_state, ... and the two pages, export_lineage_difference and export_project_lineage; and export_table_drawing, which draws ..."
   - Expected: four names I could count off.
   - What confused me: the sentence groups them 1 + 2, then adds a fourth after a semicolon. I counted twice to get to "four" at line 15.
   - Cost: a reread.

5. sqlglot_composer/lineage/__init__.py:75: `def export_table_drawing(root: Path, name: str) -> Path:`
   - Expected: lines saying what it wrote, like its three siblings, which each return `list[str]`.
   - What confused me: this one returns a Path. In a notebook I'd expect the same kind of answer from all four `export_*` calls. There is also no `>>>` example showing what `root` is from a notebook. A string root worked anyway.
   - Cost: a moment.

6. The Saved shape's Hive: graph.py:1382, `drawing.add_shape("output", name, to_hive(write), ...)`. The ticket says "the output's the INSERT".
   - Expected: the Saved shape's panel entry to show only the final `INSERT OVERWRITE ... SELECT ... FROM per_job JOIN ...`.
   - What confused me: it shows the whole Statement, `WITH per_job AS (...)` included. So the Derived table's Hive appears twice, once in its own shape and again in the Saved one. I had to work out that the "output" shape holds the whole Statement.
   - Cost: a reread.

7. The Stack shape: graph.py:1393, `drawing.add_shape("stack", call, STACK_HOW[call])`
   - What confused me: the panel heading is "Stack: `UNION_ALL`", which is the Python spelling, but its Hive is the two words `UNION ALL` and nothing more. The docstring promises each shape "its own Hive". For a Stack that is only the keyword, so the panel tells me nothing I didn't already know from the name.
   - Cost: a moment.

8. The Join shape: graph.py:1400, `f"{read._name} {read.table._name}"`
   - What confused me: the heading reads "Join: `JOIN ops.jobs`", which says "join" twice. I paused to check whether the name is the clause or the table.
   - Cost: a moment.

9. graph.py:1490-1491: "Each table it reads, each Derived table, each join and each stack, as the builder draws them; click a shape to see its Hive."
   - What confused me: this same line is written into the Markdown twin (`.md`), where there is nothing to click. "As the builder draws them" repeats stop 2's claim. In the builder, WHERE and GROUP BY are separate filter and group shapes, but here they are folded inside one Derived table shape.
   - Cost: a reread.

10. The JSON's `"kind": "output"` beside the panel heading "Saved: ..." (graph.py:1315-1316, `_SHAPE_WORDS`)
    - What confused me: the file calls the shape "output" and the page calls it "Saved". CONTEXT.md calls the thing a Saved table. I matched the two by hand.
    - Cost: a moment.

11. The first line of `export_table_drawing` (lineage/__init__.py:76-81), which is the cheat-sheet line
    - What confused me: its first sentence runs five lines, with two colons, before "Gives the drawing's path". The cheat sheet would show a fragment that stops mid-clause.
    - Cost: a reread.

## No stops

- The refusals were clear and each one told me what to do:
  - a source table: "export_table_drawing() has nothing to draw of ops.jobs: it is a source table. ... Name a Saved table, one whose file calls SavedTable(...)."
  - a missing table: "The Project has no table mart_dev.nope: there is no tables/mart_dev/nope.py."
  - a name without a Database: "team_minutes names no Database. ... Write the name as <database>.team_minutes."
- The Unchecked statement's one shape, with `sources: ["ops.job_events", "ops.jobs"]` and no arrows, read exactly as the docstring said.

## The three costliest stops

1. Stop 1: "the builder's shapes" (lineage/__init__.py:12 and :77). The glossary has no entry for builder and even lists it as a word to avoid (CONTEXT.md:347). The README never mentions it, and only a code search found builder_page.py.
2. Stop 2: "the file the builder opens" (lineage/__init__.py:78). The builder page says it can load nothing beside itself, and its shape kinds don't match the drawing's, so the promise couldn't be checked and looks untrue today.
3. Stop 6: the Saved shape's Hive repeats the whole `WITH per_job AS (...)` (graph.py:1382). The ticket and docstring led me to expect only the INSERT, and the Derived table's Hive shows twice in the panel and the Markdown twin.

Files relevant: .claude/worktrees/t9-19-drawn/sqlglot_composer/lineage/__init__.py, .../sqlglot_composer/lineage/graph.py, .../sqlglot_composer/lineage/project_lineage.py, .../sqlglot_composer/builder_page.py, .../CONTEXT.md
