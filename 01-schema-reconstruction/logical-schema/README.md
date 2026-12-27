# logical-schema

The LS is the physical schema **enriched** with the implicit structures and constraints found by the other analyses, from which the **indexes** are removed. As the project statement puts it, the physical schema is enriched with the implicit foreign keys discovered.

Inputs:

- The PS (`physical-schema/`) : 22 tables, their 704 columns, 22 primary keys, 1 secondary identifier and the 36 declared FK between them; 
- 108 implicit FK confirmed in the step before ([`implicit_fks.csv`](../foreign-key-inference/implicit_fks.csv), justification in [`implicit_fks_justification.md`](../foreign-key-inference/implicit_fks_justification.md));
- the comparison of the Java interfaces `I_*.java` with the database, an analysis of the ORM mapping for the virtual columns. 

## Approach and decisions
Building the LS means deciding what to add to the PS and what to remove from it.
**What we add: the foreign keys**. The LS differs from the PS by its FK only. Our foreign key inference confirmed 108 implicit FK but only 4 of them link two of the 22 studied tables. The other 104 point to tables outside the subset. We applied the same rule as the PS, which shows 36 declared FK between 22 tables and leaves out the 60 that point outside. The LS shows the 36 FK between the 22 tables + 4 implicit ones = 40. This keeps the diagram readable and centred on the studied module. The 164 FK toward other tables are not lost because they are summarized below and listed in full in [`foreign_keys.csv`](../physical-schema/foreign_keys.csv) (`internal = false`) and [`implicit_fks.csv`](../foreign-key-inference/implicit_fks.csv).

Once imported, DB-Main shows declared and implicit FK in the same way. To differentiate, the implicit FK are named `IMPL_<TABLE>_<COLUMN>`. 

**What we keep.**
- **Indexes**: the lectures remove indexes from the LS since they are physical constructs. There is nothing to remove here: the DDL given to DB-Main declares no index besides the primary and unique keys.
- **Technical columns**: `AD_CLIENT_ID`, `AD_ORG_ID`, `ISACTIVE`, `CREATED`, `CREATEDBY`, `UPDATED`, `UPDATEDBY` and `UUID` appear in all 22 tables. They are real columns, so we keep them. Their FK all point outside the subset and follow the same pattern in every table, described below.
- **Virtual columns**: The 6 columns of the Java interfaces that are not in the database are not added: the application computes them and they are not stored.
- **Primary key of `A_ASSET_INFO_OTH`.** It is `AD_CLIENT_ID` instead of `A_ASSET_INFO_OTH_ID` (anomaly found when extracting the PS, see [`physical-schema/README.md`](../physical-schema/README.md#anomaly-the-primary-key-of-a_asset_info_oth-is-ad_client_id)). We keep it as in the database: logical extraction adds the implicit constraints, but it does not remove a constraint that the database enforces. Its interpretation is left to the conceptual schema ([`conceptual-schema/`](../conceptual-schema/README.md)), and the anomaly is reported in the quality assessment (Step 4).
- **Secondary identifiers.** The only one is `A_ASSET_VALUE`, on `A_ASSET (AD_CLIENT_ID, VALUE)`, already in the PS.

## Implicit FK between the studied tables
 
The DDL of the LS is generated rather than written by hand, so that it can be produced again. [`make_ls_ddl.sh`](../../tools/logical_schema/make_ls_ddl.sh) starts from `ps_dbmain_import.sql` and adds the implicit FK of `implicit_fks.csv` whose target is one of the 22 tables. 
 
| Implicit FK | From | To |
|---|---|---|
| `IMPL_A_ASSET_INFO_INS_A_ASSET_ID` | `A_ASSET_INFO_INS.A_ASSET_ID` | `A_ASSET` |
| `IMPL_A_ASSET_INFO_OTH_A_ASSET_ID` | `A_ASSET_INFO_OTH.A_ASSET_ID` | `A_ASSET` |
| `IMPL_A_ASSET_INFO_TAX_A_ASSET_ID` | `A_ASSET_INFO_TAX.A_ASSET_ID` | `A_ASSET` |
| `IMPL_A_ASSET_SPLIT_A_DEPRECIATION_WORKFILE_ID` | `A_ASSET_SPLIT.A_DEPRECIATION_WORKFILE_ID` | `A_DEPRECIATION_WORKFILE` |

The first three complete a pattern that the PS leaves incomplete: in the PS, `A_ASSET_INFO_FIN` and `A_ASSET_INFO_LIC` have a declared FK to `A_ASSET`, but `A_ASSET_INFO_INS`, `A_ASSET_INFO_OTH` and `A_ASSET_INFO_TAX` have none. In the LS, the five `A_ASSET_INFO_*` tables all reference `A_ASSET`.

## FK towards tables outside the subset

Every FK starts from a column of one of the 22 tables; 164 of them point to a table outside the subset.

- **104 implicit FK**, in [`implicit_fks.csv`](../foreign-key-inference/implicit_fks.csv) (rows whose target does not start with `A_`). 87 of them come from the technical columns and follow the same pattern in every table: `AD_CLIENT_ID` → `AD_CLIENT`, `AD_ORG_ID` → `AD_ORG`, `CREATEDBY` and `UPDATEDBY` → `AD_USER`. The other 17 point to `C_VALIDCOMBINATION` (13), `M_LOCATOR` (2) and `M_ATTRIBUTESETINSTANCE` (2).
- **60 declared FK**, in [`foreign_keys.csv`](../physical-schema/foreign_keys.csv) (`internal = false`), towards 32 tables. The most referenced are `C_BPARTNER` (6) and `C_ELEMENTVALUE` (4).

`AD_CLIENT_ID` of `A_ASSET_INFO_OTH` is missing from the implicit FK: it is the primary key of the table, so our foreign key inference did not examine it, although the application fills it like every other `AD_CLIENT_ID` (see [`foreign-key-inference/README.md`](../foreign-key-inference/README.md)).
 
These FK show that the fixed-asset module depends on the rest of ADempiere (users, organisations, business partners, accounting, products), which matters for the what-if analysis (Step 3).

## Virtual columns

The Java interfaces define 6 columns that do not exist in the database: `A_Life_Period_Min` and `A_Life_Period_Max` in `A_ASSET_ADDITION`; `A_Expense_SL`, `A_Expense_SL_F`, `A_Life_Period_Min` and `A_Life_Period_Max` in `A_DEPRECIATION_WORKFILE`. They are not added to the LS. The LS describes the data structures of the database and these columns are derived data. They were found by the analysis of the ORM mapping.  

## Import into DB-Main
 
`ls_dbmain_import.sql` was imported into the DB-Main project of the PS as a second schema. The import was checked by counting the objects of the saved project (`Adempiere.lun`, a text file where each object starts with a marker line), PS and LS together:
 
| Marker | Objects | Count | PS + LS |
|---|---|---:|---|
| `*4` | tables | 44 | 22 + 22 |
| `*7` | columns | 1408 | 704 + 704 |
| `*10` | groups (primary keys, secondary identifiers, FK) | 122 | 59 + 63 |
| `foreign key` | FK | 76 | 36 + 40 |
| `IMPL_` | implicit FK | 4 | 0 + 4 |

## Diagram

The LS in DB-Main (*Graph Standard* view): ![Logical schema](ls.png)