## Beginner-reader report, ticket 14: the texts tickets 11 to 14 changed

Read at 22a09523 with ticket 14's working tree (2026-11-28), on the newest Opus, read-only. It
ran INSERT_INTO's examples and two variants (partition={...}, and a table with no Partition)
to see the Hive and the Warning.

**What it read:** the decisions cell's comment (`sqlglot_composer/workflows.py`, and the
intermediate Example project's convert notebook); `project.write_decisions`' and
`project.convert`'s docstrings; `INSERT_INTO`'s docstring; the `keep`, `original`, clash and
`write` refusals, the left-out report lines and the WholeTableReadWarning; how-to 09's section
"A long script ending in a Final query" (and docs/main/how_to.html); and
`example_projects/intermediate/references/mart__budget_overruns.py`.

## Stops

1. `sqlglot_composer/workflows.py:1853-1855`, "a row identical to one it holds left out,
   which writes only_new_rows=True into the INSERT_INTO of its write()": the participle
   phrase needed a reread. *Reread.*
2. `sqlglot_composer/workflows.py:1856-1857`, "lists that query as Hive": where? batch.md is
   named only later, in write_decisions. *Moment.*
3. `sqlglot_composer/workflows.py:1859`, "which its Seed copies and its compare reads; None,
   none.": "None, none" is cryptic; guessed it means `"original": None` names none. *Reread.*
4. all_tables' "write": the cell comment (lines 1838-1844) and write_decisions' all_tables
   paragraph list tags, seed, kind and key, not "write", though `_unmatched_all_tables_write`
   checks one. Couldn't tell whether `{"all_tables": {"write": "proposed"}}` is allowed.
   *Stuck.*
5. `sqlglot_composer/clauses.py:1147`, the cheat-sheet line "Add rows to a Saved table or its
   Partitions; sent twice, it adds twice.": with only_new_rows=True, sent twice it adds
   nothing, so the first line is half untrue. *Moment.*
6. `sqlglot_composer/clauses.py:1184-1186`, "A partition column the rows fill is matched with
   =, so Hive reads only the Partitions they land in": the Hive shown reads `FROM
   mart.job_statuses` with no WHERE, so it seems to read the whole table; only partition={...}
   adds a WHERE. Couldn't check that the ON's = prunes Partitions. *Stuck.*
7. `sqlglot_composer/clauses.py:1214`, `TRUE AS held`, then `WHERE job_statuses.held IS NULL`:
   worked out the anti-join alone; a clause naming it would help. *Reread.*
8. `sqlglot_composer/clauses.py:1176-1177`, "In the example above, a day of failed runs gets
   the runs with a high alert added": the example shows no failed runs. *Moment.*
9. `sqlglot_composer/project.py:6040-6046`, the "keep" paragraph: clear, but "its other
   answers are set aside, written once "keep": True makes it again and the step runs again"
   made it ask whether the step must run twice. *Moment.*
10. `sqlglot_composer/project.py:5413-5415`, "{table} is made by no Final query, so it has no
    Original to name: a table converted from a statement that writes a table is compared
    with that table": CONTEXT.md says every converted table has an original, so "has no
    Original" contradicts it; the lowercase "original" of how-to 09's Goal against the capital
    here sent it to the glossary. *Reread and lookup.*
11. `sqlglot_composer/project.py:5464-5466`, "hold the Final query's columns, in the same
    order", and `_columns_differing`'s "another order": see stop 15. *Moment.*
12. How-to 09, "named for the batch when the batch is one script, else for its file": the
    batch and the file are both job_fails, so the example can't show which rule applied.
    *Moment.*
13. How-to 09, "Every column is proposed as its Key": the lines printed showed KIND and WRITE
    only, not the Key. *Moment.*
14. How-to 09, "Three more answers ... none of them is open ... give each only to change what
    convert proposed", beside an example giving `"write": "new_rows"`, the value proposed;
    "more" than what; "write" is every History table's, not a Final query's; and convert
    printed `"kind": "history"  # proposed ... keep it to accept it` where the text says
    `"kind": "proposed"`: two ways to accept, no word on which. *Stuck for a while.*
15. How-to 09, the paragraph on partitioning by hand: an Original partitioned by dt lists dt
    last in its DESCRIBE, while the query gives job_id, dt, fails, so the example's
    `"original": "ops_reports.job_fails"` would be refused for "another order" unless dt is
    moved; the page said to move it only "before you create it", after the Decisions.
    *Stuck.*
16. How-to 09, "its Seed runs its write as of each past day": this Final query types in
    '2026-09-24' and has no Script tag, so as of each past day, how? *Moment.*
17. docs/main/how_to.html, the rendered Hive: `SELECT DISTINCT ... COUNT(*) ... GROUP BY
    f.job_id, f.dt` inside new_rows; the DISTINCT is redundant after a GROUP BY. *Moment.*
18. `example_projects/intermediate/references/mart__budget_overruns.py:41` and `:48`,
    "answered, proposed history" and "answered, proposed replace_partition": answered or
    proposed? Guessed "answered: it accepted the proposal". *Reread.*
19. `mart__budget_overruns.py:55`, `SEED = {}  # TODO: nothing proposed: project.upgrade()
    reads no Partitions, ...`: the table came from new_table, so naming upgrade() puzzled it;
    is {} an answer or an open Decision; and with region its only partition column,
    `{"months": 1}` can't apply, so what to write. *Stuck.*
20. `mart__budget_overruns.py:7-9`, "each write replaces a region's Partition whole": if each
    write writes both regions, it acts like a Rebuilt table; why History? *Moment.*

## The three costliest

1. How-to 09's partitioning paragraph with the order refusal (stop 15): a reader following
   the page would be refused, with no clear next step.
2. How-to 09's "Three more answers" (stop 14): couldn't tell which answers are needed.
3. INSERT_INTO's "reads only the Partitions they land in" under Hive whose held side has no
   WHERE (stop 6); close behind, all_tables' "write" left out (stop 4) and the SEED TODO
   naming upgrade() (stop 19).

## What ticket 14 changed on it (clear errors only)

- Stop 15: the section now says to partition the dev table before answering "original", and
  why (the Original lists its partition column last, and its Seed copies by place); the
  "original" bullet names the order rule.
- Stop 14: the example answers only "kind" and "original"; the text says the Key and write
  are proposed and kept, which two answers are a Final query's own, and that "write" is every
  History table's; it says keeping convert's printed `"kind": "history"` accepts it too.
- Stops 12, 13, 16: the batch's name is said; the Key line is printed; the Seed with no
  Original points to how-to 34 instead of claiming a run per past day.
- Stop 4: write_decisions' docstring and how-to 09's "all_tables, in full" name "write".
- Stop 5: INSERT_INTO's first line no longer says sent twice it adds twice.

Every other stop is left for the user (ticket 14's Answer lists them).
