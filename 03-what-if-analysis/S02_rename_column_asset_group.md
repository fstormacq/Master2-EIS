# S02: Rename the column `A_ASSET.A_ASSET_GROUP_ID`

| | |
|---|---|
| Change | Rename the column to `A_ACCT_GROUP_ID`, a role name: the group gives the accounting defaults of the asset |
| Elements | `A_ASSET.A_ASSET_GROUP_ID` (`in_lss = yes`), FK `AASSETGROUP_AASSET` → `A_ASSET_GROUP` |
| Level | Logical: the requirements do not change, only a name |
| Class | S=: an attribute is renamed |

The difficulty is the name itself: `A_ASSET_GROUP_ID` exists in 8 tables and 3 views (`A_ASSET_GROUP`, where it is the primary key, `A_ASSET_GROUP_ACCT`, `C_INVOICELINE`, `GL_JOURNALLINE`, `I_ASSET`, `I_FIXEDASSET`, `M_PRODUCT_CATEGORY`, `RV_ASSET_*`). Only the column of `A_ASSET` changes, so a global search and replace would be wrong.

## 1. Change in the schema

```sql
-- before (ps_dbmain.sql, lines 19 and 859)
  A_ASSET_GROUP_ID NUMERIC(10) NOT NULL,
ALTER TABLE A_ASSET ADD CONSTRAINT AASSETGROUP_AASSET FOREIGN KEY (A_ASSET_GROUP_ID) REFERENCES A_ASSET_GROUP (A_ASSET_GROUP_ID);
-- after
ALTER TABLE A_ASSET RENAME COLUMN A_ASSET_GROUP_ID TO A_ACCT_GROUP_ID;
```

PostgreSQL keeps the FK on the renamed column. Data: no value is lost or converted.

## 2. Impacted code

Command: `uv run tools/column_usage/column_usage.py A_ASSET.A_ASSET_GROUP_ID` (23 uses in 8 files), checked with `grep -rn "getA_Asset_Group_ID\|setA_Asset_Group_ID\|COLUMNNAME_A_Asset_Group_ID" target --include=*.java` (63 lines, all tables together). The other A_ASSET lines found by `grep` are in comments (`MAsset.java:569-571`, `MAssetGroup.java:138`) or in a test (`TestMAsset.java:75`). Paths are relative to `target/org.adempiere.asset/src/main/java/base/org/compiere/asset/`, except `MIssueProject` (`target/base/src/org/compiere/model/`).

| File | Line | Method | Use | What to change |
|---|---|---|---|---|
| `model/MAsset.java` | 183, 226, 350 | constructors, `setAssetGroup` | write | `setA_Acct_Group_ID(…)` |
| `model/MAsset.java` | 361, 542, 544, 550, 554, 556, 558 | `getAssetGroup`, `beforeSave` | read, write | `getA_Acct_Group_ID()`, `setA_Acct_Group_ID(…)` |
| `model/MAsset.java` | 653, 662 | `afterSave` | read | `getA_Acct_Group_ID()` |
| `model/MAssetAddition.java` | 81, 147, 195, 205 | `beforeSave`, `createAsset` | read, write | same renaming, only for `asset.`; `product.getA_Asset_Group_ID()` (line 195) does not change |
| `model/MDepreciationWorkfile.java` | 259 | constructor | read | same renaming |
| `model/validator/FixedAsset.java` | 424, 439 | `beforeSave` | read | `asset.getA_Acct_Group_ID()`; `invoiceLine.…` does not change |
| `model/MAssetGroup.java` | 143 | `updateAsset` | constant | `MAsset.COLUMNNAME_A_Acct_Group_ID` |
| `MIssueProject.java` | 134 | `setA_Asset_ID` | **SQL string** | `a.A_Asset_Group_ID` → `a.A_Acct_Group_ID`; `ag.A_Asset_Group_ID` (the PK of the group) does not change |
| `process/AssetDelivery.java` | 100 | `doIt` | **SQL string** (where clause of a `Query` on `A_Asset`) | `"A_Acct_Group_ID = ?"` |
| `model/MAssetSplit.java` | 557 | `createAssetSplit` | copy (`PO.copyValues`) | Nothing |
| `target/org.adempiere.asset/src/test/java/base/org/compiere/model/TestMAsset.java` | 75 | test | write | `setA_Acct_Group_ID` on the mock |

