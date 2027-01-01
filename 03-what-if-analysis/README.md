# What-if analysis (step 3)

This README explains the results of step 3 and what we learn from them. Each scenario is described in its own file; this one gives the method, the summary table and the findings that come from several scenarios together.

The goal of step 3 is to find, for at least 10 changes of the **used physical schema** (PSS, the part of the physical schema that matches the LSS of step 2.5), which code (classes, methods, lines) would have to change. We prepare each change; we do not carry it out.

```
03-what-if-analysis/
|- ROADMAP_WHATIF.md                   # plan of the step: choice of the scenarios, progress
|- TEMPLATE.md                         # common structure of a scenario
|- S01_rename_table_asset_group.md     # one file per scenario
|- S02_rename_column_asset_group.md
|- S03_drop_inventoryno.md
|- S04_add_mandatory_column.md
|- S05_change_type_inventoryno.md
|- S06_merge_depreciation_tables.md
|- S11_add_index_asset_group.md        # optional: physical change
```

Status: S01 to S06 and S11 are done. S07 to S10 are in progress; S12 (optional, outside the PSS) is not written yet.

> *Draft written with Claude Opus 5.5 (AI-generated), 27.12.2026, from the scenario files; reviewed by Louca; see [`AI_USAGE.md`](../AI_USAGE.md).*

## Method

### Choice of the scenarios

Every scenario is about tables and columns of the LSS (`in_lss = yes` in [`used_columns.csv`](../02-access-analysis/logical-subschema/used_columns.csv)): on an element that the code never uses, the impact is zero and the scenario teaches nothing. The scenarios cover the 3 levels of change and the 3 semantic classes of lecture 6:

| Level | Meaning | Scenarios |
|---|---|---|
| Conceptual | the requirements change | S03, S04, S05 |
| Logical | only the way the requirements are stored changes | S01, S02, S06 |
| Physical | a technical change (access time, storage) | S11 |

| Class | Meaning | Scenarios |
|---|---|---|
| S= | no information is gained or lost (rename, merge) | S01, S02, S06 |
| S- | information is lost or the domain is restricted | S03, S05 |
| S+ | information or a constraint is added | S04, S11 |

### Impact analysis

For each scenario, we follow the same steps:

1. **The impact script** of step 2.5, [`tools/column_usage/column_usage.py`](../tools/column_usage/column_usage.py), on the table or the column: `uv run tools/column_usage/column_usage.py A_ASSET.INVENTORYNO`. It lists the uses in the hand-written Java code (accessors, SQL, `COLUMNNAME_*`, `Table_Name`, copies), the accesses of the inventory of step 2.2, the generated classes to regenerate and the SQL views.
2. **A raw search** (`grep`) on the accessors and the name, because the script has 3 limits:
   - on a table, it does not list the FK columns of the other tables that point to it;
   - it only knows the 22 tables;
   - it links a call to a table through the declared type of the variable, so it misses a lambda parameter without a type. The raw search of S03 found such a line (`Doc_AssetSplit.java:149`).
3. **Reading the code** around each line, to tell which lines must change and which compile and keep their meaning (for example, a value added to a text in S05).
4. **Checking what the compiler cannot see.** A scenario says "not seen: 0" only after these searches give no match: SQL strings and `get_Value("…")` in the Java code, the source files of the views, the SQL stored in the application dictionary (`AD_Val_Rule`, `AD_Ref_Table`, `AD_Tab`, `AD_Column.ColumnSQL`), the database functions, and the files that are not Java.
5. **Outside the Java code**: the generated classes (`X_*`, `I_*`), the views, the application dictionary, the other sources of the schema (`Adempiere.sql`, the DDLUtils model), and the migration script.

The seed database is used only for the dictionary and the catalogues. 17 of the 22 tables are empty there, `A_ASSET` included, so the impact on the data is reasoned from the code, not measured. The depreciation catalogues of S06 are the exception: they are filled.

Paths and line numbers refer to ADempiere `4ae098f`.

## Summary table

