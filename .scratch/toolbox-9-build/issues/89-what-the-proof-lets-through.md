# What the Upgrade's proof lets through, and what its words get wrong

Type: task
Status: open
Blocked by: 84, 85, 86, 87
Size: L

## Question

From the review of tickets 72 to 88 (2026-12-25): four reviewers, then one who tried to refute
what they found and ran it. All twelve findings stood; these seven are of the Upgrade.

## Settled

By the coordinator, 2026-12-25.

- In this order: a changed row nothing names comes first, the words last.
- The proof builds its old side from what 8.x ran, never from text the Upgrade has edited: that
  is the root of the first.
- A tidy Project, and each Project the tests hold, still upgrades with no new line, box or stop.

### 1. upgrade_tables.py:731

**The fault.** A trial cell above # logic that defines a name of Python's own is copied into the
table's file, and the proof can't see it, since its old side is built from the text the Upgrade
already edited. Run beside 8.10's own code (c40a01e6): a cell with `def sorted(days)`, newest
first, moved write() from dt >= '2026-09-20' to dt >= '2026-09-21', and the checklist says "2
tables give the same Hive". `min = 5`, read only by totals(), upgrades with the same line, and
totals() then stops with TypeError. `max = 10`, read as the logic is imported, stops the Upgrade
with a TypeError at a line that is right. 8.10 ran the logic cell alone, so each of these was
Python's own.

**The fix.** In _needed_helpers, leave the names in dir(builtins) out of `needed`, both at the
start and for what a chosen helper reads. In _given_in_8, run the # logic cell's text as 8.x's
project.load ran it, not notebook_logic's text with helpers added, and take `reads` from that
text. A function that works only with a helper from another cell then has an old NameError,
which lines_not_compared already words. Tests: the three cases give 8.10's Hive, and a wrong
helper copied in on purpose stops the Upgrade.

*Where:* sqlglot_composer/upgrade_tables.py:731 (_needed_helpers);
sqlglot_composer/upgrade_proof.py:314 (_given_in_8, _logic_or_nothing)

### 2. upgrade_tables.py:1144

