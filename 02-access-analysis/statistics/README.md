# statistics

Step 2.4: commented statistics on the database accesses of the fixed-assets subset (22 tables, ADempiere `develop` @ `4ae098f`).

| Path | Content |
|---|---|
| [`figures/`](figures/) | The four figures F1 to F4 (PNG, 200 dpi) |
| [`tables/complexity.csv`](tables/complexity.csv) | T1: complexity of each `SQL` and `QUERY_API` access, measured on its snippet |
| [`tables/summary.csv`](tables/summary.csv) | T2: the raw counts behind F1 to F4 (long format: `figure,measure,key,value`) |
| [`stats.md`](stats.md) | All the tables in Markdown, including the per-access T1 and the 36 files |

Every file above is generated: do not edit by hand.

## Regenerating

From the repository root:

```bash
uv run tools/statistics/access_stats.py
```

Inputs, read only:

- [`../other-accesses/accesses_other.csv`](../other-accesses/accesses_other.csv): the 134 accesses found by our script and its review (step 2.2);
- [`../sqlinspect-results/accesses_sqlinspect.csv`](../sqlinspect-results/accesses_sqlinspect.csv): the 641 SQLInspect hotspots (step 2.3);
- [`../../database-scope/studied-tables.txt`](../../database-scope/studied-tables.txt): the 22 tables. Its `#` comments give the sub-domains used in F2.

