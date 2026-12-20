# Checklist: mart_dev.daily_failures

Written again each time its Decisions are written: don't tick or edit it. Answer each open Decision in the decisions cell of admin/workflows/convert/convert.ipynb.

## Open Decisions

- types: dt's type, written "string" as a guess, in references/mart_dev__daily_failures.py
- seed: which past rows its Seed loads, if it is a History table, nothing proposed, as the Partitions of ops_reports.daily_failures couldn't be read through your query: answer {"months": 1}, one calendar month back from the newest Partition, where a partition column's every value is a date; or, by partition column, a date, that day or later, such as {"dt": "2026-09-01"}, any other value, that value alone, a range {"from": ..., "to": ...} or a list; or {} for every Partition, in references/mart_dev__daily_failures.py

## Notes, which block nothing

- project.convert proposed its Key, (run_id, dt), from its query: if it is wrong, answer "key" in the decisions cell, such as "key": ["a", "b"], or "key": None when no columns name one row.
- If it is a History table, which each write adds to, its copy in dev starts with none of the past rows its original holds. So the convert Workflow's write step first loads them, its Seed, once, copied from its original: SEED, in its Table reference, picks which, such as {"months": 1}, one month back from the newest Partition. To load others, answer "seed" in the decisions cell, such as {"dt": {"from": "2026-01-01"}}. A table with no Partitions copies every row. A Rebuilt table has no Seed. The write step's report says what its Seed loaded.
