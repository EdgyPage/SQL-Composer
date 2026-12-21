# Ticket 23 beginner reading

1. **Stuck.** `docs/main/examples.html:5650–5652` — `Path("admin/run_logs.ipynb").unlink()` and `_ = version.write_text("8.12", encoding="utf-8")`. I expected instructions I could follow in my Project. The gallery omits `sqlglot_composer/project.py:3672` — “Only in this example, stand in for a Project that 8.12 left.” I could delete a notebook and overwrite the real version.

2. **Reread.** `docs/clean-branch-readme.md:2067–2068` — “If an older version last wrote the Project, first use Toolbox 8.10”. I had already deleted the old Toolbox and copied in the newest. I had to work out that “older” means before 8.10 and that I might need to swap downloads twice.

3. **A moment.** `sqlglot_composer/project.py:3746` — “First bring an older Project to 8.10 with Toolbox 8.10.” For a malformed version, I expected to restore the file. I found that option in the next sentence.

4. **Reread.** `worked_examples/how_to/28_upgrade_your_project_to_a_new_toolbox_version.py:61–62` — “Open in a Table reference, which only promote waits on”. I looked up Promotion and Seed in `CONTEXT.md:64,499`. I expected the check to tell me whether I could upgrade. Lines 148–150 eventually confirmed I could.

5. **Reread.** Same file, line 121 — `_ = template.write_text(fresh + note, encoding="utf-8")`. I expected to see the Build and Run cells replaced. I went back to step 1 to see why restoring the saved Template worked for this practice copy.

6. **Stuck.** `sqlglot_composer/upgrades.py:977` — “Compare the two files and move your copy to a free name before retrying.” The refusal names one destination. Where is the other file to compare?

7. **Stuck.** `sqlglot_composer/upgrade_tables.py:55` — “The table's name and the file's name differ.” I couldn't tell how `ops.jobs` should be spelled as a filename.

8. **Reread.** `sqlglot_composer/upgrade_tables.py:238,259` — “A Run value here saves the function.” Then `from sqlglot_composer import run_value`. I looked up Run value in `CONTEXT.md:257`. I still had to infer why the same name was imported twice and where to put my answer.

**Three costliest** — 1, 6, 7, in that order.
