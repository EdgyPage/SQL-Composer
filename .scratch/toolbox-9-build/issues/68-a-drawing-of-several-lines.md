# A drawing of several named lines

Type: task
Status: open
Blocked by: 67
Size: M

## Question

A drawing is one line of shapes. Hive that makes two results and joins them can't be drawn. Of the 31 queries of ours, in 300, that don't fit one line, this alone stops 11.

## Settled

With the user, 2026-12-24: yes, simply.

- **A drawing holds one or more lines, each named.** A line starts from a table or from another line; a Join or a Stack may take either. The last one is the result, unless another is chosen.
  Lines that would read each other in a circle are refused, naming them.
- **In the Hive a line is a CTE,** named as the line is, by the way the conversion writes a workbook's queries that read each other. A CTE read once and simple enough goes into its reader, as
  the Toolbox's lean Hive rule has it. In the workbook a line is a query of its own.
- The picture shows each line as a row with its name, and an arrow where one feeds another. A line can be added, renamed, and taken out when nothing reads it. Undo covers it.

## Done when

- Two totals joined, one line stacked on another, and a line read twice each give the Hive expected, and rows equal to the executor's.
- A drawing of one line saves the bytes it did before.
- Save as Excel and open again gives the same lines.

## Files

- `sqlglot_composer/sql_builder/`, `sqlglot_composer/workbooks/`, `tests/`, docs, `CHANGES.md`; what the tools write

## Comments
