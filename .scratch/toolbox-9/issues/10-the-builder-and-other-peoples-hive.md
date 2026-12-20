# The builder and someone else's Hive

Type: grilling
Status: resolved
Blocked by: 05, 07

## Question

Does the builder also open someone else's Hive, drawing it as shapes the user can then
change, or does convert stay its own door into `onboarding/` (07 kept it as one action
writing each table's `.py` and `.hql`)? If the builder reads Hive, what does it do with Hive
its steps can't show, and does convert still write the table's file or hand the user to the
builder?

## Answer

Grilled 2026-12-19 (the user: "i kind of like the idea of the html interface as a means of
centralizing all user conversions from drawing or excel or hive before onboarding. what would
that cost in code?", then "d"; the rest "all else as you said"). The page from disk runs no
sqlglot (02), so it can't read Hive itself.

- **One door, not one format** (Q1 d): the builder page is where every onboarding starts:
  draw from rows, open a Formula workbook (09), or open a Hive conversion. Hive still converts
  in Python, writing each table's `.py` and `.hql` (07); convert also writes the table's
  drawing, which the builder opens read-only beside its code. About 300 to 500 lines on top
  of Q2's drawing.
- **Ruled out for now, (b)**: Hive made editable as shapes, through a new Statement-to-workbook
  writer (CTEs to steps, Hive expressions to Excel formulas, an `.xlsx` written without
  openpyxl, a Hive-as-written shape the Excel conversion passes through): estimated 2,000 to
  2,700 Toolbox lines and 1,500 to 2,500 of tests, net 1,000 to 1,500 over today, and lossy,
  since what Excel can't say (windows, LATERAL VIEW, regex, subqueries) would come in as
  opaque shapes. It returns as its own ticket if the user wants Hive edited as shapes.
- **A converted table drawn as a flow** (Q2): each table's lineage page draws its steps
  (CTEs, joins, stacks) as the builder's shapes, read-only, from its Statement in Python,
  with the same page module (05); this is the drawing Q1 opens.
- **Changing a converted table** (Q3): edit the logic code in its `.py` (Copilot files 03 to
  05, 10). Rebuilding one in the builder from rows makes a new table of the user's, and the
  converted one is removed.
- **Hive convert can't read** (Q4): unchanged from 8.12, an Unchecked statement in the
  table's `.py`, drawn as one shape naming its source tables.
