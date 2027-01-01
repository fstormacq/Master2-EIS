# S01: Rename the table `A_ASSET_GROUP`

| | |
|---|---|
| Change | Rename the table `A_ASSET_GROUP` to `A_ASSET_CATEGORY`, the name used by the users |
| Elements | `A_ASSET_GROUP` (`in_lss = yes`); the 7 FK that point to it: `A_ASSET`, `A_ASSET_GROUP_ACCT`, and 5 tables outside the 22 (`C_INVOICELINE`, `GL_JOURNALLINE`, `I_ASSET`, `I_FIXEDASSET`, `M_PRODUCT_CATEGORY`) |
| Level | Logical: the requirements do not change, only a name |
| Class | S=: an entity type is renamed |

Scope: only the table is renamed. Its columns keep their names, including the primary key `A_ASSET_GROUP_ID`, which then no longer follows the convention `<TABLE>_ID` (renaming it is S02, on 11 columns). The child table `A_ASSET_GROUP_ACCT` also keeps its name.

## 1. Change in the schema

```sql
-- before (ps_dbmain.sql)
CREATE TABLE A_ASSET_GROUP (
-- after
ALTER TABLE A_ASSET_GROUP RENAME TO A_ASSET_CATEGORY;
```

PostgreSQL keeps the 7 FK, which point to the table and not to its name. Data: no value is lost or converted.

## 2. Impacted code

Command: `uv run tools/column_usage/column_usage.py A_ASSET_GROUP`, checked with `grep -rniP 'a_asset_group(?![_a-z0-9])' target --include=*.java` (the name of the table alone, without `A_Asset_Group_ID` or `A_Asset_Group_Acct`). Paths are relative to `target/org.adempiere.asset/src/main/java/base/org/compiere/asset/`, except `MIssueProject` and `MProduct` (`target/base/src/org/compiere/model/`).

The 52 uses of the columns given by the script do not change, since the columns keep their names. What changes is every place that names the table.

**The name of the table in a string (not seen by the compiler)**

| File | Line | Method | Use | What to change |
|---|---|---|---|---|
| `model/validator/FixedAsset.java` | 362 | `beforeSave` | SQL `FROM A_Asset_Group` | `A_Asset_Category` |
| `model/validator/FixedAsset.java` | 385 | `afterSave` | SQL `UPDATE A_Asset_Group` | same |
| `model/validator/FixedAsset.java` | 401 | `beforeDelete` | SQL `FROM A_Asset_Group` | same |
| `process/ImportFixedAsset.java` | 127 | `doIt` | SQL `FROM A_Asset_Group t` | same |
| `MIssueProject.java` | 133 | `setA_Asset_ID` | SQL `FROM A_Asset_Group ag` | same |
| `MProduct.java` | 515 | `isOneAssetPerUOM` | `MTable.get(getCtx(), "A_Asset_Group")` | same (this line was missing from the inventory of step 2.2 and has been added) |

**The model class (seen by the compiler, once renamed)**

The generated classes take the name of the table: `X_A_Asset_Group` and `I_A_Asset_Group` become `X_A_Asset_Category` and `I_A_Asset_Category`.

| File | Line | Use | What to change |
|---|---|---|---|
| `model/MAssetGroup.java` | 22, 30 | `import` and `extends X_A_Asset_Group` | `X_A_Asset_Category` |
| `model/MAssetGroup.java` | 38, 45, 55, 66, 71, 75, 142 | the model class itself: cache, 2 constructors, `get`, `updateAsset` | `MAssetCategory`, and rename the file to `MAssetCategory.java` (see below); the comments at lines 37, 48, 58 and 188 too |
| 8 files (`FixedAsset` 8, `MAsset` 8, `MAssetGroupAcct` 5, `MAssetType` 1, `MIFixedAsset` 1, `UseLifeImpl` 2, tests `IT_MAsset` 5 and `TestMAsset` 3) | 33 lines | uses of the class `MAssetGroup` | `MAssetCategory` |

