## Ticket 14 — beginner reading

Paths below are relative to `sqlglot_composer/`. I read the changed `convert` help, the generated lines and waiting messages, and `worked_examples/statements/groups_and_top_n.py`. I made no edits and ran no tests.

1. **A reread** · `onboarding/conversion.py:67` — “Give a Script tag its Hive text”. I expected to recognize a tag in the example. What does one look like? `CONTEXT.md:249` showed me `<PARM="PERIOD_END"/>`.

2. **Stuck** · `onboarding/conversion.py:68,275` — “define or import period_end” and “for each Run day”. I expected a function taking the day. What does it receive and return? `CONTEXT.md:94` finally pointed me to the Toolbox’s `today()` for a scheduled day.

3. **A moment** · `onboarding/conversion.py:269–271` — “It is inside quotes.” I compared the two date examples to work out which quotes Python consumes and which Hive needs.

4. **A reread** · `onboarding/conversion.py:276–279` — “script_tag_function as run_value” followed by “import run_value”. I expected one function. I had to trace which import applies before moving my answer.

5. **Stuck** · `project_9.py:538` and `onboarding/conversion.py:273` — “or with project.write_decision(...)” and “Or use run_value(your_function).” I expected either route to work. What do I pass for a function? Quoting the call would save text, and calling it in my notebook uses the other `run_value`.

6. **A reread** · `converting.py:3853` and `onboarding/conversion.py:533` — “COLUMN_…_NAME” and “COLUMN_…_TYPE”. I expected matching numbers. Why can the second output need `COLUMN_1_NAME` and `COLUMN_2_TYPE`?

7. **Stuck** · `onboarding/conversion.py:286–287` — “Replace None with True when the Hive is right.” `CONTEXT.md:508` explained what goes unchecked. If the query ends in `WHERE (`, do I repair both `converted()` and `write()`? I expected one copy to fix.

8. **A reread** · `onboarding/conversion.py:518–519` — “Give the columns before writing”. I expected output names and types. Does dictionary order need to match the `SELECT`, particularly when the Hive has no `AS` names?

**Most costly** — 7 (repairing the query), 5 (answering with a function), 2 (getting the scheduled day).
