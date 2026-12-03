# Beginner reader: ticket 03, the Newest-version write

Run 2026-12-03 on the uncommitted change against dev at 4d50566c (`.claude/agents/beginner-reader.md`,
Opus), scoped to what the ticket changed for a beginner: INSERT_OVERWRITE's newest_version=
paragraph and example, its refusals and the text-version warning, the WRITE and VERSION
comments of a Table reference, write_decisions' docstring and refusals, and the decisions cell.
Advisory only; what was changed after it is in the ticket's Answer.

## Stops

1. `sqlglot_composer/clauses.py`, INSERT_OVERWRITE's paragraph: "it keeps only the row whose
   Version column, one of the table's own columns, is highest, of its rows and the rows the
   table holds there". The inserted clause pushes "of its rows" far from "highest", and "its
   rows" (the Statement's) sits right beside "the rows the table holds". Reread.
2. Same paragraph: "a Key whose newer version lands in another Partition keeps its older row
   where it was". The example's Key is `["job_id", "dt"]`, so a row with another dt has another
   Key: how can one Key have versions in two Partitions? CONTEXT.md repeats the sentence without
   explaining it. Stuck, looked it up.
3. The `>>>` Hive, `ROW_NUMBER() OVER (PARTITION BY job_id ORDER BY run_id DESC, is_new
   DESC)`: nothing in the prose ties it to the rules. Had to work out that PARTITION BY isn't a
   Hive Partition, that dt is missing because partition= fixes it, and that `is_new DESC` is
   the tie going to the row written now. The names every_version, ranked and version_rank
   helped once found. Stuck for a while.
4. The first refusal's fix, "such as newest_version={alias}.{others[0]}": for the docstring's
   own latest_runs that is job_id, a Key column, a fix that makes no sense. Reread.
5. The no-Key refusal: 'or answer "key" in the decisions cell'. Someone writing a Statement by
   hand has no decisions cell. A moment.
6. The unordered-type refusal: "any type Hive orders but an array, a map and a struct": "but"
   read as "and also" before "except". A moment.
7. `sqlglot_composer/decisions.py`, WRITE_COMMENT: '"newest_version" keeps ... the highest
   Version column, the VERSION line below.' A reference whose write isn't newest_version has no
   VERSION line, the Example projects' two among them: scrolled down looking for it. Reread,
   then guessed.
8. VERSION_COMMENT: "each write keeps only the row whose value of it is highest. Answer
   "version" in the decisions cell for another.": "it" is the Version column, "another" another
   column, worked out. A moment.
9. `VERSION = "run_id"  # answered, nothing proposed: named in the decisions cell`: "answered,
   nothing proposed" looks contradictory until read as history. A moment.
10. `sqlglot_composer/project.py`, write_decisions' docstring: "with no Version column answered
    beside it or made": "made" guessed. "answered alone, it changes the column ... and
    "proposed" accepts the one convert proposed" packs two rules in one clause. Reread.
11. The all_tables refusal: '"newest_version" is each table's own, as each names its own
    Version column': "is each table's own" read oddly; the fix after it is clear. A moment.
12. `sqlglot_composer/workflows.py`, DECISIONS_CELL: the "or" closes the list of writes at
    three, then "With "newest_version"" brings a fourth two lines later; and nothing says
    all_tables refuses it, learned only from the refusal. Reread.
13. `sqlglot_composer/refusals.py`, the text-version warning: "or written as dates or
    timestamps, which text orders rightly" means text such as "2026-09-24", unsaid. A moment.

The other refusal lines (`_newest_version_problems`, `_unmatched_version`, the type check) and
the `_text_version_lines` report read cleanly on the first pass.

## The three costliest

1. Stop 2, "a Key whose newer version lands in another Partition", against the example's own
   Key `["job_id", "dt"]`.
2. Stop 3, the example Hive's ROW_NUMBER and is_new, which the prose never maps.
3. Stop 7, "the VERSION line below" in WRITE_COMMENT, absent from every other Table reference.

Stop 4, the fix suggesting a Key column, came close behind and is cheap to fix.
