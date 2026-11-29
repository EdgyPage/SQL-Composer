# A Partition picked for a Final query's table

Type: task
Status: open
Blocked by: 16
Size: M

## Question

A Final query's table comes from a SELECT, so it has no Partition: its New-rows write reads the
whole table each build and gives the WholeTableReadWarning, and its Seed copies the Original
whole, as the Seed's limit has no Partition to limit by (tickets 12 to 14's Answers). The user,
2026-11-29, asked whether convert should propose the Original's Partition: "allow users to pick
a column to partition on. I can add or edit in a date from an upsteam join."

## Settled

1. **A Decision of a Final query's table**, `"partition": "dt"` (or a list of column names, in
   order), in the convert notebook's decisions cell: the user picks it. Optional, so it blocks
   nothing; unanswered, the table stays unpartitioned as today, with its Warning.
2. **Any column the Final query gives**, including one the user adds or edits into the Final
   query's logic, such as a date from an upstream join. The step refuses a name the query
   doesn't give, naming the columns it does.
3. **Proposed** only where a named Original (ticket 13) is partitioned by columns the query
   gives: those, in the Original's order, made and marked `# proposed`, as a Key from a query
   is, so accepting it is pasting it. Otherwise nothing is proposed, and nothing is open.
4. **What answering does**: the Table reference's partition columns and the Table notebook's
   write() take the Partition, the partition columns moved last in the write's columns as Hive
   needs; the Seed's limit is proposed from the partition column again (ticket 05's rule, a
   date column giving `{"months": 1}`); the New-rows write no longer warns. The Original's
   column-order check (ticket 13) reads the columns in this order, so a dt-partitioned
   Original matches.
5. **Answered after the table is created**: refused while the dev table exists, saying to
   drop it with the convert step's remake (or remove_table and convert again), as Hive can't
   repartition a table in place.

## Done when

- Answering `partition` gives the Table reference, write() and the Seed's limit as above; the
  WholeTableReadWarning is gone; answering again changes it; no answer keeps today's table.
- The proposal from a partitioned Original, and none without one.
- The refusals: a column the query doesn't give, and an answer once the dev table exists.
- **Tests**: through the convert Workflow's journey on its stand-in warehouse or the Example
  database, as `tests/test_final_queries.py` does; the Seed limited by the picked column.
- How-to 09's "A long script ending in a Final query" teaches the answer in place of the
  partition-by-hand paragraph; Copilot file 13 names it (within 9,000 characters, its changed
  tasks asked again); CHANGES.md's 8.10; the decisions cell's comment and write_decisions'
  docstring. The beginner reader runs over these texts.
