# foreign-key-inference

Step 1.4 of the project: **inference of the foreign keys (FK)** of the 22 studied tables.

The assignment asks two questions:

1. **Evaluation.** To what extent can the declared FKs be found again from the physical schema? We hide them, guess them with heuristics, and measure precision and recall.
2. **Discovery.** Which FKs exist without being declared (**implicit FKs**)?

**In short.** A name heuristic that handles role names (H1b) finds all 36 FKs between the 22 tables with a precision of 0.88, and 91 of the 96 FKs that leave them. The ADempiere dictionary (H4) finds the FKs that names cannot reveal, and the two together find all 96. Most of their "false positives" are in fact real FKs that the database does not declare: we confirmed **108 implicit FKs**, each with its evidence.

Plan, decisions and expected values: [`ROADMAP_FK.md`](ROADMAP_FK.md). Commands: [`REPRODUCE.md`](../../REPRODUCE.md#14-foreign-key-inference). Use of AI: [`AI_USAGE.md`](../../AI_USAGE.md#14-foreign-key-inference).

## Files

| File | Content | Produced by |
|---|---|---|
| `candidates_<H>.csv` | FKs guessed by heuristic H, with the rule applied. Common format: `table,column,target_table,target_column,rule` | [`fk_infer.py`](../../tools/fk_inference/fk_infer.py) |
| `details_<H>.csv` | each guessed or declared FK labelled TP, FP or FN, with its scope (internal / external) | `fk_infer.py` |
| `evaluation.csv` | guessed, declared, TP, FP, FN, precision and recall of each heuristic, for both scopes | `fk_infer.py` |
| `implicit_candidates.csv` | the 152 FKs guessed by H1b or H4 but not declared, grouped by family, with the evidence computed automatically | `fk_infer.py` |
| `implicit_verdicts.csv` | the verdict on each candidate (157 lines: the 152 candidates and 5 FKs found by hand) | by hand |
| `implicit_fks.csv` | the 108 confirmed implicit FKs, for the logical schema (step 1.5) | `awk` on `implicit_verdicts.csv` |
| [`implicit_fks_justification.md`](implicit_fks_justification.md) | method, justification of every verdict, and the commands to check each piece of evidence | by hand |

`<H>` is one of `H1`, `H2`, `H1b`, `H4`, `H1b+H4`.

## Inputs

The script reads the CSV files of step 1.3 (`columns.csv`, `primary_keys.csv`, and `foreign_keys.csv` as ground truth) and the restored database (container `ps-check`): every table of the schema and its primary key, the ADempiere dictionary (`AD_TABLE`, `AD_COLUMN`, `AD_REF_TABLE`), and the data. It never reads the text of the dump. The heuristics never see the declared FKs: they are used only for the evaluation.

The script checks itself and writes nothing if a check fails: the counts of step 1.3 (22 tables, 704 columns, 96 FKs of which 36 internal), the primary keys (identical in `primary_keys.csv` and in the database), the expected values of `ROADMAP_FK.md` (the evaluation of every heuristic), and the manual check of H1 described below.

## Heuristics

| Heuristic | Rule | Origin |
|---|---|---|
| **H1** (name) | column `X_ID`, not the primary key of its table → table `X`, if it exists | lecture 2, schema analysis |
| **H2** (name and type) | H1, and same type as the primary key of `X` | lecture 2 |
| **H1b** (role names) | H1, and when no table has the exact name, five rules tried in order: own identifier (never an FK), one-letter suffix (`A_DEPRECIATION_F_ID` → `A_DEPRECIATION`), abbreviation (`A_DEPRECIATION_CONV_ID` → `A_DEPRECIATION_CONVENTION`), role at the end (`C_BPARTNERSR_ID` → `C_BPARTNER`), role at the beginning (`A_PARENT_ASSET_ID` → `A_ASSET`) | special cases listed in the [ROADMAP](../../ROADMAP.md) |
| **H4** (dictionary) | `AD_COLUMN.AD_REFERENCE_ID` says which columns reference a table: types Table, Table Direct and Search (target given by the dictionary), and the fixed types Account, Locator, Location and Product Attribute (target implied by the type, e.g. Account → `C_VALIDCOMBINATION`) | specific to ADempiere |
| **H1b+H4** | union of H1b and H4 | combination |

Left aside: name similarity with Jaro-Winkler (tried only in throw-away prototypes, not kept), and H3 (joins in the queries), which is optional: the assignment asks for inference from the physical schema *or* from the queries, and the few joins found at step 2 follow declared FKs (see [Limits](#limits)).

**Two scopes.** *All*: the 96 FKs declared on the 22 tables, towards any table. *Internal*: the 36 FKs between two of the 22 tables; a candidate counts in this scope only if its target is one of the 22 tables.

**Manual check.** Before the script was written, H1 was computed by hand on `A_ASSET_GROUP` and `A_ASSET_SPLIT` (02.12.2026): TP / FP / FN = 2 / 2 / 0 and 8 / 3 / 5. The script gives the same values and checks them at every run.

## Results

| Heuristic | Scope | Guessed | Declared | TP | FP | FN | Precision | Recall |
|---|---|---|---|---|---|---|---|---|
| H1 | all | 132 | 96 | 78 | 54 | 18 | 0.59 | 0.81 |
| H1 | internal | 31 | 36 | 25 | 6 | 11 | 0.81 | 0.69 |
| H2 | all | 132 | 96 | 78 | 54 | 18 | 0.59 | 0.81 |
| H2 | internal | 31 | 36 | 25 | 6 | 11 | 0.81 | 0.69 |
| H1b | all | 146 | 96 | 91 | 55 | 5 | 0.62 | 0.95 |
| H1b | internal | 41 | 36 | 36 | 5 | 0 | **0.88** | **1.00** |
| H4 | all | 239 | 96 | 94 | 145 | 2 | 0.39 | 0.98 |
| H4 | internal | 42 | 36 | 35 | 7 | 1 | 0.83 | 0.97 |
| H1b+H4 | all | 248 | 96 | 96 | 152 | 0 | 0.39 | **1.00** |
| H1b+H4 | internal | 48 | 36 | 36 | 12 | 0 | 0.75 | 1.00 |

## Analysis

### H2 adds nothing to H1

All 174 `*_ID` columns of the 22 tables are `numeric(10,0)`, like the primary keys they point to, so the type never rules out a name match. This is itself a result: in ADempiere, the type gives no information to infer an FK.

### H1b: handling role names recovers 13 of the 18 FKs missed by H1

The 91 TPs of H1b come from the exact name (78), the one-letter suffix (4, plus 2 combined with an abbreviation), the abbreviation (2), the role at the end (3: `C_BPARTNERSR_ID`, `A_ASSET_TRADE_ID`, `AD_ORGTRX_ID`) and the role at the beginning (2: `A_PARENT_ASSET_ID` in two tables). The rules add only one false positive in net: they stop taking `A_ASSET_INFO_OTH_ID` for an FK (own identifier), and wrongly send `CR_ACCOUNT_ID` and `DR_ACCOUNT_ID` to `FM_ACCOUNT` (see below).

The 5 FKs that H1b still misses cannot be found from the name:

- `A_ASSET.LEASE_BPARTNER_ID` → `C_BPARTNER`: the rule "role at the beginning" finds two tables named `<prefix>_BPARTNER` (`C_BPARTNER` and the import table `I_BPARTNER`) and does not choose;
- `A_ASSET_SPLIT.USER1_ID` to `USER4_ID` → `C_ELEMENTVALUE`: no part of the name refers to the target.

### H4: the dictionary finds what names cannot

H4 finds the 5 FKs above, because the dictionary describes them. It misses only 2: `A_ASSET_CHANGE.A_ASSET_ADDITION_ID` and `A_ASSET_RETIREMENT_ID`, which the dictionary describes as plain numbers, and which H1b finds by their exact name. The two sources are therefore **complementary**: together (H1b+H4) they find all 96 declared FKs, which neither does alone.

**What the fixed types bring.** The column `rule` of `details_H4.csv` gives the dictionary type behind each candidate:

| Dictionary type | TP | FP |
|---|---|---|
| Table, Table Direct, Search (target given by the dictionary) | 90 | 96 |
| Fixed types: Account, Locator, Location, Product Attribute (target implied by the type) | 4 | 49 |

The fixed types find 4 declared FKs (`C_LOCATION_ID` in two tables, `M_LOCATOR_ID` and `M_ATTRIBUTESETINSTANCE_ID` in `A_ASSET`) and add 49 FPs, 45 of them account columns (type Account). They lower the precision on the declared FKs, but these "FPs" are precisely the implicit FKs towards the accounts (group 3 below). To count them: `awk -F, 'NR>1 && $6!="FN" {print $6, $7}' details_H4.csv | sed 's/ (.*//' | sort | uniq -c`.

H4 also finds columns that do not end with `_ID`, which no name heuristic can see: `CREATEDBY`, `UPDATEDBY` and 27 of the 32 `*_ACCT` columns (the dictionary describes the 5 others as plain integers; they were added by hand at step F).

### Most false positives are implicit FKs

A false positive here means "guessed but not declared", not "wrong". Step F gave a verdict on every FP of H1b and H4:

| Heuristic | FP | of which confirmed implicit FKs | probable | undetermined | wrong target |
|---|---|---|---|---|---|
| H1b | 55 | 51 | 1 | 1 | 2 |
| H4 | 145 | 104 | 19 | 22 | 0 |

Counted against the declared **and** the confirmed implicit FKs, the precision of H1b would be (91 + 51) / 146 = 0.97, and that of H4 (94 + 104) / 239 = 0.83. These figures depend on our verdicts and are only indicative, but they show that the low precision of the table above mostly measures what the database fails to declare.

The only real errors of H1b are `CR_ACCOUNT_ID` and `DR_ACCOUNT_ID` of `A_DEPRECIATION_EXP`: the rule "role at the beginning" drops `CR_` / `DR_` and matches `FM_ACCOUNT`, the only table named `<prefix>_ACCOUNT`, while the code shows that the target is `C_VALIDCOMBINATION`. H4 does not make this mistake.

## Implicit FKs

Every candidate of `implicit_candidates.csv`, plus 5 columns found by hand, received a verdict from the dictionary, the data and the Java code, following a rule fixed during the analysis:

| Verdict | Rule | Lines |
|---|---|---|
| confirmed | evidence on this very column: code that uses it as a reference, data checked against the target, or a mechanism common to every table | **108** |
| probable | no direct evidence, but two sources agree, or same pattern as confirmed columns | 24 |
| undetermined | a single source, and the column is never filled nor used | 23 |
| target corrected | an FK, but towards another table | 2 |
| rejected | something contradicts it | 0 |

The dictionary is the source of the H4 candidates, so it is not counted as independent evidence for them.

The 108 confirmed implicit FKs, by group:

| Group | Columns | Confirmed | Main evidence |
|---|---|---|---|
| 1 | `AD_CLIENT_ID` → `AD_CLIENT`, `AD_ORG_ID` → `AD_ORG` | 43 | the common class `PO` fills them in every table with the client and organisation of the user |
| 2 | `CREATEDBY`, `UPDATEDBY` → `AD_USER` | 44 | `PO` fills them with the id of the user who creates or updates the row |
| 3 | `*_ACCT` → `C_VALIDCOMBINATION` | 11 | the accounting code loads the account from the column; the data of `A_ASSET_GROUP_ACCT` |
| 4 | `A_ASSET_INFO_INS/OTH/TAX.A_ASSET_ID` → `A_ASSET` | 3 | the window code filters these sub-tabs on the asset of the main tab |
| 5 | locator, attribute set instance, combination, workfile | 7 | the code copies or loads the value as an id of the target |

The details, the justification of each verdict and the commands to check every piece of evidence are in [`implicit_fks_justification.md`](implicit_fks_justification.md). The confirmed FKs are in [`implicit_fks.csv`](implicit_fks.csv), ready for the logical schema (step 1.5). The 24 probable FKs are not in this file, since they have no direct evidence; step 1.5 may show them as annotated, unconfirmed references.

## Findings for the quality assessment (step 4)

The analysis brought out several weaknesses of the schema, detailed at the end of [`implicit_fks_justification.md`](implicit_fks_justification.md#observations-for-step-4):

- **Undeclared standard FKs.** `AD_CLIENT_ID`, `AD_ORG_ID`, `CREATEDBY` and `UPDATEDBY` are FKs in every table, but ADempiere declares them in a minority of its tables only; the application enforces them.
- **Two generations of columns.** Old text columns (`A_REVAL_COST_OFFSET`, `CONVENTIONTYPE`…) are kept next to their numeric replacements (`A_REVAL_COST_OFFSET_ACCT`, `A_DEPRECIATION_CONV_ID`…), and the data use one or the other. Some of these text columns hold the id of their target written as text (`'50000'`): non-standard FKs (lecture 5).
- **A duplicate column** marked "TODO: DELETEME" in the code (`A_DEPRECIATION_EXP.A_ACCOUNT_NUMBER_ACCT`).
- **Inconsistent definitions.** The five identical `A_ASSET_INFO_*` tables declare the FK to `A_ASSET` in two cases only; the same columns have different dictionary types depending on the table; the dictionary describes some text columns as accounts.

## Limits

- **Small data.** The seed holds little data (17 of the 22 tables are empty), so data evidence is rarely available.
- **Searches in the code.** "No code found" means no code found by our searches; a column read by its name (`get_Value("…")`) or inside an SQL string may have been missed.
- **Verdicts.** They are a judgement, made transparent by the rule above and by the evidence given for each line.
- **H1b was designed on these FKs.** Its rules (suffix, abbreviation, roles) were written while looking at the declared FKs of the 22 tables, so its recall (0.95, and 1.00 on internal FKs) is measured on the data used to build it, and is optimistic. H1, H2 and H4 have no such bias.
- **H3** was not done (optional). SQLInspect maps no query of the code to the 22 tables (step 2.1). The joins between two of the 22 tables found at step 2.2 are few: the 3 SQL views `RV_ASSET_CUSTOMER`, `RV_ASSET_DELIVERY` and `RV_ASSET_SUMMONTH` join `A_ASSET_DELIVERY.A_ASSET_ID` with `A_ASSET`, and `MIssueProject` joins `A_ASSET.A_ASSET_GROUP_ID` with `A_ASSET_GROUP`. Both are declared FKs, so H3 would bring no implicit FK there. To add H3 later, a `candidates_H3.csv` in the common format is enough: `fk_infer.py` evaluates every `candidates_*.csv` of this folder.
- **A primary key that is also an FK.** The primary key of `A_ASSET_INFO_OTH` is `AD_CLIENT_ID`, so no heuristic examines it, but `PO` fills it like every other `AD_CLIENT_ID` (group 1): it also references `AD_CLIENT`. It is not in `implicit_fks.csv`; step 1.5 can add it.
- **Version.** All results are for ADempiere `4ae098f`; `fk_infer.py --no-expected` runs on another version without comparing with the expected values.