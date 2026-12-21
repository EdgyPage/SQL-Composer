# Ticket 25 beginner review

Paths start in `sqlglot_composer/`. The three costliest stops came first.

1. **Stuck** — `upgrades.py:249` says “project.check() lists every mark left.” I expected a clean check to mean I’d finished. `project_9.py:376–401` can say “Nothing to do” without checking Scheduled runs for `# UPGRADE` marks. I couldn’t trust the last step.
2. **Stuck** — `upgrade_runs.py:18–19` says “You can replace the Build and Run cells together with the loop”. `upgrades.py:247–248` says “Make the change, delete the mark, and tick its box”. I couldn’t tell if I could keep both cells and tick the box. Looking up Scheduled run in `CONTEXT.md:84–91` also raised whether I needed a Days cell.
3. **Stuck** — `upgrade_runs.py:130` says “Update any other calls to use the Project in 9.” I expected a replacement for the refused import. I couldn’t tell how to create that Project in the old notebook before retrying.

Other stops

- **A reread** — `running.py:1112–1115` says “while the Upgrade recorded Lineage” and “use a Run value.” I looked up both terms in `CONTEXT.md:595–601,257–264`. I understood why the warehouse was blocked, but couldn’t tell how wrapping my lookup would keep it from running during the Upgrade.
- **A reread** — `project.py:3782–3783` says “restore its version file from a backup.” I expected the path. Both the Toolbox and the Project have version files.
- **A reread** — `upgrade_runs.py:52` says “Use the Database and table name in its Table reference.” I looked up Table reference in `CONTEXT.md:300–303` and still needed to locate the file.
- **A moment** — `project_9.py:108–110` says “the version you copied in.” I checked `CONTEXT.md:184–189` to establish which folder gets copied.
- **A moment** — `scheduled_runs.py:650` says “names each SELECT by the function that gave it.” I had expected the table name as my results dictionary key.
