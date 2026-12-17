# Implicit foreign keys: verdicts and evidence (step 1.4, F)

This file justifies the verdict given to every candidate implicit foreign key (FK) of the 22 studied tables. It goes with two CSV files of this folder:

| File | Content |
|---|---|
| [`implicit_verdicts.csv`](implicit_verdicts.csv) | the 157 candidates, one line each, with their group and verdict |
| [`implicit_fks.csv`](implicit_fks.csv) | the 108 confirmed implicit FKs only |

The candidates come from [`implicit_candidates.csv`](implicit_candidates.csv), written by [`fk_infer.py`](../../tools/fk_inference/fk_infer.py): the 152 FKs guessed by H1b or H4 but not declared in the database. Five more were found by hand during the analysis (group 3). The verdicts were decided by the group, group by group, from the dictionary, the data and the Java code, with the help of an AI assistant (Claude), which proposed the checks and drafted the justifications (see [`AI_USAGE.md`](../../AI_USAGE.md#14-foreign-key-inference)). Every verdict was discussed and validated by the group, and every fact below can be checked again with the commands given under each block.

## Method

### Evidence

| Evidence | What it shows |
|---|---|
| **Code** | the program uses the value of the column as the id of a row of the target: it loads that row (`MClient.get(ctx, id)`, `MAccount.getValidCombination(ctx, id, …)`), or copies the value from or into a column that has a declared FK to the same target (data flow) |
| **Common mechanism** | a part of the code shared by every table (classes `PO`, `GridWindow`, `GridTab`) gives the column its meaning in all the tables at once |
| **Data** | the values of the column exist as ids in the target (no orphan value). Weak when the table is empty or holds very few distinct values |
| **Dictionary** (`AD_COLUMN`) | ADempiere describes the column as a reference. It is the source of the H4 candidates, so it is not independent evidence for them, and it is sometimes wrong (a text column described as an account, an FK column described as a plain Integer) |
| **Name** | the column name leads to the target table. Source of the H1b candidates |
| **Elsewhere in ADempiere** | the same column is a declared FK in other tables of the database |

### Verdicts

| Verdict | Rule |
|---|---|
| **confirmed** | evidence on this very column: code that uses it as a reference, data checked against the target, or a common mechanism; and nothing contradicts it |
| **probable** | no direct evidence, but two sources agree (name and dictionary, or dictionary and weak data), or the column follows the pattern of confirmed columns |
| **undetermined** | a single source, and the column is never filled nor used: no way to decide |
| **target corrected** | the column is an FK, but towards another table than the one proposed |
| **rejected** | something contradicts it (none in the end) |

Only the confirmed FKs go to [`implicit_fks.csv`](implicit_fks.csv) and to the logical schema (step 1.5).

### Versions

The dictionary and the data are those of the seed dump restored in the container `ps-check` (step 1.3). Step 1.2 showed that no migration added after the dump, up to commit `4ae098f`, changes the 22 tables, their dictionary included. The Java code is the one of the submodule `target/`, at commit `4ae098f`.

### Limits

- "No code found" means no code found by our searches (`grep` on getters and class names). A column read by its name only (`get_Value("…")`) or inside an SQL string may have been missed; some probable or undetermined FKs could be confirmed by a deeper search.
- The seed holds very little data: 17 of the 22 tables are empty, and the others have 3 to 11 rows. The data evidence is used only where the values are numerous and varied enough (group 3, A_ASSET_GROUP_ACCT).
- A confirmed FK means that the column is a reference; it does not mean that every stored value is valid, since no constraint enforces it.

## Summary

| Group | Columns | Confirmed | Probable | Undetermined | Target corrected |
|---|---|---|---|---|---|
| 1 | `AD_CLIENT_ID`, `AD_ORG_ID` | 43 | | | |
| 2 | `CREATEDBY`, `UPDATEDBY` | 44 | | | |
| 3 | `*_ACCT` | 11 | 21 | | |
| 4 | `A_ASSET_INFO_*.A_ASSET_ID` | 3 | | | |
| 5a | `M_LOCATOR_ID`, `M_ATTRIBUTESETINSTANCE_ID`, `C_VALIDCOMBINATION_ID` | 4 | 1 | | |
| 5b | text columns | | 2 | 22 | |
| 5c | `CR_ACCOUNT_ID`, `DR_ACCOUNT_ID` | 2 | | | 2 |
| 5d | `A_DEPRECIATION_WORKFILE_ID`, `A_ASSET_ACCT_ID` | 1 | | 1 | |
| **Total (157)** | | **108** | **24** | **23** | **2** |

## How to run the checks

From the repository root, with the container `ps-check` running (step 1.3) and the submodule `target/` checked out. Define these variables once:

```bash
R=$(pwd)                                                            # repository root
T=$R/target                                                         # ADempiere sources, commit 4ae098f
A=$T/org.adempiere.asset/src/main/java/base/org/compiere/asset      # fixed-asset module
M=$T/base/src/org/compiere/model                                    # common classes (PO, GridTab, GridWindow…)
C=$R/01-schema-reconstruction/foreign-key-inference/implicit_candidates.csv
PS=$R/01-schema-reconstruction/physical-schema
Q='docker exec -i ps-check psql -U postgres -d adempiere -c'
FK="from information_schema.table_constraints t join information_schema.key_column_usage k on k.constraint_schema=t.constraint_schema and k.constraint_name=t.constraint_name and k.table_name=t.table_name join information_schema.constraint_column_usage c on c.constraint_schema=t.constraint_schema and c.constraint_name=t.constraint_name where t.constraint_type='FOREIGN KEY' and t.table_schema='adempiere'"
```

Columns of `implicit_candidates.csv` used by `awk`: `$1` family, `$2` table, `$3` column, `$4` target_table, `$6` found_by, `$8` dict_type, `$9` dict_target, `$11` same_type, `$12` n_rows, `$13` n_values, `$14` n_orphans.

---

## Group 1: `AD_CLIENT_ID` → `AD_CLIENT`, `AD_ORG_ID` → `AD_ORG`

**Confirmed, 43 lines:** `AD_ORG_ID` in the 22 tables, `AD_CLIENT_ID` in 21 (in A_ASSET_INFO_OTH, it is the primary key: anomaly of step 1.3).

**In short:** a piece of code shared by all ADempiere tables fills these two columns, in every new row, with the id of the user's client and organisation, so they always point to AD_CLIENT and AD_ORG.

> Confirmed. Main evidence, valid for all 43 lines: the generated classes of the 22 tables all extend the common class PO; when a new row of any of these tables is created, PO.setStandardDefaults() fills AD_Client_ID and AD_Org_ID with the client and organisation of the logged-in user, i.e. ids of AD_CLIENT and AD_ORG rows (PO lines 1742-1745, called for every new object through loadDefaults(), lines 1414-1416 and 1713-1715). Checked for each line: dictionary reference (Table Direct; Table in A_DEPRECIATION_EXP), same type, no orphan value in the 5 non-empty tables. Supporting evidence: among the classes of the 22 tables, only MAssetDisposed loads the client from the column (line 335: MClient.get(getCtx(), getAD_Client_ID())); outside the 22 tables, MCash loads the organisation the same way (line 169: MOrg.get(ctx, getAD_Org_ID())); ADempiere declares this FK 66 times in other tables (towards AD_CLIENT) and 87 times (towards AD_ORG).

```bash
# Each of the 22 tables has a generated class that extends PO (22 lines "OK")
for t in $(sed 's/#.*//' $R/database-scope/studied-tables.txt | awk 'NF{print $1}'); do
  f=$(find $T/base/src/org/adempiere/core/domains/models -iname "X_${t}.java")
  if [ -n "$f" ] && grep -q "extends PO" "$f"; then echo "OK   $t"; else echo "FAIL $t"; fi
done
# New row -> loadDefaults() -> setStandardDefaults() -> AD_Client_ID, AD_Org_ID
sed -n '1414,1416p;1713,1715p;1725p;1742,1745p' $M/PO.java
# Dictionary, type, data, line by line
awk -F, '$1=="AD_CLIENT/AD_ORG"{print $3, "| dict:", $8, "| same_type:", $11, "| rows:", $12, "| orphans:", $14}' $C | sort | uniq -c
# Supporting evidence
sed -n 335p $A/model/MAssetDisposed.java
sed -n 169p $M/MCash.java
$Q "select k.column_name, c.table_name as target, count(*) $FK and k.column_name in ('ad_client_id','ad_org_id') group by 1,2;"
```
Expected: 22 "OK"; the PO lines; Table Direct everywhere except one "Table" per column, `same_type: yes`, `orphans: 0`; the two loading lines; 66 FKs towards `ad_client`, 87 towards `ad_org` (and 2 towards `ad_system`, not counted).

---

## Group 2: `CREATEDBY`, `UPDATEDBY` → `AD_USER`

**Confirmed, 44 lines:** both columns in the 22 tables.

**In short:** the same shared code fills these two columns with the id of the user who created or last updated the row, so they always point to AD_USER.

> Confirmed. Main evidence, valid for all 44 lines: the generated classes of the 22 tables all extend the common class PO, which fills CreatedBy and UpdatedBy with the id of the logged-in user (#AD_User_ID), i.e. an AD_USER row: for every new row (PO lines 1734-1735, in setStandardDefaults(): every column whose name ends with "tedBy"), and UpdatedBy again at each update when the program did not set it (lines 2677-2680). Checked for each line: dictionary reference to AD_USER, same type, no orphan value in the 5 non-empty tables. Supporting evidence: in A_ASSET_ADDITION and A_ASSET_DISPOSED only, getDoc_User_ID() returns getCreatedBy() (MAssetAddition line 1099, MAssetDisposed line 323), and DocAction documents this method as returning an AD_User_ID (line 204); outside the 22 tables, the code loads the user from the column (e.g. MRequest line 550: MUser.get(getCtx(), getCreatedBy())); the only table of ADempiere that declares the FK (C_ORDERSOURCE) declares it towards AD_USER. The name heuristics cannot find these columns, which do not end with _ID: only H4 proposed them.

```bash
# The PO inheritance of the 22 tables: see group 1
sed -n '1734,1735p;2677,2680p' $M/PO.java
awk -F, '$1=="CREATEDBY/UPDATEDBY"{print $3, "| dict:", $8, "->", $9, "| same_type:", $11, "| rows:", $12, "| orphans:", $14}' $C | sort | uniq -c
sed -n 1099p $A/model/MAssetAddition.java
sed -n 323p $A/model/MAssetDisposed.java
sed -n 202,206p $T/base/src/org/compiere/process/DocAction.java
sed -n 550p $M/MRequest.java
$Q "select k.table_name, k.column_name, c.table_name as target $FK and k.column_name in ('createdby','updatedby');"
```
Expected: the PO lines; `Table -> AD_USER`, `same_type: yes`, `orphans: 0` for the 44 lines; two `return getCreatedBy();`; `@return AD_User_ID`; the `MUser.get` line; 2 rows, both in `c_ordersource` towards `ad_user`.

---

## Group 3: `*_ACCT` → `C_VALIDCOMBINATION`

These columns hold an accounting combination, i.e. a row of C_VALIDCOMBINATION. `MAccount` is the Java class of that table.

### 3A. Confirmed by the code, 5 lines of A_ASSET_ACCT

`A_ASSET_ACCT`, `A_ACCUMDEPRECIATION_ACCT`, `A_DISPOSAL_LOSS_ACCT`, `A_REVAL_COST_OFFSET_ACCT`, `A_DEPRECIATION_ACCT`.

**In short:** for each of these 5 columns, the accounting code of the module reads the value and fetches the matching account in C_VALIDCOMBINATION.

> Confirmed. Main evidence, one per column: the fixed-asset accounting code reads the column from a row of A_ASSET_ACCT (class MAssetAcct) and loads the account with MAccount.getValidCombination(), MAccount being the class of C_VALIDCOMBINATION: A_ASSET_ACCT, A_ACCUMDEPRECIATION_ACCT and A_DISPOSAL_LOSS_ACCT in Doc_AssetDisposed (lines 55, 58, 61, through getAccount(), lines 73-78); A_REVAL_COST_OFFSET_ACCT in Doc_AssetReval (line 42, assetAccount being an MAssetAcct, line 34); A_DEPRECIATION_ACCT in two steps: MDepreciationExp passes it as the debit account of a new entry (line 151), stored in DR_ACCOUNT_ID (line 96), which Doc_DepreciationEntry (line 91) loads as an account. Checked for each line: dictionary type Account, same type. No data check: A_ASSET_ACCT is empty.

```bash
grep -n "class MAccount" $M/MAccount.java
sed -n '55p;58p;61p;73,78p' $A/acct/Doc_AssetDisposed.java
sed -n '34p;42p' $A/acct/Doc_AssetReval.java
sed -n '151p;96p' $A/model/MDepreciationExp.java
sed -n 91p $A/acct/Doc_DepreciationEntry.java
awk -F, '$1=="ACCT" && $2=="A_ASSET_ACCT"{print $3, "| dict:", $8, "| same_type:", $11, "| rows:", $12}' $C
```
Expected: `MAccount extends X_C_ValidCombination`; the three `getAccount(MAssetAcct.COLUMNNAME_…)` calls and `getAccount()` ending with `MAccount.getValidCombination`; `MAssetAcct assetAccount` and the line on `getA_Reval_Cost_Offset_Acct()`; `setDR_Account_ID(debitAcct)` and the line passing `getA_Depreciation_Acct()`; the line loading `getDR_Account_ID()`; `Account`, `yes`, `rows: 0`.

### 3B. Confirmed by the data, 5 lines of A_ASSET_GROUP_ACCT

`A_ASSET_ACCT`, `A_ACCUMDEPRECIATION_ACCT`, `A_DEPRECIATION_ACCT`, `A_DISPOSAL_LOSS_ACCT`, `A_DISPOSAL_REVENUE_ACCT`.

**In short:** the 25 accounts stored in these columns all exist in C_VALIDCOMBINATION, and each column holds its own kind of account (asset, accumulated depreciation, depreciation expense, disposal loss, disposal revenue), which only makes sense if they really reference it.

> Confirmed. Main evidence, valid for these 5 columns: data check: A_ASSET_GROUP_ACCT has 7 rows and these columns hold 25 different values in all (7, 7, 7, 2 and 2), which all exist as ids in C_VALIDCOMBINATION (no orphan value); each column points to its own family of accounts (A_ASSET_ACCT to 16xxx-17xxx, A_ACCUMDEPRECIATION_ACCT to 18xxx, A_DEPRECIATION_ACCT to 67xxx, A_DISPOSAL_LOSS_ACCT to 82xxx, A_DISPOSAL_REVENUE_ACCT to 80xxx), which a coincidence would not give. Checked for each line: dictionary type Account, same type.

```bash
awk -F, '$1=="ACCT" && $2=="A_ASSET_GROUP_ACCT" && $13>0{print $3, "| values:", $13, "| orphans:", $14}' $C
for col in a_asset_acct a_accumdepreciation_acct a_depreciation_acct a_disposal_loss_acct a_disposal_revenue_acct; do
  echo "== $col"; $Q "select distinct split_part(v.combination,'-',2) as account from adempiere.a_asset_group_acct g join adempiere.c_validcombination v on v.c_validcombination_id = g.$col order by 1;"
done
```
Expected: 5 columns with `values: 7`, `orphans: 0`; 7, 7, 7, 2 and 2 accounts, in the families above.

### 3C. Confirmed by the code, 1 line: A_DEPRECIATION_EXP.A_ACCOUNT_NUMBER_ACCT

**In short:** the code fills this column with the same account as DR_ACCOUNT_ID, itself a confirmed account column; it is a duplicate that the developers planned to delete.

> Confirmed. Main evidence: MDepreciationExp (lines 96-98) stores in this column exactly the same value as in DR_ACCOUNT_ID, which Doc_DepreciationEntry (line 91) loads as an account of C_VALIDCOMBINATION. Checked: dictionary type Account, same type. No data check: A_DEPRECIATION_EXP is empty. Note: duplicate column, marked "TODO: DELETEME" in the code, but still in the schema and still filled at the studied version.

```bash
sed -n 96,98p $A/model/MDepreciationExp.java
sed -n 91p $A/acct/Doc_DepreciationEntry.java
```
Expected: `setDR_Account_ID(debitAcct)`, `setCR_Account_ID(creditAcct)`, `setA_Account_Number_Acct(debitAcct); // TODO: DELETEME`; the line loading `getDR_Account_ID()`.

### 3D. Probable, 16 lines

6 columns of A_ASSET_ACCT (`A_DISPOSAL_GAIN_ACCT`, `A_DISPOSAL_REVENUE_ACCT`, `A_REVAL_ADEP_OFFSET_CUR_ACCT`, `A_REVAL_ADEP_OFFSET_PRIOR_ACCT`, `A_REVAL_COST_OFFSET_PRIOR_ACCT`, `A_REVAL_DEPEXP_OFFSET_ACCT`), the 5 empty `A_REVAL_*_ACCT` columns of A_ASSET_GROUP_ACCT, and 5 columns of A_ASSET_CHANGE (`A_ACCUMDEPRECIATION_ACCT`, `A_ASSET_ACCT`, `A_DEPRECIATION_ACCT`, `A_DISPOSAL_LOSS_ACCT`, `A_DISPOSAL_REVENUE_ACCT`).

**In short:** these columns look exactly like the confirmed account columns, but no code uses them as a reference and they hold no data, so the link is likely but not proven.

> Probable. No direct evidence: no code found that uses these columns as a reference to C_VALIDCOMBINATION, and they hold no data (6 columns of A_ASSET_ACCT, 5 empty columns of A_ASSET_GROUP_ACCT, 5 columns of A_ASSET_CHANGE). One of them, A_ASSET_ACCT.A_DISPOSAL_REVENUE_ACCT, is read by MAssetTransfer, which compares it with other account columns (lines 152 and 164), and by CalloutAssetTransfer, which copies it into A_ASSET_TRANSFER (lines 53-54); this proves nothing, since A_ASSET_TRANSFER declares no FK on these columns either. By analogy only: dictionary type Account, same type, same pattern as the 11 confirmed *_ACCT columns of this group, and ADempiere declares this convention as FK 194 times in 22 other tables.

```bash
# Where the code reads the 6 columns of A_ASSET_ACCT (outside generated classes)
for c in A_Disposal_Gain_Acct A_Disposal_Revenue_Acct A_Reval_Adep_Offset_Cur_Acct A_Reval_Adep_Offset_Prior_Acct A_Reval_Cost_Offset_Prior_Acct A_Reval_Depexp_Offset_Acct; do
  echo "$c: $(grep -rln "get${c}()" --include=*.java $T | grep -v "/X_\|/I_" | xargs -r -n1 basename | tr '\n' ' ')"
done
sed -n 150,153p $A/model/MAssetTransfer.java
sed -n 53,54p $A/controller/CalloutAssetTransfer.java
# A_ASSET_TRANSFER declares no FK on its account columns (only A_ASSET_ID, C_ACCTSCHEMA_ID, C_PERIOD_ID)
$Q "select k.column_name, c.table_name $FK and k.table_name = 'a_asset_transfer' order by 1;"
# No code fills or reads the account columns of A_ASSET_CHANGE (no output)
grep -n "set.*_Acct" $A/model/MAssetChange.java
grep -rn "getA_.*_Acct()" --include=*.java $T | grep -v "/X_\|/I_" | grep -i "change"
# No data. The list shows the 22 *_ACCT columns without values: the 16 of this block,
# plus the 5 of A_ASSET_ACCT confirmed by the code (3A) and A_ACCOUNT_NUMBER_ACCT (3C)
awk -F, '$1=="ACCT" && $13==0{print $2, $3, "| rows:", $12, "| values:", $13}' $C
# The convention declared elsewhere
$Q "select c.table_name as target, count(*) as fks, count(distinct k.table_name) as tables $FK and k.column_name like '%\_acct' group by 1;"
```
Expected: only `A_Disposal_Revenue_Acct` is read (CalloutAssetTransfer, MAssetTransfer), in comparisons; no output for the two `grep`; `values: 0` everywhere; 194 FKs in 22 tables towards `c_validcombination`.

### 3E. Probable, 5 lines found by hand in A_ASSET_CHANGE

`A_REVAL_ADEP_OFFSET_CUR_ACCT`, `A_REVAL_ADEP_OFFSET_PRIOR_ACCT`, `A_REVAL_COST_OFFSET_ACCT`, `A_REVAL_COST_OFFSET_PRIOR_ACCT`, `A_REVAL_DEPEXP_OFFSET_ACCT` (`found_by = manual`).

**In short:** no heuristic proposed these 5 columns, because the dictionary calls them plain integers in this table, but the same columns are accounts in the two other account tables: likely, not proven.

> Probable. Not proposed by any heuristic: the dictionary describes these 5 columns as Integer in A_ASSET_CHANGE. By analogy only: columns with the same names are described as accounts (type Account) in A_ASSET_ACCT and A_ASSET_GROUP_ACCT, and one of them, A_REVAL_COST_OFFSET_ACCT, is loaded as an account of C_VALIDCOMBINATION by the code (Doc_AssetReval, line 42). No data and no code use in A_ASSET_CHANGE.

```bash
$Q "select t.tablename, c.columnname, r.name as type from adempiere.ad_column c join adempiere.ad_table t using(ad_table_id) join adempiere.ad_reference r on r.ad_reference_id=c.ad_reference_id where t.tablename in ('A_Asset_Change','A_Asset_Acct','A_Asset_Group_Acct') and c.columnname ilike 'A_Reval%Acct' order by 2,1;"
sed -n 42p $A/acct/Doc_AssetReval.java
```
Expected: `Integer` in A_Asset_Change and `Account` in the two other tables, for the 5 columns; the line loading `getA_Reval_Cost_Offset_Acct()`.

---

## Group 4: `A_ASSET_INFO_*.A_ASSET_ID` → `A_ASSET`

**Confirmed, 3 lines:** A_ASSET_INFO_INS, A_ASSET_INFO_OTH, A_ASSET_INFO_TAX (the FK is declared in the two other A_ASSET_INFO_* tables).

**In short:** these three tables are tabs of the Asset window, and the window code shows in each tab only the rows whose A_ASSET_ID is the asset on screen; this only works if A_ASSET_ID points to A_ASSET.

> Confirmed. Main evidence, valid for the 3 lines: A_ASSET_INFO_INS, A_ASSET_INFO_OTH and A_ASSET_INFO_TAX are sub-tabs (level 1) of the Asset window, whose main tab (level 0) is A_ASSET. In the dictionary, three columns of each of these tables are marked as parent links (IsParent = Y): A_ASSET_ID, AD_CLIENT_ID and AD_ORG_ID. The common window code chooses as link column the parent column that is the key of a previous tab; in the Asset window, only the main tab has such a key, A_ASSET_ID (GridWindow lines 196-221). GridTab then shows in each sub-tab only the rows whose A_ASSET_ID equals the id of the asset displayed in the main tab (lines 662-666 and 706-710; without a link column it adds "2=3" and shows nothing). These tabs therefore only work if A_ASSET_ID references A_ASSET. Supporting evidence: the two sibling tables built the same way (A_ASSET_INFO_FIN, A_ASSET_INFO_LIC) declare this FK. No data check: the 3 tables are empty. Note: the dictionary type of the column is "ID" in these 3 tables but "Search" in the 2 siblings.

```bash
# Tabs of the Asset window, key column of each tab, explicit link column
$Q "select tb.seqno, t.tablename, tb.tablevel, (select string_agg(c.columnname, ',') from adempiere.ad_column c where c.ad_table_id=t.ad_table_id and c.iskey='Y') as key_cols, tb.ad_column_id as explicit_link from adempiere.ad_tab tb join adempiere.ad_window w using(ad_window_id) join adempiere.ad_table t on t.ad_table_id=tb.ad_table_id where w.name='Asset' order by tb.seqno;"
# Parent columns of the A_ASSET_INFO_* tables
$Q "select t.tablename, string_agg(c.columnname, ', ') as isparent_columns from adempiere.ad_column c join adempiere.ad_table t using(ad_table_id) where t.tablename ilike 'A_Asset_Info_%' and c.isparent='Y' group by 1 order by 1;"
# Choice of the link column, then filter of the sub-tab
sed -n 196,221p $M/GridWindow.java
sed -n '662,666p;706,710p' $M/GridTab.java
# The FK declared in the sibling tables
grep "^A_ASSET_INFO" $PS/foreign_keys.csv | cut -d, -f1,4,5
```
Expected: A_Asset at level 0 with key `A_Asset_ID`, the A_Asset_Info_INS/TAX/OTH tabs at level 1 without explicit link, no other previous tab whose key is `A_Asset_ID`, `AD_Client_ID` or `AD_Org_ID`; three parent columns per table; the loop choosing the parent equal to the key of a previous tab; the `2=3` case and the `…A_Asset_ID=` filter; `A_ASSET_ID -> A_ASSET` in A_ASSET_INFO_FIN and A_ASSET_INFO_LIC.

---

## Group 5a: locator, attribute set instance, combination

### Confirmed, 4 lines

`M_LOCATOR_ID` → M_LOCATOR and `M_ATTRIBUTESETINSTANCE_ID` → M_ATTRIBUTESETINSTANCE, in A_ASSET_ADDITION and A_ASSET_PRODUCT.

**In short:** the code copies the value of these columns from or into columns that already have a declared FK to the same table, so they hold valid ids of that table.

> Confirmed. Main evidence, one per column (data flow in the code): the value is copied from or into a column that has a declared FK to the same target, so it must be a valid id of that target: A_ASSET_ADDITION.M_ATTRIBUTESETINSTANCE_ID comes from M_MATCHINV.M_ATTRIBUTESETINSTANCE_ID (MAssetAddition line 403); A_ASSET_ADDITION.M_LOCATOR_ID comes from M_INOUTLINE.M_LOCATOR_ID (line 405) and is copied into A_ASSET.M_LOCATOR_ID (line 802); A_ASSET_PRODUCT.M_LOCATOR_ID comes from A_ASSET_ADDITION.M_LOCATOR_ID (line 1274); A_ASSET_PRODUCT.M_ATTRIBUTESETINSTANCE_ID is copied into A_ASSET.M_ATTRIBUTESETINSTANCE_ID (MAssetProduct line 105). Supporting evidence: found both by the name and by the dictionary (Locator, Product Attribute); the same columns are declared FKs in A_ASSET. No data check: the tables are empty.

```bash
sed -n '403p;405p;802p;1274p' $A/model/MAssetAddition.java
sed -n 105p $A/model/MAssetProduct.java
# The columns on the other side have a declared FK
$Q "select k.table_name, k.column_name, c.table_name as target $FK and k.table_name in ('m_matchinv','m_inoutline','a_asset') and k.column_name in ('m_locator_id','m_attributesetinstance_id');"
```
Expected: the five copy lines; declared FKs from `m_matchinv`, `m_inoutline` and `a_asset` towards `m_locator` and `m_attributesetinstance`.

### Probable, 1 line: A_ASSET_CHANGE.C_VALIDCOMBINATION_ID

**In short:** the name and the dictionary both point to C_VALIDCOMBINATION, but nothing in the code or the data uses this column.

> Probable. Two sources agree: the column name is exactly the primary key of C_VALIDCOMBINATION, and the dictionary type is Account. But no direct evidence: no code of the fixed-asset module reads or fills this column, and A_ASSET_CHANGE is empty.

```bash
awk -F, '$2=="A_ASSET_CHANGE" && $3=="C_VALIDCOMBINATION_ID"{print $3, "| found:", $6, "| dict:", $8, "| rows:", $12}' $C
grep -rn "C_ValidCombination_ID" --include=*.java $T/org.adempiere.asset | grep -v "/X_\|/I_"
```
Expected: `found: H1b;H4`, `dict: Account`, `rows: 0`; no output for the `grep`.

---

## Group 5b: text columns

Candidates of type text (`varchar`) that H4 proposed: the dictionary describes them as references, while their target is a numeric key.

### Probable, 2 lines: A_ASSET_GROUP_ACCT.CONVENTIONTYPE and .A_DEPRECIATION_CALC_TYPE

**In short:** these two text columns hold ids of the target, but always the same value ('50000'), which is too little to prove the link.

> Probable, non-standard FK (text column towards a numeric key). Two sources agree: the dictionary describes it as a reference (type Table, AD_REF_TABLE key = primary key of the target), and the 7 values of A_ASSET_GROUP_ACCT exist as ids in the target. But the data check is weak: the 7 values are all the same ('50000'), which is the first id of the target and of many ADempiere tables; no code reads the column.

```bash
$Q "select c.columnname, tt.tablename as target, k.columnname as ref_key from adempiere.ad_column c join adempiere.ad_table t using(ad_table_id) join adempiere.ad_ref_table rt on rt.ad_reference_id=c.ad_reference_value_id join adempiere.ad_table tt on tt.ad_table_id=rt.ad_table_id join adempiere.ad_column k on k.ad_column_id=rt.ad_key where t.tablename='A_Asset_Group_Acct' and c.columnname in ('ConventionType','A_Depreciation_Calc_Type');"
$Q "select conventiontype, a_depreciation_calc_type, count(*) from adempiere.a_asset_group_acct group by 1,2;"
$Q "select min(a_depreciation_convention_id) from adempiere.a_depreciation_convention;"
$Q "select min(a_depreciation_method_id) from adempiere.a_depreciation_method;"
```
Expected: the key of each reference is the primary key of the target; a single combination `50000 | 50000` for the 7 rows; 50000 as the first id of both targets.

### Undetermined, 22 lines

8 columns of A_ASSET_ACCT (`A_DISPOSAL_GAIN`, `A_DISPOSAL_LOSS`, `A_DISPOSAL_REVENUE`, `A_REVAL_ACCUMDEP_OFFSET_CUR`, `A_REVAL_ACCUMDEP_OFFSET_PRIOR`, `A_REVAL_COST_OFFSET`, `A_REVAL_COST_OFFSET_PRIOR`, `A_REVAL_DEPEXP_OFFSET`), 6 of A_ASSET_CHANGE (`A_ASSET_SPREAD_TYPE`, `A_DEPRECIATION_CALC_TYPE`, `A_DISPOSAL_LOSS`, `A_DISPOSAL_REVENUE`, `CONVENTIONTYPE`, `DEPRECIATIONTYPE`), 7 of A_ASSET_GROUP_ACCT (`A_ASSET_SPREAD_TYPE`, `DEPRECIATIONTYPE` and the five `A_REVAL_*` without `_ACCT`) and `A_ASSET_SPLIT.A_ASSET_ID_TO`.

**In short:** these old text columns are never filled and never used; only the dictionary calls them references, so we cannot decide.

> Undetermined. Only one source: the dictionary describes these columns as references (type Account or Table); the name leads to no table. Nothing else can be checked: text columns towards a numeric key, always empty in the data, and never read by hand-written code (0 use of their getters). 16 of these 22 columns have a numeric column with a similar name in the same table (a "twin"): an *_ACCT account column (e.g. A_REVAL_COST_OFFSET / A_REVAL_COST_OFFSET_ACCT) or a column with a declared FK (DEPRECIATIONTYPE / A_DEPRECIATION_ID): probably legacy columns kept in the schema.

```bash
# The 24 text columns: dictionary type and number of values
awk -F, '$1=="other" && $11=="no"{print $2, $3, "| dict:", $8, "| values:", $13}' $C
# No use in the code (outside generated classes and the target tables' own classes)
cd $T && for c in A_Disposal_Gain A_Disposal_Loss A_Disposal_Revenue A_Reval_Accumdep_Offset_Cur A_Reval_Accumdep_Offset_Prior A_Reval_Cost_Offset A_Reval_Cost_Offset_Prior A_Reval_Depexp_Offset A_Asset_Spread_Type A_Depreciation_Calc_Type ConventionType DepreciationType A_Asset_ID_To; do
  echo "$c: $(grep -rn "get${c}()" --include=*.java . | grep -v "/X_\|/I_\|MDepreciation.java\|MDepreciationConvention.java\|MDepreciationMethod.java" | wc -l)"
done; cd $R
# The twins: columns of the tables concerned, and the declared FKs of A_ASSET_GROUP_ACCT
for t in A_ASSET_ACCT A_ASSET_CHANGE A_ASSET_GROUP_ACCT A_ASSET_SPLIT; do
  echo "== $t"; awk -F, -v t=$t '$1==t{print $3"("$4")"}' $PS/columns.csv | grep -E "DISPOSAL|REVAL|CONV|DEPRECIATION_ID|METHOD|SPREAD|CALC|DEPRECIATIONTYPE|ASSET_ID" | tr '\n' ' '; echo
done
grep "^A_ASSET_GROUP_ACCT" $PS/foreign_keys.csv | cut -d, -f4,5
```
Expected: `values: 0` for these 22 columns (only the 2 probable ones have 7 values); 0 for the 13 names; twins: 8 in A_ASSET_ACCT, 2 in A_ASSET_CHANGE (`A_DISPOSAL_LOSS_ACCT`, `A_DISPOSAL_REVENUE_ACCT`), 6 in A_ASSET_GROUP_ACCT (five `A_REVAL_*_ACCT` and `A_DEPRECIATION_ID`, the only one with a declared FK), none for `A_ASSET_SPREAD_TYPE`, the 4 other A_ASSET_CHANGE columns and `A_ASSET_ID_TO`.

---

## Group 5c: `CR_ACCOUNT_ID`, `DR_ACCOUNT_ID` of A_DEPRECIATION_EXP

Each column was proposed twice: towards C_VALIDCOMBINATION by H4, towards FM_ACCOUNT by H1b.

### Confirmed, 2 lines (→ C_VALIDCOMBINATION)

**In short:** when a depreciation entry is posted, the code fetches these two accounts in C_VALIDCOMBINATION.

> Confirmed. Main evidence, one per column: when an entry is posted, Doc_DepreciationEntry reads the column and loads the account from C_VALIDCOMBINATION with MAccount.getValidCombination() (DR_ACCOUNT_ID line 91, CR_ACCOUNT_ID line 92). Supporting evidence: when the entry is created, MDepreciationExp (line 151, stored at lines 96-97) fills DR_ACCOUNT_ID with A_ASSET_ACCT.A_DEPRECIATION_ACCT and CR_ACCOUNT_ID with A_ASSET_ACCT.A_ACCUMDEPRECIATION_ACCT, two columns already confirmed as accounts; dictionary type Account, same type. No data check: A_DEPRECIATION_EXP is empty.

```bash
sed -n 91,92p $A/acct/Doc_DepreciationEntry.java
sed -n '151p;96,97p' $A/model/MDepreciationExp.java
```
Expected: the two `MAccount.getValidCombination(…, getDR_Account_ID() / getCR_Account_ID(), …)` lines; `setDR_Account_ID(debitAcct)`, `setCR_Account_ID(creditAcct)` and the line passing `getA_Depreciation_Acct()`, `getA_Accumdepreciation_Acct()`.

### Target corrected, 2 lines (→ FM_ACCOUNT, corrected to C_VALIDCOMBINATION)

**In short:** the name heuristic H1b guessed the wrong table (FM_ACCOUNT); the real target, shown by the code, is C_VALIDCOMBINATION.

> Target corrected (-> C_VALIDCOMBINATION). The column is an FK, but not towards FM_ACCOUNT: H1b's "role at the beginning" rule dropped CR_ / DR_ as a role and matched the only table named <prefix>_ACCOUNT, FM_ACCOUNT; the fixed-asset module never uses FM_ACCOUNT, and the code loads the column from C_VALIDCOMBINATION (see the confirmed lines above). Not counted twice: the corrected FK is already listed as confirmed.

```bash
$Q "select table_name from information_schema.tables where table_schema='adempiere' and table_type='BASE TABLE' and table_name like '%\_account';"
grep -rn "FM_Account\|MFMAccount" --include=*.java $T/org.adempiere.asset
```
Expected: a single table, `fm_account`; no output for the `grep`.

---

## Group 5d

### Confirmed, 1 line: A_ASSET_SPLIT.A_DEPRECIATION_WORKFILE_ID → A_DEPRECIATION_WORKFILE

**In short:** although the dictionary calls it a plain integer, the code stores in this column the id of a row of A_DEPRECIATION_WORKFILE.

> Confirmed. Found by the name only (the dictionary describes the column as a plain Integer). Main evidence: when a split is created, MAssetSplit.beforeSave (lines 70-71) stores in this column the id of the asset's balance, an MDepreciationWorkfile object, i.e. a row of A_DEPRECIATION_WORKFILE (getAssetBalance(), lines 692-694). No data check: A_ASSET_SPLIT is empty.

```bash
sed -n '67,71p;692,694p' $A/model/MAssetSplit.java
$Q "select t.tablename, c.columnname, r.name as type from adempiere.ad_column c join adempiere.ad_table t using(ad_table_id) join adempiere.ad_reference r on r.ad_reference_id=c.ad_reference_id where t.tablename='A_Asset_Split' and c.columnname='A_Depreciation_Workfile_ID';"
```
Expected: `setA_Depreciation_Workfile_ID(assetBalance.getA_Depreciation_Workfile_ID())` inside `beforeSave`, and `Optional<MDepreciationWorkfile> getAssetBalance()`; type `Integer`.

### Undetermined, 1 line: A_ASSET_CHANGE.A_ASSET_ACCT_ID → A_ASSET_ACCT

**In short:** only the column name points to A_ASSET_ACCT; nothing in the dictionary, the code or the data confirms it, so we cannot decide.

> Undetermined. Only one source: the column name is exactly the primary key of A_ASSET_ACCT, but the dictionary describes it as a plain Integer. Nothing else can be checked: A_ASSET_CHANGE is empty, and no code reads or fills this column (no call to getA_Asset_Acct_ID() or setA_Asset_Acct_ID() outside the generated classes); the other code matches of the name concern other things: the primary key of A_ASSET_ACCT itself (MAssetAcct), method parameters of the same name (MDepreciation, MDepreciationMethod, MDepreciationConvention) and an error message text (CalloutAssetTransfer).

```bash
grep -rn "getA_Asset_Acct_ID()\|setA_Asset_Acct_ID(" --include=*.java $T | grep -v "/X_\|/I_"
grep -rn "A_Asset_Acct_ID" --include=*.java $T/org.adempiere.asset | grep -v "/X_\|/I_"
$Q "select t.tablename, c.columnname, r.name as type from adempiere.ad_column c join adempiere.ad_table t using(ad_table_id) join adempiere.ad_reference r on r.ad_reference_id=c.ad_reference_id where t.tablename='A_Asset_Change' and c.columnname='A_Asset_Acct_ID';"
```
Expected: no output for the first `grep`; for the second, only MAssetAcct, parameters in MDepreciation, MDepreciationMethod and MDepreciationConvention, and the message of CalloutAssetTransfer; type `Integer`.

---

## Observations for step 4

The analysis brought out several weaknesses of the schema, to discuss in the critical assessment:

- **Two generations of columns.** A_ASSET_ACCT, A_ASSET_CHANGE and A_ASSET_GROUP_ACCT keep old text columns (`A_REVAL_COST_OFFSET`, `CONVENTIONTYPE`…) next to their numeric replacements (`A_REVAL_COST_OFFSET_ACCT`, `A_DEPRECIATION_CONV_ID`…). The data use one or the other: in A_ASSET_GROUP_ACCT, `A_DEPRECIATION_ID` is filled and `DEPRECIATIONTYPE` empty, but `CONVENTIONTYPE` is filled and `A_DEPRECIATION_CONV_ID` empty.
- **A duplicate column the developers meant to remove:** A_DEPRECIATION_EXP.A_ACCOUNT_NUMBER_ACCT, filled with the value of DR_ACCOUNT_ID and marked "TODO: DELETEME".
- **Inconsistent definitions of identical tables:** the five A_ASSET_INFO_* tables are built the same way, but the FK to A_ASSET is declared in two of them only, and the dictionary types the column "Search" in these two and "ID" in the three others.
- **Inconsistent dictionary types:** the same `A_REVAL_*_ACCT` columns are typed Account in A_ASSET_ACCT and A_ASSET_GROUP_ACCT but Integer in A_ASSET_CHANGE; text columns are typed Account or Table.
- **A_ASSET_INFO_OTH** has no key column in the dictionary, consistent with its primary key on AD_CLIENT_ID (step 1.3).
- **Standard columns without constraint:** AD_CLIENT_ID, AD_ORG_ID, CREATEDBY and UPDATEDBY are FKs in every table, but ADempiere declares them in a minority of its tables only (66, 87, 1 and 1); the application enforces them.