**The fault.** A name of the user's that 9's star import gives too, such as their own
days_between, is lost when either star is reached through another file. I ran three Scheduled
runs: `from helper import *` beside the run, above the Toolbox's star; `from
building_blocks.dates import days_between`, then `from building_blocks.common import *`, where
common.py star-imports the Toolbox; and the same with a setup file beside the run. Each read the
user's function in 8.10 and reads the Toolbox's after the Upgrade, with no line added and no
box. No proof covers runs. In a table the same shape is stopped by the proof, but its step, to
look in the two old files for a name given twice, finds nothing there.

**The fix.** In star_imports_over_yours, treat a star import of any Project file that itself
star-imports the Toolbox, directly or through another, as the Toolbox's star, so the user's
import is added again under it. For a Scheduled run, look for a module in the run's own folder
first, then in the root, both for the names a star gives and for that check. Where the code
reads one of NAMES_ADDED, a Toolbox star reaches it, and nothing read gives that name, give a
box naming the star import above that couldn't be read: 8.x's star never gave the name. Tables
and Building blocks go through the same function, so the table case then upgrades by itself and
the refusal's words can stay. Tests: the three runs, and the table.

*Where:* sqlglot_composer/upgrade_tables.py:1144 (star_imports_over_yours), used by
upgrade_runs.py:245 and upgrade_tables.py:1187; the refusal at
sqlglot_composer/upgrade_proof.py:588

### 3. upgrade_driver.py:315

**The fault.** The proof is off for every table that reads one whose logic asks the warehouse as
it is imported, though the reader's own old files built with the warehouse closed. I ran it with
no fault put in. mart.job_day has NEWEST = latest_partition(..., query) at its top.
mart.team_day reads only its Table reference, and gets its own days_between through a common
block. The Upgrade finished, said mart.team_day "wasn't checked ... It may well work", and its
write() went from dt IN ('2026-09-20') to dt IN ('2026-09-20', '2026-09-21'). With NEWEST taken
out of mart.job_day, the same Project is stopped with exactly that difference.

**The fix.** In given_after, where the new file stops only because another table's file asks the
closed warehouse, and the table's old files gave its Hive, build it once more. This time each
table whose own logic asks the warehouse as it is imported stands in as its columns-only text:
table_text(reference, "", ...), which upgrades.py:1654 already writes for a table whose logic
never worked. Compare as for any other table. If that build stops too, because the reader needs
a function of the other table's logic, keep today's line and add that its old files built
without the warehouse, so its Hive is to be read once. Test: the Project above stops, and the
same one without the block says the table gives the same Hive.

*Where:* sqlglot_composer/upgrade_driver.py:315 (_line_of_a_stop);
sqlglot_composer/upgrade_proof.py:478 (is_the_upgrades)

### 4. upgrade_proof.py:465

**The fault.** Two ways a changed value passes the proof as "the same Hive". First, a value that
had a text and now has none counts as no change. A library's star gives DAYS = ['2026-09-24'],
the reference has DAYS = pd.Index(['2026-01-01']), and totals() went from dt IN ('2026-09-24')
to '2026-01-01' with nothing said; with a plain list in the reference the Upgrade stops. Second,
the reference's own value is overwritten by the logic's before it is compared. With LEAST = 1 in
the reference, LEAST += 6 in the logic, and a Scheduled run's file importing LEAST from the
reference, the run read 1 in 8.10 and reads 7 now. Both are rare, but they are what the names
are compared for.

**The fix.** In what_changed, count text to None, and None to text, as a change, saying "is now
a value the Upgrade can't compare" for the side with none. Leave names with no text on both
sides unlisted, as every imported module is one. In _given_in_8, keep a reference's own value
beside the logic's where the two differ. Report it as a change where another file, a Scheduled
run's too, imports that name from the reference, with the step to rename it in the logic. A
table that reads the name is already caught by its own values. Tests: both cases stop the
Upgrade, and the frozen Example projects still upgrade as they do now.

*Where:* sqlglot_composer/upgrade_proof.py:465 (what_changed) and :323 (_given_in_8)

### 5. upgrade_tables.py:319

**The fault.** Following the printed step loses another table's logic. I made mart.2024_fails,
read by mart.team_day, got the refusal, did exactly what it says (the new name in its reference
and notebook, both files and the folder renamed), and ran the Upgrade again. It finished.
mart.team_day's file held its columns alone, with a box saying its logic "didn't work in 8.x
either", which is untrue. mart.t_2024_fails got WRITTEN_BY_RUNS = False, as admin/registry.csv
still had the old name. So neither table is written by a run any more. The source-table step
above it (_not_for_python) does name its readers' imports.

**The fix.** End the step with: "Write the new name in each file named above that reads it too,
in its import, as in `from references.mart__t_2024_fails import t_2024_fails`, and in
project.load(\"...\"), and in admin/registry.csv". Test by doing the step as printed on such a
Project, then upgrading: both tables keep their write(), with the Hive they gave but for the new
name, and neither file ends in WRITTEN_BY_RUNS = False.

*Where:* sqlglot_composer/upgrade_tables.py:319 (saved_table_not_for_python)

### 6. upgrade_tables.py:935, :1196, :1755 and :1985

**The fault.** What the Upgrade says of a table's code names no file the user can open. I got
"project.upgrade() cannot update mart.team_day. Line 19 makes days_between": line 19 of the
merged text, where the logic cell has it nearer its top. The Database refusal ("Line N uses the
Database ...") counts lines the same way. The loop refusal shows `tables.mart.team_day imports
references.mart imports ...`, modules that are gone once the files are put back, and its fix is
"Check the named file and its imports". A refusal for one file, unlike one for several, never
says the Project is as it was. The mark at :1985 says "Give this function conn as an argument"
on write() itself, which the Toolbox calls with none.

**The fix.** Where upgrades.py calls table_text, catch a CannotCarry whose file is the table's
name and give it the table's two files, its Table reference and its notebook's # logic cell. In
the messages of table_text, quote the line's code in place of its number. In stop_of_a_loop,
name the old files and make its step the move it already describes, not "Check the named file
and its imports". In refuse_to_carry's single case, add "The Project is as it was before this
call." Change the mark to: "In this function, write `from warehouse import query` and call
query(...) in place of conn. Don't add an argument to create(), write() or preview(): the
Toolbox calls them with none."

*Where:* sqlglot_composer/upgrade_tables.py:935, :1196, :1755 and :1985; the call at
sqlglot_composer/upgrades.py:1654; refuse_to_carry at upgrade_tables.py:162

### 7. CHANGES.md:16, :29 and :40

**The fault.** The three pages send a hurried user back to work too early. CHANGES.md and how-to
28 say to pause the scheduler "until project.upgrade() has run". But a run's boxes may say a
line stops the run until it is mended, a .hql path has moved, and the scheduler's computer needs
the commit; how-to 28 itself says at its end to run each run by hand first. The README's five
Update steps never mention the scheduler, and step 5 is "Done when project.check() lists no
UPGRADE mark left", though a Scheduled run gets a box and never a mark. CHANGES.md:29 names
upgrade_9.0.md alone, where from 8.10 the Upgrade wrote four checklists. CHANGES.md:40 and
how-to 28 say the checklist's line holds the code that writes the rows again, but convert prints
it.

**The fix.** Words only. In CHANGES.md and how-to 28's step 2: "If a scheduler runs your
Scheduled runs or a table's .hql, pause it before you delete the old folder. Start it again only
when each box is ticked, each run has run once by hand, and the upgraded Project is committed."
In the README, put the pause in step 1 and end step 5 with "Done when every box in each
checklist is ticked and project.check() lists no UPGRADE mark. Then run each Scheduled run once
by hand, commit, and start the scheduler again." CHANGES.md:29: "Read each checklist it names,
oldest first; from 8.10 there are four, the last admin/upgrade_9.0.md." CHANGES.md:40 and how-to
28: "Once convert has made the table again, it prints the code that writes its rows again. Run
that in admin/workbench.ipynb." Write docs/main/how_to.html again by its tool.

*Where:* CHANGES.md:16, :29 and :40; docs/clean-branch-readme.md:1067 (Update);
worked_examples/how_to/28_upgrade_your_project_to_a_new_toolbox_version.py:43 and :117

## Done when

- Each fault has a test that failed first, on a small Project in 8.10's layout.
- A fault put into the merge on purpose, of each kind above, stops the Upgrade.
- Each step a refusal prints has a test that does it as printed, then upgrades.
- CHANGES.md, the README template and how-to 28 say when to pause the scheduler and when to
  start it again, in the same words.

## Files

- `sqlglot_composer/upgrade_proof.py`, `upgrade_tables.py`, `upgrade_driver.py`, `upgrade_runs.py`, `upgrades.py`
- `CHANGES.md`, `docs/clean-branch-readme.md`, `worked_examples/how_to/28_upgrade_your_project_to_a_new_toolbox_version.py`

## Comments
