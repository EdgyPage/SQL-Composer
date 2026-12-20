Beginner reader report for ticket 03 (overwrite=True dropped)

What I read: the diff against ae5b9089 in the worktree .claude/worktrees/t813-03-overwrite. That covers convert's signature and the overwrite paragraph of its docstring in sqlglot_composer/project.py, the new refusal in sqlglot_composer/refusals.py, and the regenerated paragraph in docs/main/examples.html. I ran refuse_overwrite_true to see the message as printed. convert's first line on the cheat sheet did not change. No doc, Copilot file or Example project still names overwrite=True. I did not need CONTEXT.md for this change.

The printed refusal:
  What happened:  project.convert("weekly", ...) was given overwrite=True, which Toolbox 8.13 takes away.
  Why it matters: Since 8.12 you answer each file convert would write over, "overwrite" or "keep", by its path in the Project, so overwrite= is a dict.
  Usual fix:      Paste OVERWRITE = {"all_files": "overwrite"} into the convert notebook's names cell to write over every file. In your own code, give overwrite={"all_files": "overwrite"} instead.
  Opt-out:        none - this one can't be switched off.

STOPS

1. sqlglot_composer/refusals.py:765-767: what= "... was given overwrite=True, which Toolbox 8.13 takes away." and why= "Since 8.12 you answer each file convert would write over ..."
   - What I expected: a reason that matches the version I have, or the one I upgraded from.
   - What confused me: the reader most likely to hit this refusal is someone on main. main is at 8.10 (main:sqlglot_composer/version.txt). There convert takes `overwrite: bool = False`, and its docstring teaches "with overwrite=True it writes over each" (main:sqlglot_composer/project.py:3429). Commit 51ceba01 says main goes from 8.10 straight to 9, so that user never had 8.12 or 8.13. The message tells them they missed a change "since 8.12" and that "8.13" took something away. I checked my version to see whether I had skipped an Upgrade. In this worktree version.txt even says 8.12. The fix itself is clear. The version story around it is not.
   - How long: stuck. I had to look up version.txt and the history before I trusted the fix.

2. sqlglot_composer/refusals.py:766-769: why= "... by its path in the Project, so overwrite= is a dict." then fix= 'Paste OVERWRITE = {"all_files": "overwrite"} ...'
   - What I expected: that the dict's key would be a file path, since the "why" line just said so.
   - What confused me: the fix's only key is "all_files", which is not a path. The message never says "all_files" is a special key meaning every file. I only learned that from the docstring.
   - How long: a reread.

3. sqlglot_composer/refusals.py:763: what= f"{call} was given overwrite=True" (printed as project.convert("weekly", ...) was given overwrite=True)
   - What I expected: in the notebook path (tests/test_run_workflow.py, test_overwrite_true_in_the_convert_notebooks_names_cell_stops_step_1), I typed OVERWRITE = True in the names cell. I expected the message to name that line.
   - What confused me: it names a keyword call I never wrote. The fix does put the notebook paste first, which saved me.
   - How long: a moment.

4. sqlglot_composer/refusals.py, the Opt-out line: "none - this one can't be switched off."
   - What I expected: no Opt-out line at all for a plain wrong-argument TypeError.
   - What confused me: "switched off" made me wonder whether some refusals of a wrong argument can be switched off.
   - How long: a moment.

5. sqlglot_composer/project.py:4016-4018 (the same text is in docs/main/examples.html:4747): "on any conflict `overwrite` doesn't answer, it writes nothing at all, and stops"
   - What I expected: "on any conflict that `overwrite` doesn't answer".
   - What confused me: without "that", I first read "`overwrite` doesn't answer" as its own clause. This text was there before the ticket, but it is the paragraph the ticket edits, and it is now the only place that explains the dict.
   - How long: a reread.

6. sqlglot_composer/project.py:4022-4023: '{"all_files": "overwrite"}, or "keep", answers every file the others don\'t name.'
   - What I expected: an explicit "a key "all_files" ...".
   - What confused me: I had to work out that "the others" means the dict's other keys (file paths), and that "or "keep"" means the value can also be "keep". With the overwrite=True sentence gone, this line is now the only way to say "write over everything". So it carries more weight than before.
   - How long: a reread.

THE THREE COSTLIEST
1. Stop 1 (refusals.py:765-767): the refusal explains itself with 8.12 and 8.13. A main user coming from 8.10, where overwrite=True was the taught way, never had either version, so they check whether they skipped something.
2. Stop 2 (refusals.py:766-769): the "why" says the dict's keys are paths, but the fix's only key is "all_files", which the message never explains.
3. Stop 6 (project.py:4022-4023): "all_files" answers "every file the others don't name". This is now the only line in the docstring for writing over everything, and it takes working out.
