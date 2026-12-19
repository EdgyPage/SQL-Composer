# Convert stops before it overwrites

Type: task
Status: resolved
Blocked by: -
Size: L
User-facing: yes

## Question

The user wants to redo a conversion in the same Project with slightly different SQL, over the
same reference tables, and be asked file by file before anything is overwritten (map Q11, Q12,
Q22, Q23, Q27). Today convert keeps a changed file and writes the new one in `fresh/`, or with
`overwrite=True` writes over everything without a list.

## Settled

- **The stop.** Before it writes anything, `project.convert` works out every file it would
  write. A conflict is one that exists with other contents, whoever wrote it (this batch's
  last run, another batch, a finished batch, the user). On any conflict the batch not answered
  in `overwrite`, convert writes nothing, nothing at all, and refuses with every conflict
  across the batch's scripts at once, ending in a ready-to-paste block:

      OVERWRITE = {
          "tables/daily_fails_mart/daily_fails_mart.ipynb": "overwrite",  # replaces yours; the old one goes to admin/removed/
          ...
      }

- **The answers.** `project.convert(..., overwrite=OVERWRITE)`: a dict of each file, relative
  to the Project, to `"overwrite"` or `"keep"`, or `{"all_files": "overwrite"}` (or `"keep"`).
  Run again, it archives each overwritten file to `admin/removed/` first, then writes;
  `"keep"` leaves the file and writes nothing in its place. It stops again only on a conflict
  the answers don't name. An answer naming a file with no conflict is refused, naming it.
- **A finished name.** Converting under a finished batch's name is a conflict on the finished
  folder like any other; overwriting archives that folder.
- **Source tables' Table references** are never a conflict: convert keeps them as they are,
  as today.
- **`fresh/` goes**; `check()` stops naming fresh copies and names a batch whose last run
  stopped on conflicts, with the line to answer them.
- **`overwrite=True`**, for 8.12 only, means `{"all_files": "overwrite"}`, with a warning
  naming the new way.
- **The notebook.** The convert Workflow's names cell gains `OVERWRITE = {}` with a comment
  saying when to fill it; step 1 passes it. Each warning is explicit: the file, that it will
  be replaced, where the old one goes.
- Nothing refused leaves anything behind (8.11's `put_back_if_refused`).

## Done when

- A Project test converts a batch, changes one file and its SQL, converts again: nothing is
  written, every conflict is listed with the `OVERWRITE` block; answered, the overwritten
  files are in `admin/removed/`, the kept ones untouched, a source reference untouched.
- The same under a finished batch's name.
- `check()` names a batch stopped on conflicts; no test or doc names `fresh/` but the Upgrade
  (ticket 07).
- `overwrite=True` warns and overwrites all.

## Files

- `sqlglot_composer/project.py`: `convert`, `_convert_batch`, `_BatchFiles`, `FRESH` and its
  users, `_refuse_a_finished_name`, `check()`'s fresh copies.
- `sqlglot_composer/refusals.py`: the stop's refusal.
- `sqlglot_composer/workflows.py`: the convert notebook's names cell and step 1.
- `tests/`: the convert tests that read `fresh/`, and new ones.

## Comments

### Code review (2026-12-19), its two axes on Sonnet

Standards, fixed: the stop's count is `counted` and `singular_or_plural`; `_whose` is
`_why_a_conflict`, `considered` is `paths_it_would_write`, `_with_its_stop_recorded` is
`_run_recording_its_stop`; `_BatchFiles._write`'s branch names its three cases. Answered:

- The stop builds its message with `four_part_message` and raises `ConvertStopped` itself, in
  `refusals.py`, as `refuse` can't carry the conflicts that convert records for `check()`.
- "moved to admin/removed/" repeats across `_WHOSE`'s comments: each line of `OVERWRITE` must
  say where the old file goes on its own (Q27), so it stays.
- `answers=None` meaning new_table: new_table takes no `overwrite=`, so `None` is "no answers
  can be given", and its finished name stays refused as before; kept.
- The conflict kinds and answers are string constants, as the repo's other answers
  ("fold", "keep") are; no Enum.

Spec: nothing missing. Fixed: a test that a stop after the finished folder was answered
"overwrite" (so moved) puts the folder back. The deliberate choices it named are in the Answer.

### Beginner reader (2026-12-19), newest Opus

[reports/01-beginner-reader.md](../reports/01-beginner-reader.md): ten stops. Fixed eight in
the wording: the stop's fix names the cell to run, "Run up to your Decisions", and says to save
the notebook first; each OVERWRITE comment says what "overwrite" would do, so it stays true once
changed to "keep"; "as this batch last wrote it" says the scripts now give other contents; the
"Why" says only conflicts are listed, and that batch.md and scripts/ move without asking; an
"all_files" line answers every file no other line names; the overwrite=True warning says you
answer; the names cell's comment reads "while it is {}". Left for the user: every line is
proposed "overwrite", even a file you changed yourself (map Q27); the reader expected "keep"
there.

## Answer

Built 2026-12-19 on `claude/t812-01-overwrite-b8dd47`, from dev at 893d1882. No version raise.

- **The stop.** `_BatchFiles._write` works out, for each file convert writes, whether it is
  there already holding something else, and why: changed since this batch wrote it, as this
  batch last wrote it (the new Hive differs), or not this batch's (another batch's, or yours).
  Not answered, it is written all the same and noted; once every table is made, `_convert_batch`
  calls `stop_on_conflicts`, which raises `refusals.ConvertStopped` (a `FileExistsError`) with
  every conflict of the batch, and `put_back_if_refused` puts every file back. The message ends
  with `OVERWRITE = {...}`, a line a file, each `"overwrite"` with a comment saying whose it is,
  that it is replaced and that the old one goes to admin/removed/.
