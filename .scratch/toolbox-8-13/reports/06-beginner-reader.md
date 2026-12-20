Beginner reader report: toolbox-8-13 ticket 06 (the 8.13 Upgrade step and the raise), worktree <user folder>/Code and Repos/SQL-Composer/.claude/worktrees/t813-06-raise, diff against d776a7dd.

What I read: the new public docstring `upgrades.to_8_13` and the user-facing strings it writes (the mark on a changed Template, the mark for overwrite=True, the checklist line for admin/scheduled_runs.ipynb). I also read the docs the raise regenerated (docs/main/how_to.html, docs/main/examples.html, the Copilot headers), the 8.13 parts of CHANGES.md and docs/clean-branch-readme.md, and the Worked example the raise matters most to: how-to 28, worked_examples/how_to/28_upgrade_your_project_to_a_new_toolbox_version.py, both as source and as the generated page shows it. The Copilot files changed only their version number, which cost no stop. I edited no files.

## Stops

1. **docs/main/how_to.html around line 20396 (how-to 28, steps 1 to 5); its source is worked_examples/how_to/28_upgrade_your_project_to_a_new_toolbox_version.py:50**
   - Quoted: `>>> _ = version.write_text(version.read_text(encoding="utf-8").replace("8.12", "7.2", 1),`
   - What I expected: step 1 makes a Project that looks like 7.2 made it, step 2 shows `project.check()` saying it is behind, step 3 upgrades it, step 4 reads admin/upgrade_8.0.md and step 5 fills in admin/databases.py.
   - What the regenerated page shows instead:
     - The Example project now says 8.13, so `.replace("8.12", ...)` changes nothing, and the "It writes admin/project_version.txt too" note is gone.
     - Step 2's `project.check()` prints "Every Table folder ... is registered", with no version line.
     - Step 3's `project.upgrade()` prints "The Project is at 8.13 already, as this Toolbox is: nothing to upgrade."
     - Step 4 stops with "FileNotFoundError: ... 'admin\\upgrade_8.0.md'" and then "NameError: name 'checklist' is not defined".
     - Step 5 stops with "FileNotFoundError: ... 'admin\\databases.py'" and three NameErrors.
   - The ticket says "how-to 28 and the README upgrade to 8.13", but the source of how-to 28 was not changed. The page was regenerated from the old source, so main would ship a how-to that fails from step 2 on.
   - How long: stuck. I could not follow the how-to at all.

2. **worked_examples/how_to/28_upgrade_your_project_to_a_new_toolbox_version.py:129, 134 and 112-127 (how_to.html:20417-20418)**
   - Quoted: `Done when it prints "Upgraded the Project from 7.2 to 8.12.". Then step 4.` and `It ran the step from each version to the next, here thirteen`
   - Even if line 50 is fixed, the expected printout at lines 92-110 ends at 8.12, "thirteen" should become fourteen, and the paragraph on what each step did stops at 8.12's step. Nothing says what 8.13's step did here (it adds run_logs.ipynb, writes the Template again and marks overwrite=True). On the page, "Done when it prints ... 8.12" sits right under a printout that says "nothing to upgrade".
   - How long: a reread.

3. **sqlglot_composer/__init__.py:22-25, shown in docs/main/examples.html:1465-1468**
   - Quoted: `>>> TOOLBOX_VERSION` / `'8.12'` / `'sqlglot Composer 8.12, ...'`
   - The gallery's heading now reads "sqlglot Composer 8.13: Example gallery", but its TOOLBOX_VERSION entry shows '8.12'. I stopped to work out which one is my version.
   - The 8.12 raise (7907a760) changed this docstring, and this raise did not. It looks like a doctest that will fail too.
   - How long: a reread.

4. **sqlglot_composer/project.py:3618-3638, the `project.upgrade` docstring, shown in docs/main/examples.html:5652-5672**
   - Quoted: `Upgraded the Project from 7.1 to 8.12.` ... `8.12: nothing to change by hand. admin/upgrade_8.12.md lists what it did.`
   - On an 8.13 page I expected the list to end with an 8.13 line and admin/upgrade_8.13.md. The test was changed to expect an 8.12 line and then an 8.13 line (said[14] and said[15]), but the docstring a user reads was not.
   - How long: a reread.

5. **CHANGES.md:17-22**
   - Quoted: `**What the Upgrade does, from 8.12**, with nothing for you to change by hand: ... A convert notebook still passing `overwrite=True` is marked with the `OVERWRITE` line to use in its place.`
   - "Nothing for you to change by hand" and "is marked" contradict each other: a mark is a change left for me. The step can also mark a scheduled_run Template I changed (`upgrade.mark(relative, 1, mark)`), which neither CHANGES.md nor the README mentions.
   - I also had to work out that the step marks any .py file or notebook code cell outside scheduled_runs/, not only "a convert notebook", as CHANGES.md:21 and docs/clean-branch-readme.md:2170 both say.
   - How long: a reread.

