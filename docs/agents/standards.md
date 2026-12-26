# Standards

What the code reviewer judges on `dev`. It holds what no test can check: anything a test can
hold lives in `pytest`, and isn't spelled out here. One paragraph, at the end of "Simple over
short", only names the rules ruff and `tests/repo/test_standard.py` hold, so the reviewer knows
what to skip. The `code-review` skill reads this file as the repo's coding standards.

## Simple over short

Write the version a reader follows in one pass, even when it takes more lines. Share a function
only when the same job recurs and the function's name says the whole job; otherwise repeat the
plain code. Where fewer lines and plainer code pull apart, plainer wins: the aim is less code to
review that the reviewer understands, not less code.

Which code follows what:

- **Code a user reads and copies** (the Worked examples, the how-tos, the Templates, the Example
  projects' sources) keeps "No abstraction to study first" below, repetition and all.
- **The Toolbox's insides and `tools/`** follow "One way per job" too: a job done in two places
  is done by one function.

ruff (as `pyproject.toml` selects) and `tests/repo/test_standard.py` hold every rule of this
file that a test can: a function body of at most 50 lines, its docstring left out; no
conditional expression inside another; no `next(...)` with a default; a comprehension with one
`for`, at most one `if` and no comprehension inside it; no walrus; a lambda only as a `key=`;
a private function or class at a Toolbox file's top named as no other Toolbox file
names one. `tests/repo/known_breaks.py` held each break known when the rules were turned on;
Toolbox 8.0's refactor emptied it, so any break now fails. What follows here is what only a
reader can judge.

## One way per job

Each recurring job of the Toolbox has one function, in
`sqlglot_composer/sql_builder/core/shared.py` but for the refusal, in
`sqlglot_composer/core/refusals.py`, and Hive's common type, the type a calculation gives and
whether Hive orders a type, in `sqlglot_composer/sql_builder/core/hive_types.py`, which knows
Hive's types, and every place that does the job calls it:

| Job | The one function |
|---|---|
| A list in prose: "a, b and c" | `shared.in_words` |
| A count and its noun: "1 table", "2 tables" | `shared.counted` |
| A word that agrees with a count: "is" or "are", "it" or "them" | `shared.singular_or_plural` |
| A noun with "a" or "an" before it | `shared.with_article` |
| Text cut to a number of characters, ending in … where it was cut | `shared.shortened` |
| A name with its 's, or its ' after an s | `shared.possessive` |
| A value written as Python, for code the Toolbox writes | `shared.python_literal` |
| The same, in a Table reference or its messages, each letter outside ASCII escaped | `shared.escaped_literal` |
| A table's name split into its Database and its table | `shared.split_table_name` |
| The day text writes, as 2026-09-24 or 20260924 does, or None | `shared.day_written` |
| The day a value starts with, as Hive's day functions read one, a time after it left out, or None | `shared.day_read_from` |
| A Hive variable's namespace and name: hivevar:run_day for `${run_day}`, hiveconf:run_day for a bare SET | `shared.name_with_namespace` |
| Each variable in Hive text, however it is spelled | `shared.hive_variables_in` |
| Each variable in Hive text that nothing sets, for a refusal or a printed line | `shared.unset_variables_in` |
| Hive text with each variable's value in its place, as Hive fills it in | `shared.with_variables_filled_in` |
| Where Hive text only says something: a string, a name in backticks, a -- or a /* */ comment | `shared.QUOTED_OR_COMMENT`, alone or first in a longer pattern |
| Hive text with its comments made spaces, every other letter in its place | `shared.without_comments` |
| Hive text with its strings, backticked names and comments made spaces | `shared.without_quoted` |
| The value Hive reads from a SET line, with no blank around it and no -- comment after it | `shared.set_value_read_from` |
| Hive written as an Unchecked expression's text: each brace doubled, a Hive variable as it is | `shared.unchecked_expression_text` |
| One thing or a list of them, as a list: a list's or a tuple's items, or the thing alone | `shared.items_of` |
| A list with its repeats dropped, in order | `list(dict.fromkeys(items))`, Python's own |
| The number Hive reads text as, to compare it with a number, or None | `shared.number_read_from` |
| The whole number Hive 3 narrows text to beside a whole-number column, or None | `shared.whole_number_read_from` |
| Whether text is a number as Java writes one, which Hive 3 asks before it makes an = false | `shared.is_written_as_a_number` |
| The one type Hive 3 gives values together: a CASE's, a COALESCE's, a stacked column's | `hive_types.common_type` |
| The type Hive 3 gives a +, a -, a * or a / of two values, a decimal's digits counted | `hive_types.calculated_type` |
| The type Hive 3 gives a SUM, a MAX or another function that adds rows up | `hive_types.aggregate_type` |
| Whether Hive orders a type's values: every type but an array, a map and a struct | `hive_types.is_ordered` |
| Each text in +, -, *, / or % written as the number Hive 3 reads it as, or NULL | `writing.replace_text_in_arithmetic` |
| Hive read by sqlglot with no warning of a statement it keeps as a Command | `writing.without_sqlglots_warning` |
| SHOW PARTITIONS of a table, a name that is one of Hive's own words quoted | `describe.show_partitions` |
| A refusal, with its four parts | `refusals.refuse` |

A new recurring job gets a row here and its function there, in the same change. Before writing
a helper, look here: "use the table's function" is a finding.

## Names

- A function that only returns a value is named for what it returns: `refusal_text`,
  `kept_and_dropped_rows`, `body_lines`. One that acts (writes a file, sends, refuses, changes
  what it is given) starts with a verb: `write_notebook`, `refuse`, `add_table`.
- A name says what its value is, with no word left to guess: not `_held`, `_said`, `_plain`,
  `_kept` or `_ran`, but what is held, said or kept.
- A prefix means one thing everywhere: `read_` reads a file; `check_` returns nothing and
  refuses on a failure; `is_` and `has_` return a bool.
- Public names keep theirs; renaming one is a ticket's decision ("No new public name without a
  ticket").

## Plain expressions

- `or` and `and` give a bool, but `x or default` where `x` may be None or empty. No test can
  tell a bool from a value, so this one is the reader's.
- A conditional expression a reader must stop to unpick is an `if`, even one the test passes.

## Beginner readability

The Toolbox's user is Python-first and new to SQL. Read every change as they would, on first
contact: a Statement, a docstring, a refusal message. A change passes when they could follow it
without stopping to study it. Some safety complication may stay, if it reads plainly.

A doc a person or Copilot follows step by step, a Copilot file, the README template, a how-to,
the Formula workbook's Steps sheet or a notebook's text cell, is written to
`docs/agents/instruction-rules.md`: steps with a goal, an action and a transition, explicit
if/then decision rules, an output contract, more than one example, and a final self-check.

## Glossary words

Code, docstrings and refusal messages use the words in `CONTEXT.md`, and none of the words it
says to avoid. A new domain word is added to the glossary in the same change, or not used.

## No abstraction to study first

No class hierarchy, decorator, metaclass, registry or other machinery the user has to learn
before they can use a function. A plain function with plain arguments wins over a cleverer
shape, and in code a user copies, even at the cost of some repetition ("Simple over short" says
where the Toolbox's insides share a function instead).

## Type hints

Every function hints each argument (but `self` and `cls`) and its return, `-> None` included:
in the Toolbox first, and in its tools, hooks and tests, and in the code a user reads and copies
(the Worked examples, the how-tos, the Templates and the Example projects' sources). The hints
are there to explain the code, so each one is true and as precise as the code allows. No test
or type checker holds them: the reviewer does.

- Modern built-ins: `list[str]`, `dict[str, int]`, `X | None`, never `Optional`, `List` or
  `Union`. A container names what it holds: `list[Column]`, not `list`.
- Plain types only: no TypeVar, Protocol, overload, Generic, ParamSpec or type alias, which are
  machinery to study first. `Callable`, `Iterator` and their like come from `collections.abc`.
- `*args` and `**kwargs` hint the type of one item: `*columns: Column | str`.
- A function that never returns, as a refusal doesn't, is `-> NoReturn`.
- `object` only where any value is fine, or for the user's value as given, which a private
  helper checks itself; once it is checked, the code hints the checked type.
- A public function hints what the user should pass, by its public name where it has one:
  `help()` shows the signature to the beginner.
- Code a user copies names only public names, imported from `sqlglot_composer` itself, and has
  no `from __future__ import annotations`.
- An import used only by a hint goes under `if TYPE_CHECKING:` only to break an import cycle or
  to keep the Toolbox's import order, with a comment saying which. In the Toolbox, sqlglot's
  types are named only in the files that may import it, `tools/toolbox_registry.py`'s
  `LIBRARY_FILES`: `sqlglot_composer/sql_builder/core/writing.py`,
  `sqlglot_composer/sql_builder/core/engine.py`, `sqlglot_composer/core/compared_hive.py`, which
  compares two queries, and `sqlglot_composer/onboarding/converting.py`,
  and since 8.9 `sqlglot_composer/sql_builder/workbooks/hive.py`,
  `sqlglot_composer/sql_builder/workbooks/formulas.py`,
  `sqlglot_composer/sql_builder/workbooks/power_query.py`,
  `sqlglot_composer/sql_builder/workbooks/totals.py` and
  `sqlglot_composer/sql_builder/workbooks/pivot_hive.py`, which write a Formula workbook's Hive,
  `sqlglot_composer/sql_builder/core/lean_hive.py`, which keeps any query's CTEs lean,
  `sqlglot_composer/onboarding/pivot_filters.py`, which reads the Pivot filters Hive marks, and
  `sqlglot_composer/sql_builder/hive_executor.py` and
  `sqlglot_composer/sql_builder/workbooks/check.py`, which run Hive on sqlglot's executor on
  this computer, for the Workbook check, and since 9
  `sqlglot_composer/sql_builder/workbooks/builder_answers.py`, which answers SQL Builder,
  and the `hive_*.py` files of `sqlglot_composer/sql_builder/` that `LIBRARY_FILES` names, which
  read someone's SQL as shapes.

## HTML pages

The Toolbox's pages are written to the same care as its Python (Toolbox 8.7, ticket 04). The
user's words: "maintain good code conventions for the html pages ... add coding guidelines for
the html that we have for python". Today the module builds each lineage page, the Workflows
overview and the Example projects page; `docs/main/how_to.html` and `docs/main/examples.html`
(main's `docs/`), which `tools/how_to_page.py` and `tools/example_gallery.py` write, aren't
under it yet, and a new page is built from it.

- **One page module.** Each page it builds comes from
  `sqlglot_composer/sql_builder/html_page.py`'s `page`, from its colour tokens, its base CSS and
  each kind's CSS. A page adds its own CSS and script as pieces after the module's, and takes
  what another page needs too from the module: a piece two pages need moves into the module,
  extended there, never copied into a second page.
- **Colours only through named tokens.** A colour is written once, in the module's `COLOURS`;
  CSS names it as `var(--name)`, and the legend's swatches are made from `KINDS`, which names
  tokens. A new kind of box is a row of `KINDS`; a palette change is an edit to `COLOURS`
  alone. A page's Markdown twin has no colour, and no drawing.
- **The HTML page is the full view.** A page's Markdown twin is its text alone; whatever the
  Markdown says, the page says too. A section both show is a `Part`, written to the page by
  the module's `panel` and to the Markdown by `part_markdown`, never written twice.
- **No inline `style=`.** A look is a class and a CSS rule. A script may set a size it works
  out, through `element.style`, but never a colour.
- **A notebook's output.** What SQL Builder shows as HTML takes the module's tokens, boxes and
  legend too, its CSS held to its own output by `scoped_style`, and holds no script.
- **Offline.** A page loads nothing from outside its own file: no font, script, stylesheet or
  image fetched, as ADR 0004 asks of everything the Toolbox writes.
- **Text escaped.** Every text a page shows from the user's code or the warehouse goes through
  `html.escape`, or the module's `script_json` inside a `<script>`; a script escapes what it
  writes into markup with `escapeHtml`.
- **No build step.** A script is plain JavaScript a browser runs as written: no library, no
  bundler, no framework, nothing to install. Of this file's other rules, "Names" and "One way
  per job" hold for it: a function is named for what it returns or does, and a job two pages'
  scripts do is one function in the module's `DRAWING_SCRIPT` or `PANEL_SCRIPT`. The limits
  ruff and `tests/repo/test_standard.py` hold on Python don't reach it.
- **Plain words.** What a page says to the user is as plain as the Python's messages, in the
  glossary's words ("Beginner readability", "Glossary words").

`tests/test_html_page.py` holds what a test can, for the pages the module builds: no colour
outside the token table, no `style=`, each page passing the offline policy, each coming from
the one module, and each line of a page's Markdown being on its HTML page too; and of the
colours, a box's text readable on every kind's fill (WCAG AA, 4.5:1), no two kinds on one
page sharing a colour, and the loops' red used for nothing else. What is left here is the
reader's.

## No new public name without a ticket

The Toolbox's public names are decided in the tracker. A change that adds, removes or renames
one points at the ticket that decided it.

## A Formula workbook's two paths say the same

A Formula workbook converts two ways, by Copilot loaded with the Excel files (15, 11, 12; 23
for a total; 20 for a PivotTable and 24 for its Pivot filters) and by the Toolbox's code, and
neither is the other's reference (ADR 0016). So a rule changes in the code and in its Copilot
file in one commit: the code, the rule's line, and the test of the code named for its ID.
`tests/repo/test_rules_tied_to_tests.py` holds that every rule ID has a test naming it and every
ID a test names is a file's; the reviewer judges that the code and the line give the same Hive.
A change to one path alone, or a line that says less than the code does, is a finding.

## Nothing reaches the network

A new entry in `ALLOWED`, in `tools/offline_policy.py`, gives its reason and has the user's OK,
asked for in the session or the ticket (ADR 0004). A change that adds an entry without both
fails review, however local the site looks.
