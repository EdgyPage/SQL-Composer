# A column with no name is a Decision

Type: task
Status: open
Blocked by: 01
Size: M
User-facing: yes

## Question

Copilot's Hive for the user's convert had no aliases. Convert named each calculation `_c0`,
`_c1` (`converting.py:749`, 859), the name spread into every file convert wrote, and the final
write was refused, its SELECT not lining up with the Table reference (map Notes, Q3, Q13).

## Settled

Map Q13 and Q24.

- Each column convert would name `_cN`, in a Staging table or a final, becomes a Decision of
  its table in the convert notebook: `"columns": {"_c0": "sum_duration"}`, proposed from the
  expression (a function and its column: `sum_duration`, `count_job_id`; a CASE: `case_N`
  only when nothing better shows), each proposal checked unique in its table.
- Convert stops on an open one, as on any open Decision; answered, the name is used
  everywhere convert writes the column: the Statement, the Table reference, every reader of
  it, the notebook.
- The compare pairs each renamed column with the original's `_cN` by the batch's record, and
  its report names both.
- With every column named, the final write lines up, and the user's case converts.

## Done when

- A test rebuilds the user's case on the Example database: six Staging tables with
  unaliased calculations and a final write. Convert stops on the `_cN` Decisions with a
  proposal each; answered with the proposals, it converts and compares equal.
- A renamed column's compare report names both names.

## Files

- `sqlglot_composer/converting.py`: the names, the proposal.
- `sqlglot_composer/decisions.py`: the `columns` Decision.
- `sqlglot_composer/comparisons.py`: the pairing.
- `sqlglot_composer/project.py`, `workflows.py`: only where the Decision is read and written.
- `tests/`: new.

## Comments
