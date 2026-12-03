# Usability scenarios W13 and W14

Type: task
Status: open
Blocked by: 03, 06
Size: S

## Settled

The map's Q29: W13, a converter given the user's state-based script shape (map Q13), with
staging loaded by INSERT INTO in one run and INSERT OVERWRITE in another; W14, a fresh start
after a Conversion given up. Written by `tools/usability_scenario_files.py`; each run only
when the user asks (docs/usability-loop.md), records in `.eval-local/`.
