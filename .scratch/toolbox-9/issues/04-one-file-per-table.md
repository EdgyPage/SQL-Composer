# One file per table?

Type: grilling
Status: claimed
Blocked by: 01

## Question

Why are a table's Table reference (`references/<table>.py`: columns, types, Partitions, Key,
filters) and its Table notebook (`tables/<table>/<table>.ipynb`, its logic, and its `.hql`)
separate? A source table has a reference and no logic; a Saved table has both. Should 9 keep
one file per table holding both, a source table's file then only its description, or keep
them apart, and why? What else follows: the references Workflow, Decisions written into a
reference, lineage, the Reference sheet. Overturns or keeps ADR 0010.
