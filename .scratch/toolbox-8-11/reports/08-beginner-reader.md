# Ticket 08, The docs and Copilot: the beginner reader

Run 2026-12-03 on Opus, over the uncommitted change on top of dev 87d739aa
(`git diff refs/heads/dev`), before the wording fixes the ticket's Answer lists. It read how-to
35 whole, how-to 08's steps 10 and 11, how-to 09's new sections, the README's changed parts,
CHANGES.md's `## 8.11` and Copilot file 25, and ran how-to 35 as a doctest, which passed.

## Stops

### worked_examples/how_to/35_change_and_clean_up_a_saved_table.py

1. L7 "Maintenance, ALTER: change one of your own Saved tables": the bare label before the
   sentence reads like a leftover tag. A moment.
2. L81 "As it makes the Statement it writes the column's line in the Table reference again":
   building the change edits my file before anything is sent, on a page that sends nothing.
   If I only wanted to look, is my reference now wrong? Nothing says how to put it back. A
   reread, close to stuck.
3. L89-91 "the rows written before may read NULL in note_text, by how your warehouse matches a
   file's columns": a plain rename may blank my data? It doesn't say what to check. A reread.
4. L112 the doubled backslash in `'...\\n        "noted_by"...'`: typed as shown, it gives a
   literal backslash. A moment.
5. L114 `project.table_reference("mart.job_notes")` in place of `mart.job_notes`: a second way
   to get the table. The comment helps. A moment.
6. L144-146 "lists a Partition each value names": "lists" turns out to mean registers. A
   reread.
7. L170-171 "once repair_partitions(t) lists their Partitions" (the drop's own text): a
   function not introduced yet. Looked up.
8. L204-205 `admin.set_location` "for a table made somewhere else": when would I need it? A
   reread.
9. L248 "Hive renames a table whose files are in a folder you give without moving them" (the
   rename's own text) is hard to parse, and its path is /data/mart.db/ where every other step
   shows /data/your_team/mart.db/. A reread.
10. L270 "Its note says no admin function does the job" and L279 "Where an admin function does
    the job, the note names it": both outputs show the same one-line header, and no note. Only
    running it showed the note is a Python Warning, `UncheckedNote`, never in `show_hive`'s
    text. CHANGES.md makes the same promise. Stuck.
11. L301-302 "The move is two rounds of steps 1 to 3": which move? The folder move from L220.
    A reread.
12. L71 "This page sends nothing to change a table", then L312 `run_execute(... .create(),
    execute)` prints "execute: CREATE ...". Did it send? A reread.
13. L336 "while `job_notes` is still imported": the reference was just moved to admin/removed/;
    is the object still good? A moment.
14. L349-354 `project.check()` names Rebuilt or History, and Seed, items unrelated to this
    page: had I done something wrong? A moment.

### worked_examples/how_to/08_keep_the_project_in_order.py

15. L377 "the Database module goes ... only once no Table reference names its Database": that
    the Database module is references/mart.py, I learned only from 09. A reread.
16. L408 defines an Admin statement as one that "changes one of your Saved tables in the
    warehouse, such as dropping it", unlike 35's definition. A moment.
17. L415-417 "Import the table's Table reference before you remove it, so it is there to drop":
    the same idea as 35 L336, worded differently. A reread.

### worked_examples/how_to/09_convert_someone_elses_hive.py

18. L886 "ops.job_runs's run_id stands for version_n": version_n is nowhere in the script. A
    reread.
19. L891-917 the script's view, UNION ALL, JOIN and subqueries are beyond my SQL; the prose
    cues how to read it, but no comment in the script does. A reread.
20. L925-931 "Nothing here goes round in a loop ... convert keeps the write their readers saw
    as each one's logic ... Both are folded, Staging tables proposed folded": I hadn't
    wondered about loops, "folded" is never defined on the page, and CONTEXT.md's Staging
    table speaks of CREATE TABLE ... AS SELECT where this script uses CREATE TABLE and INSERT.
    Stuck.
21. L945 `STAGING = {"ops_reports.latest_staging": "keep"}`: where does STAGING go? Guessed.
22. L951-952 "where a newer row of a job lands in another day's Partition, the older one stays
    in its own". A reread.
23. L958-961 a long chain on what remove_conversion takes and keeps. A reread.

### docs/clean-branch-readme.md (the changed parts)

24. The remove_table bullet "archives its Table folder with its Table reference, keeping the
    reference ... while another table's logic ... reads it": on first read it archives and
    keeps the reference. A reread.
25. Same bullet, `run_execute(admin.drop_table(t), execute)`: where does `t` come from after the
    remove? A moment.
26. The Newest-version bullet: "folded" again, with no definition in the README. A moment.
27. "its logic is the write its readers saw. Each write after it only leaves the state the next
    run reads": the same knot as stop 20. A reread.

### CHANGES.md ## 8.11

28. `INSERT_OVERWRITE(t, partition=..., newest_version=t.version_n)`: an argument on no page I
    read. A moment.

### copilot/25_change_and_clean_up_a_saved_table.txt

29. L1 "(sqlglot Composer 8.10)", where CHANGES says file 25 is new in 8.11 (version.txt still
    says 8.10). A moment.
30. P9 sends TRUNCATE to `unchecked_hive`, but R6 says Hive refuses TRUNCATE on a Saved table.
    A reread.
31. `project.remove_table("mart_dev.a")`: the how-tos use `mart.`. Is mart_dev the Dev
    Database? A guess.
32. A1 "never `import *`", where how-to 35 uses it. A moment.
33. "The move is two lists": two lists of what? A moment.
34. W1 shows and sends in the same loop, leaving no time to read before sending, though R1
    says show, then send. A moment.

## The three most costly

1. Stop 10: the page promises a note naming the admin function, and its output shows none.
2. Stop 20, with 27: a dense sentence on loops, readers and state, "folded" undefined.
3. Stop 2: `admin.change_column` rewrites the Table reference as the Statement is built, on a
   page that sends nothing, and nothing says what to do if it isn't sent.
