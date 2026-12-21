## Ticket 22 beginner reading

Paths below are relative to `sqlglot_composer/`.

1. **Reread** — `project_9.py:128–129` “then record the Project’s Lineage state.” I expected a CSV. What else changes on disk? I looked up Lineage state in `CONTEXT.md:595`.
2. **Moment** — `project_9.py:175` “Make a Building block from admin/templates/building_block.py.” Is this a function or a table? `CONTEXT.md:325` explained that it’s reusable code.
3. **Reread** — `project_9.py:132–133` “belongs to the Key or partitions the table, its Aliases”. I expected column names and types. I looked up Key, Partition and Alias in `CONTEXT.md:313`, `622` and `286` to interpret the other fields.
4. **Reread** — `project_9.py:138` “it keeps the rows it had for that table.” Does a full refresh also keep previous rows for unfinished files? I had to compare the two paragraphs.
5. **Moment** — `project.py:11196` “The Reference sheet’s columns have changed. The file is unchanged.” Did my edit change the CSV? I inferred that the refresh stopped before writing.
6. **Reread** — `project.py:1790` “Take the import of {name} out of each, and what reads it, then remove it.” Does the final “it” mean the file or the function call? I expected an explicit instruction to retry `remove_block`.
7. **Stuck** — `project_templates.py:676–681` “for job_runs in tables/ops/job_runs.py, use these imports”. Is that the file I edit? It would import itself. I couldn’t identify the receiving Saved table.
8. **Stuck** — `project_templates.py:686,458` “Read per_job like a table” and “return derived(”. I expected rows. `CONTEXT.md:377` explained the temporary table, but how do I return its counts and minutes from `preview()`?
9. **Reread** — `project_templates.py:463–464` “to keep each Partition’s rows apart”. Does filtering one day already do that? I had to reason through grouping by job versus job and day.
10. **Moment** — `project_templates.py:737` “check the report for files left out.” I’d just opened the CSV. Is the report there or in the notebook output?

**Three costliest stops** — 7, 8, 4, in that order.