6. **sqlglot_composer/upgrades.py:3081-3084, TEMPLATE_MARK_8_13, the `# UPGRADE 8.13:` mark on a Template I changed**
   - Quoted: `"8.13's Scheduled runs loop over their Run days: copy its Days and Loop cells, in place of the Build and Run cells, and the text above them, from this Template as project.start() writes it in an empty folder's admin/templates/"`
   - I could not tell what "its" refers to, or where I am meant to get the new Template. As I read it, I have to run `project.start()` in some other, empty folder and copy cells out of the admin/templates/scheduled_run.py it writes there.
   - "Cells" in a .py Template also made me stop. The step does not keep the new Template anywhere in my Project, for example beside the old one, so this is the only way to get it.
   - How long: stuck for a while.

7. **sqlglot_composer/upgrades.py:3094, the to_8_13 docstring**
   - Quoted: `the Scheduled run Template is written again where it is as 8.12 wrote it, and marked where you changed it`
   - I first read "where it is" as a place in the folder. Only after reading `_write_templates_again` did I see it means "if it is still exactly as 8.12 wrote it". "Where it is still as 8.12 wrote it" would avoid this.
   - How long: a reread.

8. **sqlglot_composer/upgrades.py:3092-3093 (to_8_13 docstring): looked up in CONTEXT.md**
   - Quoted: `a Scheduled run loops over its Run days, keeping a Run log`
   - I had to look up "Run day" and "Run log" in CONTEXT.md (lines 94-107) to tell a Run day from a Seed's day and the Run log from the Admin log. CONTEXT.md defines them clearly.
   - How long: a moment.

9. **sqlglot_composer/upgrades.py:3086-3089, OVERWRITE_TRUE_8_13, the mark placed above `OVERWRITE = True`**
   - Quoted: `"8.13 refuses overwrite=True: write OVERWRITE = {"all_files": "overwrite"} in its place, or overwrite={...} in a call"`
   - The mark sits above the line `OVERWRITE = True`, but it talks about lowercase `overwrite=True`. I had to check that the two mean the same thing, because the notebook hands OVERWRITE to `overwrite=`.
   - The docstring says "Each line of yours giving overwrite=True ... is marked", but `_mark_overwrite_true` skips scheduled_runs/, so such a line in a Scheduled run is left unmarked and is refused when it runs. The docstring does not mention this exception.
   - How long: a moment.

10. **sqlglot_composer/upgrades.py:3106-3108, the checklist line for admin/scheduled_runs.ipynb**
    - Quoted: `"it names a run's project.build_run(...) call in place of its Build cell"`
    - The checklist will read "wrote the text of admin/scheduled_runs.ipynb again: it names a run's project.build_run(...) call in place of its Build cell". As a user whose runs still have Build cells, which this step deliberately keeps, I first read it as "your Build cell was replaced". It means the notebook's text now talks about the build_run call rather than the Build cell.
    - How long: a moment.

11. **sqlglot_composer/upgrades.py:3097-3098, the to_8_13 docstring's voice**
    - Quoted: `the user's scheduler runs them as they are`
    - The rest of the docstring speaks to me ("unless you made one", "Each line of yours"), so "the user's scheduler" made me pause on who is meant.
    - How long: a moment.

## The three costliest stops, most costly first

1. **Stop 1:** how-to 28 (worked_examples/how_to/28_upgrade_your_project_to_a_new_toolbox_version.py:50 and the regenerated docs/main/how_to.html around 20396). `.replace("8.12", "7.2", 1)` no longer matches, so the generated page shows no version warning, "nothing to upgrade", a FileNotFoundError and NameErrors from step 2 on. Its expected outputs (lines 67, 92-110, 129, 134, 203) and the paragraph on what each step did still stop at 8.12. This is stuck, and main would ship it.
2. **Stop 6:** the mark on a changed scheduled_run Template (upgrades.py:3081-3084). It tells me to copy cells from a Template that exists only if I run `project.start()` in another, empty folder, and "its" has no clear subject.
3. **Stops 3 and 4 together:** the public docstrings the raise left at 8.12. They are `TOOLBOX_VERSION`/`VERSION` in sqlglot_composer/__init__.py:23-25 and the `project.upgrade` printout in sqlglot_composer/project.py:3618-3638, which the "8.13" gallery (docs/main/examples.html:1465 and 5652) shows as '8.12' and as an upgrade that ends at 8.12. A close fourth is stop 5: CHANGES.md:17 says "nothing for you to change by hand" while the step leaves marks.
