# A reserved name, quoted where a name is written

Type: task
Status: open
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
