# Access code quality (step 4.2)

This file lists the merits and the drawbacks of the code that accesses the 22 studied tables, and gives a concrete recommendation for each drawback. It summarises the results of steps 2 and 3 on ADempiere `4ae098f`. Only one measure is new (criterion 1).

Sources cited below:

| Short name | File |
|---|---|
| 2.2 | [`02-access-analysis/other-accesses/README.md`](../02-access-analysis/other-accesses/README.md) |
| 2.4 | [`02-access-analysis/statistics/README.md`](../02-access-analysis/statistics/README.md) |
| 3, S01 to S06 | [`03-what-if-analysis/README.md`](../03-what-if-analysis/README.md) and its scenarios |

> *Structure and first draft made with Claude (AI-generated), 01.01.2027, from the results of steps 2 and 3, then rewritten by Florian; see [`AI_USAGE.md`](../AI_USAGE.md).*

## Criteria

| # | Criterion | Result | Source |
|---|---|---|---|
| 1 | One access technology per table | 8 of the 17 accessed tables mix ORM and SQL | New measure, [`REPRODUCE.md`](../REPRODUCE.md#42-access-code) |
| 2 | SQL kept for complex queries | 18 `SQL` accesses: no join, 4 with a subquery | 2.4 (T1, which counts 2), completed by reading the full statements (with AI) |
| 3 | Writes go through the ORM | 10 of the 75 writes are in SQL | 2.4 (F1) |
| 4 | Schema changes are easy to follow | The compiler reports 84 of the 92 lines to change | 3 (S01, S02, S03, S05) |
| 5 | Queries can be read by a tool | SQLInspect rebuilds 35 of 641 queries, none on the studied tables | 2.4 (F4) |
| 6 | No dead or duplicated code | Several cases | 2.2, 3 |

## Merits

### M1. A generated access layer

The classes `X_*` and `I_*` are generated from the application dictionary, with a getter, a setter and a constant for each column. When a column is renamed or dropped, the lines that use them no longer compile. In the four scenarios that change existing code, the compiler reports 84 of the 92 lines to change (S01, S02, S03, S05). In S01, 40 of these lines are reported only after the model class has been renamed by hand.

### M2. Grouped accesses

127 of the 134 accesses (95 %) are in the module `org.adempiere.asset` (2.4, F3). A developer who changes one of these tables therefore has few places to read outside this module.

## Drawbacks and recommendations

### D1. Mixed technologies, and SQL for simple queries

**Evidence.** The ORM makes 84 % of the accesses, but 8 of the 17 accessed tables are also accessed in SQL, among them `A_ASSET` and `A_ASSET_ADDITION`. This SQL is rarely complex, since 14 of the 18 `SQL` accesses have neither a join nor a subquery. For example, `MAsset.java:399` only counts the deliveries of an asset.

**Consequence.** After a change to one of these tables, both the ORM code and the SQL strings must be searched.

**Recommendation.** Use the ORM by default and the `Query` API for simple reads. `Query.count()` can replace the SQL of `MAsset.java:399`. Keep SQL for complex queries and for writes on several rows.

### D2. Writes that bypass the ORM

**Evidence.** 8 `UPDATE` and 2 `DELETE` are written in SQL, out of 75 writes (2.4, F1). Three of them change a single row (`MAsset.java:645` and `:658`, `MDepreciationExp.java:339`).

**Consequence.** These writes do not execute `beforeSave` and `afterSave`, which contain the checks of the model. The `UPDATE` statements also leave `Updated` and `UpdatedBy` unchanged, so the audit columns do not show the change.

**Recommendation.** Use the ORM when a single row changes. For example, `IsDepreciated` and `IsOwned` can be set in `MAsset.beforeSave` instead of `MAsset.java:658`. For the writes on several rows, keep the SQL, update the two audit columns and document why the ORM is not used.

### D3. Names written as text

**Evidence.** In S01 and S02, 8 strings contain a table or column name that the compiler does not check. ADempiere also finds the model class of a table from the name of the table (S01).

**Consequence.** After a renaming, this code still compiles and fails only at run time.

**Recommendation.** Use the generated constants `Table_Name` and `COLUMNNAME_*`, as in `MAssetGroup.java:95` and `:143`. When a table is renamed, rename its model class too.

### D4. Queries hidden from the tools

**Evidence.** SQLInspect rebuilds 35 of 641 queries, and none of them uses a studied table (2.4, F4). 39 of the 45 visible queries are assembled at run time (2.4, T1).

**Consequence.** An impact analysis with this tool would report no access to the 22 tables, whereas the inventory contains 134. For the ORM, the table can still be deduced from the class, which is how the inventory was built (2.2).

**Recommendation.** Write each SQL query as one constant, built only from literals and generated constants (D3), with `?` for the values.

### D5. Dead and duplicated code

**Evidence.** The classes `MDepreciationMethod` and `MDepreciationConvention` are never used (S06), and 5 accesses are in comments (2.2). `MAsset` computes the inventory number twice, in `beforeSave` and in `afterSave` (S03).

**Consequence.** This code must be read at each evolution of the schema, although it is not executed or repeats another block. In S03, the same change must be made in both blocks.

**Recommendation.** Remove the dead code, since Git keeps the history. Keep one block for the inventory number. It uses the ID of the asset, which a new asset does not have yet in `beforeSave`, so the remaining block must run after the insertion and save the number.

### D6. Mandatory columns not checked before the `INSERT`

**Evidence.** `PO.isMandatoryOK()` checks that the mandatory columns are filled, but no code calls it (S04).

**Consequence.** When the code forgets a mandatory column, the error comes from the database, during the `INSERT`.

**Recommendation.** Call this method before saving, to give a clear error message. The default values that exist only in the database must first be copied into the dictionary. Otherwise, the check would refuse 6 columns of `A_ASSET` (S04).

## Limits

- The analysis is static and ADempiere was not run. The consequences at run time are deduced from the code.
- The recall of the inventory is unknown (2.2), so some accesses may be missing from the figures.
- Criterion 4 covers only four scenarios. The result could be different for other changes.
