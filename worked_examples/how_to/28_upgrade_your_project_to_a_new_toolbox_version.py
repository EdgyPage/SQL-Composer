"""Upgrade your Project to a new Toolbox version

For: Intermediate

## Goal

Carry your Project's files, its Table references, Building blocks, Table notebooks and the
rest, to a newer Toolbox you copied in, so you never redo by hand what a Project action made
once. A Project is your folder of scripts at work, in the Toolbox's fixed layout; a Project
action is a one-time change to its files, such as starting it or adding a Table reference. An
Upgrade is the Project action that carries the files from one Toolbox version to the next: it
makes each change that needs no judgement itself, and marks each one it leaves for you at its
line.

## When you'd use it

- If you copied in a newer `sqlglot_composer` download, upgrade the Project: after deleting the
  old folder, copying in the new one and restarting the kernel, as the README's Update says.
- If admin/project_version.txt records 8.10 or later, up to the version of the Toolbox
  you installed, you can run `project.upgrade()`.
- An Upgrade never moves, renames or deletes a file under `scheduled_runs/`, so a scheduler
  that finds each Scheduled run by its path keeps working; it may change lines inside them,
  each marked `# UPGRADE <version>:`.
- If you skipped versions, copy in the newest and upgrade once: `project.upgrade()` runs each
  version's step in turn, from the Project's recorded version to the Toolbox's.
- If you have no Project yet, do [Start a Project](#start_a_project) first, and read
  [Keep the Project in order](#keep_the_project_in_order) for `project.check()`.

## Steps

### 1. Start from a Project an older Toolbox wrote

Goal: know which version last wrote your Project. In your own Project, read
admin/project_version.txt, leave it as it is and go straight to step 2.

**Practice copy only.** To practise the Upgrade from 8.12, we start with a copy of the
Intermediate Example project at 8.13 and take out its new Run logs notebook. We save the
8.13 Scheduled run Template in `fresh` for step 5, then add a note to the Template so the
Upgrade will mark it for us to review. Finally we set the copy's version to 8.12.

>>> from pathlib import Path
>>> example_project("intermediate")
>>> Path("admin/run_logs.ipynb").unlink()
>>> template = Path("admin/templates/scheduled_run.py")  # -> Path
>>> fresh = template.read_text(encoding="utf-8")  # -> str
>>> note = "# Check the team calendar before choosing the Run days."  # -> str
>>> _ = template.write_text(fresh + note, encoding="utf-8")
>>> version = Path("admin/project_version.txt")  # -> Path
>>> _ = version.write_text("8.12", encoding="utf-8")

Done when you know the version that last wrote the Project, here 8.12. Then step 2.

### 2. See that it needs an Upgrade

Goal: check whether the Project needs an Upgrade. When you restart the kernel and import
the Toolbox, it warns you if your Project is behind. Your notebooks can still run. Here the
Toolbox was already imported, so read the first lines of `project.check()` for the warning.

If they name the older version and point you to `project.upgrade()`, go to step 3.
You can upgrade even if you see "Open in a Table reference". The choices about each table's
kind and loading its past rows (its Seed) can wait until you put the table into production.

>>> from sqlglot_composer import project
>>> print(project.check())
The Project was last written by Toolbox 8.12, and this Toolbox is 8.13: run step 1's cell of
    admin/workflows/upgrade/upgrade.ipynb, project.upgrade().
Open in a Table reference, which only promote waits on: each table's kind, Rebuilt or
    History, or its Seed, below. Answer each by the table's name in the decisions cell of the
    Workflow you run next on it, or in admin/check_project.ipynb, such as
    project.write_decisions({"mart.x": {"kind": "history"}}).
  references/mart__budget_overruns.py: mart.budget_overruns' seed, nothing proposed
  references/mart__job_day_costs.py: mart.job_day_costs' kind, nothing proposed
  references/mart__job_events_checks.py: mart.job_events_checks' kind, nothing proposed
  references/mart__team_days.py: mart.team_days' kind, nothing proposed
  references/mart__team_failures.py: mart.team_failures' kind, nothing proposed
Done: each convert batch below.
...

Done when `project.check()` names the version that last wrote the Project. Then step 3.

### 3. Upgrade it

Goal: the Project's files carried to this Toolbox. Open admin/workflows/upgrade/upgrade.ipynb
and run its step 1 cell.

>>> print(project.upgrade())
Upgraded the Project from 8.12 to 8.13.
8.13: 1 change for you to make, each marked `# UPGRADE 8.13:`, and listed in
    admin/upgrade_8.13.md.
Read the step's checklist: admin/upgrade_8.13.md.

The step to 8.13 adds admin/run_logs.ipynb and keeps each Scheduled run as it was. It
writes the Scheduled run Template again if you left it as it was. If you changed it, as
we did by adding the note, the Upgrade marks it so you can keep your changes.

Done when the report names your Toolbox's version and its checklist. Then step 4.

### 4. Read each checklist

Goal: know what the Upgrade did and what it left you. Read each checklist in the order the
report names them. Under Done for you, look for the new notebook. Under For you to do,
look for a box for each change left to you. Here is the file the Upgrade marked.

>>> report = Path("admin/upgrade_8.13.md")  # -> Path
>>> checklist = report.read_text(encoding="utf-8")  # -> str
>>> for line in checklist.splitlines():
...     if line.startswith("- added admin/run_logs"):
...         print(line)
...     if line.startswith("- [ ]"):
...         print(line.split(",")[0])
- added admin/run_logs.ipynb
- [ ] admin/templates/scheduled_run.py

Done when you know which files hold a mark. Then step 5.

### 5. Make each change it marked

Goal: make each change, delete its mark and tick its box. Open admin/templates/scheduled_run.py.
If your Template still has the Build and Run cells, replace them and the text above them
with the Days and Loop cells and their text from the 8.13 Template. To get a clean copy,
run `project.start()` in an empty folder. Keep your own edits. The Upgrade keeps the
original file under admin/removed/.

**Practice copy only.** The `fresh` text we saved in step 1 already has the 8.13 Days and
Loop cells. Our only edit was the note. Writing `fresh + note` keeps that edit and leaves
out the Upgrade mark. Then we tick the box in the checklist.

>>> _ = template.write_text(fresh + note, encoding="utf-8")
>>> box = "- [ ] admin/templates/scheduled_run.py"  # -> str
>>> done = checklist.replace(box, "- [x] admin/templates/scheduled_run.py")  # -> str
>>> _ = report.write_text(done, encoding="utf-8")

Done when the file holds your choice and the checklist's box is ticked. Then check it worked,
below.

## Check it worked

`project.check()` says nothing of the version, and lists no `# UPGRADE` mark left:

>>> print(project.check())
Every Table folder, Table reference, Building block and Scheduled run is registered, and each
    one registered is there.
Open in a Table reference, which only promote waits on: each table's kind, Rebuilt or
    History, or its Seed, below. Answer each by the table's name in the decisions cell of the
    Workflow you run next on it, or in admin/check_project.ipynb, such as
    project.write_decisions({"mart.x": {"kind": "history"}}).
  references/mart__budget_overruns.py: mart.budget_overruns' seed, nothing proposed
  references/mart__job_day_costs.py: mart.job_day_costs' kind, nothing proposed
  references/mart__job_events_checks.py: mart.job_events_checks' kind, nothing proposed
  references/mart__team_days.py: mart.team_days' kind, nothing proposed
  references/mart__team_failures.py: mart.team_failures' kind, nothing proposed
Done: each convert batch below.
...

The Upgrade is complete even though the Example project still has the same open Decisions
as in step 2. [Load a History table's past days](#load_a_history_tables_past_days) says
how to answer them before you use `project.promote`.

Run again, the Upgrade does nothing:

>>> print(project.upgrade())
The Project is at 8.13 already, as this Toolbox is: nothing to upgrade.

Before you go on, check that:

- `project.check()` names no Toolbox version and no `# UPGRADE` mark;
- `project.upgrade()` says there is nothing to upgrade;
- each box under For you to do in each admin/upgrade_*.md checklist is ticked.

## Common mistakes

### Pasting the new folder over the old one

Delete the old `sqlglot_composer` folder first, then copy in the new one: a file a newer version
dropped would otherwise be left behind, and the import stops on it, since the folder checks
itself against its version.txt, as the README's Update says.

### Checking the Project's version

- If admin/project_version.txt is missing, blank or holds an invalid version, restore it
  from a backup of the Project. Guessing a version could make the Upgrade skip a step.
- If the recorded version is older than 8.10, first use Toolbox 8.10 to bring the Project to
  8.10.
- If the recorded version is newer than your installed Toolbox, copy in that version of
  the Toolbox or a newer one and restart the kernel before you upgrade.

### Leaving the marks

Each `# UPGRADE` mark is a change only you can make: make it, then delete the mark.
`project.check()` lists every one left.

## Next

- [Keep the Project in order](#keep_the_project_in_order): `project.check()` and the registry.
- [Convert someone else's Hive](#convert_someone_elses_hive): what
  admin/workflows/convert/convert.ipynb is for.
"""
