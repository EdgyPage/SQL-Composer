"""Hive 3.1.3's types, as it names them and as it makes one type of several (Toolbox 8.10,
ticket 10).

`common_type` is the one type Hive gives values together: a CASE's, an if_else's or a
COALESCE's, or a column of Statements stacked with UNION ALL. `calculated_type` is the type of
a +, -, * or /, and `aggregate_type` a count's, a sum's or another aggregate's (Toolbox 9,
ticket 75). `hive_type_name` writes a type as Hive names it, and `type_with_its_sizes` one a
column is made with. `is_type_change_allowed` says whether Hive 3 lets a column's type change,
as admin.change_column asks (Toolbox 8.11, ticket 04). Each reads type names alone, with nothing
of the Toolbox's own.
"""

from __future__ import annotations

import re

# The text types, by their names without sizes.
STRING_TYPES = ("string", "varchar", "char")
# Hive 3.1.3's number types by the rank it widens one to another in (TypeInfoUtils's
# numericTypes): a decimal ranks below a float and a double.
NUMBER_RANKS = ("tinyint", "smallint", "int", "bigint", "decimal", "float", "double")
# Its whole-number types, narrowest first, and its fractions but for a decimal.
WHOLE_NUMBERS = NUMBER_RANKS[:4]
FLOATS = NUMBER_RANKS[5:]
# The types that hold a single value, each of which Hive 3 lets a column change to text from.
_SINGLE_VALUE_TYPES = (*NUMBER_RANKS, *STRING_TYPES, "boolean", "date", "timestamp", "binary")
# The digits of each whole-number type, as Hive counts them to make it a decimal
# (HiveDecimalUtils.getPrecisionForType), and the most digits a decimal holds.
_WHOLE_DIGITS = {"tinyint": 3, "smallint": 5, "int": 10, "bigint": 19}
_MOST_DIGITS = 38
# The fraction digits Hive keeps of a decimal's sum or product past those, or all it had when
# fewer (GenericUDFBaseNumeric's MINIMUM_ADJUSTED_SCALE).
_FEWEST_FRACTION_DIGITS = 6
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


def stack_cuts(types: list[str]) -> bool:
    """Whether the one type Hive gives values of `types` stacked with UNION ALL holds one of
    them only in part, or whether it has none for them: beside a decimal(4,4) a bigint gets
    that decimal, which has no whole digit, so 207 is NULL."""
    together = common_type(list(types), stacked=True)
    if together is None:
        return True
    if _type_word(together) != "decimal":
        return False
    whole, fraction = _decimal_digits(together)
    for each in types:
        its_whole, its_fraction = _decimal_digits(hive_type_name(each))
        if its_whole > whole or its_fraction > fraction:
            return True
    return False


def is_widest(hive_type: str, stacked: bool = False) -> bool:
    """Whether common_type, `stacked` or not, gives `hive_type` beside every type it gives one
    with, as for text: a value beside it whose type is untold then can't change it. An int
    isn't: COALESCE(SUM(price), 0) is a decimal where price is one."""
    beside_each = [common_type([hive_type, each], stacked) for each in _SINGLE_VALUE_TYPES]
    return all(each in (None, hive_type_name(hive_type)) for each in beside_each)


def calculated_type(symbol: str, left: str | None, right: str | None) -> str | None:
    """The type Hive 3.1.3's +, -, * or /, whichever `symbol` is, gives a value of type `left`
    and one of type `right` (GenericUDFBaseNumeric). Text, which it reads as a number, gives a
    double, and so does a double; so does a float, for which Hive gives a float, which a double
    holds. Two whole numbers give the wider, but a double for /. Two decimals give one with room
    for their sum or product (_calculated_decimal).

    None, so that a Conversion asks for the type, where either is untold; for a decimal beside
    a whole number, as Hive counts the digits of a whole number typed into the Hive, not its
    type's; for a / of decimals; and for anything but numbers and text, such as a day less
    another, which is no day."""
    left, right = hive_type_name(left), hive_type_name(right)
    groups = (_type_group(left), _type_group(right))
    if not all(group in ("number", "string") for group in groups):
        return None
    if "string" in groups:
        return "double"
    wider = _higher_ranked(left, right)
    if _type_word(wider) == "decimal":
        if symbol == "/" or _type_word(left) != _type_word(right):
            return None
        return _calculated_decimal(symbol, left, right)
    if symbol == "/" or wider in FLOATS:
        return "double"
    return wider


def type_worked_out(symbol: str, left: str | None, right: str | None) -> str | None:
    """calculated_type, and where that leaves a decimal to ask for, the one Hive 3.1.3 works
    out: beside a decimal a whole number is a decimal of its digits, and a / of decimals has its
    own rule (_calculated_decimal). A whole number typed into the Hive has the digits typed, not
    its type's: give it as type_of_a_typed_whole does."""
    first, second = hive_type_name(left), hive_type_name(right)
    kind = calculated_type(symbol, first, second)
    if kind is None and _type_group(first) == _type_group(second) == "number":
        return _calculated_decimal(symbol, first, second)
    return kind


def type_of_a_typed_whole(number: str) -> str:
    """A whole number typed into the Hive as the decimal Hive 3.1.3 takes it for beside one,
    such as decimal(2,0) for 12."""
    return f"decimal({len(number.lstrip('0')) or 1},0)"


def rounded_type(read: str, places: int) -> str:
    """The decimal Hive 3.1.3 gives a decimal, `read`, rounded to so many fraction digits
    (GenericUDFRound): one more whole digit where it drops any."""
    whole, fraction = _decimal_digits(read)
    kept = min(max(places, 0), _MOST_DIGITS)
    whole += places < fraction
    return f"decimal({min(whole + kept, _MOST_DIGITS)},{kept})"


