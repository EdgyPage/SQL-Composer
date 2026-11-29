## Beginner-reader report, ticket 16: the rewritten Final-query and write texts

Read at 6882dd2e with ticket 16's working tree (2026-11-29), on the newest Opus, read-only. It
ran `help(INSERT_INTO)` and two variants of its own: a New-rows write with `partition={"dt":
...}`, and the same write into a partitioned table and into one with no Partition, to see which
warns. It looked up CONTEXT.md twice (Upgrade and Seed; Plan, Final query and Original), each
counted as a stop, and read mart.budget_overruns' notebook to check what its Table reference
claims.

**What it read:** the decisions cell's comment (`DECISIONS_CELL` in
`sqlglot_composer/workflows.py`, the same in the starter Example project's convert notebook);
`INSERT_INTO`'s docstring; `write_decisions`' "keep" paragraph; the "original" refusal for a
table no Final query made (`_unmatched_original`); the intermediate Example project's
`references/mart__budget_overruns.py`; how-to 34's "What each line says"; and CHANGES.md's
8.10 bullets "Each History table gets its write" and "How a History table's write adds its
rows".

## The earlier report's stops (reports/14-beginner-reader.md)

- **Gone:** 1, 2, 3, 4, 6 (within INSERT_INTO itself), 7, 8, 10 and 18.
- **Answered, a smaller stop left:** 9 (E below) and 20 (H, I).
- **Partly standing:** 19 (I, J).

## Stops

- **A.** CHANGES.md's "partition the table by a column its rows give, such as dt, to end it",
  and the WholeTableReadWarning's fix (`refusals.py`), "each write then reads only the
  Partitions its rows land in", against INSERT_INTO's new "whether Hive reads only the
  Partitions the new rows land in ... is for its Plan to say". It ran a partitioned table with
  no `partition=`: no Warning, and no WHERE on the held side. Two texts promised what the third
  now says may not hold. *Stuck.*
- **B.** INSERT_INTO, "check it with run_query(explain(s), query)": `s` appears nowhere in the
  example; it opened `help(explain)`, and looked up Plan. *Moment.*
- **C.** INSERT_INTO, "each run once, by its Key, run_id": reads as if the Key drops the
  repeats, where the SELECT_DISTINCT does, and the paragraph above says the Key is only
  checked. *Moment.*
- **D.** INSERT_INTO, "Hive reads each piece once: its rows, each once": two "once"s meaning two
  things. The next sentence, on TRUE AS held, makes the anti-join clear. *Moment.*
- **E.** write_decisions, "the step's run with "keep": True makes the table again, and its next
  run, once, writes them": it answers the old question (two runs), but "its next run, once" and
  which step took a reread. *Moment.*
- **F.** The "original" refusal, "compared with what its script writes, the table its statement
  writes, or a query alone's rows": a list of three, or one and two examples? "A query alone"
  unmet so far; and no next step (take "original" out). *Reread.*
- **G.** The decisions cell, "the answer writes only_new_rows=True into the INSERT_INTO of its
  write()": a table proposed replace_partition has an INSERT_OVERWRITE. *Moment.*
- **H.** The decisions cell, "batch.md lists that query as Hive again": why "again", on first
  contact? *Moment.*
- **I.** mart.budget_overruns' docstring: "write" meaning both write() and each of its writes;
  "a region written alone" not saying how (found by editing REGIONS in the notebook). Then the
  real stall: if each write() replaces both regions whole, what past rows could its Seed load
  that the first write wouldn't replace? The glossary's Seed ("its own write for each past
  Partition") made a region-partitioned table harder to picture. *Stuck.*
- **J.** mart.budget_overruns' SEED line: "the Upgrade to 8.10 asked it" fixes the
  project.upgrade() wording, but the docstring still says project.new_table wrote the file;
  only how-to 34's last bullet ("written before 8.10") reconciled them. "one of other values,
  such as a region, takes its values to load, or every Partition" needed two reads; and that
  closing the TODO means answering `"seed": {}`, though `{}` is written already. *Reread.*
- **K.** mart.budget_overruns' KIND reason "replaces one Partition" against its WRITE reason
  "replaces each Partition it writes": one or each? *Moment.*
- **L.** The SEED comment, "a value, that value or later": for region = "eu", what is later?
  *Moment.*
- **M.** How-to 34, "A line's comment says which of three it is": the three answered forms are
  clear now (stop 18 gone), but "proposed" is in every state; it settled on "the first word
  after # decides". *Moment.*
- **N.** CHANGES.md, "proposed from its write() and written in as answered, as write() does it
  already", and "as for a logic that stops": a write() that raises? *Reread.*
- **O.** CHANGES.md, "as one converted before 8.10": the Example project's one case,
  mart.budget_overruns, was made with new_table, so are those asked too? *Moment.*

## The three costliest

1. A: three texts at odds on whether a partitioned table's New-rows write reads only the
   Partitions its rows land in, the one thing a user acts on.
2. I: mart.budget_overruns argued History, which raises what its Seed loads that its first
   write() won't replace.
3. J: the SEED TODO beside the docstring's "project.new_table wrote this file", and its clause
   on other values.

## What ticket 16 changed on it (clear errors only)

- A: the Warning's fix, CONTEXT.md's New-rows write, how-to 09's sentence, CHANGES.md and
  `tests/test_new_rows_write.py`'s docstring now say only what INSERT_INTO says: a Partition
  named with partition={...} is read alone; filled from the rows, whether Hive reads only those
  it lands in is for its Plan to say (ticket 17 researches it).
- B: "run_query(explain(statement(...)), query)", explain of the same Statement.
- C: "each run once, as SELECT_DISTINCT keeps it; its Key, run_id, is checked as above".
- D: "Its Hive reads each table once: the rows it adds, each row once".
- E: "run the convert notebook's step that writes the answers once with "keep": True, which
  makes the table again, then once more, which writes them".
- F: "compared with the table its statement writes, or, for a query alone, with its query's
  rows, so take "original" out of its answer".
- G: "the answer rewrites its write() to call INSERT_INTO with only_new_rows=True".
- H: "lists that query as Hive instead".
- I (its first half): "each INSERT OVERWRITE its write() gives replaces one region's Partition
  and keeps the other regions', so a write() of one region alone, with REGIONS naming only it,
  leaves the others' rows as they were".
- J (its clause): the SEED's reason is now "the Upgrade to 8.10 added this SEED, reading no
  Partitions, so nothing says which partition column, if any, holds dates, as the months form
  needs; a partition column of other values, such as a region, is answered with the values to
  load, or every Partition".
- N (its first half) and O: "since write() does it already"; "as one written before 8.10,
  converted or made with new_table, whose write doesn't read itself".

Left for the user: I's question of what a region-partitioned History table's Seed loads; J's
"project.new_table wrote this file" beside the Upgrade's SEED, and closing a TODO whose value
is already `{}`; K, L and M; and N's "a logic that stops".
