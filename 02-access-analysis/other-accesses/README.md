# other-accesses

Step 2.2: the accesses to the 22 studied tables that SQLInspect does not see. Commands: [`REPRODUCE.md`](../../REPRODUCE.md#22-accesses-not-detected-by-sqlinspect).

> *Draft written with Claude Opus 5.5 (AI-generated), 08.12.2026, from the results of this folder; reviewed by Florian.*

| File | Content |
|---|---|
| [`candidates.csv`](candidates.csv) | Output of [`find_accesses.py`](../../tools/access_detection/find_accesses.py): 152 candidates. Regenerated on every run, never edited by hand |
| [`accesses_other.csv`](accesses_other.csv) | The reviewed inventory: **134 accesses**. This is the deliverable of 2.2 |
| [`sample.csv`](sample.csv), [`sample_review.md`](sample_review.md) | 20 rows drawn at random and checked by hand, to estimate the precision of the script |

Columns: `file` (relative to `target/`), `line` (line of the call, which the statement accepts instead of start and end lines), `mechanism`, `operation`, `tables`, `snippet`, `detected_by`, `note`.

## Why SQLInspect is not enough

SQLInspect found no query on the 22 tables (see [step 2.1](../README.md#21-sqlinspect-analysis)). ADempiere reaches these tables mostly through its own ORM (classes `PO` / `M*`) and its `Query` API: the SQL is generated at runtime from the class and never appears in the code. Following course 3 (DAHLIA+), **an ORM access counts as a query**, and its table follows from the mapping between the class and the table: `class MAsset extends X_A_Asset` → `A_ASSET`, so `asset.saveEx()` writes into `A_ASSET`.

## Approach

**1. A script of candidates.** [`find_accesses.py`](../../tools/access_detection/find_accesses.py) reads every Java file of `target/` (3460 files; tests and the generated `I_*` / `X_*` classes excluded), so it also covers the modules SQLInspect was not run on. It uses simple regular expressions and the Python standard library only. It first maps the ORM classes to the studied tables (17 classes `M* extends X_A_*`), then applies five rules to each line:

| Mechanism | What is matched | Operation |
|---|---|---|
| `QUERY_API` | `new Query(ctx, <table>, …)`, table on the line or the next 2 | `SELECT` |
| `JDBC_HELPER` | `DB.*(…)` with the SQL in the call | from the SQL |
| `SQL` | a string literal with SQL that names a studied table, or concatenated with a `Table_Name` constant | from the SQL; if the query is split over several lines, looked for up to 5 lines above |
| `PO` | `new M…(ctx, id, trx)` with an id: loads the row | `SELECT` |
| `PO` | `save*()` / `delete*()` on an object of a mapped class | `SAVE` / `DELETE` |

A table is recognised by its name in the SQL, by a `Table_Name` constant (`X_A_Asset.Table_Name`, `MAsset.Table_Name`) or by `Table_Name` alone inside a mapped class. `new M…(ctx, 0, trx)` creates an empty object and is skipped: the access is its later `save`.

**2. A manual review**, which turns `candidates.csv` into `accesses_other.csv`:

- **A constructor is not an access.** The 13 rows marked `other constructor` (for example `new MAssetAddition(matchInvoice)`) build an object in memory and send no query. For each of them, the `save` that writes the object is already a row of the CSV, so they were removed after a check in the code. In three cases this `save` is not next to the constructor: it is in the caller (`MAssetAddition.java:244` → `:201`) or inside the constructor itself (`MAssetDisposed`, `MAssetDelivery`). Details in [`REPRODUCE.md`](../../REPRODUCE.md#from-candidates-to-accesses_othercsv).
- **One query, one row.** The script writes one row per line of code, so a query split over two lines that each name a studied table gives two rows. This happens once: `MIssueProject.java:132-133` (`SELECT * FROM A_Asset a WHERE EXISTS (SELECT * FROM A_Asset_Group ag …)`), merged into one row (line 132, `A_ASSET;A_ASSET_GROUP`).
- **Commented-out code is not an access.** The script marks a line inside `/* … */` with the note `in a block comment`. The 5 marked rows were removed (see [the correction](#correction-after-step-3-30122026)).
- **`SAVE` stays `SAVE`.** ADempiere's `save()` sends an `INSERT` for a new object and an `UPDATE` for a loaded one. Deciding means following the object back to its creation, sometimes into another method, which a regex cannot do.
- **SQL views are not in the inventory.** Four PostgreSQL views read studied tables (`db/ddlutils/postgresql/views/`): `RV_ASSET_CUSTOMER`, `RV_ASSET_DELIVERY` and `RV_ASSET_SUMMONTH` read `A_ASSET` and `A_ASSET_DELIVERY`; `RV_UNPOSTED` reads `A_ASSET_ADDITION` (among many other document tables). They are objects of the schema, not accesses from the code. The joins on `A_Asset_ID` of the first three are evidence for the foreign-key inference of step 1.4 (heuristic H3).

## Results

134 accesses in 35 files:

| Mechanism | Accesses | | Operation | Accesses |
|---|---|---|---|---|
| `PO` | 86 | | `SAVE` | 64 |
| `QUERY_API` | 27 | | `SELECT` | 59 |
| `SQL` | 18 | | `UPDATE` | 8 |
| `JDBC_HELPER` | 3 | | `DELETE` | 3 |

- **The ORM dominates:** 113 of the 134 accesses (84 %) go through `PO` or `Query`, where the SQL is never written in the code. This explains why SQLInspect, which rebuilds SQL strings, finds nothing.
- **The accesses are concentrated in the fixed-asset module:** 127 in `org.adempiere.asset`, 4 in `serverApps` (the web store servlet) and 3 in `base`.
- **17 of the 22 tables are accessed.** The five `A_ASSET_INFO_*` tables are never named in the code outside their generated classes. The most accessed tables are `A_ASSET` (32), `A_DEPRECIATION_WORKFILE` (21), `A_DEPRECIATION_EXP` (17) and `A_ASSET_ADDITION` (17).

Detailed statistics and charts: step 2.4.

## Correction after step 3 (30.12.2026)

The first version of this inventory had 138 accesses. The what-if scenarios of step 3 revealed two errors in it:

- **One access was missing.** `MProduct.java:515` loads an asset group with `MTable.get(getCtx(), "A_Asset_Group").getPO(…)`. No rule of the script covers this call, so the row was added by hand (`detected_by` = `manual`).
- **One row was commented-out code**, `MInOut.java:2111`. The script tested each line alone, so it did not see a `/*` opened a few lines above.

The whole inventory was then checked for the second error, which gave four more rows: `MAssetAddition.java:853` and `:982`, `MDepreciationWorkfile.java:333` and `ImportFixedAsset.java:147`. The five rows were removed, and the script now marks such lines.

The manual check of step 2.2 had not revealed this error, because none of the five rows was among the 20 drawn at random. This was bad luck, but not a rare case: a sample of 20 rows out of 139 misses all five about 45 % of the time.

The conclusions do not change. The ORM and `Query` still account for 84 % of the accesses, and the used logical subschema (step 2.5) keeps the same tables and columns.

## Precision and recall

- **Precision: 20/20** on a random sample of 20 rows, checked one by one in the code ([`sample_review.md`](sample_review.md)). With only 20 rows the estimate is rough, and the correction above shows that it was too optimistic: 5 of the 139 rows from which the sample was drawn were commented-out code, so the real precision was at most 96 % (134/139).
- **Recall: not measured.** Step 3 found one missing access, and there may be others. We have no oracle, the complete list of accesses to compare with. Course 3 obtained one by running tests; that would require running ADempiere (dynamic analysis, course 2).

## Limits

- **Regular expressions, not a Java parser.** The script does not know the type of a variable that is not declared in the same file, nor the value of a table name passed through a variable or a method parameter. Such accesses are missed, which is why the recall is unknown.
- **Code locations, not executions.** A line is listed once, whether it runs once or in a loop, and whatever path leads to it. An access hidden behind a helper (`MDepreciationWorkfile.forA_Asset_ID(...)`) is listed where the helper sends the query, not where it is called.
- **One query is never sent.** `MIssueProject.java:132` builds a `SELECT` on `A_ASSET` and `A_ASSET_GROUP`, but the method ends without running it. The row stays in the inventory because this code is compiled and names the tables, so it must be changed with the schema.
- **Line of the call only**, no end line: the statement accepts it.
