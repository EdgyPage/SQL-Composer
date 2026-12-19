# Copilot changes only what's asked, briefly, and keeps what worked

Type: task
Status: open
Blocked by: 03, 04
Size: M
User-facing: yes

## Question

Behaviors 4, 6 and 7 of map Q5: rewriting code not asked about, long explanations, and a fix
that breaks what worked (map Q18 to Q20). "Don't suffocate the model" (8.11's ticket 11)
still holds: these steer what Copilot hands back, not how it thinks.

## Settled

In `_always.txt`, so every file holds them:

- **Only what's asked**: give back only the cells the change touches, every other line as the
  user had it; never rename, reorder or restyle what the request didn't name.
- **Brief**: code first, then at most three sentences, only what the user must do or decide;
  no tour of the code. A12's step list stands apart.
- **Keeps what worked**: on a refusal or correction, change only what it names; recheck each
  Self-check line the last reply met.

## Done when

- The Only what's asked, Brief and Keeps what worked tasks of 03, dev and held-out, pass in
  arm C; every other task still passes.
- Each rule names the baseline task that failed without it.

## Files

- `tools/copilot_sources/_always.txt`, `00_start_here.txt`.
- `copilot/`: written again.

## Comments
