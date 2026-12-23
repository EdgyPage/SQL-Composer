"""mart_dev.budget_overruns - one row per job and region: its budget and days over it.

Why: it saves, for each region, how often each job's daily cost went over its budget there, so
whoever pays for a region reads its own Partition without adding up every bill again.

It is partitioned by region, the region the job is billed in, as ops.region_budgets is, and
holds no day: each write replaces a region's Partition whole, with the days FIRST_DAY and
LAST_DAY name. It is still a History table, not a Rebuilt one: each INSERT OVERWRITE its
write() gives replaces one region's Partition and keeps the other regions'. So a write() of
one region alone, with REGIONS naming only it, leaves the others' rows as they were.
"""

from sqlglot_composer import (
    AS, FROM, GROUP_BY, INSERT_OVERWRITE, JOIN, SELECT, WHERE, Clause, SavedTable,
    Statement, all_of, between, count_rows, create_table, equals, more_than, statement,
)
from building_blocks.costs_per_job import as_written_here
from tables.ops.region_budgets import region_budgets
from tables.ops.region_costs import region_costs

budget_overruns = SavedTable(
    "mart_dev.budget_overruns",
    columns={
        "job_id": "bigint",
        "budget_cents": "bigint",
        "days": "bigint",
        "days_over": "bigint",
        "region": "string",
    },
    partitioned_by=["region"],
    key=["job_id", "region"],
    stored_as="ORC",  # "ORC" or "PARQUET": choose before create()
    location="/data/your_team/dev/mart_dev.db/budget_overruns",  # its own folder
    descriptions={
        "budget_cents": "the most a day of the job should cost in the region",
        "days": "the days the job has a cost row in the region, its bill in or not",
        "days_over": "those whose cost was more than the budget",
        "region": "where the job is billed: eu or us",
    },
)

KIND = "history"  # the regions a write doesn't hold stay as they were
WRITE = "replace_partition"  # the regions it holds are replaced


REGIONS = ["eu", "us"]  # the Partitions write() writes, one write each
FIRST_DAY = "2026-09-11"  # the days of ops.region_costs it counts: the Example database's 14
LAST_DAY = "2026-09-24"


def create() -> Statement:
    """Create mart_dev.budget_overruns, if it isn't there yet."""
    return create_table(budget_overruns, may_exist=True)


def rows(region: str) -> list[Clause]:
    """One region's rows, the clauses preview and write share: each job billed there, its
    budget, its days and the days it went over. Both tables are partitioned by region, so each
    filters it, region_budgets in JOIN's ON=; region_costs filters its dt too."""
    return [
        SELECT(
            region_costs.job_id,
            region_budgets.budget_cents,
            AS(count_rows(), "days"),
            AS(count_rows(where=more_than(region_costs.cost_cents,
                                          region_budgets.budget_cents)), "days_over"),
        ),
        FROM(region_costs),
        JOIN(region_budgets, ON=all_of(equals(region_budgets.job_id, region_costs.job_id),
                                       equals(region_budgets.region, region))),
        WHERE(equals(region_costs.region, region),
              between(region_costs.dt, as_written_here(FIRST_DAY), as_written_here(LAST_DAY))),
        GROUP_BY(region_costs.job_id, region_budgets.budget_cents),
    ]


def preview() -> Statement:
    """The rows write() would save in the first region, as a SELECT to run and check
    first."""
    return statement(*rows(REGIONS[0]))


def write() -> list[Statement]:
    """A write per region, each replacing that region's Partition alone."""
    return [statement(INSERT_OVERWRITE(budget_overruns, partition={"region": region}),
                      *rows(region))
            for region in REGIONS]
