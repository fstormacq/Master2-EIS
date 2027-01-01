# Precision of the column usage script

Check of 20 rows drawn at random from the 1719 certain uses of [`column_usages.csv`](column_usages.csv). Full paths: [`sample.csv`](sample.csv). Command, with a fixed random source:

```bash
(head -n 1 column_usages.csv; grep ',certain,' column_usages.csv | shuf -n 20 --random-source=<(yes)) > sample.csv
```

A row is correct if the **table**, the **column** (active code, real getter or setter) and the **operation** (for SQL, the query is executed) are right.

| # | file:line | column | operation | table ok | column ok | operation ok | correct | justification |
|---|---|---|---|---|---|---|---|---|
| 1 | `MIssueProject.java:134` | `A_ASSET.A_ASSET_GROUP_ID` | READ | yes | yes | no | **no** | `a` is `A_Asset` (line 132), but the query is never sent to the database |
| 2 | `FixedAssetSplit.java:50` | `A_ASSET_SPLIT.DOCACTION` | WRITE | yes | yes | yes | yes | `assetSplit` is a `MAssetSplit` (line 38), generated setter |
| 3 | `MDepreciationWorkfile.java:92` | `A_DEPRECIATION_WORKFILE.A_ASSET_ID` | READ | yes | yes | yes | yes | Call on the object itself (`MDepreciationWorkfile`), generated getter |
| 4 | `MAssetChange.java:125` | `A_ASSET_CHANGE.A_QTY_CURRENT` | WRITE | yes | yes | yes | yes | `change` is a `MAssetChange` (line 114), generated setter |
| 5 | `FixedAssetSplit.java:43` | `A_ASSET_SPLIT.A_ASSET_ID` | WRITE | yes | yes | yes | yes | `assetSplit` is a `MAssetSplit` (line 38), generated setter |
| 6 | `MAssetSplit.java:670` | `A_DEPRECIATION_EXP.A_ASSET_REMAINING_F` | WRITE | yes | yes | yes | yes | `depreciationTarge` is a `MDepreciationExp` (line 603), generated setter |
| 7 | `MDepreciationExp.java:163` | `A_DEPRECIATION_EXP.HELP` | WRITE | yes | yes | yes | yes | `depexp` is a `MDepreciationExp` (line 148), generated setter |
| 8 | `MDepreciationEntry.java:264` | `A_DEPRECIATION_EXP.DATEACCT` | READ | yes | yes | yes | yes | `depexp` is a `MDepreciationExp` (line 262), generated getter |
| 9 | `CalloutAssetDisposed.java:69` | `A_ASSET_DISPOSED.A_DISPOSAL_AMT` | WRITE | yes | no | no | **no** | Hand-written method with the name of the setter (`MAssetDisposed.java:414`): it reads the column and writes two others |
| 10 | `MAsset.java:122` | `A_ASSET.M_PRODUCT_ID` | REFERENCE | yes | yes | yes | yes | Constant of `I_A_Asset`, in the clause of a `Query` on `MAsset` (line 126) |
| 11 | `MAsset.java:525` | `A_ASSET.A_PARENT_ASSET_ID` | WRITE | yes | yes | yes | yes | Call on the object itself (`MAsset`), generated setter |
| 12 | `MAssetDisposed.java:418` | `A_ASSET_DISPOSED.A_DISPOSAL_AMT` | READ | yes | yes | yes | yes | `bean` is an `I_A_Asset_Disposed` (line 414), generated getter |
| 13 | `MAsset.java:295` | `A_ASSET.M_PRODUCT_ID` | WRITE | yes | yes | yes | yes | Call on the object itself (`MAsset`), generated setter; `product` is only the source of the value |
| 14 | `MAsset.java:645` | `A_ASSET.A_PARENT_ASSET_ID` | WRITE | yes | yes | yes | yes | `UPDATE A_Asset SET A_Parent_Asset_ID=…`, sent on the same line |
| 15 | `MAssetDisposed.java:67` | `A_ASSET_DISPOSED.A_DISPOSED_METHOD` | WRITE | yes | yes | yes | yes | Call on the object itself (`MAssetDisposed`), generated setter |
| 16 | `MAsset.java:586` | `A_ASSET.M_PRODUCT_ID` | READ | yes | yes | yes | yes | Call on the object itself (`MAsset`), generated getter |
| 17 | `Doc_AssetReval.java:48` | `A_ASSET_ACCT.A_ACCUMDEPRECIATION_ACCT` | READ | yes | yes | yes | yes | `assetAccount` is a `MAssetAcct` (line 34), generated getter |
| 18 | `MDepreciationEntry.java:130` | `A_DEPRECIATION_EXP.AD_CLIENT_ID` | READ | yes | yes | yes | yes | `WHERE` of an `UPDATE` on `A_Depreciation_Exp` (line 125), sent at line 133 |
| 19 | `MAssetAddition.java:595` | `A_ASSET_ADDITION.A_ASSET_ID` | READ | yes | yes | yes | yes | Call on the object itself (`MAssetAddition`), generated getter |
| 20 | `MAssetTransfer.java:210` | `A_ASSET_ACCT.A_DEPRECIATION_VARIABLE_PERC` | COPY | yes | yes | yes | yes | Both objects are `MAssetAcct` (lines 208-209), and `PO.copyValues` does not skip this column |

**Precision: 18/20.** With only 20 rows, the estimate is rough.

- **Row 1:** the only column that depends on this query alone is `A_ASSET_GROUP.ISTRACKISSUES`. It stays in the LSS, because the rule also counts a column that the code only names.
- **Row 9:** at least 28 of the 1719 uses are calls to such a hand-written method. The LSS does not change, because each column concerned has another certain use.
