# Precision of the access script: manual review of a sample

Step 2.2. Manual check of 20 rows drawn at random from [`accesses_other.csv`](accesses_other.csv), to estimate the **precision** of [`tools/access_detection/find_accesses.py`](../../tools/access_detection/find_accesses.py). Reviewers: Florian Stormacq (08.12.2026).

## Sample

Drawn with a fixed random source, so that the same 20 rows come out on every run (from `02-access-analysis/other-accesses/`):

```bash
tail -n +2 accesses_other.csv | shuf -n 20 --random-source=<(yes) > sample.csv
```

## Method

For each row, open `target/<file>` at the given line and answer three questions:

1. **Is it a database access?** `new Query(...)` executed (`list`, `first`, `getIDs`…), `save*()` / `delete*()`, SQL sent through `DB.*` or a `PreparedStatement`, or a constructor `new M…(ctx, id, trx)` that loads a row.
2. **Is the table right?** For `QUERY_API` and `SQL`: the `Table_Name` constant or the table in the SQL text. For `PO`: the class of the variable (go back to its declaration), then the `X_A_…` class it extends (`class MAsset extends X_A_Asset` → `A_ASSET`).
3. **Is the operation plausible?** `SAVE` is accepted as is (`INSERT` or `UPDATE`, not decidable statically).

A row is **correct** if the answer to 1 and 2 is yes and the operation is plausible.

## Review

| # | file:line | mechanism | operation | tables | correct? | remark |
|---|---|---|---|---|---|---|
| 1 | `DepreciationWorkfileBuild.java:41` | QUERY_API | SELECT | A_DEPRECIATION_WORKFILE | yes | `Query(...).getIDs()` → `SELECT` on `A_DEPRECIATION_WORKFILE`; table via `MDepreciationWorkfile.Table_Name`, and `MDepreciationWorkfile extends X_A_Depreciation_Workfile` |
| 2 | `MAsset.java:653` | PO | SELECT | A_ASSET_GROUP | yes | `new MAssetGroup(ctx, getA_Asset_Group_ID(), trx)` loads the row by id → `SELECT` on `A_ASSET_GROUP` (`MAssetGroup extends X_A_Asset_Group`) |
| 3 | `DepreciationWorkfileBuild.java:47` | PO | SAVE | A_DEPRECIATION_WORKFILE | yes | `saveEx()` on an object loaded at line 45 (`new MDepreciationWorkfile(ctx, id, trx)`) → `UPDATE` in practice; `SAVE` accepted |
| 4 | `MAsset.java:667` | PO | SAVE | A_ASSET_ACCT | yes | `saveEx()` on a `MAssetAcct` **created** at line 665 (`new MAssetAcct(asset, assetgrpacct)` calls `this(ctx, 0, trx)`, then copies the group values) → `INSERT` in practice |
| 5 | `FixedAssetSplit.java:61` | PO | SAVE | A_ASSET_SPLIT | yes | `saveEx()` after `processIt()` on a `MAssetSplit` created at line 38 (`new MAssetSplit(ctx, 0, trx)`) and first inserted at line 55 → `UPDATE` in practice |
| 6 | `MAsset.java:692` | SQL | UPDATE | A_DEPRECIATION_WORKFILE | yes | `UPDATE A_Depreciation_Workfile SET IsDepreciated=? WHERE A_Asset_ID=?`, sent by `DB.executeUpdateEx` (line 695); table via `MDepreciationWorkfile.Table_Name` |
| 7 | `ImportFixedAsset.java:138` | SQL | SELECT | A_ASSET_GROUP_ACCT | yes | `UPDATE I_FixedAsset … AND NOT EXISTS (SELECT 1 FROM A_Asset_Group_Acct aga …)`, sent by `DB.executeUpdate` (line 140). The `UPDATE` is on `I_FixedAsset` (not studied); `A_ASSET_GROUP_ACCT` is **read** in the subquery on line 138 → `SELECT` on that table is right (see Conclusion) |
| 8 | `MAsset.java:782` | PO | SAVE | A_DEPRECIATION_WORKFILE | yes | `saveEx()` in a loop over the workfiles loaded at line 779 by `MDepreciationWorkfile.forA_Asset_ID(...)` (`Query.list()`), after `truncDepreciation()` → `UPDATE` in practice |
| 9 | `ImportFixedAsset.java:390` | PO | SAVE | A_ASSET_ADDITION | yes | `saveEx()` on the `MAssetAddition` returned at line 379 by `MAssetAddition.createAsset(ifa)`, which created it (id 0) and already inserted it (`MAssetAddition.java:175`) → `UPDATE` in practice |
| 10 | `MAssetAcct.java:125` | QUERY_API | SELECT | A_ASSET_ACCT | yes | `Query(...).first()` (lines 125-128) → `SELECT` on `A_ASSET_ACCT`; table via the `Table_Name` inherited from `X_A_Asset_Acct` |
| 11 | `ImportFixedAsset.java:404` | PO | SELECT | A_ASSET | yes | `new MAsset(ctx, assetAdd.getA_Asset_ID(), trx)` loads an existing asset → `SELECT` on `A_ASSET` (updated by `saveEx()` at line 409) |
| 12 | `MAssetAddition.java:175` | PO | SAVE | A_ASSET_ADDITION | yes | `saveEx()` on a `MAssetAddition` created at line 166 (`new MAssetAddition(importFixedAsset)`, id 0) → `INSERT` in practice |
| 13 | `ProjectCreateAsset.java:77` | PO | SAVE | A_ASSET_ADDITION | yes | `saveEx()` on the object returned at line 69 by `MAssetAddition.createAsset(project, product)`, already inserted there (`MAssetAddition.java:209`) → `UPDATE` in practice |
| 14 | `MAssetAddition.java:209` | PO | SAVE | A_ASSET_ADDITION | yes | `saveEx()` on a `MAssetAddition` created at line 188 (`new MAssetAddition(project)`, id 0) → `INSERT` in practice |
| 15 | `AssetServlet.java:176` | PO | SELECT | A_ASSET | yes | `new MAsset(ctx, A_Asset_ID, null)` with the id of the request loads the row → `SELECT` on `A_ASSET` (`org.compiere.asset.model.MAsset`, checked at line 177) |
| 16 | `MAssetAddition.java:232` | PO | SAVE | A_ASSET | yes | `saveEx()` on a `MAsset` created at line 226 and already inserted at line 227; line 232 saves the new name → `UPDATE` in practice |
| 17 | `AssetServlet.java:307` | PO | SAVE | A_ASSET | yes | `saveEx()` on the `MAsset` loaded at line 176, changed in `confirmDelivery` (lines 344-345) → `UPDATE` in practice |
| 18 | `MAssetAddition.java:681` | QUERY_API | SELECT | A_ASSET_ADDITION | yes | `Query(...).list()` (lines 681-683) → `SELECT` on `A_ASSET_ADDITION`; table via the `Table_Name` inherited from `X_A_Asset_Addition` |
| 19 | `MAssetAcct.java:82` | PO | SELECT | A_ASSET_ACCT | yes | `new MAssetAcct(ctx, A_Asset_Acct_ID, null)` loads the row by id, on a cache miss only (line 77) → `SELECT` on `A_ASSET_ACCT` |
| 20 | `MAssetAddition.java:154` | PO | SAVE | A_ASSET_ADDITION | yes | `saveEx()` on a `MAssetAddition` created at line 141 (`new MAssetAddition(matchInvoice)`, id 0) → `INSERT` in practice |

