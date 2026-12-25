# Quotes and comments in Hive read in one place

Type: task
Status: open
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
