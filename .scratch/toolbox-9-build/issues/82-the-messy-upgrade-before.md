# The messy Upgrade, before: what a year of hurried use breaks

Type: task
Status: open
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
