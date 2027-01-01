# S04: Add a mandatory column to `A_ASSET`

| | |
|---|---|
| Change | A new column `A_ACQUISITION_COST NUMERIC NOT NULL` (the cost of the asset when it was acquired), required by a new accounting rule. Two variants: without a default value (A), with a default value (B) |
| Elements | `A_ASSET` (56 columns in the LSS): every place that creates an asset |
| Level | Conceptual: a new piece of information is required |
| Class | S+: an attribute is added |

## 1. Change in the schema

```sql
-- variant A: no default value
ALTER TABLE A_ASSET ADD COLUMN A_ACQUISITION_COST NUMERIC NOT NULL;
-- variant B: with a default value
ALTER TABLE A_ASSET ADD COLUMN A_ACQUISITION_COST NUMERIC DEFAULT 0 NOT NULL;
```

Data: in variant A, the `ALTER TABLE` fails as soon as the table holds a row, since the existing assets have no value: the migration must first add the column as nullable, fill it, then add `NOT NULL`. The seed database cannot show this (`A_ASSET` is empty there).

## 2. Impacted code

Commands: `uv run tools/column_usage/column_usage.py A_ASSET` (33 accesses to the table in 17 files, inventory of step 2.2), and `grep -rn "new MAsset" target --include=*.java` to keep only the creations. Paths are relative to `target/org.adempiere.asset/src/main/java/base/org/compiere/asset/`.

A new column breaks nothing that exists: no line stops compiling. What matters is where an asset is created, since in variant A each creation must give the value.

| File | Line | Method | Use | What to change (variant A) |
|---|---|---|---|---|
| `model/MAsset.java` | 161 | `MAsset(MMatchInv)` (from an invoice, called by `MAssetAddition:226`) | creation | Set the cost, for example from the invoice line |
| `model/MAsset.java` | 204 | `MAsset(MIFixedAsset)` (import, called by `MAssetAddition:237`) | creation | Set the cost from the import file: `I_FIXEDASSET` needs the same column, and `ImportFixedAsset` its check |
| `model/MAsset.java` | 241 | `MAsset(MProject)` (from a project, called by `MAssetAddition:244`) | creation | Set the cost, for example from the project |
| `model/MAsset.java` | 253 | `MAsset(MInOut, MInOutLine, int)` (from a delivery, called by `FixedAsset:223`) | creation | Set the cost |
| `model/MAssetSplit.java` | 556-557 | `createAssetSplit` | creation by copy (`PO.copyValues`) | Nothing: the new asset gets the cost of the source; to decide: divide it between the assets |
| `model/MAsset.java` | 273 | `MAsset(MInventory, …)` | creation | Nothing: this constructor is never called |
| window *Asset* | | | creation by the user | The field must be mandatory in the dictionary, so that the window asks for it |

No `INSERT INTO A_Asset` is written in SQL: every creation goes through the model class.

Seen by the compiler: nothing. Not seen: all the creations above. In variant A, a creation that does not set the value fails at run time, on the `NOT NULL` constraint, when `saveEx()` writes the row. `PO` does not check the mandatory columns before: its method `isMandatoryOK()` exists (`PO.java:1868`) but is never called.

**Variant B: no line to change.** A default value is used by every creation, by two mechanisms:
- a default value in the dictionary (`AD_Column.DefaultValue`) is set on every new object by `PO.setStandardDefaults` (`PO.java:1753`);
- a default value in the database also works, since `PO` leaves out of the `INSERT` the columns whose value is null (`PO.java:2813`, "Don't insert NULL values (allows Database defaults)").

`A_ASSET` already uses both. Of its 21 `NOT NULL` columns, 8 have a default in the dictionary (`A_ASSET_STATUS`, `A_ASSET_ACTION`, `A_ASSETTYPE`, `PROCESSED`…), 6 only in the database (`ISOWNED`, `ISDEPRECIATED`…), and the technical columns are set by `PO`. Only 4 business columns rely on the code: `VALUE`, `NAME`, `M_PRODUCT_ID`, set by the creations above, and `A_ASSET_GROUP_ID`, set in `beforeSave` from the default group.

## 3. Outside the Java code

- Generated classes to regenerate: `I_A_Asset`, `X_A_Asset` (a new getter, setter and constant)
- SQL views: none has to change; the views `RV_ASSET_*` list their columns, so they do not show the new one unless it is added
- Application dictionary: a new element and a new column on `A_Asset` (mandatory; with `DefaultValue` in variant B), and a field in the window *Asset*. The table `A_ASSET` is also shown in 8 other windows (*Fixed Asset Split*, *Asset Transfers*, *Project Info*…), which only select existing assets
- Other sources of the schema: `db/database/Create/Adempiere.sql` and the DDLUtils model (`db/ddlutils/model/A_ASSET.xml`, `adempiere-model.xml`) do not get the new column by themselves; without a change, they fall further behind the database (step 1.2 already found 13 columns of `A_ASSET` missing from the DDLUtils model)
- Migration script: an XML file in `migration/` that creates the element, the column and the field, then the `ALTER TABLE` (in variant A, in 3 steps: add, fill, `NOT NULL`)

## 4. What to do

1. Choose the variant: is there a sensible default value? If yes, variant B, and the work is only in the dictionary and the migration.
2. In variant A: decide where the value comes from for each kind of creation (invoice, import, project, delivery, split), and set it in the 4 constructors.
3. Add the column to `I_FIXEDASSET` if the import must provide it.
4. Fill the existing assets before the `NOT NULL`.
5. Test each kind of creation: only a run shows a missing value.

Automatic propagation: not possible. An S+ change has no co-transformation, and the value of a new piece of information cannot be invented.

## Summary

| Files | Lines | Not seen by the compiler | Difficulty |
|---|---|---|---|
| A: 1 (`MAsset`), plus the import and the window | A: 4 constructors to change; B: 0 | A: all 4 creations, and the window | A: medium; B: low |
