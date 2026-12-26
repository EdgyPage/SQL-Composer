# The messy Upgrade, after: the first round replayed, and a new one

Type: task
Status: resolved
Blocked by: 72, 73, 74, 75, 76, 77, 78, 79, 80, 81, 84, 85, 86, 87, 88, 89, 90
Size: L

## Question

The second round, on the code tickets 72 to 87 leave: every script of the first round replayed,
what broke and what held; then new testers, told nothing of the first round, make new messy
Projects. Then the whole suite, the drift review, the push and CI.

## Done when

- No fault that stops an unattended run, changes its rows or loses a file is left open.

## Comments

### The second round (2026-12-25, on e9e115ed)

Two testers replayed the first round and three new ones, told nothing of it, attacked: a year of
one team's Project lived through an Upgrade midweek, a scheduler's side of production, and the day
after. Each finding was run again by one who tried to refute it.

- **The replay.** Runs and process: 41 findings, 30 gone, 9 told with a step that works, 2 minor ones
  left; 210 runs compared, 184 the same, and the 26 that differed told, or explained. Tables: of 17
  findings 11 gone and the rest told; no wrong rows came back.
- **The new testers.** 31 findings in all, 29 of them real and 12 more found while refuting: tickets
  91, 92 and 93.
- A fourth new tester, on conversions (on 31b5c60e): the Upgrade came through whole, 83 warehouse tables
  the same over four nights. 12 findings, all real, and 6 more found while refuting, nearly all in what
  convert has misread since 8.10: ticket 94.
- What is fixed is checked by replaying these scripts, not by a third round.

### The fixes, replayed (2026-12-26, on 1afab4df)

Two testers ran the scripts of both rounds against tickets 84 to 93, and the beginner reader read
the new words and one upgraded Project's checklist. Another then ran each finding again, to refute it.

- **The first round:** 78 faults, 55 gone and 23 told with a step that works; none is still there. 221
  runs compared, 191 the same, and the 30 that differ told or explained. 87 new runs: 81 the same.
- **The second round:** 41 faults, 10 gone, 30 told with a step that works. The one left, a day set through
  `logic.write.__globals__`, is a form 8.10 never showed, and stays.
- **18 findings, 12 real, all fixed here, each with a test where a test can hold it:**
  - Wrong rows: a table whose function loads another with `project.load(...)` wrote the first call's
    day again. The Upgrade had made that load an import. It now stays as it was (ADR 0022).
  - The Table notebook box had the user write `logic.DAY = ...` in place of `DAY = ...`, so a cell that
    gives its own day to a function wrote the file's day. It now keeps the line, and names what the logic
    took from a Building block too.
  - How-to 31's step for the loop: a fixed day in `run_values=` is the loop's day there, and
    `last_day = RUN_DATE or today()`, as RUN_DATE alone stops a night with no date passed.
  - `project.check()` called the Toolbox folder's own `.gitignore` missing, in every Project.
  - Words: a table the Upgrade couldn't compare has a box, with the call that prints its Hive;
    `project.upgrade()` says where to find a version that is gone; `check()` before `connect(...)` no longer
    says to fix a file that is right; `git add -f` is run in the Project the commit came from; the `.h5`
    box; the box for a pattern of `.hql` files; and a run a box names isn't said to run as it is.
- Conversions were replayed on ticket 94's tree, below.

### The last fixes, replayed (2026-12-26, on 8ec19efb and 468b8933)

About 110 runs over 30 small 8.10 Projects, made to break the load that stays: every one sends 8.10's Hive
but for a load in a lambda, fixed since. Eight findings, 6 real, all fixed, each with a test:

- **A run made before 9 sent an unanswered Script tag.** A converted table made again waits for its
  answers, and that night's `project.load(...).write()` matched no row and left it empty, with exit 0. The
  load's create() and write() now refuse, as a run made in 9 does.
- `remove()` refuses a table that another table's function loads by name.
- Two threads of a run no longer load tables at the same moment, which stopped it.
- `promote()` names a table the copy loads by name that has no prod copy yet.
- Left as they are: a table that never worked that another's function loads, as the Upgrade can't tell that
  the function is never called; and two tables that load each other as their files are read. Both stop
  the Upgrade with nothing changed, and name the line.

