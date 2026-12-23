# 9's own words, and the raise

Type: task
Status: open
Blocked by: 49
Size: M
User-facing: yes

## Question

What messages and docstrings still say of 8.x, and the version.

## Settled

O8 and H10 of the [review](../reports/review-of-waves-7-to-14.md); D3 of the [audit](../reports/audit-of-the-old-shell/checked.md).

## Done when

- Every call a message, docstring, page or notebook names exists in 9: a test reads them all.
- The raise to 9.0 asked of the user before `sqlglot_composer/version.txt` changes; then it reads 9.0,
  every generated file written again, and `tests/test_upgrades.py` holds the step.
- The code review and the beginner reader run over tickets 28, 49 and 50 as one.

## Files

- `sqlglot_composer/`
- `sqlglot_composer/version.txt`
- `docs/main/`

## Comments
