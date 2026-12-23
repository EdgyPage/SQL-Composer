"""mart_dev.job_notes - one row per note and each job its team owned that day.

Why: a note in ops.team_notes names only a team, so finding the jobs it is about means looking
up which jobs the team owned that day; this does it once and saves it.

It isn't partitioned, so each write replaces the whole table, and it has no Key: nothing names
one row, since a team can write the same note twice on one day.
"""

from sqlglot_composer import (
    FROM, INSERT_OVERWRITE, JOIN, SELECT, Clause, SavedTable, Statement, all_of, between,
    create_table, equals, statement,
)
from tables.ops.job_owners import job_owners
from tables.ops.team_notes import team_notes

job_notes = SavedTable(
    "mart_dev.job_notes",
    columns={
        "job_id": "bigint",
        "team": "string",
        "note": "string",
        "written_on": "string",
    },
    partitioned_by=[],  # none: a write replaces the whole table
    key=None,  # none: nothing names one row
    stored_as="PARQUET",  # "ORC" or "PARQUET": choose before create()
    location="/data/your_team/dev/mart_dev.db/job_notes",  # its own folder
    descriptions={
        "job_id": "a job the team owned on the day the note was written",
        "written_on": "the day the note was written, as yyyy-MM-dd",
    },
)

KIND = "rebuilt"  # each write replaces the whole table
WRITE = None


FIRST_DAY = "2026-09-11"  # the days of ops.job_owners a note's day is looked up in
LAST_DAY = "2026-09-24"


def create() -> Statement:
    """Create mart_dev.job_notes, if it isn't there yet."""
    return create_table(job_notes, may_exist=True)


def rows() -> list[Clause]:
    """The clauses preview and write share: each note, once for each job its team owned on the
    day it was written."""
    return [
        SELECT(job_owners.job_id, team_notes.team, team_notes.note, team_notes.written_on),
        FROM(team_notes),
        JOIN(job_owners,
             ON=all_of(equals(job_owners.team, team_notes.team),
                       equals(job_owners.dt, team_notes.written_on),
                       between(job_owners.dt, FIRST_DAY, LAST_DAY)),
             many_matches=True),  # a note is about every job its team owned that day
    ]


def preview() -> Statement:
    """The rows write() would save, as a SELECT to run and check first."""
    return statement(*rows())


def write() -> Statement:
    """Save the rows, replacing the whole table: sent twice, it leaves the same rows,
    not twice as many."""
    return statement(INSERT_OVERWRITE(job_notes), *rows())