Seen by the compiler: the 20 lines with an accessor or the constant `COLUMNNAME_A_Asset_Group_ID` (they are renamed in `X_A_Asset` and `I_A_Asset`), plus the test. Not seen: the 2 SQL strings (`MIssueProject:134`, `AssetDelivery:100`), which compile and only fail at run time, with an unknown column, and the 3 views. In PostgreSQL, `RENAME COLUMN` updates the views already created in the database, so they keep working; but their source files still use the old name, and fail when the views are created again (new installation, migration that recreates them).

Not to change, although they contain the same name: the SQL strings on other tables (`ImportFixedAsset.java:127-196` on `I_FixedAsset` and `M_Product_Category`, `FixedAsset.java:385` and `:401` on `A_Asset_Group`), the parameters of processes (`AssetDeliveryAbstract`, `ImportFixedAssetAbstract`, `SvrProcess:285`), and the message `@A_Asset_Group_ID@` (`FixedAsset.java:418`), which is a label.

## 3. Outside the Java code

- Generated classes to regenerate: `I_A_Asset`, `X_A_Asset` (`getA_Acct_Group_ID()`, `setA_Acct_Group_ID()`, `COLUMNNAME_A_Acct_Group_ID`; the getter of the group, `getA_Asset_Group()`, becomes `getA_Acct_Group()`, and is called by no hand-written code)
- SQL views: `RV_ASSET_CUSTOMER`, `RV_ASSET_DELIVERY`, `RV_ASSET_SUMMONTH`. The database updates them by itself, but their source files (`db/ddlutils/postgresql/views/`) must be changed: their `SELECT` must read `a.A_Acct_Group_ID`. They can keep `A_ASSET_GROUP_ID` as the name of their own column (declared at the top of each file), so that the views and their dictionary columns do not change for their users
- Other sources of the schema: the creation scripts `db/database/Create/Adempiere.sql`, `db/database/DatabaseBuild.sql` and `db/database/Create/Views.sql`, and the DDLUtils model (`db/ddlutils/model/A_ASSET.xml`, `db/ddlutils/adempiere-model.xml`) also name the column. They must be changed too, or they drift further from the database (step 1.2 already found these sources out of sync). The exports of the dictionary in `db/ddlutils/data/` (`AD_COLUMN.xml`, `AD_ELEMENT.xml`, `adempiere-data.xml`) follow the dictionary when they are exported again
- Application dictionary: the column `AD_Column_ID = 8051` takes its name from the element `AD_Element_ID = 1929`, shared by 11 columns (the 8 tables and the 3 views). Renaming the element would rename all 11: a new element `A_Acct_Group_ID` must be created, and only column 8051 moved to it
- Migration script: an XML file in `migration/` that creates the element, updates column 8051, renames the column (`ALTER TABLE … RENAME COLUMN`) and recreates the 3 views. No other SQL of the dictionary uses the name (`AD_Val_Rule`, `AD_Ref_Table`, `AD_Tab`, `AD_Column.ColumnSQL`, database functions: 0 match)

## 4. What to do

1. Create the element `A_Acct_Group_ID` and move column 8051 to it; regenerate `I_A_Asset` and `X_A_Asset`.
2. Fix the 20 lines and the test that no longer compile, changing only the calls on an asset.
3. Fix the 2 SQL strings by hand, changing only the alias of `A_Asset`.
4. Change the `SELECT` of the source files of the 3 views.
5. Write the migration script.
6. Test the 2 SQL strings at run time (issue tracking of assets, process *Asset Delivery*): the compiler cannot check them.

Automatic propagation: possible in principle, since the change is S=: a co-transformation can rename the column and every reference to it. Here it would need to tell the column of `A_ASSET` from the 10 other columns of the same name, including inside SQL strings; a plain text replacement does not.

## Summary

| Files | Lines | Not seen by the compiler | Difficulty |
|---|---|---|---|
| 7 Java files, 1 test, 3 views | 23 (22 to change), plus 1 test and 3 views | 2 SQL strings, 3 views | medium |
