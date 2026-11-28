# Hive 3.1.3's implicit conversions, and where the Toolbox differs

Research for ticket 10, 2026-11-28. The rules were read from Hive's source at tag
`rel/release-3.1.3` and the Language Manual (the user: "We're on Hive 3"). Each case was
probed through the Toolbox, on the Example database, at commit 5ea67cee. Nothing was run on a
real Hive 3.

### Sources (rel/release-3.1.3 line numbers)

- **[M1]** Language Manual, Types, "Allowed Implicit Conversions": https://cwiki.apache.org/confluence/display/Hive/LanguageManual+Types
- **[M2]** Language Manual, UDFs: https://cwiki.apache.org/confluence/display/Hive/LanguageManual+UDF
- **[S1]** FunctionRegistry.java: union L753-794, comparison L805-862, common category L864-930, getCommonClass L933. https://github.com/apache/hive/blob/rel/release-3.1.3/ql/src/java/org/apache/hadoop/hive/ql/exec/FunctionRegistry.java
- **[S2]** TypeInfoUtils.java: type ranks at L70-77 are tinyint, smallint, int, bigint, decimal (5), float (6), double (7), string. implicitConvertible at L919-960: string converts only to double, numbers and dates convert to string, boolean converts to nothing. https://github.com/apache/hive/blob/rel/release-3.1.3/serde/src/java/org/apache/hadoop/hive/serde2/typeinfo/TypeInfoUtils.java
- **[S3]** GenericUDFBaseCompare.java L130-148: when there is no common type, the compare falls back to double.
- **[S4]** TypeCheckProcFactory.java L1129-1167: a constant compared with a numeric column is narrowed to the column's type. If it fails to parse and the text isn't `NumberUtils.isNumber`, an `=` becomes `false`.
- **[S5]** ExprNodeGenericFuncDesc.java L236-258: comparing bigint with string calls the strict check.
- **[S6]** HiveConf.java L1549-1552: `hive.strict.checks.type.safety` defaults to true. L1563: `hive.mapred.mode` defaults to null. L5708-5745: the error is "Unsafe compares between different types are disabled...".
- **[S7]** GenericUDFUtils.java L125-176. Used by When L60-80, Case L61-83, If L109-131, Coalesce L45-48, Nvl L42-45 and In L86-101.
- **[S8]** RexNodeConverter.java L247-312: CBO casts compare, BETWEEN and IN to the common comparison type.
- **[S9]** SemanticAnalyzer.java: UNION schema mismatch at L10671-10678, INSERT cast at L8068-8083. CalcitePlanner.java L2310-2317 and L2408-2460.
- **[S10]** GenericUDFLength L63-82 (refuses a number), GenericUDFBaseNumeric L237-245 (text is read as double), GenericUDAFSum L82-95 and GenericUDAFAverage L91-101 (string gives double; boolean and date are refused).

**Where Hive 3.1.3 differs from the manual:**
- string does not convert to decimal;
- decimal ranks below float and double;
- the strict type-safety check is not mentioned in the manual;
- boolean compared with a number runs as double.

### Results by case

| # | Case | Hive 3.1.3 | Toolbox | Where it's decided |
|---|------|-----------|---------|--------------------|
| 1 | bigint against '3' with `=`, `<>`, `<`, BETWEEN, IN ('2','3') and IN ('3',4) | runs [S4, S8] | accepted | tables.py:390, :405 |
| 2 | string column = 1, IN (1,2), dt = 20260924, dt BETWEEN two numbers | runs as double | accepted | tables.py:405 |
| 3 | bigint = '2.5', '3.0' or '1e3' | refused [S4, S5, S6] | accepted | shared.py:21 |
| 4 | int = ' 30' | `=` becomes false [S4] | accepted, and the Example database matches 30 | shared.py:21, hive_executor.py:103 |
| 5 | string = 10000000000 | refused [S5] | accepted | tables.py:405 |
| 6 | bigint column = string column, in WHERE and JOIN | refused [S5, S9] | accepted (columns aren't checked against each other) | tables.py:461 |
| 7 | bigint = 'one' | no rows or refused | refused | tables.py:394 |
| 8 | int > 'one' | runs, matches no rows | convert stops | tables.py:394 |
| 10 | date with string, timestamp with date | runs | accepted | tables.py:373 |
| 11 | date = 'garbage' | NULL, no rows | accepted silently | tables.py:373 |
| 12 | date = 20260924 | compared as strings, no rows | refused | tables.py:382 |
| 13 | boolean = 1 | runs as double [S3] | refused | tables.py:378 |
| 15 | CAST, datediff, year, month on a string | runs | becomes an Unchecked piece, no refusal | converting.py:907 |
| 16 | concat, substr, upper of a number; to_date, date_add | runs | written with hive_function | converting.py:1075 |
| 17 | length(bigint) | refused [S10] | accepted | calculations.py:749 |
| 18 | string column + 1 | double | accepted, type guessed "string" | tables.py:315 |
| 19 | job_id + '1', '2' * col | double | convert stops | tables.py:260 |
| 20 | '3' + 1 | 4.0 | Python TypeError | converting.py:973 |
| 22 | job_id = '1' + '2' | 3.0 | written as '12' | converting.py:973 |
| 23 | SUM or AVG of a string | double | accepted, type guessed "string" | calculations.py:121 |
| 24 | SUM of a boolean or a date | refused | accepted | calculations.py:100 |
| 26 | CASE with a number and text, 2 or more WHENs | STRING [S7] | convert stops | calculations.py:590 |
| 27 | one-WHEN CASE or IF with a number and text | STRING | accepted (if_else) | calculations.py:293 |
| 28 | CASE job_id WHEN '3' ... WHEN 4 | runs | convert stops | calculations.py:491 |
| 29 | if_else of a boolean and an int | refused [S7] | accepted | calculations.py:293 |
| 30, 31 | COALESCE or NVL(bigint, 'x' or 2.5) | string or double | typed bigint, written into the reference | calculations.py:643 |
| 32 | COALESCE(boolean, 1) | refused | accepted | calculations.py:643 |
| 33 | UNION ALL of int then bigint | bigint | typed int | stacking.py:345 |
| 34 | UNION ALL of int with string, date with string, boolean with int | refused [S9] | refused | stacking.py:324 |
| 35 | UNION ALL of date with timestamp | timestamp [S1 L789] | refused | stacking.py:324 |
| 37 | INSERT of a mismatched type | Hive casts it [S9] | accepted as written | — |
| 38 | PARTITION (dt=20260924) on a string partition | runs | the write is refused | comparisons.py:367, tables.py:382 |

### Notes

- **IN:** without CBO, Hive compares IN as strings. With CBO, which is on by default, it compares as double, which is what the executor does.
- **CASE string_col WHEN 1:** GenericUDFCase compares as strings, but the executor compares as numbers.
- **Not checked on a real Hive 3:** whether the CBO join path really hits the strict check, and whether a boolean compared with a number really falls back to double.
- **The Example database's executor can't run:** CAST, TO_DATE, SUBSTR, LENGTH or UPPER of a number, string + number, or SUM/AVG of text. Those compares fail there, but they aren't refusals.
