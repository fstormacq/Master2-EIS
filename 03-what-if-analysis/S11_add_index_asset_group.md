# S11 (optional): Add an index on `A_ASSET.A_ASSET_GROUP_ID`

| | |
|---|---|
| Change | Add an index on the FK column `A_ASSET.A_ASSET_GROUP_ID` |
| Elements | `A_ASSET.A_ASSET_GROUP_ID` (`in_lss = yes`), FK `AASSETGROUP_AASSET` → `A_ASSET_GROUP` |
| Level | Physical: a technical requirement (access time), not a business one |
| Class | S+: an access key is added |

`A_ASSET` has only 2 indexes: its primary key `A_ASSET_PKEY` and the unique index `A_ASSET_VALUE` on `(AD_CLIENT_ID, VALUE)` (`indexes.csv`). PostgreSQL does not create an index on an FK by itself, and no table of the database indexes a column `A_ASSET_GROUP_ID` except `A_ASSET_GROUP`, where it is the primary key.

## 1. Change in the schema

```sql
-- before: no index on A_ASSET_GROUP_ID (indexes.csv: A_ASSET_PKEY, A_ASSET_VALUE)
-- after
CREATE INDEX A_ASSET_GROUP_IDX ON A_ASSET (A_ASSET_GROUP_ID);
```

Data: no value changes. The seed database cannot measure the gain, since `A_ASSET` is empty there; the gain only appears with many assets.

## 2. Impacted code

Command: the same as S02, `uv run tools/column_usage/column_usage.py A_ASSET.A_ASSET_GROUP_ID`.

No line has to change: an index changes how the database finds the rows, not the text of a query. The uses of S02 only show which accesses can become faster:

| File | Line | Method | Use | Effect of the index |
|---|---|---|---|---|
| `process/AssetDelivery.java` | 100 | `doIt` | filter `A_Asset_Group_ID = ?` on `A_Asset` | The assets of one group are found without reading the whole table |
| `MIssueProject.java` | 134 | `setA_Asset_ID` | join `a.A_Asset_Group_ID = ag.A_Asset_Group_ID` | Can help, depending on the plan chosen by PostgreSQL |
| (database) | | | check of the FK `AASSETGROUP_AASSET` | When a group is deleted or its key changes, PostgreSQL looks for the assets that reference it: with the index, without reading the whole table |

The accessors (`getA_Asset_Group_ID()`, `setA_Asset_Group_ID()`) and the 3 views only read or write the value of one known asset, or select the column without filtering on it: the index does not change them.

Seen by the compiler: nothing to see. Not seen: nothing to change.

## 3. Outside the Java code

- Generated classes to regenerate: none (the dictionary does not change)
- SQL views: none
- Application dictionary: none. This version of ADempiere has no tables to describe indexes (`AD_TableIndex`, `AD_IndexColumn` do not exist in the database), so the index is not managed by the dictionary
- Other sources of the schema: the DDLUtils model (`db/ddlutils/model/A_ASSET.xml`) can also declare the index, to stay in step with the database
- Migration script: a migration file with a plain SQL step, `CREATE INDEX …`

## 4. What to do

1. Measure first, on a database with real data: `EXPLAIN ANALYZE` on the query of `AssetDelivery`.
2. Create the index in a migration script.
3. Measure again.

Automatic propagation: nothing to propagate in the code. The cost is on the side of the database: each insert or change of `A_ASSET_GROUP_ID` also updates the index.

## Summary

| Files | Lines | Not seen by the compiler | Difficulty |
|---|---|---|---|
| 0 | 0 to change (2 queries and the FK check can become faster) | 0 | low |
