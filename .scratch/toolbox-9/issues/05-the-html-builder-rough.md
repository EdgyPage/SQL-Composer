# The HTML builder, rough

Type: prototype
Status: resolved
Blocked by: 02

## Question

How should the builder look and behave? A rough page on the design ticket 02 chose: paste a
snippet of rows, see their columns and types, shape them (pick, rename, compute), combine sets
(join, union, filter, group), see the result on the pasted rows, and get the Hive, or the
recipe that becomes it. The user reacts; the prototype is linked as an asset, never shipped.

## Answer

Prototyped 2026-12-19 (asset: `.scratch/toolbox-9/prototypes/builder-PROTOTYPE.html` on the
branch `prototype/toolbox-9-05`, never merged). One page, offline from disk, three designs over
the same pasted rows and the same actions (pick and rename, a new column, filter, group and
total, join, stack), each showing its rows, a rough Hive and the recipe: A, a list of steps;
B, shapes joined by lines, a joined or stacked table coming in from the side; C, the sheet
itself, acted on from each column's header.

- **Shapes** (B; the user: "I like the shapes because it can be built on to help users to
  understand data flows"): the builder is a flow of shapes, each a step; clicking one shows
  the pasted rows as they stand there.
- **The same look as the lineage pages** (the user: "we can align the shapes to be consistent
  with the lineage exports"): the builder's shapes, colours and side panel are drawn by the
  same page module as the lineage pages (`html_page.py`, 8.7), so a table's steps in the
  builder and its place in the Project's lineage read as one picture.
- Kept from the prototype as given: rows pasted as CSV per source table; each column's type
  read from its rows; the result, the Hive and the recipe beside the flow. The Hive shown is
  the Toolbox's own, from the recipe (02), never the page's.
- Not tried: CASE, windows and date sums, left for the build.
