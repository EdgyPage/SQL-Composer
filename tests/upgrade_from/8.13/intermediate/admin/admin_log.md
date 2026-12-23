# Admin log

Each Admin statement, Unchecked statement, Statement holding an Unchecked expression or Unchecked derived table, and Project action the Toolbox has run, oldest first. The Toolbox only ever adds to this file. Its Unchecked statements, expressions and derived tables are the list of what the Toolbox should learn to write next.

## 2026-09-25 06:00:00, Project action

- Call: `project.start()`
- Files: created admin/, references/, building_blocks/, tables/, scheduled_runs/, warehouse.py
- Script: a notebook, at commit nogit
- Result: worked

## 2026-09-25 06:00:00, Project action

- Call: `project.add_references(["ops.job_events", "ops.job_owners", "ops.region_costs", "ops.region_budgets", "ops.team_notes"], query=...)`
- Tables named: ops.job_events, ops.job_owners, ops.region_costs, ops.region_budgets, ops.team_notes
- Files: created references/ops__job_events.py; created references/ops__job_owners.py; created references/ops__region_costs.py; created references/ops__region_budgets.py; created references/ops__team_notes.py; wrote references/ops.py
- Script: a notebook, at commit nogit
- Result: worked

## 2026-09-25 06:00:00, Project action

- Call: `project.new_block("costs_per_job")`
- Files: created building_blocks/costs_per_job.py
- Script: a notebook, at commit nogit
- Result: worked

## 2026-09-25 06:00:00, Project action

- Call: `project.new_block("days_rewritten")`
- Files: created building_blocks/days_rewritten.py
- Script: a notebook, at commit nogit
- Result: worked

## 2026-09-25 06:00:00, Project action

- Call: `project.new_block("events_per_job")`
- Files: created building_blocks/events_per_job.py
- Script: a notebook, at commit nogit
- Result: worked

## 2026-09-25 06:00:00, Project action

- Call: `project.new_block("owner_on_day")`
- Files: created building_blocks/owner_on_day.py
- Script: a notebook, at commit nogit
- Result: worked

## 2026-09-25 06:00:00, Project action

- Call: `project.new_table("mart.job_day_costs")`
- Tables named: mart.job_day_costs
- Files: created tables/mart__job_day_costs/ (mart__job_day_costs.ipynb, lineage/); created references/mart__job_day_costs.py
- Script: a notebook, at commit nogit
- Result: worked

## 2026-09-25 06:00:00, Project action

- Call: `project.new_table("mart.job_day_facts")`
- Tables named: mart.job_day_facts
- Files: created tables/mart__job_day_facts/ (mart__job_day_facts.ipynb, lineage/); created references/mart__job_day_facts.py; wrote references/mart.py
- Script: a notebook, at commit nogit
- Result: worked

## 2026-09-25 06:00:00, Project action

- Call: `project.new_table("mart.team_days")`
- Tables named: mart.team_days
- Files: created tables/mart__team_days/ (mart__team_days.ipynb, lineage/); created references/mart__team_days.py; wrote references/mart.py
- Script: a notebook, at commit nogit
- Result: worked

## 2026-09-25 06:00:00, Project action

- Call: `project.new_table("mart.job_events_checks", template="quality_checks")`
- Tables named: mart.job_events_checks
- Files: created tables/mart__job_events_checks/ (mart__job_events_checks.ipynb, lineage/); created references/mart__job_events_checks.py; wrote references/mart.py
- Script: a notebook, at commit nogit
- Result: worked

## 2026-09-25 06:00:00, Project action

- Call: `project.new_table("mart.budget_overruns")`
- Tables named: mart.budget_overruns
- Files: created tables/mart__budget_overruns/ (mart__budget_overruns.ipynb, lineage/); created references/mart__budget_overruns.py; wrote references/mart.py
- Script: a notebook, at commit nogit
- Result: worked

## 2026-09-25 06:00:00, Project action

- Call: `project.new_table("mart.job_notes")`
- Tables named: mart.job_notes
- Files: created tables/mart__job_notes/ (mart__job_notes.ipynb, lineage/); created references/mart__job_notes.py; wrote references/mart.py
- Script: a notebook, at commit nogit
- Result: worked

## 2026-09-25 06:00:00, Project action

- Call: `project.convert("team_failures", ...)`
- Tables named: mart.team_failures
- Files: converted 1 script into 1 Saved table; wrote admin/workflows/convert/team_failures/
- Script: a notebook, at commit nogit
- Result: worked

## 2026-09-25 06:00:00, Project action

- Call: `project.write_decisions(...)`
- Tables named: mart.team_failures
- Files: wrote references/mart__team_failures.py
- Script: a notebook, at commit nogit
- Result: worked

## 2026-09-25 06:00:00, Project action

- Call: `project.compare_batch("team_failures")`
- Tables named: mart.team_failures
- Files: wrote tables/mart__team_failures/conversion/compare.md; moved admin/workflows/convert/team_failures/ to admin/workflows/convert/finished/team_failures/
- Script: a notebook, at commit nogit
- Result: worked

## 2026-09-25 06:00:00, Project action

- Call: `project.convert("job_hours", ...)`
- Tables named: mart.teams_pivot
- Files: converted 1 script into 1 Saved table; wrote admin/workflows/convert/job_hours/
- Script: a notebook, at commit nogit
- Result: worked

## 2026-09-25 06:00:00, Project action

- Call: `project.write_decisions(...)`
- Tables named: mart.teams_pivot
- Files: wrote references/mart__teams_pivot.py
- Script: a notebook, at commit nogit
- Result: worked

## 2026-09-25 06:00:00, Project action

- Call: `project.write_decisions(...)`
- Tables named: mart.job_hours
- Files: wrote references/mart__job_hours.py
- Script: a notebook, at commit nogit
- Result: worked

## 2026-09-25 06:00:00, Project action

- Call: `project.compare_batch("job_hours")`
- Tables named: mart.job_hours
- Files: wrote tables/mart__job_hours/conversion/compare.md; moved admin/workflows/convert/job_hours/ to admin/workflows/convert/finished/job_hours/
- Script: a notebook, at commit nogit
- Result: worked

## 2026-09-25 06:00:00, Project action

- Call: `project.new_scheduled_run("weekly_team")`
- Files: created scheduled_runs/weekly_team/ (weekly_team.ipynb)
- Script: a notebook, at commit nogit
- Result: worked

## 2026-09-25 06:00:00, Project action

- Call: `project.new_scheduled_run("daily_team")`
- Files: created scheduled_runs/daily_team/ (daily_team.ipynb)
- Script: a notebook, at commit nogit
- Result: worked

## 2026-09-25 08:00:00, Project action

- Call: `project.record_lineage_state()`
- Files: none changed
- Script: a notebook, at commit nogit
- Result: worked

## 2026-09-25 08:00:00, Project action

- Call: `project.export_lineage_difference()`
- Files: wrote admin/lineage/20260925-080000-difference.html; wrote admin/lineage/20260925-080000-difference.md
- Script: a notebook, at commit nogit
- Result: worked
