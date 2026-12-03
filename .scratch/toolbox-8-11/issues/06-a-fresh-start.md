# A fresh start

Type: task
Status: open
Blocked by: -
Size: M

## Question

The user: "reset partial implementations and delete bad tables and their references for a
'fresh start'", and keep `project.check()` relevant. Today `remove_reference` refuses while
the Table folder is there, `remove_conversion` leaves everything the batch made, and a removed
name left in a Workflow notebook's cells likely comes back in `check()`.

## Settled

The map's Q2 to Q4 and Q14 to Q17:

- **`remove_table`** takes the table's Table reference too, by default, keeping it, and naming
  it, where another table's logic or a Building block reads it.
- **`remove_conversion`** takes every Table folder and Table reference the batch made, by
  default, keeping, and naming, any that something outside the batch reads.
- Each prints the `admin.drop_table` Statement for each removed table created in the Dev
  Database (admin/sent.csv's create), never one in prod, for the user to run; nothing calls
  the warehouse.
- Each removed name is taken out of every Workflow notebook's names and decisions cells.
- Archived to `admin/removed/`, never deleted.
- One name or many, as every remover; `admin/remove.ipynb`'s text says so.

## Done when

- **Tests**: a fresh-start journey on the stand-in warehouse: convert a batch, give it up,
  `remove_conversion`, and `project.check()` names nothing of it; `remove_table` with its
  reference, and one kept because another reads it; the drop Statements printed for dev and
  none for prod; a promoted table's prod copy untouched.
