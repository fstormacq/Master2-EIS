# S03: Drop the column `A_ASSET.INVENTORYNO`

| | |
|---|---|
| Change | Remove the inventory number of a fixed asset |
| Elements | `A_ASSET.INVENTORYNO` (`in_lss = yes`: 8 reads, 6 writes in `used_columns.csv`) |
| Level | Conceptual: the information is no longer kept |
| Class | S-: an attribute is removed |

The column is partly redundant: when it is empty, `MAsset.afterSave` fills it with the ID of the asset (lines 627-633), and an imported asset gets the same number in its search key `VALUE` (`MAsset.java:215-216`).

## 1. Change in the schema

```sql
-- before (ps_dbmain.sql, line 69)
  INVENTORYNO VARCHAR(30),
-- after
ALTER TABLE A_ASSET DROP COLUMN INVENTORYNO;
```

Data: the seed database cannot measure this impact: like 17 of the 22 tables, `A_ASSET` is empty there (`0|0|0`). In a real installation, every inventory number is lost; to keep it, copy it first into another column (for example `VALUE`, when it is empty).

## 2. Impacted code

Command: `uv run tools/column_usage/column_usage.py A_ASSET.INVENTORYNO` (15 uses in 4 files), checked with `grep -rn "getInventoryNo\|setInventoryNo" target --include=*.java`, which finds one more line: `Doc_AssetSplit.java:149`, where the asset is a parameter of a lambda without a declared type, so `column_usage.py` cannot tell its table. Paths are relative to `target/org.adempiere.asset/src/main/java/base/org/compiere/asset/`.

| File | Line | Method | Use | What to change |
|---|---|---|---|---|
| `model/MAsset.java` | 215 | `MAsset(MIFixedAsset)` (import) | write | Remove `setInventoryNo(inventoryNo)`; keep `setValue(inventoryNo)` (line 216) |
| `model/MAsset.java` | 529, 533, 537, 539 | `beforeSave` | read, write | Remove the block *Set inventory number* (lines 528-539) |
| `model/MAsset.java` | 628, 632, 636, 638 | `afterSave` | read, write | Remove the same block (lines 627-638), a copy of the previous one |
| `model/MAssetAddition.java` | 230 | `createAsset` | read | The name gets the suffix `-<inventory number>`: use `getValue()` instead, or no suffix |
| `model/MAssetSplit.java` | 557 | `createAssetSplit` | copy (`PO.copyValues`) | Nothing: the copy goes through every column of the dictionary, so the column simply stops being copied |
| `model/MAssetSplit.java` | 559 | `createAssetSplit` | read | Same as `MAssetAddition:230` |
| `model/MAssetSplit.java` | 560 | `createAssetSplit` | read, write | Remove: the new asset already gets `VALUE` + suffix (line 558) |
| `acct/Doc_AssetSplit.java` | 100, 149 | `createFacts` | read | Remove `" @InventotyNo@ "` and the number from the descriptions of the accounting facts (source asset, then each new asset) |

Seen by the compiler: all 14 lines with `getInventoryNo()` or `setInventoryNo()`, because these methods disappear from `X_A_Asset` and `I_A_Asset` when they are regenerated. Not seen: none. The column name is not written in any SQL string, `get_Value("…")` or view, nor in the SQL stored in the application dictionary (`AD_Val_Rule`, `AD_Ref_Table`, `AD_Tab`, `AD_Column.ColumnSQL`) or in a database function: 0 match in each. Nothing breaks only at run time.

## 3. Outside the Java code

- Generated classes to regenerate: `I_A_Asset`, `X_A_Asset` (the constant `COLUMNNAME_InventoryNo` and its getter and setter disappear)
- SQL views: none
- Application dictionary: the column `AD_Column_ID = 59258` (`InventoryNo`, length 30, not mandatory) and the fields that show it in the windows
- Other sources of the schema: nothing to change. Neither `db/database/Create/Adempiere.sql` nor the DDLUtils model (`db/ddlutils/model/A_ASSET.xml`, `adempiere-model.xml`) has the column `INVENTORYNO`: no file outside `migration/` names it. These sources are already behind the database (step 1.2)
- Migration script: an XML file in `migration/` that removes the `AD_Column` record and its fields, then `ALTER TABLE A_ASSET DROP COLUMN INVENTORYNO`

The import table `I_FIXEDASSET` also has a column `INVENTORYNO`. It can stay: after the change, the import still uses it to fill `VALUE` (`MAsset.java:216`).

## 4. What to do

1. Decide what replaces the inventory number for the users: the search key `VALUE`, or nothing.
2. Copy the existing numbers if they must be kept.
3. Remove the column from the dictionary and regenerate `I_A_Asset` and `X_A_Asset`.
4. Fix the 14 lines that no longer compile, as in the table above.
5. Write the migration script, with the `DROP COLUMN` last.

Automatic propagation: not possible. An S- change has no co-transformation. However, the compiler lists every line to change, so the adaptation is guided.

## Summary

| Files | Lines | Not seen by the compiler | Difficulty |
|---|---|---|---|
| 4 | 15 (14 to change) | 0 | low |