The script hard-codes no result. Every number, including those in titles and annotations, is computed from these files. The script checks the expected sizes (134 and 641 rows, 22 tables) and that every table named in `accesses_other.csv` is one of the 22. If a check fails, it stops with a message. It also cross-checks the `in_scope` column of the SQLInspect file with a regex on the resolved SQL. Details and expected output: [`REPRODUCE.md`](../../REPRODUCE.md#24-statistics).

> **Numbers updated on 30.12.2026.** Step 3 revealed errors in the inventory of step 2.2, which went from 138 to 134 accesses (see [the correction](../other-accesses/README.md#correction-after-step-3-30122026)). The figures, the tables and the comments below use the corrected inventory. The conclusions are the same.

## Counting rules

- **We count call sites, not executions.** A row is a place in the code that accesses the database. A call inside a loop counts once, and so does a method called from many places.
- **`SAVE` stays its own category.** `PO.save()` / `saveEx()` issues an `INSERT` for a new object and an `UPDATE` for a loaded one, which cannot be decided statically. `SAVE` is never split between the two.
- **An access to several tables counts once per table in the per-table view (F2), and once everywhere else.** Today there is exactly one such access: `MIssueProject.java:132`, a `SELECT` on `A_ASSET` with an `EXISTS` subquery on `A_ASSET_GROUP`. So the 134 accesses give 135 table uses.
- **Read = `SELECT`; write = `SAVE`, `UPDATE`, `DELETE`, `INSERT`.** No access of the inventory is an explicit `INSERT`: every insert goes through `SAVE`.
- Mechanisms are those of step 2.2:
  - `PO`: ORM, `new MX(ctx, id, trx)`, `save`, `delete`;
  - `QUERY_API`: `new Query(...)`;
  - `SQL`: SQL text in Java;
  - `JDBC_HELPER`: `DB.executeUpdate*` and similar helpers.

## F1. How the code accesses the database

![F1: mechanism × operation](figures/mechanism_operation.png)

86 of the 134 accesses (64%) go through the ORM (`PO`). The largest cell by far is `PO` × `SAVE`, with 64 call sites: almost half of all accesses are an object saving itself. This is how ADempiere is built. Business logic lives in the `MX` model classes, which inherit their persistence from `PO`. Hand-written SQL (18, plus 3 `JDBC_HELPER`) is kept for bulk `UPDATE` / `DELETE` and for counts. None of the 64 saves contains any SQL text, which is why SQLInspect cannot see them (F4). Limit: the `PO` × `SELECT` cell counts loads by ID, through the constructor or, once, through `MTable.getPO` (`MProduct.java:515`). Lazy loads done by the framework (`getA_Asset()` on a foreign key, for instance) are not counted.

## F2. Which tables are used

![F2: accesses per table](figures/accesses_per_table.png)

`A_ASSET` is touched by 32 accesses (24%; 12 reads, 20 writes). Next come `A_DEPRECIATION_WORKFILE` (21), `A_DEPRECIATION_EXP` (17) and `A_ASSET_ADDITION` (17). The code concentrates on the life cycle of an asset: it is created by an addition, then depreciated period after period. The roles of the tables can be read from the shape of their bars:
- some movement tables are only written (`A_ASSET_CHANGE`, `A_ASSET_DISPOSED`, `A_ASSET_SPLIT`): they work as logs;
- reference tables are only read (`A_ASSET_CLASS`, `A_ASSET_TYPE`, `A_DEPRECIATION_METHOD`, `A_DEPRECIATION_CONVENTION`).

The five `A_ASSET_INFO_*` tables have no access in the hand-written code, so they are removed from the used logical subschema (step 2.5). Limit: a zero means "no specific Java code", not "never used at run time". ADempiere can still read and write these tables through its generic, dictionary-driven windows, which static analysis does not see.

## F3. Where the accesses are in the code

![F3: accesses per file](figures/accesses_per_file.png)

The 134 accesses are spread over 35 files. The top 5 hold 61 of them (46%), and `MAssetAddition` alone holds 22 (16%). 127 accesses (95%) are in the module `org.adempiere.asset`. Only 7 are outside it: `AssetServlet` (web store, `serverApps`, 4), `MProduct` (`base`, 2) and `MIssueProject` (`base`, 1). The fixed-assets module is therefore well encapsulated: few classes of the core touch its tables, which matters for the what-if analysis (step 3). Limit: a file's count says nothing about how complex its accesses are.

## F4. What each method sees

![F4: SQLInspect vs script](figures/sqlinspect_vs_script.png)

SQLInspect reports 641 JDBC hotspots. For 605 of them it could not rebuild the SQL (`{{na}}`), and one hotspot has an empty query, which leaves 35 resolved queries. None of the 35 names one of the 22 tables: both the `in_scope` column and a regex check give 0. Our inventory has 134 accesses to these tables: 133 found by the script and one added by hand. The reason is how ADempiere is written. SQLInspect follows SQL strings down to JDBC calls, but ADempiere wraps JDBC in its own layer (`PO`, `Query`, `DB.*`). Most of the JDBC calls SQLInspect finds therefore sit in framework code, where the SQL is a variable. The asset module itself has only 8 direct JDBC calls (for instance `CalloutAsset`), and SQLInspect resolves the SQL of none of them: all 8 are `{{na}}`, because the query is concatenated from constants and variables (T1). Limits:
- the bars do not measure the same unit: hotspots are JDBC call sites in the whole code, accesses are call sites to the 22 tables. The common scale shows orders of magnitude, not a ratio;
- our script is regex-based. Its precision was checked on a sample (20/20, although five other rows later turned out to be commented-out code, step 2.2), and its recall is unknown.

## Tables

### T1. Complexity of the visible SQL

Scope: the 45 accesses with SQL text, 18 `SQL` and 27 `QUERY_API`. The measures are simple regexes on the `snippet` column:
- `JOIN`;
- `(SELECT` for a subquery;
- `COUNT|SUM|AVG|MIN|MAX(` for an aggregate;
- `GROUP BY`.

"Concatenated or dynamic" means the text is built at run time: a `+` outside string literals, or a `Query` whose where clause is a Java variable. "Fragment only" means the snippet does not end the statement (no final `;`).

| mechanism | accesses | with join | with subquery | with aggregate | with GROUP BY | concatenated or dynamic | fragment only |
|---|---:|---:|---:|---:|---:|---:|---:|
| SQL | 18 | 0 | 2 | 5 | 0 | 12 | 14 |
| QUERY_API | 27 | 0 | 0 | 0 | 0 | 27 | 27 |
| total | 45 | 0 | 2 | 5 | 0 | 39 | 41 |

The visible SQL is simple: no join, no `GROUP BY`, a few `COUNT(*)` / `MAX` and two subqueries (both in `ImportFixedAsset`). On the other hand it is almost always assembled at run time (39 of 45), from `Table_Name` / `COLUMNNAME_*` constants and where-clause variables. This is exactly what prevents a string-based tool from resolving it. Limits:
- **the snippet is often only a piece of the query** (41 of 45 are fragments): the first line of a multi-line literal, or the `new Query(...)` call without its where clause. The counts are therefore lower bounds. For example, the subquery of `MIssueProject.java:132` is on the next line and is not counted;
- for `QUERY_API` the "fragment only" column is always "yes" by construction: the call is chained (`.first()`, `.list()`) and the where clause is a separate variable;
- **a `PO` access has no measurable complexity:** its SQL is generated by the ORM at run time, so the 86 `PO` accesses are out of T1.

The per-access values are in [`tables/complexity.csv`](tables/complexity.csv) and in [`stats.md`](stats.md#t1-complexity-per-access).

### T2. Raw counts behind the figures

All values are in [`tables/summary.csv`](tables/summary.csv).

**F1. Mechanism × operation**

| mechanism | SELECT | SAVE | UPDATE | DELETE | total | share |
|---|---:|---:|---:|---:|---:|---:|
| PO | 21 | 64 | 0 | 1 | 86 | 64% |
| QUERY_API | 27 | 0 | 0 | 0 | 27 | 20% |
| SQL | 11 | 0 | 5 | 2 | 18 | 13% |
| JDBC_HELPER | 0 | 0 | 3 | 0 | 3 | 2% |
| total | 59 | 64 | 8 | 3 | 134 | 100% |

**F2. Accesses per table** (an access counts once per table; shares out of the 134 accesses, so they add up to more than 100%)

| sub-domain | table | read | write | total | share of accesses |
|---|---|---:|---:|---:|---:|
| Asset and classification | A_ASSET | 12 | 20 | 32 | 24% |
| Asset and classification | A_ASSET_GROUP | 9 | 1 | 10 | 7% |
| Asset and classification | A_ASSET_CLASS | 2 | 0 | 2 | 1% |
| Asset and classification | A_ASSET_TYPE | 1 | 0 | 1 | 1% |
| Asset and classification | A_ASSET_PRODUCT | 2 | 3 | 5 | 4% |
| Information records | A_ASSET_INFO_FIN | 0 | 0 | 0 | 0% |
| Information records | A_ASSET_INFO_INS | 0 | 0 | 0 | 0% |
| Information records | A_ASSET_INFO_LIC | 0 | 0 | 0 | 0% |
| Information records | A_ASSET_INFO_OTH | 0 | 0 | 0 | 0% |
| Information records | A_ASSET_INFO_TAX | 0 | 0 | 0 | 0% |
| Asset movements | A_ASSET_ADDITION | 8 | 9 | 17 | 13% |
| Asset movements | A_ASSET_DELIVERY | 2 | 4 | 6 | 4% |
| Asset movements | A_ASSET_DISPOSED | 0 | 2 | 2 | 1% |
| Asset movements | A_ASSET_SPLIT | 0 | 2 | 2 | 1% |
| Asset movements | A_ASSET_CHANGE | 0 | 6 | 6 | 4% |
| Accounting | A_ASSET_ACCT | 2 | 2 | 4 | 3% |
| Accounting | A_ASSET_GROUP_ACCT | 3 | 1 | 4 | 3% |
| Depreciation | A_DEPRECIATION | 3 | 0 | 3 | 2% |
| Depreciation | A_DEPRECIATION_WORKFILE | 4 | 17 | 21 | 16% |
| Depreciation | A_DEPRECIATION_EXP | 9 | 8 | 17 | 13% |
| Depreciation | A_DEPRECIATION_METHOD | 2 | 0 | 2 | 1% |
| Depreciation | A_DEPRECIATION_CONVENTION | 1 | 0 | 1 | 1% |

**F3. Accesses per file** (top 15; all 35 files in [`stats.md`](stats.md#f3-accesses-per-file))

| rank | class | package | module | accesses | cumulative |
|---:|---|---|---|---:|---:|
| 1 | MAssetAddition | asset.model | org.adempiere.asset | 22 | 16% |
| 2 | MAsset | asset.model | org.adempiere.asset | 12 | 25% |
| 3 | FixedAsset | asset.model.validator | org.adempiere.asset | 10 | 33% |
| 4 | MDepreciationExp | asset.model | org.adempiere.asset | 10 | 40% |
| 5 | MAssetSplit | asset.model | org.adempiere.asset | 7 | 46% |
| 6 | ImportFixedAsset | asset.process | org.adempiere.asset | 6 | 50% |
| 7 | MAssetChange | asset.model | org.adempiere.asset | 5 | 54% |
| 8 | MAssetDisposed | asset.model | org.adempiere.asset | 5 | 57% |
| 9 | MDepreciationWorkfile | asset.model | org.adempiere.asset | 5 | 61% |
| 10 | AssetServlet | wstore | serverApps | 4 | 64% |
| 11 | DepreciationWorkfileBuild | asset.process | org.adempiere.asset | 3 | 66% |
| 12 | MAssetGroup | asset.model | org.adempiere.asset | 3 | 69% |
| 13 | MAssetGroupAcct | asset.model | org.adempiere.asset | 3 | 71% |
| 14 | MDepreciationEntry | asset.model | org.adempiere.asset | 3 | 73% |
| 15 | AssetDelivery | asset.process | org.adempiere.asset | 2 | 75% |
| | 20 other files | | | 34 | 100% |

| module | accesses | share |
|---|---:|---:|
| org.adempiere.asset | 127 | 95% |
| serverApps | 4 | 3% |
| base | 3 | 2% |

| package | accesses | share |
|---|---:|---:|
| asset.model | 94 | 70% |
| asset.process | 21 | 16% |
| asset.model.validator | 10 | 7% |
| wstore | 4 | 3% |
| base.model | 3 | 2% |
| asset.controller | 2 | 1% |

Short package names drop the `org.compiere.` prefix. `base.` marks a class of the `base` module (`org.compiere.model`).

**F4. SQLInspect vs script**

| method | measure | count |
|---|---|---:|
| SQLInspect | JDBC hotspots | 641 |
| SQLInspect | SQL resolved (not `{{na}}`, not empty) | 35 |
| SQLInspect | on the 22 tables (`in_scope = yes`) | 0 |
| SQLInspect | resolved SQL naming one of the 22 tables (regex check) | 0 |
| script | accesses to the 22 tables | 134 |