def whole_part_type(read: str) -> str:
    """The decimal Hive 3.1.3 gives the FLOOR or the CEIL of a decimal, `read`
    (GenericUDFFloorCeilBase): its whole digits and one more."""
    whole, _ = _decimal_digits(read)
    return f"decimal({min(whole + 1, _MOST_DIGITS)},0)"


def aggregate_type(kind: str, read: str | None) -> str | None:
    """The Hive type an aggregate of `kind` gives, by the type of the column it reads: a count a
    bigint whatever it reads; a sum a bigint of whole numbers, a double of fractions or of text,
    which Hive 3 reads as numbers; an average a double; a sum or an average of a decimal a
    wider decimal (_summed_decimal); a smallest or largest value its column's type; None where
    what it reads doesn't tell."""
    if kind == "Count":
        return "bigint"
    if read is None:
        return None
    read = hive_type_name(read)
    if kind in ("Min", "Max"):
        return read
    if kind not in ("Sum", "Avg") or _type_group(read) not in ("number", "string"):
        return None
    if _type_word(read) == "decimal":
        return _summed_decimal(kind, read)
    return "bigint" if kind == "Sum" and read in WHOLE_NUMBERS else "double"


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


def type_with_its_sizes(hive_type: str) -> str:
    """A type as Hive names it, a decimal with the sizes Hive gives one written without them:
    decimal(10,0) for DECIMAL or NUMERIC, and decimal(12,0) for DECIMAL(12)."""
    name = hive_type_name(hive_type)
    if _type_word(name) != "decimal":
        return name
    whole, fraction = _decimal_digits(name)
    return f"decimal({whole + fraction},{fraction})"


# The letters of each type's longest value, as a bigint's -9223372036854775808.
_LONGEST_TEXTS = {"tinyint": 4, "smallint": 6, "int": 11, "bigint": 20, "boolean": 5,
                  "date": 10}


def longest_text(hive_type: str | None) -> int | None:
    """How many letters Hive writes a type's longest value with; None for a type with no
    longest, such as a string."""
    name = hive_type_name(hive_type)
    word, sizes = _type_word(name), [int(each) for each in re.findall(r"\d+", name)]
    if word == "decimal":
        whole, fraction = _decimal_digits(name)
        return whole + fraction + 3  # Its digits, a sign, a point and the 0 before it.
    if word in ("varchar", "char") and sizes:
        return sizes[0]
    return _LONGEST_TEXTS.get(word)


def type_of_a_typed_decimal(number: str) -> str | None:
    """The type Hive 3.1.3 gives a number typed with a point, by its digits, the zeros it ends
    in left out: 1.50 is a decimal(2,1), and 0.015 a decimal(3,3). None past 38 digits."""
    whole, _, fraction = number.partition(".")
    whole, fraction = whole.lstrip("0"), fraction.rstrip("0")
    digits = max(len(whole) + len(fraction), 1)
    return f"decimal({digits},{len(fraction)})" if digits <= _MOST_DIGITS else None


def is_text_or_day(hive_type: str | None) -> bool:
    """Whether a type is text, a date or a timestamp: what Hive's day functions read."""
    return _type_group(hive_type_name(hive_type)) in ("string", "day")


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


def _higher_ranked(first: str, second: str) -> str:
    """The number type of the two that Hive widens the other to; the first of two decimals."""
    return max(first, second, key=lambda each: NUMBER_RANKS.index(_type_word(each)))


def _widest_number(first: str, second: str, stacked: bool) -> str:
    """The wider of two number types: the one of higher rank. Two decimals give a decimal wide
    enough for both, and so, outside a stack, does a decimal beside a whole number."""
    wider = _higher_ranked(first, second)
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


def _calculated_decimal(symbol: str, first: str, second: str) -> str:
    """The decimal Hive 3.1.3 gives two decimals multiplied, added or taken away, or divided
    (GenericUDFOPMultiply, GenericUDFOPNumericPlus, GenericUDFOPNumericMinus,
    GenericUDFOPDivide): a product has the fraction digits of both, and a sum those of the
    longer, each with room for one more whole digit; a quotient has the first's, one for each
    digit of the second, and one more, and at least 6. Past 38 digits it keeps the whole digits
    and cuts the fraction's to what is left, but to no fewer than 6 (adjustPrecScale)."""
    first_whole, first_fraction = _decimal_digits(first)
    second_whole, second_fraction = _decimal_digits(second)
    if symbol == "*":
        whole = first_whole + second_whole + 1
        fraction = first_fraction + second_fraction
    elif symbol == "/":
        whole = first_whole + second_fraction
        fraction = max(_FEWEST_FRACTION_DIGITS,
                       first_fraction + second_whole + second_fraction + 1)
    else:
        whole = max(first_whole, second_whole) + 1
        fraction = max(first_fraction, second_fraction)
    if whole + fraction > _MOST_DIGITS:
        fraction = max(_MOST_DIGITS - whole, min(fraction, _FEWEST_FRACTION_DIGITS))
        return f"decimal({_MOST_DIGITS},{fraction})"
    return f"decimal({whole + fraction},{fraction})"


def _summed_decimal(kind: str, read: str) -> str:
    """The decimal Hive 3.1.3 gives a SUM or an AVG of a decimal, at most 38 digits: a sum has
    room for ten more whole digits (GenericUDAFSum), and an average for four more fraction
    digits (GenericUDAFAverage)."""
    whole, fraction = _decimal_digits(read)
    if kind == "Avg":
        fraction = min(fraction + 4, _MOST_DIGITS - whole)
        return f"decimal({whole + fraction},{fraction})"
    return f"decimal({min(whole + fraction + 10, _MOST_DIGITS)},{fraction})"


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
