# The change_a_saved_table Workflow takes any change

Type: task
Status: claimed
Blocked by: -
Size: S

## Question

The Workflow's done-check needs `change = admin.<fn>(` (`workflows.py:875`, `Calls.change`
typed Statement), so an Unchecked statement can't finish it; and its step 3 sends one
`change`, though `move_to_own_folder` and `check_the_copy` give a list.

## Settled

The map's Q10: it finishes on an Unchecked statement, `change = unchecked_hive(...)`, and on a
list of steps, each sent in turn, the move's check between them as its notebook says.

## Done when

- The done-check, `Calls.change`, step 2's show and step 3's send take a Statement, an
  Unchecked statement or a list.
- The notebook's text names both, and `unchecked_hive` where no admin function does the job.
- **Tests**: the Workflow's journey with an Unchecked ALTER and with the move.