## Conclusion

- **Precision: 20/20 rows correct.** No false positive in the sample. With only 20 rows the estimate is rough: it shows that the script is reliable, not that it is perfect.
- **False positives:** none. Row 7 was first marked as a false positive: the statement is an `UPDATE` on `I_FixedAsset`, a table outside our scope. It is counted as correct because the inventory lists the code locations that **touch** one of the 22 tables, and this statement reads `A_ASSET_GROUP_ACCT` in a `NOT EXISTS` subquery. For that table the operation is a `SELECT`. With a stricter rule (only the main table and operation of a statement), row 7 would be a false positive and the precision 19/20.
- **`SAVE` rows:** the 11 `SAVE` rows of the sample split into 4 `INSERT` (rows 4, 12, 14, 20: object created with id 0 just before) and 7 `UPDATE` (rows 3, 5, 8, 9, 13, 16, 17: object loaded by id, or already inserted by an earlier `save`). The split can only be decided by following the object back to its creation, sometimes into another method (rows 9 and 13). This confirms that the script cannot decide it with a regex, and that `SAVE` is the right label.
- **Other observations:**
  - ADempiere often saves the same object twice in a row: it inserts it, then updates it after changing a field or running `processIt()` (rows 5, 9, 13, 16).
  - Some reads go through a static helper that hides the `Query` (row 8: `MDepreciationWorkfile.forA_Asset_ID`), and some through a cache (row 19: the `SELECT` happens only on a cache miss). Static analysis gives the code locations, not how often the queries run.
- **Recall:** not measured by this review. A sample of the script's output can only find false positives; finding the accesses the script misses needs another source (step A5, LLM detection) or the execution of the application (dynamic analysis, course 2).
