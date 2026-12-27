# S06: Merge `A_DEPRECIATION`, `A_DEPRECIATION_METHOD` and `A_DEPRECIATION_CONVENTION`

| | |
|---|---|
| Change | The 3 catalogues of depreciation parameters become one table, `A_DEPRECIATION`, with a new column `A_DEPRECIATION_KIND` that tells the kind of each row: calculation (`D`), adjustment method (`M`) or first-year convention (`C`) |
| Elements | `A_DEPRECIATION`, `A_DEPRECIATION_METHOD`, `A_DEPRECIATION_CONVENTION` (`in_lss = yes`); the 21 columns that point to them through the dictionary: 12 FK columns (6 in `A_ASSET_ACCT`, 6 in `A_ASSET_GROUP_ACCT`) and 9 text columns without a declared FK (`DEPRECIATIONTYPE`, `CONVENTIONTYPE` and `A_DEPRECIATION_CALC_TYPE` in `A_ASSET_CHANGE`, `A_ASSET_GROUP_ACCT` and `I_ASSET`) |
| Level | Logical: the requirements do not change, only how they are stored |
| Class | S=: entity types are merged, and the new column keeps what told them apart |

The 3 tables have almost the same columns: a name, a description, a type code (`DEPRECIATIONTYPE`, or `CONVENTIONTYPE` for the conventions), a text (`TEXT`, or `TEXTMSG`) and `PROCESSED`. `A_DEPRECIATION` alone has `SCRIPT`, `A_DEPRECIATION_CONVENTION` alone `PROCESSING`. The merged table is `A_DEPRECIATION`: its rows keep their IDs, and the rows of the 2 other tables are added to it.

## 1. Change in the schema

```sql
-- before: 3 tables (ps_dbmain.sql), each with its own primary key
CREATE TABLE A_DEPRECIATION ( A_DEPRECIATION_ID …, NAME …, DEPRECIATIONTYPE …, SCRIPT …, TEXT …, … );
CREATE TABLE A_DEPRECIATION_METHOD ( A_DEPRECIATION_METHOD_ID …, NAME …, DEPRECIATIONTYPE …, TEXT …, … );
CREATE TABLE A_DEPRECIATION_CONVENTION ( A_DEPRECIATION_CONVENTION_ID …, NAME …, CONVENTIONTYPE …, TEXTMSG …, PROCESSING …, … );
-- after
ALTER TABLE A_DEPRECIATION ADD COLUMN A_DEPRECIATION_KIND CHAR(1) DEFAULT 'D' NOT NULL;
ALTER TABLE A_DEPRECIATION ADD COLUMN PROCESSING CHAR(1);
-- then: copy the rows of the 2 tables with new IDs, point the 12 FK to A_DEPRECIATION,
-- renumber the values of the 9 text columns, drop the 2 tables
```

Data: unlike the other tables of the scenarios, these catalogues are filled in the seed database: 11 calculations (`SL`, `DB200`, `SYD`…), 3 methods (`MDI`, `LDI`, `YDI`) and 6 conventions (`FMCON`, `HYCON`…). All the IDs collide: the 3 tables number their rows from 50000, so 3 methods and 6 conventions have the same ID as a calculation. The rows of the methods and of the conventions must get new IDs, and every row of `A_ASSET_ACCT` and `A_ASSET_GROUP_ACCT` that points to them must be updated with the new ID. In the seed database, the FK columns do not point to them yet (`A_ASSET_ACCT` is empty, and the 7 rows of `A_ASSET_GROUP_ACCT` leave `A_DEPRECIATION_METHOD_ID` and `A_DEPRECIATION_CONV_ID` empty), but the text columns do: in the 7 rows of `A_ASSET_GROUP_ACCT`, `CONVENTIONTYPE` and `A_DEPRECIATION_CALC_TYPE` both hold `'50000'`, the ID of the convention `FMCON` and of the method `MDI`. These 14 values must be renumbered too. Otherwise, after the merge, `'50000'` would designate the calculation `DB200` (200% Declining Balance), which keeps its ID, and the data would be wrong without any error. `A_ASSET_CHANGE` and `I_ASSET` are empty; in a real installation, their rows must be updated too. The type codes, on the other hand, do not collide, so `DEPRECIATIONTYPE` can hold the codes of the 3 kinds.

## 2. Impacted code

Commands: `uv run tools/column_usage/column_usage.py A_DEPRECIATION` (10 uses in 2 files), `… A_DEPRECIATION_METHOD` (3 uses in 1 file), `… A_DEPRECIATION_CONVENTION` (1 use in 1 file), checked with `grep` on the accessors of the 12 FK columns and on the classes `MDepreciation`, `MDepreciationMethod` and `MDepreciationConvention`. Paths are relative to `target/org.adempiere.asset/src/main/java/base/org/compiere/asset/`.

The search shows something unexpected: **the classes `MDepreciationMethod` and `MDepreciationConvention` are used nowhere**. No other class names them, and no line of code reads the 8 FK columns that point to these 2 tables (`A_DEPRECIATION_METHOD_ID`, `A_DEPRECIATION_CONV_ID` and their `_F_` versions). Their 4 uses (3 and 1) are all inside their own class. Only the window and the dictionary use these 2 tables.

