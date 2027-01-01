# S05: Change the type of `A_ASSET.INVENTORYNO` to a number

| | |
|---|---|
| Change | The inventory number becomes a number: `VARCHAR(30)` → `NUMERIC(10)` |
| Elements | `A_ASSET.INVENTORYNO` (`in_lss = yes`: 8 reads, 6 writes in `used_columns.csv`) |
| Level | Conceptual: a new business rule, "an inventory number is a number" |
| Class | S-: the domain of the attribute is restricted (only digits remain allowed) |

The change looks natural: when the number is empty, `MAsset.afterSave` fills it with the ID of the asset (lines 627-633), which is a number. The same 15 uses as in S03 are impacted, but differently: here the question is which lines use the value as text.

## 1. Change in the schema

```sql
-- before (ps_dbmain.sql, line 69)
  INVENTORYNO VARCHAR(30),
-- after
ALTER TABLE A_ASSET ALTER COLUMN INVENTORYNO TYPE NUMERIC(10) USING INVENTORYNO::NUMERIC;
```

Data: the seed database cannot measure this impact (`A_ASSET` is empty there). In a real installation, the conversion fails on any number that is not made of digits only. Such numbers can exist: the import copies the inventory number of the file as it is (`MAsset.java:212-215`), for example `INV-2024-001`. Leading zeros are also lost (`007` becomes `7`). The rows must be checked and cleaned before the `ALTER TABLE`, for example with `WHERE INVENTORYNO !~ '^[0-9]+$'`.

## 2. Impacted code

Command: `uv run tools/column_usage/column_usage.py A_ASSET.INVENTORYNO` (15 uses in 4 files), plus `Doc_AssetSplit.java:149`, which the script does not see (see S03). Paths are relative to `target/org.adempiere.asset/src/main/java/base/org/compiere/asset/`.

After the change, the dictionary type is *Integer*, so the generated getter returns an `int` instead of a `String`, and the setter takes an `int`.

| File | Line | Method | Use | What to change |
|---|---|---|---|---|
| `model/MAsset.java` | 215 | `MAsset(MIFixedAsset)` (import) | write | The import gives text (`I_FIXEDASSET.INVENTORYNO` stays `VARCHAR(30)`): convert it with `Integer.parseInt`, and decide what to do when it is not a number (reject the row, or keep it only in `VALUE`, line 216) |
| `model/MAsset.java` | 529, 533, 537 | `beforeSave` | read, write | Rewrite the block: `if (getInventoryNo() == 0) setInventoryNo(get_ID());`. The tests on text (`trim()`, `length()`, `equals("0")`) disappear |
| `model/MAsset.java` | 628, 632, 636 | `afterSave` | read, write | Same rewrite |
| `model/MAssetSplit.java` | 560 | `createAssetSplit` | read, write | `getInventoryNo() + sufixValue` builds a text (`"123" + "01"`): it must become a number, and a new numbering rule is needed (`12301` may exceed 10 digits) |
| `model/MAsset.java` | 539, 638 | `beforeSave`, `afterSave` | read (log) | Nothing: the number is added to a text, which still compiles |
| `model/MAssetAddition.java` | 230 | `createAsset` | read | Nothing: same reason (name `<name>-<number>`) |
| `model/MAssetSplit.java` | 559 | `createAssetSplit` | read | Nothing: same reason |
| `acct/Doc_AssetSplit.java` | 100, 149 | `createFacts` | read | Nothing: `append()` also accepts a number |
| `model/MAssetSplit.java` | 557 | `createAssetSplit` | copy (`PO.copyValues`) | Nothing: the copy follows the type of the dictionary |

Seen by the compiler: the 8 lines that assign the value to a `String` or pass a `String` to the setter (215, 529, 533, 537, 628, 632, 636, 560). Not seen: none of the lines to change. The 6 lines that only add the value to a text still compile and keep their meaning. What the compiler cannot see is the data: the conversion of existing values only fails at migration time. As in S03, the name is not written in any SQL string, view or SQL of the dictionary.

## 3. Outside the Java code

- Generated classes to regenerate: `I_A_Asset`, `X_A_Asset` (`getInventoryNo()` returns `int`, `setInventoryNo(int)`)
- SQL views: none
- Application dictionary: column `AD_Column_ID = 59258`, reference *String* (10) → *Integer* (11), length 30 → 10
- Other sources of the schema: nothing to change. Neither `db/database/Create/Adempiere.sql` nor the DDLUtils model (`db/ddlutils/model/A_ASSET.xml`, `adempiere-model.xml`) has the column `INVENTORYNO`: no file outside `migration/` names it. These sources are already behind the database (step 1.2)
- Migration script: an XML file in `migration/` that changes the reference and the length of the column, after a step that cleans the values that are not numbers, then the `ALTER TABLE`

The import table `I_FIXEDASSET.INVENTORYNO` keeps the type *String*: an import file contains text, and the conversion is done in `MAsset.java:215`.

## 4. What to do

1. Look for the existing values that are not made of digits, and decide what to do with them (move them to `VALUE`, renumber them).
2. Decide the numbering rule of the assets created by a split (today: number + 2-digit suffix).
3. Change the reference and the length in the dictionary, and regenerate `I_A_Asset` and `X_A_Asset`.
4. Fix the 8 lines that no longer compile.
5. Write the migration script: cleaning first, then the change of type.

Automatic propagation: not possible. An S- change has no co-transformation, and the cleaning of the data needs a decision.

## Summary

| Files | Lines | Not seen by the compiler | Difficulty |
|---|---|---|---|
| 4 | 15 (8 to change) | 0 lines; the conversion of the existing data | medium |
