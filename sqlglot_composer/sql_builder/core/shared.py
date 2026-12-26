"""The functions many of the Toolbox's files share, one for each job they all do.

docs/agents/standards.md's "One way per job" lists each job and its function here; every place
that does the job calls it. Nothing here is a public name, and nothing here imports another of
the Toolbox's files, so any of them may import it.
"""

from __future__ import annotations

import datetime
import json
import re
from collections.abc import Collection, Mapping

# A Hive variable, such as ${hivevar:run_day}, which Hive fills in from a SET line sent first.
# In an Unchecked expression's text it is Hive, never a {name} placeholder, written as it is or
# with its braces doubled, ${{hivevar:run_day}}, as the Conversion wrote it before 8.4: the
# variable's name, hivevar:run_day, is group 1 when they are doubled and group 2 when not.
HIVE_VARIABLE = re.compile(r"\$\{\{([^{}]+)\}\}|\$\{([^{}]+)\}")
# A string in either kind of quotes, or a name in backticks; one that never closes runs to the
# end of the text.
_QUOTED = (r"""'(?:[^'\\]|\\[\s\S])*(?:'|\Z)|"(?:[^"\\]|\\[\s\S])*(?:"|\Z)"""
           r"""|`(?:[^`]|``)*(?:`|\Z)""")
# What Hive text says, as opposed to what it does: a string, a name in backticks, or a comment,
# -- or /* */, the one named group. Whichever starts first is matched first, as Hive reads it,
# so an apostrophe in a comment opens no string. It needs no flag, so a pattern that looks for
# a word outside them can hold it as its first choice.
QUOTED_OR_COMMENT = re.compile(
    rf"{_QUOTED}|(?P<comment>--[^\n]*|/\*[\s\S]*?(?:\*/|\Z))")
# The same in a SET line, where Hive takes only a -- for a comment.
QUOTED_OR_COMMENT_IN_SET = re.compile(rf"{_QUOTED}|(?P<comment>--[^\n]*)")
# The namespace of a name written with none: a bare SET is a hiveconf's, a bare ${name} a
# hivevar's.
OF_A_BARE_SET, OF_A_BARE_VARIABLE = "hiveconf", "hivevar"

# A number written as text, as Hive reads text to compare it with a number: '3', '-2.5',
# '1e3', with spaces before or after it; its digits and spaces ASCII's alone.
_NUMBER_TEXT = re.compile(r"\s*[+-]?(\d+\.?\d*|\.\d+)([eE][+-]?\d+)?\s*",
                          re.ASCII)
# A whole number written as text, as Java's Long.valueOf reads it, which Hive 3 narrows text
# to beside a whole-number column: a sign and digits alone, no space, point or exponent.
_WHOLE_NUMBER_TEXT = re.compile(r"[+-]?[0-9]+", re.ASCII)


def in_words(items: list[str], last: str = "and") -> str:
    """Items as a sentence lists them: "a", "a and b", or "a, b and c"; with last="or",
    "a, b or c"."""
    if len(items) < 2:
        return "".join(items)
    return f"{', '.join(items[:-1])} {last} {items[-1]}"


def singular_or_plural(count: int, singular: str, plural: str) -> str:
    """`singular` for a count of one, else `plural`: "is" or "are", "it" or "them"."""
    if count == 1:
        return singular
    return plural


def counted(count: int, noun: str, plural: str | None = None) -> str:
    """A count and its noun, plural but for one: "1 line", "25 lines". `plural` is the noun's
    plural where an s won't do: counted(2, "property", "properties")."""
    return f"{count} {singular_or_plural(count, noun, plural or f'{noun}s')}"


def python_literal(value: object) -> str:
    """A value written as Python, for code or a message the Toolbox writes: text in double
    quotes, escaped as Python reads it, and anything else as Python shows it."""
    if isinstance(value, str):
        return json.dumps(value, ensure_ascii=False)
    return repr(value)


def escaped_literal(value: object) -> str:
    """A value written as Python as a Table reference and its messages write it: as
    python_literal does, but with each letter outside ASCII as an escape, as they always
    have, and a list of names as a list of such text."""
    if isinstance(value, (str, list)):
        return json.dumps(value)
    return repr(value)


def split_table_name(name: str) -> tuple[str, str]:
    """A table's name split into its Database and its table: "ops.jobs" gives ("ops", "jobs"),
    and a name with no Database gives ("", its name)."""
    database, _, table = name.rpartition(".")
    return database, table


def with_article(noun: str) -> str:
    """The noun with "a" before it, or "an" when it starts with a vowel: "a list", "an
    object", "an ALTER TABLE"."""
    if noun[0].lower() in "aeiou":
        return f"an {noun}"
    return f"a {noun}"


def unchecked_expression_text(hive: str) -> str:
    """Hive written as an Unchecked expression's text: each brace doubled, as a brace meant as
    a brace is, "'[a-z]{{2}}'", but each Hive variable written as it is, ${hivevar:run_day}."""
    doubled = hive.replace("{", "{{").replace("}", "}}")
    return HIVE_VARIABLE.sub(r"${\1\2}", doubled)