- **The answers.** `overwrite=` takes `{path: "overwrite" | "keep"}` and `"all_files"`; a path
  given with `\` is read with `/`. "overwrite" archives to
  `admin/removed/<time>-<batch>/<path>`, then writes; "keep" writes nothing there. Anything but
  a dict of those two answers is refused. An answer naming a file convert doesn't write at all
  is refused, naming it.
- **A finished name** is a conflict on `admin/workflows/convert/finished/<name>/`; "overwrite"
  moves that folder whole to admin/removed/; "keep" is refused (give the batch another name).
  `new_table`, which takes no answers, still refuses a finished name as before.
- **check()** reads `admin/workflows/convert/<name>/stopped.json` and names the batch, the
  `project.convert(..., overwrite=OVERWRITE)` call and the `OVERWRITE` again. A convert that
  runs through removes it. `fresh/` is gone from convert, `check()` and compare_batch's finish;
  `FRESH` stays for the Upgrade alone.
- **`overwrite=True`** warns (`refusals.warn_overwrite_true`) and means
  `{"all_files": "overwrite"}`.
- **The notebook.** `workflows.CONVERT` gains `Input("OVERWRITE", {}, ...)` and step 1's call
  passes `overwrite=OVERWRITE`; `convert_the_batch` passes it for `run_workflow`.
- **Tests.** `tests/test_convert_stops_before_it_overwrites.py` (15) holds the Done-when list;
  the tests that read `fresh/` or called `overwrite=True` now answer, and the four 8.11 tests of
  fresh copies are gone.

Choices the ticket didn't spell out, for the user to overrule:

1. A batch's own files in its folder (batch.md, scripts/), still as it last wrote them, are
   archived to admin/removed/ and written again without asking. Without this, a batch that made
   no table (as when a DESCRIBE was refused) stopped on its own batch.md when run again
   (usability run W11's path). Changed by anyone since, they are asked about.
2. A stop leaves one file, `stopped.json`, for `check()`; everything else is put back.
3. "An answer naming a file with no conflict is refused" is read as "a file convert doesn't
   write": an answer for a file that now matches is accepted, so a pasted `OVERWRITE` left in
   the names cell doesn't refuse the next run.

Past the Files list, as the suite needed: `tools/copilot_sources/13_workflows.txt` quotes step
1's new call and names cell (R5 and C1 shortened to stay under 9,000 characters), and the
generated Copilot files, Example projects, pages, README chart and how-to 29 were written again
by their tools. `tests/test_upgrades.py`'s `AWAITING_ITS_STEP` lists the convert notebook and
check_project.ipynb, which ticket 07's step writes and then empties.

For later tickets:

- 06: the how-tos and README still describe `fresh/` and `overwrite=True`
  (`docs/clean-branch-readme.md`, how-to 01 and 28); Copilot file 17 quotes step 1's old call.
- 07: the Upgrade adds `OVERWRITE = {}` and the new step 1 call to each convert notebook, writes
  check_project's text again, archives any `fresh/` (Q23), then empties `AWAITING_ITS_STEP`.
- 03: `tools/copilot_eval_tasks.py` quotes step 1's old call in five tasks.
- Found in passing, not fixed: converting the same scripts twice isn't the same twice.
  `tests/test_batches.py`'s ops_reports batch, run again unchanged, gives
  `fails_per_job_ops_reports` no proposed Key and a scan that stops on "has stored_as= but no
  location=", so a plain re-run now stops on those files too.