| # | Scenario | Level | Class | Files | Lines to change | Not seen by the compiler | Difficulty |
|---|---|---|---|---|---|---|---|
| [S01](S01_rename_table_asset_group.md) | Rename the table `A_ASSET_GROUP` | logical | S= | 12 Java files (2 tests) | 48: 6 strings, 9 in `MAssetGroup`, 33 uses of the class | 6 SQL strings; the model class found by its name | high |
| [S02](S02_rename_column_asset_group.md) | Rename the column `A_ASSET.A_ASSET_GROUP_ID` | logical | S= | 7 Java files, 1 test, 3 views | 22, plus 1 test and 3 views | 2 SQL strings; the source files of 3 views | medium |
| [S03](S03_drop_inventoryno.md) | Drop the column `A_ASSET.INVENTORYNO` | conceptual | S- | 4 | 14 (of 15 uses) | 0 | low |
| [S04](S04_add_mandatory_column.md) | Add a `NOT NULL` column to `A_ASSET` | conceptual | S+ | A: 1 (`MAsset`), plus the import and the window; B: 0 | A: 4 constructors; B: 0 | A: the 4 creations and the window (they fail at run time) | A: medium; B: low |
| [S05](S05_change_type_inventoryno.md) | Change the type of `A_ASSET.INVENTORYNO` to a number | conceptual | S- | 4 | 8 (of 15 uses) | 0 lines; the conversion of the existing data | medium |
| [S06](S06_merge_depreciation_tables.md) | Merge the 3 depreciation catalogues | logical | S= | 2 classes, never used (to remove) | 0 other line | the renumbering of 9 IDs; 12 FK columns and 9 text columns without a declared FK (14 values); 4 references of the dictionary | medium |
| S07 | Split `A_ASSET`: the location in a table of its own | | | | | | to do |
| S08 | Turn `A_ASSET` → `A_ASSET_GROUP` from 1-N into N-N | | | | | | to do |
| S09 | Drop the table `A_ASSET_TYPE` | | | | | | to do |
| S10 | Declare an implicit FK of step 1.4 | | | | | | to do |
| [S11](S11_add_index_asset_group.md) *(optional)* | Add an index on `A_ASSET.A_ASSET_GROUP_ID` | physical | S+ | 0 | 0 | 0 | low |
| S12 *(optional)* | Merge the 5 `A_ASSET_INFO_*` into `A_ASSET` (outside the PSS) | | | | | | to do |

"Lines to change" counts the lines of hand-written code. The generated classes, the dictionary and the migration script come on top, for every scenario except S11.

## What we learn

### 1. The generated layer turns most changes into compile errors

ADempiere generates `X_*` and `I_*` from the application dictionary (lecture 7). When a column is renamed, removed or changes type, its getter, setter and `COLUMNNAME_*` constant change at the next generation, and the compiler then lists the hand-written code to fix:

- S03: all 14 lines to change;
- S05: all 8 lines to change, and only those (the 6 lines that add the value to a text still compile and keep their meaning);
- S02: 20 of the 22 lines.

For these changes, the work is guided: the compiler gives the list, and the impact script only confirms it.

### 2. What the compiler does not see

The cost of a scenario comes from what escapes the compiler:

- **Names in strings.** SQL written in a string compiles whatever it names: 6 lines in S01 (`FixedAsset.java:362`, `:385`, `:401`, `ImportFixedAsset.java:127`, `MIssueProject.java:133`, `MProduct.java:515`), 2 in S02 (`MIssueProject.java:134`, `AssetDelivery.java:100`). They only fail at run time.
- **Names used at run time.** ADempiere finds the model class of a table from the table name (`MTable.getClass`, `MTable.java:287-305`): in S01, if `MAssetGroup` is not renamed `MAssetCategory`, the code compiles, but a group loaded through the dictionary is a plain `X_` object and the cast in `FixedAsset.java:134` fails. In S06, a cache is emptied when a table whose name is a prefix of the cache name changes (`CacheMgt.java:155`): it keeps working after a change only if its name still starts with the right table name.
- **Missing values.** In S04 variant A, a creation that does not set the new mandatory column fails at run time on the `NOT NULL` constraint. `PO` does not check the mandatory columns before the `INSERT`: `isMandatoryOK()` (`PO.java:1868`) is never called.
- **The data.** In S05, the conversion of existing values; in S06, the renumbering of 9 IDs and of the rows that point to them. The compiler sees neither.
- **Undeclared FK.** In S06, 9 text columns point to the catalogues through the dictionary, without a declared FK (the non-standard FK of step 1.4, group 5b). Neither the compiler nor the impact script sees them, and no hand-written code reads them. Yet 14 of their values hold an ID that the merge renumbers: without a change, they would designate another row, without any error. They were found only by listing the references of the dictionary.

### 3. The same query, written two ways

The code mixes names written by hand and generated constants. `MAssetGroup.java:95` writes `" FROM " + Table_Name`, and follows S01 by itself; `FixedAsset.java:362` writes `FROM A_Asset_Group` and must be fixed by hand. `MAssetGroup.java:143` uses `COLUMNNAME_A_Asset_Group_ID` and is seen by the compiler in S02; `AssetDelivery.java:100` writes `"A_Asset_Group_ID = ?"` and is not. Every string of section 2 could have been a constant.

### 4. The dictionary is part of the schema