The model class must be renamed too, although nothing forces it at compile time. ADempiere finds the model class of a table from its name (`MTable.getClass`, lines 287-305): it removes the prefix `A_` and the underscores, and looks for `M<name>` in the model package of the entity type of the table (`FA`, package `org.compiere.asset.model`). So `A_Asset_Group` gives `org.compiere.asset.model.MAssetGroup`, and `A_Asset_Category` would give `MAssetCategory`. If the class keeps its old name, the code still compiles, but a group read through the dictionary (the windows, or `MTable.get(…).getPO(…)` as in `MProduct:515`) is created as a plain `X_A_Asset_Category`. Then `MAssetGroup.afterSave` no longer runs, and the cast `(MAssetGroup)po` in `FixedAsset.java:134` fails at run time.

**What changes by itself**

The code that uses the constant `Table_Name` instead of the name in a string follows the change when the classes are regenerated: `MAssetGroup.java:95` (`" FROM " + Table_Name`) and `FixedAsset.java:67` (`addModelChange(MAssetGroup.Table_Name, this)`). The same queries as `FixedAsset.java:362`, written with the constant, would need no change.

Seen by the compiler: the 2 lines of `MAssetGroup` and, once the class is renamed, its own 7 lines and the 33 lines that use it. Not seen: the 6 lines with the name in a string, and the lookup of the model class by name.

## 3. Outside the Java code

- Generated classes to regenerate: `I_A_Asset_Group`, `X_A_Asset_Group` (renamed), and the classes of the 7 tables that point to it, whose method `getA_Asset_Group()` returns `I_A_Asset_Group` (`X_A_Asset`, `X_C_InvoiceLine`, `X_GL_JournalLine`, `X_I_Asset`, `X_I_FixedAsset`, `X_M_Product_Category` and their `I_` interfaces)
- SQL views: none name the table
- Application dictionary: the table `AD_Table_ID = 542` (`TableName`), and its sequence `AD_Sequence_ID = 669`, named `A_Asset_Group`: ADempiere finds the sequence that gives the new IDs by the name of the table, so it must be renamed too. The reference `AD_Reference_ID = 53357` (type *Table*) is also named `A_Asset_Group`: it points to the table by its ID, so it keeps working, and its name is changed only for coherence. No SQL of the dictionary names the table (`AD_Val_Rule`, `AD_Ref_Table`, `AD_Tab`, `AD_Column.ColumnSQL`, database functions: 0 match)
- Other sources of the schema: `db/database/Create/Adempiere.sql` and the DDLUtils model (`db/ddlutils/model/A_ASSET_GROUP.xml`, `adempiere-model.xml`, and the models of the tables that point to it, which name it as the target of their FK). The exports of the dictionary in `db/ddlutils/data/` (`AD_TABLE.xml`, `AD_SEQUENCE.xml`, the data file `A_ASSET_GROUP.xml`) and the translations in `data/*/` follow the dictionary when they are exported again
- Migration script: an XML file in `migration/` that renames the table and its sequence in the dictionary, then `ALTER TABLE … RENAME TO`

## 4. What to do

1. Rename the table and its sequence in the dictionary; regenerate the classes of `A_Asset_Group` and of the 7 tables that point to it.
2. Rename the model class `MAssetGroup` to `MAssetCategory` (file and class), and fix the 42 lines that no longer compile.
3. Fix the 6 strings by hand.
4. Write the migration script, and update `Adempiere.sql` and the DDLUtils model.
5. Test at run time the paths of the 6 strings and the loading of a group from its window.

Automatic propagation: possible in principle (S=), and simpler than for S02, since the name `A_Asset_Group` alone is not shared. A co-transformation would still need to know that the model class is found by its name.

## Summary

| Files | Lines | Not seen by the compiler | Difficulty |
|---|---|---|---|
| 12 Java files (2 of them tests) | 48 to change: 6 strings, 9 in `MAssetGroup`, 33 uses of the class | 6 strings, and the lookup of the model class by name | high |
