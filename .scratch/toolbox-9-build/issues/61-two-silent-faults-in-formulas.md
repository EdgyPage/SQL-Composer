# Two silent faults in a workbook's Hive

Type: task
Status: open
Blocked by: 60
Size: S

## Question

57's second agent found two workbooks whose Hive is wrong or won't run, with nothing refused.

## Settled

- `SUMPRODUCT((job_runs[job_id]=[@job_id])*(job_runs[duration_mins]>[@duration_mins]))+1`, a rank in a group, gives `COUNT(CASE WHEN job_id = job_id AND
  duration_mins > duration_mins ...) OVER () + 1`: each side is this row's, so it is 1 in every row. Write it as the COUNTIFS form's `RANK()`, or
  refuse it. Look for the same loss in every form that takes a whole column beside this row's cell.
- A column or table named by a reserved word, `select`, `group`, `from`, is not quoted, so its Hive can't be read back. Quote it as Hive does, by the
  one function the rest of the Toolbox quotes with.
- `LEN([@n])` and `TRIM([@n])` of a number column: 60's builder says Hive 3 refuses LENGTH and TRIM of a number. Check it against what the repo holds of
  Hive's source or manual; if it does, write the number as text first, as Excel shows it, or mark it.

## Done when

- A test for each, run on the executor, and one that reads every Hive the converter's tests give back through sqlglot.
- The Hive corpus and the examples keep their bytes.

## Files

- `sqlglot_composer/workbooks/`, `tests/`, `tools/copilot_sources/` if a rule there says otherwise; what the tools under `tools/` write

## Comments
