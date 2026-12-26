# A reserved name, quoted where a name is written

Type: task
Status: resolved
Blocked by: 76, 79
Size: M

## Question

From the architecture sweep of 2026-12-25: three readers proposed 24 refactors, a sceptic ran
each one's evidence and kept twelve. The user asked for the sweep before 9.0 is exported.

## Settled

**The fault.** Confirmed. A table called user, kept as Hive, gets CREATE ... mart_dev.`user` and
then INSERT OVERWRITE TABLE mart_dev.user, which Hive refuses. The failure is loud and the name
rare, but the user can't try it at work. _name_hive already does this job for a leading
underscore, so the rule belongs there. It touches every line of Hive written, so it goes last
and alone.

**The change.** Tests first: the conversion above, a partition column called date, and a SET
line, which must not change. Then _name_hive also quotes a name whose capitals are in
HIVE_RESERVED, except inside an exp.Set. Because it tests that list and not plain_name, a <...>
stays bare. Delete with_reserved_names_quoted and its two calls, and the quoted= choice in
power_query. Keep identifier's quoting for names that aren't plain words. Read every line that
changes in the Hive corpus and the snapshots, at sqlglot's pin and at the newest version tested.
If a struct's field named with a reserved word changes, leave types out.

**The evidence, as run.** onboarding.convert("user", "SELECT job_id, team FROM ops.runs LATERAL
VIEW EXPLODE(tags) t AS s") wrote "CREATE EXTERNAL TABLE IF NOT EXISTS mart_dev.`user` (" and
then "INSERT OVERWRITE TABLE mart_dev.user SELECT ...". A query that converts fully, saved as
`date` or `order`, came out quoted in both.

I tried the change in memory, with _name_hive also quoting any name in HIVE_RESERVED, over the
repo's 164 .hql files (407 statements). 19 statements changed, each a SET line's own name
(hive.exec.dynamic.partition). The failing case came out as mart_dev.`user`.

## Done when

- Each fault above has a test that failed first and passes now.
- Every table file, notebook and Scheduled run a user has works as before; no public name changes.
- `CHANGES.md` says, in plain words, what a user would notice.

## Files

- sqlglot_composer/sql_builder/core/writing.py:79 (_name_hive), :332 (name_in_hive);
  sqlglot_composer/sql_builder/hive_formulas.py:32 (with_reserved_names_quoted), called at
  hive_reader.py:314 and hive_rows.py:118; sqlglot_composer/sql_builder/workbooks/formulas.py:286
  (identifier); sqlglot_composer/sql_builder/workbooks/power_query.py:1635;
  sqlglot_composer/onboarding/converting.py:3939, :4302 (exp.to_table)

## Comments

- For each phase (coordinator, 2026-12-25): the claims were run before tickets 74 to 79, 87 and 88
  changed these files, so check each first; line numbers have moved. The user can't test at work: a
  name that needs no quotes must come out as it does now, in every kind of statement. The Upgrade's
  proof (`upgrade_proof.py`) builds a table's Hive before and after with this same writer, so quoting
  can't stop an Upgrade; the Lineage state must not show a change for it either.
- Tests phase, 2026-12-25. The fault still holds after 74 to 79, 87 and 88. `tests/test_names_hive_reserves.py` pins it at two
  seams: `onboarding.convert` and `convert_workbook`, read in the exported .hql, and `sql_text(read_hive(..))`, one case for each
  kind of statement. 24 cases fail for the missing backticks, the same on sqlglot 30.23.0 and 30.34.0. Two were found by running,
  written bare by the Toolbox from Hive or a workbook that had no fault: `PARTITION(date = ..)` of a Pivot filter's batch, and
  `AS end` of a view read by its own name. **22 pass today on purpose, and must still**: the same statements with plain names, a
  SET line, a function or value such as DATE(dt), a type, Read SQL on bare names, and the Lineage state.
  For the implementation, tried in memory: Settled's rule passes every case but two that need more. A struct's field inside a type
  does change (`STRUCT<`user`: STRING>`), so leave out what stands in an `exp.DataType`. And
  `test_the_lineage_state_shows_no_change_for_the_backticks` breaks, as `unchecked_column("{owners}[0].user", ..)` is written with
  the same writer in `lineage/effective_logic.py` (`_expression_text`), which isn't in Files: the own logic must stay as it was
  recorded, while the table's Hive gets its backticks. With that rule in memory, 29 nearby test files (convert, compare, workbook,
  SQL Builder, corpus and lineage among them) had no failure but the snapshot's "doesn't know".
- Implementation phase, 2026-12-25. `_name_hive` quotes a word of `HIVE_RESERVED` too, but in a SET line or inside a type
  (`_needs_backticks`, writing.py); `with_reserved_names_quoted` and its two calls are gone, and power_query names its alias with
  `name_in_hive`. `identifier`, `name_in_hive` and converting.py needed no change. The choice left open, the Lineage state, is settled
  in writing.py, so `effective_logic.py` is untouched: `hive_text`, a part of a Statement on its own, which the Lineage state, its
  pages and the messages show, writes a bare reserved word as it was given (`_text_as_given`), and `hive_statement` and `sql_text`,
  which write what is sent, add the backticks. A `hive_function` call reads its own Hive back, so it is written as given there too:
  the tests' table now has a second column for that, its recorded row made by the code before this ticket. Each word of
  `HIVE_RESERVED` in 26 places of a statement, and every .hql file in git, written before and after: only backticks differ, none in a
  SET line, a type or a .hql file.
- Review fixes, 2026-12-25. Standards: `_needs_backticks` is now `_writer_adds_backticks`, its docstring naming each reserved word
  that stays bare; `_text_as_given` is `_hive_with_reserved_words_as_given` (not `_hive_adding_no_backticks`, as it still quotes `_c0`),
  and its mark `_STAYS_BARE`. `CHANGES.md` says "in the Hive the Toolbox sends or exports", and where the name can still show bare.
  Spec: the lines that change, read at 30.23.0 and at 30.34.0. The Hive corpus: none, both goldens pass whole. The snapshots: 29 test
  files (convert but `test_convert_made_scripts.py`, workbook, SQL Builder, lineage, statements), run on the code before this ticket and
  after it, each text the recorder keeps compared. The same 402 Hive texts change at each version, and no message, printed text, report
  or row; 400 only gain backticks round a reserved word, most of them `database` of SQL Builder's checks. The other 2 are one query of
  `test_a_name_that_is_one_of_hives_own_words_is_in_backticks`: SQL Builder drew it as a Join and a Filter where its names were
  reserved, and now keeps it as one SELECT, as it already did with plain names. The snapshots don't know the new texts yet: the
  whole-suite phase writes them, and reads the files not named here. The finding that no test was loosened asks for nothing.

## Answer

A name that is one of Hive's own words, such as `user` or `date`, is now put in backticks in the one place each name of a Statement is written, `_name_hive` in `sql_builder/core/writing.py`, so
`convert` gives a table called `user` its backticks in the INSERT as in the CREATE. A SET line's own name and a field inside a type stay as they were. `with_reserved_names_quoted`, its two calls and
`power_query`'s own choice of quotes are gone.
Two things differ from Settled. A struct's field in a type did change, so types are left out, as Settled said to. And `hive_text`, which writes a part of a Statement for the Lineage state, its pages and
the messages, keeps such a word as the user gave it in an Unchecked expression, so the Lineage state shows no change; a message or lineage page may so still show one bare, as `CHANGES.md` says.

Done when:

- **Each fault has a test that failed first and passes now:** holds, in `tests/test_names_hive_reserves.py`: 24 cases failed first, and all 46 pass at sqlglot 30.23.0 and at 30.34.0, but for the
  snapshot's check.
- **Every table file, notebook and Scheduled run works as before; no public name changes:** waits on the whole suite, which runs once, after this wave is merged. `public.py` is unchanged, the tests near
  the change pass, and no .hql file in git changes.
- **`CHANGES.md` says what a user would notice:** holds.

Waiting, beside that:

- The whole-suite run writes `tests/snapshot/known.txt` and `known-30.34.0.txt`: until then each of this ticket's 46 tests, and others whose Hive gained backticks, ends in "doesn't know". The 402 texts
  that change in 29 test files were read at both versions; those of the other files, `test_convert_made_scripts.py` among them, are still to be read as the snapshots are written.
- No beginner reader has run: no public name, docstring of one or refusal changed, only the backticks in the Hive shown.
