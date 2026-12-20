# Checklist: mart_dev.stg_alerts_ops_reports

Written again each time its Decisions are written: don't tick or edit it. Answer each open Decision in the decisions cell of admin/workflows/convert/convert.ipynb.

## Open Decisions

None: each Decision in references/mart_dev__stg_alerts_ops_reports.py is made.

## Notes, which block nothing

- project.convert proposed its Key, (run_id), from its query: if it is wrong, answer "key" in the decisions cell, such as "key": ["a", "b"], or "key": None when no columns name one row.
- If it is a History table, which each write adds to, its copy in dev starts with none of the past rows its original holds. So the convert Workflow's write step first loads them, its Seed, once, copied from its original: SEED, in its Table reference, picks which, such as {"months": 1}, one month back from the newest Partition. To load others, answer "seed" in the decisions cell, such as {"dt": {"from": "2026-01-01"}}. A table with no Partitions copies every row. A Rebuilt table has no Seed. The write step's report says what its Seed loaded.
