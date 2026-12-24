"""Hive 3.1.3's types, as it names them and as it makes one type of several (Toolbox 8.10,
ticket 10).

`common_type` is the one type Hive gives values together: a CASE's, an if_else's or a
COALESCE's, or a column of Statements stacked with UNION ALL. `hive_type_name` writes a type
as Hive names it. `is_type_change_allowed` says whether Hive 3 lets a column's type change, as
admin.change_column asks (Toolbox 8.11, ticket 04). Each reads type names alone, with nothing of
the Toolbox's own.
"""

from __future__ import annotations

import re

# The text types, by their names without sizes.
STRING_TYPES = ("string", "varchar", "char")
# Hive 3.1.3's number types by the rank it widens one to another in (TypeInfoUtils's
# numericTypes): a decimal ranks below a float and a double.
NUMBER_RANKS = ("tinyint", "smallint", "int", "bigint", "decimal", "float", "double")
# The types that hold a single value, each of which Hive 3 lets a column change to text from.
_SINGLE_VALUE_TYPES = (*NUMBER_RANKS, *STRING_TYPES, "boolean", "date", "timestamp", "binary")
# The digits of each whole-number type, as Hive counts them to make it a decimal
# (HiveDecimalUtils.getPrecisionForType), and the most digits a decimal holds.
_WHOLE_DIGITS = {"tinyint": 3, "smallint": 5, "int": 10, "bigint": 19}
_MOST_DIGITS = 38
# The other names a Table reference may give a type, by the name Hive gives it; a double
# precision is a double too.
_TYPE_NAMES = {"integer": "int", "numeric": "decimal", "real": "float"}


def common_type(types: list[str | None], stacked: bool = False) -> str | None:
    """The one type Hive 3.1.3 gives values of `types` together, as its FunctionRegistry works
    it out. For a CASE's values, if_else's or COALESCE's (getCommonClass), numbers get the
    widest number type among them, and a number or a day beside text gets text. When
    `stacked`, for a column of Statements stacked with UNION ALL (getCommonClassForUnionAll),
    numbers get the widest too and a date beside a timestamp a timestamp, but a number or a day
    beside text gets none. None when any type is untold, or when Hive has none for them, as
    for a number and a date, or True or False and anything else."""
    if not types or any(each is None for each in types):
        return None
    found = hive_type_name(types[0])
    for each in types[1:]:
        found = _common_of_two(found, hive_type_name(each), stacked)
        if found is None:
            return None
    return found


def is_type_change_allowed(old: str, new: str) -> bool:
    """Whether Hive 3.1.3 lets a column of type `old` become `new` with
    hive.metastore.disallow.incompatible.col.type.changes true, as it sets it by default
    (ColumnType.areColTypesCompatible): the same type; a number made a number of the same rank
    or a higher one, as decimal(10,2) a decimal(12,2) or an int a bigint; or a single value,
    such as a number or a date, made text. A decimal made one with fewer whole or fraction
    digits is not, as it no longer holds every value the old one did."""
    old, new = hive_type_name(old), hive_type_name(new)
    if old == new:
        return True
    old_word, new_word = _type_word(old), _type_word(new)
    if new_word in STRING_TYPES and old_word in _SINGLE_VALUE_TYPES:
        return True
    if old_word == new_word == "decimal":
        old_whole, old_fraction = _decimal_digits(old)
        new_whole, new_fraction = _decimal_digits(new)
        return new_whole >= old_whole and new_fraction >= old_fraction
    if old_word in NUMBER_RANKS and new_word in NUMBER_RANKS:
        return NUMBER_RANKS.index(new_word) >= NUMBER_RANKS.index(old_word)
    return False


def is_ordered(hive_type: str | None) -> bool:
    """Whether Hive orders values of a type, as ORDER BY needs: every type but an array, a map
    and a struct, which each hold several values together (Toolbox 8.11, ticket 03)."""
    return hive_type_name(hive_type).split("<")[0] not in ("array", "map", "struct")


def hive_type_name(hive_type: str | None) -> str:
    """A type as Hive names it: in small letters, with no spaces around its sizes, an integer
    an int; "" for a type that isn't known."""
    lowered = re.sub(r"\s*([(),])\s*", r"\1", (hive_type or "").strip().lower())
    lowered = lowered.replace("double precision", "double")
    word = _type_word(lowered)
    return _TYPE_NAMES.get(word, word) + lowered[len(word):]


def _type_word(hive_type: str) -> str:
    """A type's name without its sizes: decimal for decimal(10,2), varchar for varchar(20);
    "" for one that starts with no letter."""
    word = re.match(r"[a-z_]+", hive_type)
    return word.group(0) if word else ""


def _type_group(hive_type: str) -> str | None:
    """The group Hive puts a type in to find a common one: number, string, day (a date or a
    timestamp) or boolean; None for any other, such as an array."""
    word = _type_word(hive_type)
    if word in NUMBER_RANKS:
        return "number"
    if word in STRING_TYPES:
        return "string"
    if word in ("date", "timestamp"):
        return "day"
    if word == "boolean":
        return "boolean"
    return None


def _common_of_two(first: str, second: str, stacked: bool) -> str | None:
    """The type Hive 3.1.3 gives two types together, as common_type says."""
    if first == second:
        return first
    first_group = _type_group(first)
    second_group = _type_group(second)
    if first_group == second_group == "number":
        return _widest_number(first, second, stacked)
    if first_group == second_group:
        # Two days are a timestamp, and two texts, such as a varchar and a string, a string.
        return {"day": "timestamp", "string": "string"}.get(first_group)
    if stacked:
        return None
    return _text_beside(first, second)


def _text_beside(first: str, second: str) -> str | None:
    """The text type of the two, where one is text and the other a number or a day, which Hive
    turns into text beside it, as 1 into '1'; None for any other two."""
    for text, other in ((first, second), (second, first)):
        if _type_group(text) == "string" and _type_group(other) in ("number", "day"):
            return text
    return None


def _widest_number(first: str, second: str, stacked: bool) -> str:
    """The wider of two number types: the one of higher rank. Two decimals give a decimal wide
    enough for both, and so, outside a stack, does a decimal beside a whole number."""
    wider = max(first, second, key=lambda each: NUMBER_RANKS.index(_type_word(each)))
    if _type_word(wider) != "decimal":
        return wider
    if stacked and _type_word(first) != _type_word(second):
        return wider
    return _decimal_for_both(first, second)


def _decimal_for_both(first: str, second: str) -> str:
    """A decimal wide enough for both number types: the whole digits of the wider and the
    fraction digits of the wider, at most 38 digits in all."""
    first_whole, first_fraction = _decimal_digits(first)
    second_whole, second_fraction = _decimal_digits(second)
    whole = max(first_whole, second_whole)
    fraction = max(first_fraction, second_fraction)
    return (f"decimal({min(whole + fraction, _MOST_DIGITS)},"
            f"{min(fraction, _MOST_DIGITS - whole)})")


def _decimal_digits(hive_type: str) -> tuple[int, int]:
    """A number type's whole digits and fraction digits, as Hive counts them for a decimal: a
    decimal with no sizes is decimal(10,0)."""
    word = _type_word(hive_type)
    if word in _WHOLE_DIGITS:
        return _WHOLE_DIGITS[word], 0
    sizes = [int(each) for each in re.findall(r"\d+", hive_type)] or [10]
    digits = sizes[0]
    fraction = sizes[1] if len(sizes) > 1 else 0
    return digits - fraction, fraction
