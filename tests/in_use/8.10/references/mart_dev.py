"""mart_dev - a Database: written by the Project actions, never by hand.

Why: `from references import mart_dev` gives each of its Table references by its name, so a
column is reached as mart_dev.alerts_per_run.run_id.

Its tables: alerts_per_run (references/mart_dev__alerts_per_run.py), alerts_per_severity
(references/mart_dev__alerts_per_severity.py), bills_per_job
(references/mart_dev__bills_per_job.py), budgets_per_job
(references/mart_dev__budgets_per_job.py), busy_jobs (references/mart_dev__busy_jobs.py),
daily_failures (references/mart_dev__daily_failures.py), day_report
(references/mart_dev__day_report.py), events_per_job (references/mart_dev__events_per_job.py),
failed_runs (references/mart_dev__failed_runs.py), jobs_per_owner_team
(references/mart_dev__jobs_per_owner_team.py), jobs_per_team
(references/mart_dev__jobs_per_team.py), notes_per_team
(references/mart_dev__notes_per_team.py), period_runs (references/mart_dev__period_runs.py),
run_minutes (references/mart_dev__run_minutes.py), runs_per_job
(references/mart_dev__runs_per_job.py), runs_per_status
(references/mart_dev__runs_per_status.py), stg_alerts_ops_reports
(references/mart_dev__stg_alerts_ops_reports.py), stg_events_ops_reports
(references/mart_dev__stg_events_ops_reports.py), stg_jobs_ops_reports
(references/mart_dev__stg_jobs_ops_reports.py), stg_run_alerts_ops_reports
(references/mart_dev__stg_run_alerts_ops_reports.py), stg_run_jobs_ops_reports
(references/mart_dev__stg_run_jobs_ops_reports.py), stg_runs_ops_reports
(references/mart_dev__stg_runs_ops_reports.py), team_day_ops_reports
(references/mart_dev__team_day_ops_reports.py).

The Project actions and refresh_reference_sheet write this file again from the Table
references in references/, so a change made here is lost. A Table reference with a <...> still
in it, as new_table writes one, is left out until it is filled in.
"""

import difflib
from typing import NoReturn

from references.mart_dev__alerts_per_run import alerts_per_run
from references.mart_dev__alerts_per_severity import alerts_per_severity
from references.mart_dev__bills_per_job import bills_per_job
from references.mart_dev__budgets_per_job import budgets_per_job
from references.mart_dev__busy_jobs import busy_jobs
from references.mart_dev__daily_failures import daily_failures
from references.mart_dev__day_report import day_report
from references.mart_dev__events_per_job import events_per_job
from references.mart_dev__failed_runs import failed_runs
from references.mart_dev__jobs_per_owner_team import jobs_per_owner_team
from references.mart_dev__jobs_per_team import jobs_per_team
from references.mart_dev__notes_per_team import notes_per_team
from references.mart_dev__period_runs import period_runs
from references.mart_dev__run_minutes import run_minutes
from references.mart_dev__runs_per_job import runs_per_job
from references.mart_dev__runs_per_status import runs_per_status
from references.mart_dev__stg_alerts_ops_reports import stg_alerts_ops_reports
from references.mart_dev__stg_events_ops_reports import stg_events_ops_reports
from references.mart_dev__stg_jobs_ops_reports import stg_jobs_ops_reports
from references.mart_dev__stg_run_alerts_ops_reports import stg_run_alerts_ops_reports
from references.mart_dev__stg_run_jobs_ops_reports import stg_run_jobs_ops_reports
from references.mart_dev__stg_runs_ops_reports import stg_runs_ops_reports
from references.mart_dev__team_day_ops_reports import team_day_ops_reports

# Its tables, by the names tab completion lists and a wrong name's message gives: the names
# `from references.mart_dev import *` gives, too.
__all__ = ["alerts_per_run", "alerts_per_severity", "bills_per_job", "budgets_per_job", "busy_jobs", "daily_failures", "day_report", "events_per_job", "failed_runs", "jobs_per_owner_team", "jobs_per_team", "notes_per_team", "period_runs", "run_minutes", "runs_per_job", "runs_per_status", "stg_alerts_ops_reports", "stg_events_ops_reports", "stg_jobs_ops_reports", "stg_run_alerts_ops_reports", "stg_run_jobs_ops_reports", "stg_runs_ops_reports", "team_day_ops_reports"]
_TABLES = __all__


def __getattr__(name: str) -> NoReturn:
    """A name that isn't one of its tables: say which tables it has, and the closest."""
    if name.startswith("_"):
        raise AttributeError(name)
    close = difflib.get_close_matches(name, _TABLES, n=1)
    hint = f" Did you mean {close[0]!r}?" if close else ""
    raise AttributeError(f"mart_dev has no table {name!r}.{hint} Its tables are: "
                         f"{', '.join(_TABLES)}.", obj=None)


def __dir__() -> list[str]:
    """Its tables, so tab completion lists them."""
    return list(_TABLES)
