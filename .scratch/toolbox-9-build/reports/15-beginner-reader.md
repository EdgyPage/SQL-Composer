## Ticket 15 beginner reading

Paths start in `sqlglot_composer/`. I read the new public call, its messages and Decisions, and `worked_examples/statements/groups_and_top_n.py`. I made no changes and ran no tests.

1. **Reread** — `onboarding/workbook.py:28` “Save each final”. I expected a worksheet or table. Does “final” mean the last sheet? I looked up `CONTEXT.md:756` before finding the explanation on line 35.

2. **A moment** — `onboarding/workbook.py:28` “as a table in your Dev Database”. I expected an immediate warehouse write. Line 36 names two local files. When will the warehouse change?

3. **Reread** — `onboarding/workbook.py:33` `database="ops"`. I expected the destination. I had to connect `DEV`, `mart_dev` and `ops.job_runs` to work out which database supplies inputs.

4. **Reread** — `onboarding/workbook.py:46` `rename={"job_runs": "run_costs"}`. I thought `job_runs` was the source and `by_job` was the final. Are these still the same workbook?

5. **Stuck** — `onboarding/workbook.py:51` “with a Script tag for the team”. I looked up Partition and Script tag. Where do I supply the team? The current refusal at `onboarding/conversion.py:251` says “In a copy of the script”. I supplied an Excel file. Ticket 14 may resolve this after merge.

6. **Stuck** — `onboarding/workbook.py:291` “convert again with” and `project_9.py:538` “Answer it in that line”. Can I type `PIVOT_FILTER_1 = "fold"` directly? Both instructions appear together. I expected editing that line to change the rows.

7. **Reread** — `onboarding/workbook.py:59` “A kept .py supplies its own logic”. If I change `filters=` but keep my edited `.py`, will the new filter reach the `.hql`? Which files should I replace?

8. **Stuck** — `pivot_filters.py:673–677` “a CTE” and “move the filter out of the step in the Hive”. The glossary led me to Derived table. Which workbook calculation do I change?

9. **Reread** — `workbook_check.py:793–796` “check the logic in the table’s .py file” and “compare … with the table’s .original.hql”. Does reconversion check my Python edits or the workbook’s original calculation?

**Three costliest** — 6, conflicting Decision instructions. 5, supplying the team. 8, locating the shared step in Excel.