def without_comments(text: str) -> str:
    """Hive text with each letter of a comment made a space, so every other keeps its place."""

    def blank(found: re.Match[str]) -> str:
        if found["comment"] is None:
            return found[0]
        return re.sub(r"[^\n]", " ", found[0])

    return QUOTED_OR_COMMENT.sub(blank, text)


def without_quoted(text: str) -> str:
    """Hive text with each letter of a string, a name in backticks or a comment made a space, so
    every other keeps its place."""

    def blank(found: re.Match[str]) -> str:
        return re.sub(r"[^\n]", " ", found[0])

    return QUOTED_OR_COMMENT.sub(blank, text)


def set_value_read_from(text: str) -> str:
    """The value Hive reads from what a SET line writes after its =: with no blank around it and
    no -- comment after it. A -- in quotes is the value's own, and so is the /* of a folder
    such as /data/*/2026, which starts no comment in a SET line."""

    def kept(found: re.Match[str]) -> str:
        if found["comment"] is None:
            return found[0]
        return ""

    return QUOTED_OR_COMMENT_IN_SET.sub(kept, text).strip()


def name_with_namespace(name: str, bare: str) -> str:
    """A variable's name after its namespace, such as hivevar:run_day; `bare` is the namespace
    of a name written with none."""
    namespace, _, short = name.rpartition(":")
    return f"{(namespace or bare).lower()}:{short}"


def hive_variables_in(text: str) -> dict[str, str]:
    """Each variable in Hive text, by its namespace and name, such as hivevar:run_day, and as
    the text writes it."""
    return {name_with_namespace(found[1] or found[2], OF_A_BARE_VARIABLE): found[0]
            for found in HIVE_VARIABLE.finditer(text)}


def with_variables_filled_in(text: str, given: Mapping[str, str]) -> str:
    """Hive text with each variable `given` holds, by its namespace and name, written as its
    value, as Hive fills it in: ${run_day} and ${hivevar:run_day} alike."""

    def value(found: re.Match[str]) -> str:
        name = name_with_namespace(found[1] or found[2], OF_A_BARE_VARIABLE)
        return given.get(name, found[0])

    return HIVE_VARIABLE.sub(value, text)


def unset_variables_in(text: str, given: Collection[str]) -> dict[str, str]:
    """Each hivevar and hiveconf in Hive text that `given`, the names SET lines give a value,
    leaves out, as hive_variables_in gives it. One with a dot in its name is a setting of
    Hive's own, which Hive knows, and one only in a comment changes nothing Hive does."""
    return {name: written for name, written in hive_variables_in(without_comments(text)).items()
            if name.startswith(("hivevar:", "hiveconf:"))
            and name not in given and "." not in name}


def shortened(text: str, most: int) -> str:
    """Text cut to at most `most` characters, ending in "…" when it was cut."""
    if len(text) <= most:
        return text
    return text[: most - 1] + "…"


def possessive(name: str) -> str:
    """A name with its 's, or only ' when it ends in s: "numbered's", "job_runs'"."""
    if name.endswith("s"):
        return f"{name}'"
    return f"{name}'s"


def items_of(value: object) -> list[object]:
    """What may be one thing or a list of them, as a list: a list's or a tuple's items, or
    anything else alone, as a write() gives one Statement or a list."""
    if isinstance(value, (list, tuple)):
        return list(value)
    return [value]


def number_read_from(text: str) -> float | None:
    """The number Hive reads text as, to compare it with a number: 3.0 for "3", -2.5 for
    "-2.5"; None for text that reads as no number, such as "one", which Hive reads as NULL."""
    if _NUMBER_TEXT.fullmatch(text) is None:
        return None
    return float(text)


def whole_number_read_from(text: str) -> int | None:
    """The whole number Hive 3 narrows text to, to compare it with a whole-number column, as
    Java reads one (TypeCheckProcFactory): 3 for "3", -2 for "-2"; None for any other text,
    such as "2.5", "3.0", "1e3" or " 3", which Hive leaves as text."""
    if _WHOLE_NUMBER_TEXT.fullmatch(text) is None:
        return None
    return int(text)


def is_written_as_a_number(text: str) -> bool:
    """Whether text is a number as Java's NumberUtils.isNumber reads one, which Hive 3 asks of
    text an = compares with a whole-number column and can't narrow to its type: "2.5", "1e3"
    or "-3", with no space around it and no + before it. Hive makes an = with any other text,
    such as " 30", false."""
    return number_read_from(text) is not None and text == text.strip() and text[0] != "+"


def day_written(text: str) -> datetime.date | None:
    """The day text writes, as 2026-09-24 or 20260924 does; None for text that isn't a day."""
    for pattern, written in ((r"\d{4}-\d{2}-\d{2}", "%Y-%m-%d"), (r"\d{8}", "%Y%m%d")):
        if re.fullmatch(pattern, text):
            try:
                return datetime.datetime.strptime(text, written).date()
            except ValueError:
                return None
    return None


def day_read_from(value: object) -> datetime.date | None:
    """The day a text such as '2026-09-24' starts with, or None for NULL and for a text that
    writes none, such as '', which Hive's day functions read as NULL."""
    if value is None:
        return None
    try:
        return datetime.date.fromisoformat(str(value)[:10])
    except ValueError:
        return None
