"""Upgrade your Project to a new Toolbox version

For: Intermediate

## Goal

Carry your Project's files to a newer Toolbox you copied in, so you never redo by hand what a
Project action made once. A Project is your folder at work, in the Toolbox's fixed layout. An
Upgrade changes its files from one Toolbox version's layout to the next: it makes each change
that needs no judgement itself, marks each one it leaves for you at its line, and keeps each
file it changed as it was in admin/removed/. It takes a Project from 8.10 or later to 9 in one
call, your tables' logic unchanged.

## When you'd use it

- If you copied in a newer `sqlglot_composer` download, upgrade the Project, as the steps below
  do.
- If admin/project_version.txt records 8.10 or later, `project.upgrade()` takes it to the
  version you installed. If it records an older one, use Toolbox 8.10 to bring the Project to
  8.10 first.
- If you skipped versions, copy in the newest and upgrade once: `project.upgrade()` runs each
  version's step in turn.
- If a scheduler runs your Scheduled runs, upgrade as any other: an Upgrade never moves, renames
  or deletes a file under `scheduled_runs/`, and each runs as it is. A run that imports a table
  now runs the top of that table's file, and of each table it reads, so it needs the libraries,
  settings and rights those lines use.
- If a scheduler runs a table's `.hql` by its path, change the path there after step 4: 9 keeps
  each beside its table's file, and one box of the checklist lists every old path with its new
  one. If it finds them by a pattern, such as `tables/*/*.hql`, keep each
  `<table>.original.hql` out of it: that one is someone else's script, and running it writes
  their table.
- If a scheduler runs a Table notebook by its path, it finds nothing there after step 4, as 9
  has none. One box of the checklist lists each that has a cell of yours that sends or saves
  something, with what to run in its place.
- If PyTables is installed, as with Anaconda, make two changes. First, in each Scheduled run,
  put the Project first on the path with sys.path.insert(0, ...), as the Template does, and not
  last. Second, save and read any `.h5` file in a script that doesn't have the Project on its
  path: a run that does so itself gets a box. The Project's folder now takes the module name
  tables, which is PyTables' own too, and pandas keeps an `.h5` file through PyTables.
- If your own code finds your tables by their old folders, by a pattern such as
  `tables/mart_dev__*` or a listing of `tables/`, it would find none in 9, and write nothing.
  After step 4 such code gets one box a file, with the line that names each table in 9.
- If you have no Project yet, do [Start a Project](#start_a_project) instead.

## Steps

### 1. Save your Project as it is

Goal: a way back. Commit the Project, or copy its folder somewhere else. The Upgrade keeps what
it changes in admin/removed/, and puts everything back if it fails, but a copy of your own is
yours to trust.

Done when the Project is committed or copied. Then step 2.

### 2. Copy in the new Toolbox

Goal: the new Toolbox in place of the old.

- If a scheduler runs your Scheduled runs or a table's `.hql`, pause it before you delete the
  old folder. Start it again only when each box is ticked, each run has run once by hand, and
  the upgraded Project is committed. A run fails without the folder, and a box can name a line
  that stops one. With the new folder and no Upgrade yet, each call of `project` in a run stops
  and names `project.upgrade()`, as it would find no table there. Only `project.check()` goes
  on.
- In the Project's folder, delete the old `sqlglot_composer` folder, copy the new one in, whole,
  and restart the kernel of each open notebook.

Done when sqlglot_composer/version.txt holds the new version. Then step 3.

### 3. See that it needs an Upgrade

Goal: the version the Project is at, and the one you installed. In a new notebook in the
Project's folder, open the Project and check it. Work in your own Project, at its top. This page
works in a copy of the Intermediate Example project, which the download's Example projects page
shows file by file: `example_project("intermediate")` makes that copy in the folder the page
runs in. It is a line of this page alone, not a Toolbox name, as `conn` is this page's
connection: in your own Project leave it out.

>>> example_project("intermediate")
>>> from pathlib import Path
>>> from sqlglot_composer import Project
>>> project = Project(".")

In a Project an older Toolbox wrote, `project.check()` starts with the version that wrote it,
and names the call that upgrades it, `project.upgrade()`. This page's Project is at its
Toolbox's version already, so it says nothing of one:

>>> project.check()
Nothing to do: 16 tables checked.

Done when you know whether yours needs an Upgrade. Then step 4.

### 4. Upgrade it

Goal: the Project's files in the new layout. It sends nothing to the warehouse:

>>> project.upgrade()
The Project is at 9.0 already, as this Toolbox is: nothing to upgrade.

This page's Project was made with 9.0, so there is nothing to do. If yours was last written
by 8.13, say, it prints `Upgraded the Project from 8.13 to 9.0.` instead, then what it left to
you, and the checklist it wrote, admin/upgrade_9.0.md. From an older version it may name more
than one checklist.

The Upgrade to 9 builds each table's Hive twice, from its old files and from its new one. If a
line differs, it stops, names the table and shows the line, so no table starts to write other
rows without a word. If it couldn't compare one, as when its write asks the warehouse for a day,
it says which, in a box of the checklist: read that table's Hive once.

It stops only for a file that a table or a Scheduled run needs and that it can't carry, such as
one that reads raw.global, a table whose name Python can't import. It names every such file at
once, each with what to do. Any other file it can't read, such as an old copy or a Template
nobody filled in, stops nothing: the file is left as it was and gets a box in the checklist. A
table it can't carry whose create() and write() never worked goes to admin/removed/, with a box
that says how to have it in 9.

If a step fails, it puts the Project's files back as they were, and says why. If the kernel dies
partway, run it again: it puts them back, then upgrades.

Done when it names your Toolbox's version. Then step 5.

### 5. Read each checklist

Goal: know what it did, and what it left to you. Read each file it names, oldest version first,
such as admin/upgrade_8.12.md, then admin/upgrade_9.0.md. **Done for you** lists each file it
wrote, moved or archived. **For you to do** has a box for each change only you can make, at a
line marked `# UPGRADE <version>:`. Make the change, delete the mark, and tick the box.
`project.check()` names each mark left. A line of a Scheduled run gets a box and no mark, as the
Upgrade changes only imports in those files. So does a file nothing uses: its box says why it
was left, and where it is. Delete the file if you don't need it, or do what the box says.

A box can also name a table you converted with an older Toolbox. Some scripts came out wrong:
the table adds rows where its script replaces them, say, so each run doubles them, or a CAST to
VARCHAR(10) became a CAST to STRING, which cuts nothing. The Upgrade to 9 reads each script
again, beside the table's file, and says what goes wrong:

- If the table is wrong, run the call to convert that the line gives, in the Convert Hive cell
  of admin/onboarding.ipynb. It stops before it writes over a file, and shows the answers to
  run it with. It carries over your `key=`, your Decisions and the table's other settings
  where they still apply, and prints what it couldn't and where the old file is. It never
  carries over a change you made to the logic: copy that yourself.
- Then write the table again. Making it again mends its code alone: the rows it saved stay as
  they are until they are written again. Once convert has made the table again, it prints the
  code that writes its rows again. Run that in admin/workbench.ipynb. Fill in its connection
  first:
  - If it is a Rebuilt table, one write makes it right, and any extra rows go with it.
  - If it is a History table, the code starts it afresh from the original's rows.
    [Load a table's past days](#load_a_history_tables_past_days) shows how to write the days
    since the original was last filled.
- If convert stops at the script, copy the script to admin/, change the copy as the line says,
  then run the line's call, which names the copy.
- If the table is right as it is, add the line `RIGHT_AS_IT_IS = True` to its file.
- If one line names several tables, as nothing says the order of their columns, run
  `project.check(query)` in admin/workbench.ipynb, once its connection is filled in. It
  asks your warehouse for that order and checks them for you: a table that is right is named
  no more, and one that is wrong gets a line of its own.
- If the line says the script isn't where it was, put the script back there, or a copy of it in
  the scripts/ folder the line names, and run `project.check()` again. It then checks the table.
  `RIGHT_AS_IT_IS = True` would end the line too, but for a wrong table as for a right one.
- If the line says the table wasn't checked for another reason, compare it with its script
  yourself, then do one of the first two.

`project.check()` names each of these tables until its file is mended and the Project's log
holds what puts its rows right: any write of a Rebuilt table, but for a History table the copy
of the original the line gives or, with no original, the emptying the line gives and then a
write. A daily write alone doesn't end its line, as the past days stay as they were.
`RIGHT_AS_IT_IS = True` in the file ends either.

Done when no box is left to tick. Then step 6.

### 6. Find your files in 9's layout

Goal: know where each thing of 8.x went. In 9 each table is one Python file, and there are no
notebooks to fill in for each job:

- A Table reference, references/ops__jobs.py, is now the table's file, tables/ops/jobs.py, and
  is imported as `from tables.ops.jobs import jobs`. A Database's folder is in small letters,
  whatever its Table reference had: references/OPS__jobs.py is tables/ops/jobs.py too. The name
  in Table("OPS.jobs", ...), which your Hive holds, stays as you wrote it.
- A Table notebook's logic cell, in `tables/mart__team_days/`, joined its Table reference in
  tables/mart/team_days.py: the SavedTable(...), its Decision lines, then your functions, as you
  wrote them. Its `.hql` is beside it.
- The Table notebooks' other cells are admin/workbench.ipynb's: name any table there, and see
  its Hive, its rows and its lineage.
- The Workflow notebooks, in `admin/workflows/`, are one call each. The ones that bring a table
  in are in admin/onboarding.ipynb: add a table, convert Hive, convert a workbook, compare. The
  others are calls on a table or the Project, such as team_days.promote() and
  team_days.change(...): [Follow a Workflow](#follow_a_workflow) lists them.
- admin/sent.csv and admin/admin_log.md are one log, admin/log.csv.
- What 9 has no use for, the Table notebooks, the Workflow notebooks, admin/registry.csv and the
  `references/` folder, is in `admin/removed/`, in a folder named for the time and the Upgrade.
- Each Scheduled run is where it was, and runs as it is: `project.load(...)` and
  `project.build_run(...)` still work there. Only its imports from `references/` changed, to
  imports from `tables/`. If it imports a function of yours whose name 9's star import gives
  too, it has one line more, which imports yours again below the star. A new run imports each
  table from its file instead. [Schedule a run](#schedule_a_run) shows how to add the loop to a
  run made before 8.13.
- Each run adds a line to admin/log.csv for each Statement it sends. Without the log it still
  sends, and warns once.

Done when you have found one of your own tables' files. Then step 7.

### 7. Check that each table says what it said

Goal: proof that your logic came through. Open admin/workbench.ipynb, fill in its connect(...),
name a table and run its cells: its Hive is the Hive its 8.x notebook gave. The first export
after an Upgrade from 8.x rewrites the comment at the top of the `.hql`, which named the old
notebook, so yours prints False. This page's Project was made with 9.0, so its check prints
True:

>>> text = Path("tables/mart_dev/team_days.hql").read_text(encoding="utf-8")
>>> project.table("mart_dev.team_days").export()
Wrote team_days.hql beside team_days.py, the Hive of 2 steps, in the order they are sent:
    create() and write().
Lineage state: no change since the last recording.
>>> Path("tables/mart_dev/team_days.hql").read_text(encoding="utf-8") == text
True

Done when nothing below that comment changed. Then step 8.

### 8. Commit it

Goal: the upgraded Project in Git, whole, so that a colleague, or the computer your scheduler
runs on, gets all of it.

- Commit every file the Upgrade wrote, moved or took out, in `tables/`, `building_blocks/`,
  `scheduled_runs/`, `sqlglot_composer/` and `admin/`. That includes admin/log.csv,
  admin/project_version.txt and `admin/removed/`, which `project.check()` reads to name each
  table an older convert got wrong.
- If your own `.gitignore` has a line such as `*.xlsx` or `lineage/`, check that
  sqlglot_composer/.gitignore is there and commit it too: it keeps such a line from leaving a
  file of the Toolbox out, which would stop every run in the clone at its first import.
- If such a line leaves `tables/` out, run `git add -f tables` too. In a clone without them,
  a run that writes every table stops where it finds no table to write.
- If Git on Windows says `Filename too long`, run `git config core.longpaths true` in the
  Project's folder, then add the files again: the paths in admin/removed/ are longer than the
  old ones.

Done when `git status` lists nothing. Then check it worked, below. If something you need
doesn't work in 9, go back, as the next part says.

### To go back, only if you need to

Goal: the Project as it was, on the Toolbox it had. Copy anything you wrote since the Upgrade to
another folder first, admin/log.csv too if you want its new lines: going back takes them out.

Put your files back in the one way that fits what you did in step 1 and since:

- If you committed the Project in step 1 and nothing since, run `git restore .` in its folder.
  That alone leaves 9's new files, which stop 8.x and your next Upgrade. Run `git clean -nd` to
  list them, read the list, then run `git clean -fd` to delete them.
- If you committed the Project in step 1, and the Upgrade too, make the files what they were
  before the Upgrade's commit. This works whatever you ran, committed or merged since. Run
  these in the Project's folder, with the commit's letters and digits, which `git log --oneline`
  lists, in place of `<commit>`:
  `git restore --source=<commit>~1 --staged --worktree .` puts back every file Git had then.
  `git clean -nd` lists what Git has no copy of. Read the list, then run `git clean -fd` to
  delete it. `git commit -m "Go back to the Toolbox from before the Upgrade"` saves it all as a
  new commit.
- If you copied the folder in step 1, put the copy in the Project's place.

Then, whichever you did, delete the `sqlglot_composer` folder, copy in the older download's,
whole, and restart the kernel of each open notebook.

Done when sqlglot_composer/version.txt and admin/project_version.txt hold the same older
version.

## Check it worked

Run again, the Upgrade does nothing, as step 4's line on this page says.

Before you go on, check that:

- `project.check()` names no Toolbox version and no `# UPGRADE` mark;
- each box under For you to do in each admin/upgrade_*.md is ticked;
- `project.tables` lists each of your tables;
- each Scheduled run runs once, by hand, before your scheduler runs it.

## Common mistakes

### Pasting the new folder over the old one

Delete the old `sqlglot_composer` folder first, then copy in the new one: a file a newer version
dropped would otherwise be left behind. The import checks the folder against its version.txt. If
a file is missing or left over, it stops and names it. If a file differs from the download's, it
warns, naming it, and goes on.

### Importing from references

`from references import ops` stops in 9, in a notebook of your own the Upgrade doesn't know.
Import each table from its file: `from tables.ops.jobs import jobs`.

### Deleting admin/removed/ too soon

It holds your 8.x files as they were, and the scripts your tables were converted from, which
`project.check()` reads to name each table that came out wrong. Keep it until every table and
Scheduled run has run on 9, and `project.check()` names no converted table.

### A version the Upgrade can't read

If admin/project_version.txt is missing, blank or mistyped, `project.check()` says that it gives
no Toolbox version. Restore the file from your copy of the Project, or write the version on its
first line: the last `project.upgrade()` entry in admin/admin_log.md names it, or, where there
is none, it is the version you started the Project with. Don't guess: a guessed version could
make the Upgrade skip a step. If the file names a newer version than your Toolbox, copy in that
Toolbox instead.

### Opening the Project from another folder

If `project.upgrade()` says that a folder isn't a Project's, the notebook runs in a folder
inside the Project. From one in admin/, open the Project with `Project("..")` in place of
`Project(".")`.

## Next

- [Follow a Workflow](#follow_a_workflow): each job, and the call that does it in 9.
- [Keep the Project in order](#keep_the_project_in_order): what `project.check()` names.
- [Save a table](#save_a_table): a Saved table's file, line by line.
"""
