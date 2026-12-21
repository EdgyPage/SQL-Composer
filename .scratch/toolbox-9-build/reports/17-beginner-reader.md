## Ticket 17 beginner report

- `sqlglot_composer/project_9.py:454,509` — “run the add_table cell.” **Reread.** I expected to run it as supplied. The default example needs a connection in this notebook, even though the startup message mentions connecting only in the workbench.
- `sqlglot_composer/project_9.py:458` — “fill in the Dev and Prod Database settings”. **Reread.** I thought I needed production details before starting. The notebook asks for only `DEV` before conversion.
- `sqlglot_composer/project_templates.py:772` — “You can add a Saved table ... without a connection.” **Reread.** I wondered how it saves anything offline. I checked `CONTEXT.md:438–440` and the add-table instructions to distinguish creating a Python file from writing warehouse rows.
- `sqlglot_composer/project_templates.py:774` — “and its `location_root`.” **Reread.** I pictured the Project folder. `CONTEXT.md:56–59` and the settings example clarified that this is where the warehouse stores tables.
- `sqlglot_composer/project_templates.py:796` — “replace the query with yours.” **A moment.** I saw both `hive` and `query=query`. I had to identify which was the SQL text.
- `sqlglot_composer/project_templates.py:821` — “Choose a table whose rows are already in the warehouse.” **Stuck.** After converting `slow`, I expected to compare it. The explanation tells me why I can’t yet. I couldn’t find where to create and populate `mart_dev.slow` in either notebook.
- `worked_examples/statements/saved_table.py:53` — “dt isn't selected”. **A moment.** I expected to see the date in `SELECT`. The comment and generated Hive clarified how `PARTITION` supplies it.

### Most costly

1. Getting from conversion to comparison.
2. Knowing which connection to set before the first run.
3. Deciding whether production settings are required.
