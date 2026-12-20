# Checklist: mart_dev.stg_run_alerts_ops_reports

Written again each time its Decisions are written: don't tick or edit it. Answer each open Decision in the decisions cell of admin/workflows/convert/convert.ipynb.

## Open Decisions

- types: run_id's type, written "string" as a guess, in references/mart_dev__stg_run_alerts_ops_reports.py
- types: job_id's type, written "string" as a guess, in references/mart_dev__stg_run_alerts_ops_reports.py
- types: team's type, written "string" as a guess, in references/mart_dev__stg_run_alerts_ops_reports.py
- types: duration_mins's type, written "string" as a guess, in references/mart_dev__stg_run_alerts_ops_reports.py
- types: alerts's type, written "string" as a guess, in references/mart_dev__stg_run_alerts_ops_reports.py
- key: the columns whose values name one row, or None when none do, in references/mart_dev__stg_run_alerts_ops_reports.py

## Notes, which block nothing

- Make each unchecked_ piece a Toolbox function where you can.
- If it is a History table, which each write adds to, its copy in dev starts with none of the past rows its original holds. So the convert Workflow's write step first loads them, its Seed, once, copied from its original: SEED, in its Table reference, picks which, such as {"months": 1}, one month back from the newest Partition. To load others, answer "seed" in the decisions cell, such as {"dt": {"from": "2026-01-01"}}. A table with no Partitions copies every row. A Rebuilt table has no Seed. The write step's report says what its Seed loaded.