Every scenario except S11 changes the dictionary as much as the database: `AD_Table` and `AD_Sequence` (S01: ADempiere finds the sequence of a table by its name, so it must be renamed too), `AD_Column` (S03, S05), `AD_Element` (S02), `AD_Reference` and `AD_Ref_Table` (S06). The dictionary also brings its own difficulties:

- an element is shared by all the columns of the same name: `A_Asset_Group_ID` (`AD_Element_ID = 1929`) is used by 11 columns, so renaming one column means creating a new element (S02);
- the indexes are not in the dictionary of this version (no `AD_TableIndex`), so S11 is a plain SQL step.

### 5. The other sources of the schema must be updated by hand

The creation scripts (`Adempiere.sql`, `DatabaseBuild.sql`, `Views.sql`), the DDLUtils model and the source files of the views do not follow the database. They are already out of sync: the DDLUtils model misses 13 columns of `A_ASSET`, `INVENTORYNO` included (S03, S05). For the views, PostgreSQL updates the views of the database after `RENAME COLUMN` (tested locally), but the source files keep the old name and fail when the views are created again (S02).

### 6. The class does not predict the cost

A co-transformation exists only for S= (lecture 6), but here S= is not the cheapest class:

- S01 (S=) is the most expensive scenario, and S03 (S-) the cheapest;
- S02 (S=) could be propagated in principle, but the name `A_ASSET_GROUP_ID` belongs to 11 columns, also inside SQL strings: a plain text replacement would be wrong;
- S06 (S=) costs almost nothing in the code, but needs a data migration;
- S04 (S+) costs nothing with a default value (variant B), since `PO` applies the defaults of the dictionary (`PO.java:1753`) and leaves null values out of the `INSERT`, so the defaults of the database also apply (`PO.java:2813`).

What decides the cost is where the name appears (generated code or strings) and whether the data must be converted.

## Findings for step 4

The scenarios bring evidence for the quality assessment:

| Finding | Evidence | Kind |
|---|---|---|
| Hard-coded table and column names in SQL strings, next to code that uses the generated constants | 8 lines in S01 and S02 (section 2), against `MAssetGroup.java:95` and `:143` | access code: weakness |
| Generated access layer: most changes are caught by the compiler | S03 (14 of 14), S05 (8 of 8), S02 (20 of 22) | access code: merit |
| Dead code | `MDepreciationMethod` and `MDepreciationConvention` used nowhere, and no code reads the 8 FK columns that point to their tables (S06); constructor `MAsset(MInventory, …)` never called (`MAsset.java:273`, S04) | access code: weakness |
| Duplicated code | the block *Set inventory number* is in `MAsset.beforeSave` (lines 528-539) and again in `afterSave` (lines 627-638) (S03) | access code: weakness |
| No check of the mandatory columns before the `INSERT` | `PO.isMandatoryOK()` never called (S04) | access code: weakness |
| Links by name, invisible to the compiler | model class found from the table name (`MTable.getClass`), caches emptied by prefix (`CacheMgt.reset`) (S01, S06) | access code: weakness |
| Sources of the schema out of sync | DDLUtils model, `Adempiere.sql`, source files of the views (S02, S03, S05) | schema: weakness |
| FK without index | `A_ASSET.A_ASSET_GROUP_ID`; `A_ASSET` has only its primary key and `A_ASSET_VALUE` (S11) | schema: weakness |
| Naming convention `<TABLE>_ID` for the FK | readable and useful for FK inference (step 1.4), but one name is shared by 11 columns and one dictionary element (S02) | schema: merit and cost |
| Text columns used as FK, without a declared FK | 9 `varchar` columns that the dictionary describes as references to the depreciation catalogues (step 1.4, group 5b; S06); the generated classes even read them as numbers (`int getConventionType()` in `X_A_Asset_Group_Acct`) | schema: weakness |
| Almost identical tables | the 3 depreciation catalogues have the same structure and IDs that collide (all start at 50000) (S06) | schema: weakness |

## Findings for step 2

The scenarios also checked the inventory of step 2.2 and the impact script:

- `MProduct.java:515` opens `A_Asset_Group` with `MTable.get(getCtx(), "A_Asset_Group")`, but was missing from [`accesses_other.csv`](../02-access-analysis/other-accesses/accesses_other.csv) (found in S01). It has been added;
- the inventory contained `MInOut.java:2111`, a line in a comment. It has been removed, with four other rows of the same kind;
- `column_usage.py` misses a lambda parameter without a declared type (`Doc_AssetSplit.java:149`, found in S03).

## Reproduce

The commands of each scenario are given in its section 2, and gathered with their expected results in [`REPRODUCE.md`](../REPRODUCE.md#32-scenarios), section 3.2.
