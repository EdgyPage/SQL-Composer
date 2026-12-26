# The messy Upgrade, after: the first round replayed, and a new one

Type: task
Status: open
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
