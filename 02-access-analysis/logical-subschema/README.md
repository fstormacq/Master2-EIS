# logical-subschema

Step 2.5: the part of the schema that the code really uses (LSS). Commands: [`REPRODUCE.md`](../../REPRODUCE.md#25-used-logical-subschema). The diagram is still to be made, from the logical schema of step 1.5.

| File | Content |
|---|---|
| [`used_columns.csv`](used_columns.csv) | One row per column (704): its status, whether it is in the LSS, and how many times it is read, written, referenced or copied |
| [`used_tables.csv`](used_tables.csv) | The same counts per table |
| [`column_usages.csv`](column_usages.csv) | The proof: one row per use (1798), with the file, the line and the method |
| [`sample.csv`](sample.csv) | 20 certain uses drawn at random, checked one by one in [`sample_review.md`](sample_review.md) |
| [`figures/`](figures/) | Three figures, written by [`usage_figures.py`](../../tools/column_usage/usage_figures.py) from the CSV files |

The three CSV files are written by [`column_usage.py`](../../tools/column_usage/column_usage.py). Never edit them by hand.

## Rule: when is a column used?

A column is used if **hand-written code** reads it, writes it or names it. The generated classes (`I_*`, `X_*`) do not count: they have a getter and a setter for every column, so everything would be used. Tests do not count either.

Each column gets the first status that applies:

| Status | Meaning | In the LSS |
|---|---|---|
| `used` | At least one certain use in the code | yes |
| `key` | Primary key or declared foreign key of a used table, never named in the code. Without it the table loses its identity or its links | yes |
| `technical` | `AD_Client_ID`, `AD_Org_ID`, `IsActive`, `Created`, `CreatedBy`, `Updated`, `UpdatedBy`, `UUID` of a used table: filled by the ORM (`PO`) | yes |
| `copied` | Only moved from one record to another by `PO.copyValues`, which copies every column without naming it | no |
| `ambiguous` | Named in the code, but the table is not certain | no |
| `unused` | None of the above | no |

A table is used if it is in the inventory of step 2.2 or if one of its columns has a certain use.

## What is searched

| Kind | Example |
|---|---|
| `ACCESSOR` | `asset.getA_Asset_Group_ID()`, `setIsOwned(true)` |
| `NAMED_ACCESSOR` | `set_Value("C_Project_ID", id)` |
| `CONSTANT` | `MAssetAddition.COLUMNNAME_DateAcct` |
| `SQL` | a column name in an SQL statement, also when it is built with `append` or `+=` |
| `QUERY` | a column name in the clauses of `new Query(…)`, also when the clause is a variable |
| `SQL_FRAGMENT` | `"a.VersionNo"` in a file that declares `"A_ASSET a"` in another string; always ambiguous |
| `COPY` | `PO.copyValues(source, target)` |

Many classes have a `getName()` or a `getDescription()`. The script therefore looks for the **class of the object** (declaration of the variable, cast, constructor, type returned by the previous call) and keeps the call only if this class is mapped to a studied table. If the class is unknown, the use is `ambiguous`, and it is kept only when no other table of ADempiere has a column of that name.

## Results

| | Number | Share |
|---|---:|---:|
| Tables in the LSS | 17 / 22 | 77.3 % |
| **Columns in the LSS** | **450 / 704** | **63.9 %** |
| `used` | 287 | 40.8 % |
| `key` | 53 | 7.5 % |
| `technical` | 110 | 15.6 % |
| `copied` (not in the LSS) | 64 | 9.1 % |
| `unused` (not in the LSS) | 190 | 27.0 % |
| Non-technical columns used by the code | 261 / 528 | 49.4 % |

- **Half of the business columns are never named by the code.** The last row is the strictest figure: it leaves out the technical columns, and the keys count only if the code names them.
- **The unused columns are concentrated.** The five `A_ASSET_INFO_*` tables have 98 of them (all their columns) and `A_ASSET_CHANGE` has 51 of its 79. The other 16 tables share 41.
- **The accounting settings are copied, not used.** 27 columns of `A_ASSET_GROUP_ACCT` and 17 of `A_ASSET_ACCT` only go from the group to the asset. Most of them are the `A_REVAL_*` and `A_DISPOSAL_*` accounts.
- **Most used columns:** `A_ASSET_ADDITION.A_CREATEASSET` (37 uses), `A_ASSET.A_ASSET_ID` (34), `A_ASSET_ADDITION.A_ASSET_ID` and `A_DEPRECIATION_WORKFILE.A_ASSET_COST` (28), `A_DEPRECIATION_WORKFILE.A_ACCUMULATED_DEPR` (27). Copies and ambiguous uses are left out.

## Figures

Same style as step 2.4. A use is one place in the code, not one execution.

![Columns of each table by status](figures/subschema_per_table.png)

**Used subschema per table.** The blue part is the LSS. The tables of the daily work (`A_ASSET`, `A_ASSET_ADDITION`, the depreciation work file and expenses) have 80 to 95 % of their columns in it. `A_ASSET_CHANGE` is the largest table, but the code uses only 28 of its 79 columns: most of it repeats columns of the other tables. The two accounting tables have many columns that are only copied. Limit: a column that only a window shows counts as unused.

![Columns with the most uses](figures/most_used_columns.png)

**Most used columns.** No column dominates: the first 15 hold 23 % of the uses. The list mixes identifiers (`A_ASSET_ID`), amounts (`A_ASSET_COST`, `A_ACCUMULATED_DEPR`) and flags that drive the process (`A_CREATEASSET`, `DOCSTATUS`). These columns are good candidates for the scenarios of step 3, because a change has a large impact. Limit: one line that reads a column twice counts once.

![Used columns found by each kind of search](figures/columns_per_kind.png)

**What each search finds.** The SQL text names only 36 of the 285 columns (13 %), and the getters and setters 268. This confirms the comparison with SQLInspect in step 2.4: in ADempiere, a tool that only reads SQL misses most of the used schema. The SQL is still needed, because 10 columns appear nowhere else. Limit: the constants `COLUMNNAME_*` are often part of an SQL clause, but they are counted apart.

The last two figures count 285 columns and not 287: the two columns checked by hand have no row in `column_usages.csv`.

## Two columns checked by hand

The script cannot prove the use of these two columns. They were found in the source code and are listed in `CHECKED_BY_HAND`, so they have the status `used`:

- `A_ASSET_GROUP.ISONEASSETPERUOM`: read by `MProduct.isOneAssetPerUOM` (`MProduct.java:517`) on a generic `PO` object;
- `A_ASSET_DISPOSED.A_ASSET_STATUS`: written by `MAssetDisposed.updateFromAsset` (`MAssetDisposed.java:370`) with `SetGetUtil.copyValues`, which copies the value from `A_ASSET`.

## Limits

- **Unused does not mean that the column can be dropped.** ADempiere builds its windows from the application dictionary: a user can see and fill a column that no Java code names. Only Java code is searched.
- **Generic code is not seen.** `PO` loads and saves all the columns of a record. `FactAcctReset` updates `Posted` and `Processing` on tables whose name is only known at runtime.
- **Lambda parameters have no type.** In `MAssetSplit.java`, `depreciation -> depreciation.getExpense()` is `ambiguous`, or not found if other tables have the column.
- **SQL on several tables** without an alias is `ambiguous`.
- No table or column is removed from the LSS because of an ambiguous use: none has `ambiguous` as its final status.
- **The precision is 18/20** on a random sample ([`sample_review.md`](sample_review.md)). The two errors do not change the LSS.

## Reuse in step 3.1

With a table or a column, the same search prints the code to change and writes nothing:

```bash
uv run tools/column_usage/column_usage.py A_ASSET.A_ASSET_GROUP_ID
```

It lists the uses by file, line and method, the accesses to the table (step 2.2), the generated classes to regenerate and the SQL views that name the column. For a change of a column, the accesses are the places to check, not lines that must all change.
