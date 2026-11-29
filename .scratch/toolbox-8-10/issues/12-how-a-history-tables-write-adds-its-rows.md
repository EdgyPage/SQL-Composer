# How a History table's write adds its rows, and the New-rows write

Type: task
Status: open
Blocked by: -
Size: L

## Question

The user, 2026-11-28: the systems their scripts come from "assume the slect statements are
being merged in to a shard of a database that grows with time and automatically removes
duplicates", which the final output's Hive never says. Today a History table's write appends
(`INSERT INTO`) or replaces a Partition, and the Key check reads only the rows written, so
nothing drops a row the table holds already. Settled in the map's "Final queries" (rounds 1
to 4, 2026-11-28); CONTEXT.md's **New-rows write** and **History table**.

## Settled

1. **Duplicates are identical rows** (round 1, Q1, answer c): a row identical to one the table
   holds is left out; a row with the same Key and other values is a new row.
2. **A Decision of every History table**, `"write"`: `"append"`, `"replace_partition"` or
   `"new_rows"` (round 2, Q6, Q11), answered in a Workflow's decisions cell as `"kind"` is,
   under a table or `all_tables`. Proposed from the Hive: `INSERT INTO` append, a Partition
   overwrite (a value given or dynamic) replace_partition; a Final query's table (ticket 11)
   History with `new_rows` (round 2, Q10), its reason "a Final query's rows are stored outside
   the script, as a table that grows". A Rebuilt table has no `write` line, as it has no Seed.
   `new_table` answers it too.
3. **Within one write**, a second copy of a row is left out too (round 2, Q7); NULLs match NULLs
   (round 2, Q8). The Seed copies the Original as it is.
4. **The Key** (round 2, Q9): every column is proposed for a `new_rows` table, the only Key it is
   sure to keep; the user may answer a narrower one, checked on the rows each write adds, as
   every Key is today.
5. **The Hive** (round 4, Q19), one `INSERT INTO`, each piece read once:

   ```sql
   INSERT INTO TABLE mart_dev.x PARTITION (dt)
   SELECT new_rows.* FROM (SELECT DISTINCT ... ) new_rows
   LEFT JOIN (SELECT DISTINCT <every column>, TRUE AS held FROM mart_dev.x) x
     ON new_rows.dt = x.dt AND new_rows.a <=> x.a AND ...
   WHERE x.held IS NULL
   ```

   Partition columns matched with `=`, so Tez's dynamic partition pruning reads only the
   Partitions the new rows land in; every other column with `<=>`. A static Partition value
   filters the held side by it.
6. **The Python** (round 4, Q20): `INSERT_INTO(mart.x, partition={...}, only_new_rows=True)` in
   the Table notebook's `write()`; the `"new_rows"` answer writes it.
7. **A Warning on a table with no Partition** (round 2, Q12): each write reads the whole table,
   which grows; its opt-out on the call, as every Warning has.

## Done when

- `INSERT_INTO(..., only_new_rows=True)` writes the Hive above; on the Example database a second
  write of the same rows adds none, a row differing in one column is added, rows with NULLs
  aren't added twice, and a duplicate within one write is stored once.
- The `write` Decision is proposed from each write shape above, accepted as 8.5's proposals are,
  answered again to change it, offered once under `all_tables`; write_decisions refuses an
  answer that isn't one of the three and one for a Rebuilt table, and promote refuses a
  History table whose write is open.
- The Key proposal and the no-Partition Warning, each with its test.
- **Tests**: the builders' tests for the Hive and the Warning; the convert and new_table
  journeys on the stand-in warehouse for the proposals and answers (as ticket 04's are).
- CONTEXT.md (already holds **New-rows write**, 2026-11-28); `INSERT_INTO`'s docstring and the
  decisions cell's comment name the answer; how-to 33's DECISIONS show it. The beginner reader
  runs in ticket 14.
