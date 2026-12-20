# The catch-up loop as the default Scheduled run

Type: grilling
Status: claimed
Blocked by: 03

## Question

With the loop the default (Q6), a day that fails skipped (Q9) and today from the scheduler or
the Project's timezone (Q7): what does a Scheduled run's notebook hold, and what does the user
set? Its parameters (start day, end day, or none for "from the latest Partition to today");
which table's latest Partition it reads; a Rebuilt table, written whole, in a loop (once, or
each day); a History table; a table with no days; what reads a table the loop has not yet
caught up; the run log outside the notebook (Q9) and how a later run retries a skipped day;
and a Seed as the loop from an early start (Q8). Overturns or keeps ADR 0011 (tables have no
days).
