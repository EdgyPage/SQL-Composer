# Quotes and comments in Hive read in one place

Type: task
Status: resolved
Blocked by: nothing
Size: M

## Question

From the architecture sweep of 2026-12-25: three readers proposed 24 refactors, a sceptic ran
each one's evidence and kept twelve. The user asked for the sweep before 9.0 is exported.

## Settled

**The fault.** Confirmed. with_today leaves CURRENT_DATE in place after /* the day's failed */,
so a catch-up day loads the wrong rows with no message. tables_given_rows misses a real write
after such a comment, and counts one that is only named inside a comment. sqlglot turns every --
comment into /* */ when convert keeps a query as Hive, so the Toolbox writes this text itself.
setting_given also cuts 'late -- check' to 'late, which leaves an unclosed quote.

**The change.** Tests first: with_today on the text above, on a comment over two lines and on an
apostrophe in a -- comment; tables_given_rows on both comment cases; setting_given on SET
hivevar:label='late -- check'. Then put one pattern and without_comments in
sql_builder/core/shared.py, beside HIVE_VARIABLE: both kinds of string, a backticked name with
doubled backticks, -- and /* */ comments, each allowed to run to the end of the text. Write it
with [\s\S], not DOTALL, because project_log and conversion.py place it inside patterns compiled
without that flag. Build _HIVES_TODAY, what_it_does (which blanks /* */ too),
unchecked._strings_blanked (which keeps both kinds of comment), _STORED_AS_IN_HIVE and
converting's split_statements from it, and delete SAID and _QUOTED_OR_COMMENT's own copy.
setting_given takes comments off with without_comments. Last, LogicToday.values_set calls
variables_set_by, which strips each value. Add the row to 'One way per job' in standards.md, and
the row for the decimals ticket too. Leave script_tags._inside_at and _settings_and_query alone:
neither gives a wrong answer today.

**The evidence, as run.** Ran in a scratch Project: convert of `INSERT OVERWRITE TABLE mart.late
SELECT -- the day's rows\n job_id, tag FROM ops.job_runs LATERAL VIEW explode(tags) t AS tag
WHERE dt = CURRENT_DATE AND status = 'FAILED' ...`, Decisions answered, then
table.write(execute) inside RunLog.day() for 2026-09-23 and 2026-09-24. With the comment `the
days rows`: `WHERE dt = DATE '2026-09-23'`, then `DATE '2026-09-24'`. With `the day's rows`:
`WHERE dt = CURRENT_DATE` sent on both days. SAID is `'...'|"..."|`...`|--[^\n]*`;
_QUOTED_OR_COMMENT adds `/\*.*?(?:\*/|\Z)`, and with that pattern in with_today the same text
gives DATE. Second run: `SET hivevar:label='late -- check';` converts to `"hivevar:label":
"'late"`, and the .hql holds `SET hivevar:label='late;`, an unclosed quote. No test in tests/
gives with_today a /* */ comment.

## Done when

- Each fault above has a test that failed first and passes now.
- Every table file, notebook and Scheduled run a user has works as before; no public name changes.
- `CHANGES.md` says, in plain words, what a user would notice.

## Files

- sqlglot_composer/project_log.py:43 (SAID), used at :136 (_HIVES_TODAY / with_today) and :268
  (what_it_does); sqlglot_composer/onboarding/converting.py:2465 (_QUOTED_OR_COMMENT), :2174
  (setting_given's own `\s--` pattern), :4705 (_settings_and_query);
  sqlglot_composer/core/script_tags.py:51 and :92 (_CLOSING, _inside_at);
  sqlglot_composer/onboarding/conversion.py:56 (_STORED_AS_IN_HIVE) and
  sqlglot_composer/unchecked.py:424, both built on SAID

## Comments

- 2026-12-25, built. Every fault in Settled was run first and is as told; each has a test that failed for that reason. `shared.py` holds `QUOTED_OR_COMMENT` and `without_comments`; `with_today`, `what_it_does`,
  `unchecked_text`, the file format a CREATE gives, and `split_statements` read by it. `SAID` and `_QUOTED_OR_COMMENT` are gone. The end-to-end test converts the sweep's script and writes it inside `run_log().day()` for
  two days.
- **Not as Settled says: `setting_given` doesn't use `without_comments`.** That would take `/*/2026/*/` out of `/data/*/2026/*/part`, and `/* rows */` off `10 /* rows */`, which are kept today. As far as I know Hive 3 takes
  only a `--` outside quotes off a SET line; I had no Hive to run it on. So `shared.set_value_read_from` takes off that alone, and `variables_set_by` uses it too. Without that, `LogicToday.values_set` would have kept a comment it
  cuts today. It mends a preview too, which filled the value's comment and blanks into its Hive.
- `variables_set_by` reads only `SET name=value` as `hive_settings` writes it, so `_logic_of` writes a script's own lines, `set  x = 5`, that way first. Otherwise an unchanged file would be said to have a change of yours.
- Near relations, fixed the same way: a string kept open over a line end by a backslash; an ORC or PARQUET only named in a comment, which became the table's format; the note on `/* ... */ DROP TABLE`; and a Hive variable only
  named in a comment, for which `write()` refused to run (`unset_variables_in`).
- Outside Files: `scheduled_runs.py`'s `step_texts` gives `with_today` each piece apart, as each is sent. A build prints a table's SET lines above its write, and a folder's `/*` there would have hidden CURRENT_DATE in the write
  printed. `example_database/__init__.py` imported `SAID`. Tests are in the test files of each.
- The rows for ticket 75 in `standards.md` name `hive_types.calculated_type` and `hive_types.aggregate_type`, as its Settled does; they are true once 75 is merged.
- Found and left, each there before and none about quotes: a script that sets a variable twice (`a=1`, `b=${a}`, `a=2`) is converted with `a=2` alone, so `b` is 2 where Hive had 1; `SET hive.exec.parallel;`, which only shows a value,
  is converted to one that empties it; a folder with an unquoted `/*` in a SET line stops convert with sqlglot's own TokenError; and `PURGE /* a comment */` after a DROP PARTITION is refused, where `PURGE` alone is read.
- For the whole-suite phase, which writes `tests/snapshot/known.txt`: the Hive of the new tests.
