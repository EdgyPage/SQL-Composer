# The messy Upgrade, before: what a year of hurried use breaks

Type: task
Status: resolved
Blocked by: nothing
Size: L

## Question

The user, 2026-12-25: "Do an adversarial review of upgrading a sloppy 8.10 repo with scheduled
runs and tabes and references in use in production and look for any conversion issues or issues
that make scripts unrunable", and "one before and after the changes". Four testers each make a
messy Project with 8.10 as main ships it, run it, upgrade it to 9.0, run it again and compare
the Hive and the rows: Scheduled runs, tables and references, converted tables, and the Upgrade
itself; another refutes what they found. Each fault that stands is fixed here, tests first.

## Done when

- No fault that stops an unattended run, changes its rows or loses a file is left open.

## Comments

### The round (2026-12-25, on 8179ff3a)

Four testers made messy Projects with 8.10 as main ships it: Scheduled runs (some 70
runs), tables and references, 156 converted scripts, and the Upgrade and what surrounds it. Each
Project ran before and after, its Hive and its rows compared. Two more refuted what they could.

63 findings: 58 are in tickets 84 (Scheduled runs), 85 (tables that give other Hive), 86 (what stops
the Upgrade) and 87 (converted tables). Three repeat what ticket 72 or 86 settles, and two were
refuted: a count of 0 where the script gives NULL, which convert says, and `project.check()` on a
Project whose version file is gone, as `project.upgrade()` says it. 11 more were found while
refuting, and are in the same tickets. 74 things tried came through right.

A tidy 8.10 Project upgrades and runs as it did. A messy one may write other rows or stop the next
morning with nothing said, so 9.0 is not to be exported until these are fixed.
