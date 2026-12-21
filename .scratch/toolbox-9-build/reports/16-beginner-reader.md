## Ticket 16 beginner read

Paths below start at `sqlglot_composer/` unless stated otherwise.

| Stop | What held me |
|---|---|
| `onboarding/comparison.py:23` “with its original” | **Reread.** I expected the saved Hive file. `CONTEXT.md:211–216` describes a warehouse table, but the example uses a query. |
| `onboarding/comparison.py:25` “after writing the table” | **Stuck.** I expected `convert` to prepare everything. It only writes files. I couldn’t find the call that puts rows in the warehouse before comparing. |
| `onboarding/comparison.py:28` `onboarding.compare(table, query=query)` | **Reread.** I expected a SQL string. `CONTEXT.md:36–41` explained that I supply a Python function returning a DataFrame. The signature’s `None` default suggested I could omit it. |
| `onboarding/comparison.py:31` “the latest Partition both tables hold” | **Reread.** `CONTEXT.md:622–625` explained the slice. I still wondered what “latest” means for teams or regions. |
| `onboarding/comparison.py:32–33` “read slow.original.hql and fill each Script tag” | **Stuck.** I thought I had to edit that file manually. I looked up Script tag, Decision and Run value before realizing compare fills it from the Python file. |
| `onboarding/conversion.py:55` “a comment keeps it with the” | **A moment.** I reread to connect “it” to `database="ops"` and locate the comment in `.original.hql`. |
| `project.py:9695` “and the original its query's.” | **Reread.** I had to reconstruct which report label meant stored rows and which meant freshly queried rows. |
| `project.py:9865` “before promoting.” | **A moment.** I looked up Promotion at `CONTEXT.md:64–72` to understand whether failure blocks it. |
| `project.py:9953` “list one” | **Stuck.** I expected a Partition argument or list. `compare` accepts neither. I couldn’t tell how to select a different workbook Partition. |

The Worked example `worked_examples/statements/saved_table.py:45–57` and its Hive made the day filter and Partition clear.

### Costliest first

1. Choosing a different Partition after a failed check.
2. Knowing how to write rows before comparing.
3. Knowing who fills Script tags.
