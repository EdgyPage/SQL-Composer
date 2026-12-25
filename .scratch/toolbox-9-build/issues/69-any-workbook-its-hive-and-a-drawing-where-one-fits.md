# Any workbook: its Hive, and a drawing where one fits

Type: task
Status: resolved
Blocked by: 59
Size: M

## Question

Some workbooks convert but can't be drawn, as one with a PivotTable. The user, 2026-12-24: "I would like the drawing if possible, but if it's prohibitive to develop then no."

## Settled

- **Opening any Formula workbook shows the Hive of each result,** to read, copy and save as SQL Builder saves, with what the conversion refused or marked, in plain words.
- **A PivotTable is drawn where the shapes say it:** a Report or Pivot filter is a Filter, its fields and values a Group, a running total, a rank or a % of a group's total a "Compare with its group". Of the
  evaluations' 49, 21 are a Filter and a Group alone. The drawing is made from the pivot's Hive by 59's reader, so nothing reads a pivot twice, and passes 59's check.
- **The rest show Hive alone,** saying why in one line: calculated items, bins, a Top 10, a base item.

## Done when

- Each of the 49 gives its Hive as `convert_workbook` does, byte for byte, and a drawing that passes the check or the line that says why not. The test says how many of each.

## Files

- `sqlglot_composer/sql_builder/`, `tests/`, docs, `CHANGES.md`; what the tools write

## Comments

- **Built with 59, 2026-12-24.** "Read SQL" opens any `.xlsx`: one SQL Builder draws opens as its steps, as before; any other shows each result's SQL, what the conversion refused or marked, and a drawing where one fits. `hive_taken.workbook_results` gives them.
  - **Counted** over the 40 evaluation workbooks that hold a PivotTable, 49 results, each one's SQL equal to `workbook_finals`', which `convert_workbook` writes: 45 are PivotTables, 19 drawn whole, 14 drawn with parts as written, such as a % of a total or a variance, and 12
    shown as SQL alone, with why. The other 4 results aren't PivotTables.
  - A % of a total is one part as written, not a "Compare with its group" and a New column, as Settled has it.
- **Joined with 68, 2026-12-24.** A pivot whose SQL takes several lines goes into a drawing. The 49 are counted again, and none changed: 17 whole, 16 with parts as written, 12 as SQL alone with why, and
  4 that are no pivot's, each one's SQL `convert_workbook`'s, byte for byte.