| File | Line | Method | Use | What to change |
|---|---|---|---|---|
| `model/MDepreciationMethod.java` | whole class | `get`, `addToCache`, `invoke` | class of `A_Depreciation_Method` (`extends X_A_Depreciation_Method`) | Remove it, since it is not used, or move its `invoke` into `MDepreciation`. It no longer compiles once `X_A_Depreciation_Method` disappears |
| `model/MDepreciationConvention.java` | whole class | `get`, `invoke` | class of `A_Depreciation_Convention` | Same |
| `model/MDepreciation.java` | 107-110 | `get(ctx, type)` | query `DepreciationType=? AND AD_Client_ID IN (0,?)` | Nothing needed, since the codes of the 3 kinds do not collide; adding `A_Depreciation_Kind='D'` makes it safe |
| `controller/CalloutAsset.java` | 137-139 | `fieldClear` | SQL `SELECT DepreciationType FROM A_Depreciation WHERE A_Depreciation_ID=…` | Nothing: the table keeps its name, and the calculations keep their IDs |
| `model/MDepreciationWorkfile.java` | 620-621 | | `MDepreciation.get(ctx, id)` on `A_Depreciation_ID` and `A_Depreciation_F_ID` | Nothing, same reason |
| `model/MAssetAcct.java` | 159-165 | | copy of `A_Depreciation_ID` and `A_Depreciation_F_ID` from the asset | Nothing |
| `model/MIFixedAsset.java` | 306-311 | | `MDepreciation.get(ctx, default type)` | Nothing |

Seen by the compiler: the 2 classes `MDepreciationMethod` and `MDepreciationConvention`, whose generated parent classes disappear. Not seen: nothing in the Java code. The work is in the data and the dictionary.

One subtle point: each class keeps its objects in a cache named after its table (`CCache`, for example `"A_Depreciation_Convention"` in `MDepreciationConvention.java:41`), and ADempiere empties the caches whose name starts with the name of a table when a row of that table changes (`CacheMgt.reset`, line 155). If the 2 classes were kept, their caches would still be emptied, since `"A_Depreciation_Method"` starts with `"A_Depreciation"`, but only by the luck of the names.

A second subtle point: 9 text columns point to the catalogues without a declared FK. They are the non-standard FK of step 1.4 (group 5b): text columns that the dictionary describes as references to a catalogue. Neither the compiler nor `column_usage.py` sees them, since no FK and no hand-written code names them (their getters are never called). They were found by listing every column of the dictionary that uses a reference to one of the 3 catalogues (see `REPRODUCE.md`, section 3.2).

## 3. Outside the Java code

- Generated classes to regenerate: `I_A_Depreciation`, `X_A_Depreciation` (new column); `I_A_Depreciation_Method`, `X_A_Depreciation_Method`, `I_A_Depreciation_Convention`, `X_A_Depreciation_Convention` disappear; `X_A_Asset_Acct`, `X_A_Asset_Group_Acct` and their interfaces, whose getters `getA_Depreciation_Method()` and `getA_Depreciation_Conv()` return the type of the target table
- SQL views: none name the 3 tables
- Application dictionary:
  - the tables `AD_Table_ID = 53124` (`A_Depreciation_Method`) and `53125` (`A_Depreciation_Convention`) and their 2 sequences are removed;
  - the 12 FK columns and the 9 text columns use the reference type *Table* (18), through 4 references (`AD_Reference_Value_ID`, records of `AD_Ref_Table`): 53264 to the calculations, 53267 to the conventions, 53362 and 53266 to the methods (53266 only for `I_Asset.A_Depreciation_Calc_Type`). The references of the methods and of the conventions must point to `A_Depreciation`, with a filter on the kind (`A_Depreciation_Kind='M'`, `='C'`), so that each field keeps showing only its kind; the 21 columns themselves keep their names;
  - the reference to `A_Depreciation` must get the filter `A_Depreciation_Kind='D'`;
  - the windows of the 3 catalogues become tabs of `A_Depreciation`, each with a filter on the kind;
  - the lists of values of `DEPRECIATIONTYPE` and `CONVENTIONTYPE` become one list, or a validation by kind.
- Other sources of the schema: `db/database/Create/Adempiere.sql`, the DDLUtils model (`adempiere-model.xml`, `model/A_DEPRECIATION_CONVENTION.xml`, and the models of `A_ASSET_ACCT` and `A_ASSET_GROUP_ACCT`, which name the targets of their FK), and the data files of the 3 tables in `db/ddlutils/data/`
- Migration script: create the column, copy the rows with new IDs, update the 12 FK columns, the values of the 9 text columns (14 values in the seed database) and the 4 references, remove the 2 tables from the dictionary and from the database

## 4. What to do

1. Add `A_DEPRECIATION_KIND` (and `PROCESSING`) to `A_DEPRECIATION`; regenerate the classes.
2. Copy the 3 methods and the 6 conventions into `A_DEPRECIATION`, with new IDs from its sequence; keep a table of the old and new IDs.
3. Update, with this table, the FK columns of methods and conventions in `A_ASSET_ACCT` and `A_ASSET_GROUP_ACCT`, and the text columns `CONVENTIONTYPE` and `A_DEPRECIATION_CALC_TYPE` in `A_ASSET_GROUP_ACCT`, `A_ASSET_CHANGE` and `I_ASSET`.
4. Point the 4 references of the dictionary to `A_Depreciation` with a filter on the kind, and merge the windows.
5. Remove `MDepreciationMethod` and `MDepreciationConvention`, or move their logic into `MDepreciation`.
6. Remove the 2 tables, their dictionary records and their sequences.

Automatic propagation: possible in principle (S=), since the new column keeps the information. But it needs the renumbering of the IDs and the update of every row that points to them, including the text columns that no FK declares, which is a data migration more than a change of code.

## Summary

| Files | Lines | Not seen by the compiler | Difficulty |
|---|---|---|---|
| 2 Java classes, never used (to remove) | 0 other line to change | the renumbering of 9 IDs; the update of the 12 FK columns and of the 9 text columns (14 values in the seed database); 4 references of the dictionary | medium |
