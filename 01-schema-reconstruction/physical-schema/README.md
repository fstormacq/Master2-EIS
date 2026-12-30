# physical-schema

Physical schema (PS) of the 22 studied tables (step 1 of the project, sections 1.2 and 1.3).

| File | Content |
|---|---|
| `columns.csv` | One row per column: position, type (`data_type`, length, precision, scale), nullability, default |
| `primary_keys.csv` | One row per column of a primary key or a unique index (`kind` = `PRIMARY KEY`, `UNIQUE` or `UNIQUE INDEX`) |
| `foreign_keys.csv` | One row per column of a declared FK: target, `internal` (target in the subset), `on_delete`, `on_update`, `deferrable`. **Ground truth of the FK inference (step 1.4)** |
| `indexes.csv` | One row per column of an index, primary key indexes included |
| `check_constraints.csv` | One row per `CHECK` constraint: PostgreSQL definition and the version written in the DDL |
| `ps_dbmain.sql` | DDL of the 22 tables with the 36 internal FK. Read by SQLInspect (step 2.1, `--schema`) and by `check_ddl.py`. **Not for DB-Main**, which loses 5 tables with it: import `ps_dbmain_import.sql` instead |
| `ps_dbmain_nofk.sql` | Same DDL without any FK, for the "blind" FK inference |
| `ps_dbmain_with_stubs.sql` | Same DDL with the 96 FK and 32 stub tables (primary key only) for the targets outside the subset |
| `ps_dbmain_test_a_asset.sql` | `A_ASSET` alone, to test the import in DB-Main before using the full DDL |
| `ps_dbmain_import.sql` | Same DDL as `ps_dbmain.sql`, with the column name `TEXT` between double quotes: **the file to import into DB-Main** (see *DDL for DB-Main*) |
| `table_sources.csv` | One row per studied table: in which source it is defined (DDLUtils XML, `adempiere-model.xml`, `Adempiere.sql`, seed dump, Java interface) and the number of migration files (Oracle, PostgreSQL and XML) that name it. Section 1.2 |
| `column_counts.csv` | One row per studied table: number of columns in the Java interface, the DDLUtils XML and the dump. Section 1.2 |
| `table_origin.csv` | One row per studied table: migration script that creates it (`not found` = initial schema), number of scripts with an `ALTER TABLE` on it, first and last of them. Section 1.2 |
| [`ROADMAP_PS.md`](ROADMAP_PS.md) | Work plan of section 1.3 |

All files except this README and the roadmap are generated. The three files of section 1.2 by the commands of [`REPRODUCE.md`](../../REPRODUCE.md#12-source-of-the-physical-schema), section 1.2 (f); the others by `tools/physical_schema/restore_dump.sh`, then `uv run tools/physical_schema/extract_ps.py` (section 1.3). Do not edit them by hand.

## Source and origin of the physical schema (step 1.2)
 
This section answers two questions:
 
1. **Where is the physical schema of our 22 tables defined, and which source do we use?**
2. **Where does each table come from** (initial definition, migrations that create or modify it)?
 
The commands behind every figure are listed in [`REPRODUCE.md`](../../REPRODUCE.md#12-source-of-the-physical-schema), section 1.2. All results refer to ADempiere commit `4ae098f`.
 
### 1. Inventory of the sources
 
First, there are several files describing the tables, so we need to find which one represents our situation best, that is to say the one where we find all our tables. Normally they should be the same, but we are not immune to differences. We inventoried the following sources:
 
| Source | Location | Format | What it describes |
|---|---|---|---|
| DDLUtils model | `db/ddlutils/model/<TABLE>.xml` (one file per table) and `db/ddlutils/adempiere-model.xml` (whole model in one file) | XML | Tables and columns (type, size, key, nullability) |
| Creation script | `db/database/Create/Adempiere.sql` | SQL | `CREATE TABLE` statements |
| Seed dump | `data/seed/Adempiere_pg.jar` → `Adempiere_pg.dmp` | plain SQL (`pg_dump`) | A whole installed database: schema **and** data, including the Application Dictionary |
| Migrations | `migration/<from>-<to>/` (2,176 SQL and 978 XML files) | SQL, XML | Changes from one version to the next |
| Java interfaces | `base/src/org/adempiere/core/domains/models/I_<Table>.java` | Java (generated) | Column names only, one `COLUMNNAME_*` constant per `AD_Column` record |
 
In `data/seed` there are 2 dumps: `Adempiere_pg.jar` and `Adempiere.jar`. The first one is for PostgreSQL, and as the project uses PostgreSQL, we use this one. The `.jar` is a compressed file, so we first extracted it: it contains one file, `Adempiere_pg.dmp`, dated 2023-01-17, produced by `pg_dump` 15.1, with all objects in the schema `adempiere`. We checked that this dump is plain SQL text and not a binary format (not a `pg_restore` archive), so that it can be read with `grep` and restored with `psql`. Inside the dump, `AD_System` gives `Version = 2023-01-24` and `ReleaseNo = 3.9.4`.
 
### 2. Which sources contain the 22 tables, and with how many columns
 
We looped over the 22 tables to check which sources define each of them ([`table_sources.csv`](table_sources.csv)):
 
| Source | Tables | Missing tables |
|---|---|---|
| Seed dump (`Adempiere_pg.dmp`) | 22/22 | — |
| Java interfaces | 22/22 | — |
| DDLUtils XML (per table and `adempiere-model.xml`) | 19/22 | A_ASSET_CLASS, A_ASSET_PRODUCT, A_ASSET_TYPE |
| `Adempiere.sql` | 8/22 | the 14 tables created by migrations (see section 6) |
 
The number of tables is just the first unknown: a source can contain a table but not all its columns. We therefore counted the columns of each table in each source ([`column_counts.csv`](column_counts.csv)), taking the Java interfaces as the reference of the code:
 
| Table | Java (`I_*.java`) | Dump | XML | Dump − Java | XML − Java |
|---|---:|---:|---:|---:|---:|
| A_ASSET | 70 | 70 | 57 | 0 | −13 |
| A_ASSET_ACCT | 50 | 50 | 36 | 0 | −14 |
| A_ASSET_ADDITION | 54 | 52 | 21 | **−2** | −33 |
| A_ASSET_CHANGE | 79 | 79 | 71 | 0 | −8 |
| A_ASSET_CLASS | 20 | 20 | — | 0 | absent |
| A_ASSET_DELIVERY | 26 | 26 | 24 | 0 | −2 |
| A_ASSET_DISPOSED | 39 | 39 | 19 | 0 | −20 |
| A_ASSET_GROUP | 21 | 21 | 16 | 0 | −5 |
| A_ASSET_GROUP_ACCT | 49 | 49 | 36 | 0 | −13 |
| A_ASSET_INFO_FIN | 22 | 22 | 20 | 0 | −2 |
| A_ASSET_INFO_INS | 17 | 17 | 16 | 0 | −1 |
| A_ASSET_INFO_LIC | 17 | 17 | 15 | 0 | −2 |
| A_ASSET_INFO_OTH | 26 | 26 | 25 | 0 | −1 |
| A_ASSET_INFO_TAX | 16 | 16 | 15 | 0 | −1 |
| A_ASSET_PRODUCT | 15 | 15 | — | 0 | absent |
| A_ASSET_SPLIT | 45 | 45 | 25 | 0 | −20 |
| A_ASSET_TYPE | 15 | 15 | — | 0 | absent |
| A_DEPRECIATION | 15 | 15 | 14 | 0 | −1 |
| A_DEPRECIATION_CONVENTION | 15 | 15 | 14 | 0 | −1 |
| A_DEPRECIATION_EXP | 37 | 37 | 18 | 0 | −19 |
| A_DEPRECIATION_METHOD | 14 | 14 | 13 | 0 | −1 |
| A_DEPRECIATION_WORKFILE | 48 | 44 | 28 | **−4** | −20 |
| **Total** | **710** | **704** | **483** (19 tables) | **−6** | **−177** |
 
The dump matches the Java interfaces for 20 of the 22 tables; the 6 missing columns are virtual columns, explained in section 5. The XML model is behind for every table it contains: 483 columns instead of 660 for its 19 tables (73 %), and 3 tables are missing. `Adempiere.sql` only contains 8 tables.

### 3. Choice: the PostgreSQL seed dump

We extract the physical schema from the seed dump, for three reasons:
 
1. **It is complete.** It is the only schema source that contains all 22 tables, and its 704 physical columns are exactly the physical columns of the code (section 5).
2. **It is the real database.** It is the database actually created by an ADempiere installation: restoring it gives a real PostgreSQL catalogue, from which columns, keys, constraints and indexes can be read without interpretation.
3. **It also contains the Application Dictionary** (`AD_Table`, `AD_Column`, …), which we use later to infer foreign keys (step 1.4).
 
You may ask why we do not take the Java interfaces directly, since they seem more complete (710 columns instead of 704). The answer is that they only give column names: they do not describe types, nullability, keys or indexes, so they cannot be used as a physical schema.
 
We then had to check that the dump is still up to date at the analysed commit `4ae098f`, that is, that no later migration changes one of our 22 tables.

### 4. No migration has to be applied on top of the dump

**Date of the dump in the Git history.** The Git blob of the jar is `c55e6e08` at tag `3.9.4` (2023-01-24), at tag `3.9.4.001` (2023-12-11) and at `4ae098f` (2026-10-25). It was `c1d8d097` in November 2022. The jar was therefore replaced for release 3.9.4 and has not changed since. We compared blob hashes instead of reading `git log`: the submodule is a shallow clone, and `git log` attributes files to the commits at the edge of the fetched history, which gives wrong dates.

**Migrations added after the dump.** Two independent methods give the same 18 files:

- *Git:* between tag `3.9.4` and `4ae098f`, `migration/` gains 18 XML files, all in `migration/394lts-3.9.4.001/` (`09910_…` to `10320_…`), and 2 build files are modified (`build.gradle`, `build.properties`), which do not touch the schema.
- *Dump:* the dump records the migrations already applied in `adempiere.ad_migration`. Their highest `SeqNo` is 9900 (*Synchronize DB version and date version on seed with code*, release 3.9.4). Among the 978 XML files of `migration/`, exactly 18 have a higher `SeqNo` (9910 to 10320), and they are the 18 files of `394lts-3.9.4.001/`.

The second method does not depend on the Git history and shows that every migration older than the dump is already applied in it.

**None of the 18 files touches our tables.** An XML migration changes the application dictionary record by record, and can change a table without naming it. A new column is an `AD_Column` record that only holds the numeric ID of its table (`<Data Column="AD_Table_ID">53137</Data>`). An update of an existing column (`<PO Table="AD_Column" Action="U" Record_ID="56816">`) only holds the ID of the column. A search by table name is therefore not enough. We parsed each file as XML ([`tools/physical_schema/scan_migrations.py`](../../tools/physical_schema/scan_migrations.py)) and searched for:

1. one of the 22 `AD_Table_ID` values in an `AD_Table_ID` field, with the type of the record that holds it;
2. a record of `AD_Table` itself with one of these IDs;
3. the name of one of the 22 tables as a whole word, in any text or attribute, including SQL steps;
4. a record of `AD_Column` whose ID is one of the 710 columns of our tables in the dump.

All 18 files give 0 hits. Two positive controls show that the search works:

- On `M_RequisitionLine`, it finds the 2 changes of `09930_4179_AddingBusinessPartnerLocationRequisitionLine.xml`: a new column (rule 1) and an update of the existing column `C_BPartner_ID` (rule 4), which rules 1 to 3 alone did not detect.
- On `HR_Employee`, it finds the 2 files that modify it, by name.

Two limits remain, and neither changes the result:

- Rule 4 only knows the columns that exist in the dump. An update of a column created by a migration (in `09930_4179`, the length of the new column goes from 22 to 10) is not detected, but the creation of that column is, in the same file.
- Rule 1 also matches references that are not schema changes. For example, `AD_Table_ID=466` (`AD_TabCustom`) appears in an `AD_Ref_Table` record of `09930_Add_process_for_Copy_ASP_Window.xml`, which is a reference list, not a new column. This is why the script prints the type of the record. For our tables, there is no such match to sort.

A plain `grep` on the IDs would have given false positives: `539`, the ID of `A_Asset`, matches 6 times in `09970_Add_Import_Requisition.xml`, always in the milliseconds of a timestamp (`2021-10-29 09:27:25.539`).

### 5. Columns of the Java interfaces that are not in the database

The generated interfaces `I_<Table>.java` define one `COLUMNNAME_*` constant per column of the application dictionary (`AD_Column`). Over the 22 tables, they define 710 columns, the same number as the `AD_Column` records of these tables in the dump, and the restored database contains 704 physical columns. The 6 missing columns are:

| Table | Columns |
|---|---|
| `A_ASSET_ADDITION` | `A_Life_Period_Min`, `A_Life_Period_Max` |
| `A_DEPRECIATION_WORKFILE` | `A_Expense_SL`, `A_Expense_SL_F`, `A_Life_Period_Min`, `A_Life_Period_Max` |

All 6 are **virtual columns**: their `AD_Column.ColumnSQL` is not NULL. The application evaluates this SQL expression when it reads the record (for example, `A_Life_Period_Max` is a sub-query on `A_Asset` and `A_Asset_Class`), and the column has no physical existence. They are defined in `migration/370lts-380lts/postgresql/979_FA_Stabilization.sql`. In the restored database, they are the only columns of our 22 tables with a non-NULL `ColumnSQL`, and none of them exists in `information_schema.columns`. The other direction is empty: every physical column has a constant in the interfaces.

They do not exist in the database, so they are left out of the PS and of the logical schema (section 1.5).

### 6. Origin of each table
 
To know where each table comes from, we searched the migration scripts for the first `CREATE TABLE` of each table and for the scripts containing an `ALTER TABLE` on it ([`table_origin.csv`](table_origin.csv)). We left out the Oracle scripts, so that each migration is counted once (most SQL migrations exist in an Oracle and a PostgreSQL version); XML migrations and scripts common to both databases are kept.
 
#### Three waves
 
| Wave | Version | Tables | Created by |
|---|---|---|---|
| Initial schema | before the migrations (no `CREATE TABLE` in `migration/`, except the recreation of 2 tables in 3.8.0) | A_ASSET, A_ASSET_ACCT, A_ASSET_ADDITION, A_ASSET_CHANGE, A_ASSET_DELIVERY, A_ASSET_GROUP, A_ASSET_GROUP_ACCT, A_DEPRECIATION | `db/database/Create/Adempiere.sql` |
| Integration of the module | 3.4.0 → 3.5.1 | A_ASSET_DISPOSED, A_ASSET_SPLIT, the 5 A_ASSET_INFO_*, A_DEPRECIATION_CONVENTION, A_DEPRECIATION_EXP, A_DEPRECIATION_METHOD, A_DEPRECIATION_WORKFILE | `migration/340s-351a/postgresql/186_fixedAssetsIntegration.sql` |
| Stabilisation | 3.7.0 → 3.8.0 | A_ASSET_CLASS, A_ASSET_PRODUCT, A_ASSET_TYPE (new); A_ASSET_ACCT and A_ASSET_GROUP_ACCT (dropped and recreated) | `migration/370lts-380lts/postgresql/979_FA_Stabilization.sql` |
 
The 8 tables of the initial schema are exactly the 8 tables of `Adempiere.sql`, and the 3 tables created in 3.8.0 are exactly the 3 tables missing from the DDLUtils XML (section 2).
 
#### Table by table
 
`ALTER` counts the migration scripts (Oracle versions excluded) that contain an `ALTER TABLE` on the table, including the creating script when columns are added just after the `CREATE TABLE`. The last script is the last one in alphabetical order of path; since migration folders are named after the version, it is also the most recent version.
 
| Table | Initial definition | Created by migration | `ALTER` scripts | Last `ALTER` script |
|---|---|---|---:|---|
| A_ASSET | `Adempiere.sql` | — | 11 | 3.9.1, `04320_2191_CreateNewForeignKeys.xml` |
| A_ASSET_ACCT | `Adempiere.sql` | recreated in 3.8.0, `979_FA_Stabilization.sql` | 9 | 3.8.0, `ForeignKeys380.sql` |
| A_ASSET_ADDITION | `Adempiere.sql` | — | 8 | 3.8.0, `ForeignKeys380.sql` |
| A_ASSET_CHANGE | `Adempiere.sql` | — | 7 | 3.8.0, `ForeignKeys380.sql` |
| A_ASSET_CLASS | — | 3.8.0, `979_FA_Stabilization.sql` | 1 | 3.8.0, `979_FA_Stabilization.sql` |
| A_ASSET_DELIVERY | `Adempiere.sql` | — | 3 | 3.9.4, `09890_4035_Add_Foreign_Keys_3_9_4.xml` |
| A_ASSET_DISPOSED | — | 3.5.1, `186_fixedAssetsIntegration.sql` | 6 | 3.8.0, `ForeignKeys380.sql` |
| A_ASSET_GROUP | `Adempiere.sql` | — | 3 | 3.8.0, `ForeignKeys380.sql` |
| A_ASSET_GROUP_ACCT | `Adempiere.sql` | recreated in 3.8.0, `979_FA_Stabilization.sql` | 9 | 3.8.0, `ForeignKeys380.sql` |
| A_ASSET_INFO_FIN | — | 3.5.1, `186_fixedAssetsIntegration.sql` | 3 | 3.8.0, `ForeignKeys380.sql` |
| A_ASSET_INFO_INS | — | 3.5.1, `186_fixedAssetsIntegration.sql` | 1 | 3.5.1, `186_fixedAssetsIntegration.sql` |
| A_ASSET_INFO_LIC | — | 3.5.1, `186_fixedAssetsIntegration.sql` | 3 | 3.8.0, `ForeignKeys380.sql` |
| A_ASSET_INFO_OTH | — | 3.5.1, `186_fixedAssetsIntegration.sql` | 1 | 3.5.1, `186_fixedAssetsIntegration.sql` |
| A_ASSET_INFO_TAX | — | 3.5.1, `186_fixedAssetsIntegration.sql` | 1 | 3.5.1, `186_fixedAssetsIntegration.sql` |
| A_ASSET_PRODUCT | — | 3.8.0, `979_FA_Stabilization.sql` | 2 | 3.8.0, `ForeignKeys380.sql` |
| A_ASSET_SPLIT | — | 3.5.1, `186_fixedAssetsIntegration.sql` | 6 | 3.9.4, `09800_Rename_Fixed_Asset_Packages.xml` |
| A_ASSET_TYPE | — | 3.8.0, `979_FA_Stabilization.sql` | 1 | 3.8.0, `979_FA_Stabilization.sql` |
| A_DEPRECIATION | `Adempiere.sql` | — | 1 | 3.5.1, `186_fixedAssetsIntegration.sql` |
| A_DEPRECIATION_CONVENTION | — | 3.5.1, `186_fixedAssetsIntegration.sql` | 2 | 3.6.0, `673_BF2948897.sql` |
| A_DEPRECIATION_EXP | — | 3.5.1, `186_fixedAssetsIntegration.sql` | 3 | 3.8.0, `ForeignKeys380.sql` |
| A_DEPRECIATION_METHOD | — | 3.5.1, `186_fixedAssetsIntegration.sql` | 1 | 3.5.1, `186_fixedAssetsIntegration.sql` |
| A_DEPRECIATION_WORKFILE | — | 3.5.1, `186_fixedAssetsIntegration.sql` | 3 | 3.8.0, `ForeignKeys380.sql` |
 
Full paths of the scripts: `migration/340s-351a/postgresql/` (3.5.1), `migration/354a-360lts/postgresql/` (3.6.0), `migration/370lts-380lts/postgresql/` and `…/postgresql/PostMigration/` (3.8.0), `migration/390lts-391lts/` (3.9.1), `migration/393lts-394lts/` (3.9.4). All these scripts are older than the dump and already applied in it (section 4).
 
Most foreign keys were declared late: the last change of 11 tables is `ForeignKeys380.sql` (3.8.0), and 2 tables received foreign keys in 3.9.x (`04320_2191_CreateNewForeignKeys.xml`, `09890_4035_Add_Foreign_Keys_3_9_4.xml`). This matters for the foreign key analysis (step 1.4).
 
**Limits of this search.** We only find the scripts that contain `CREATE TABLE` or `ALTER TABLE` as text. An XML migration can add or change a column through the Application Dictionary without this text (section 4), so the number of modifications may be underestimated. This does not affect the physical schema we extract, since the dump already includes every migration up to release 3.9.4 and no later one changes our tables.

### 7. Discrepancy between migration scripts

Migration 979 declares **8** virtual columns on our tables, not 6. The two extra ones are `Processed` in `A_ASSET_INFO_FIN` (`AD_Column_ID` 59319) and in `A_ASSET_INFO_LIC` (59320), with `ColumnSQL = 'N'`, a constant. The next migration, `980_armen_fix_dictionary.sql` (lines 62 and 70), sets their `ColumnSQL` back to NULL, and an `ALTER TABLE … ADD COLUMN Processed CHAR(1) DEFAULT 'N'` (lines 66 and 74) makes them physical. The dump agrees with 980: both columns exist in the database.

So reading a single migration file is not enough to know the state of a column, because a later script can undo it. This is one more reason to extract the PS from the restored database rather than from the migration scripts. It is also an observation for the quality assessment (step 4): the dictionary went through an inconsistent state between two consecutive migrations.

### 8. Pitfalls met while restoring the dump

- `unzip -p Adempiere_pg.jar` without an entry name also writes `META-INF/MANIFEST.MF` in front of the dump, and the restore fails on its first statement (`syntax error at or near "Manifest"`). Always use `unzip -p Adempiere_pg.jar Adempiere_pg.dmp`.
- The dump grants rights to a role `adempiere`, which must be created before the restore.
- The dump is plain SQL: restore it with `psql -f`, not `pg_restore`.

### Summary
 
- The 22 tables are described in five places of the repository, which are **not in sync**.
- We extract the physical schema from the **PostgreSQL seed dump** (`data/seed/Adempiere_pg.jar`). It is the only schema source that contains all 22 tables, its 704 physical columns match the code, and no migration after the dump changes our tables.
- The 6 columns of the Java interfaces that are not in the dump are **virtual columns** (computed by SQL, not stored): they are left out of the physical and logical schemas.
- The 22 tables arrived in **three waves**: 8 come from the initial schema, 11 were created in version 3.5.1 (integration of the fixed assets module) and 3 in version 3.8.0 (stabilisation of the module). Most foreign keys were only declared in 3.8.0 and later.

## Physical schema (PS)

The commands behind every figure of this section are listed in [`REPRODUCE.md`](../../REPRODUCE.md#13-physical-schema-extraction), section 1.3.

### Extraction method

The seed dump is restored in PostgreSQL 15 ([`tools/physical_schema/restore_dump.sh`](../../tools/physical_schema/restore_dump.sh)), and [`tools/physical_schema/extract_ps.py`](../../tools/physical_schema/extract_ps.py) reads the catalogue of the restored database (`information_schema.columns`, `pg_constraint`, `pg_index`, `pg_get_constraintdef`). The text of the dump is never parsed: its `COPY` blocks contain DDL strings (for example in `AD_Column` and in the migration tables) that a regex would take for real definitions. All names are written in upper case, as in the rest of the repository.

The script checks its own output and stops if a check fails:

- every table of [`studied-tables.txt`](../../database-scope/studied-tables.txt) exists;
- for each table, the physical columns are exactly the `COLUMNNAME_*` constants of `I_<Table>.java` minus the virtual columns of the table (`AD_Column.ColumnSQL` not NULL, read from the database, see [above](#5-columns-of-the-java-interfaces-that-are-not-in-the-database)): 710 − 6 = 704;
- the counts below (22 tables, 704 columns, 22 PK, 96 FK of which 36 internal, 57 `CHECK`, 1 unique index);
- the generated DDL contains no PostgreSQL syntax and loads without error in an empty database.

We also compared the 96 FK names with the `-- Name: …; Type: FK CONSTRAINT` headers of the dump, by text: the two lists are identical.

### Description

| Element | Count |
|---|---|
| Tables | 22 (out of 1,177 in the schema `adempiere`) |
| Columns | 704, from 14 (`A_DEPRECIATION_METHOD`) to 79 (`A_ASSET_CHANGE`) per table; 325 `NOT NULL`, 379 nullable; 205 with a `DEFAULT` |
| Primary keys | 22, all on a single column, 21 of them on `<TABLE>_ID` (exception: `A_ASSET_INFO_OTH`, below) |
| Secondary identifiers | No `UNIQUE` constraint. 1 unique index: `A_ASSET_VALUE` on `A_ASSET (AD_CLIENT_ID, VALUE)` |
| Other indexes | None besides the 22 PK indexes and the unique index |
| `CHECK` constraints | 57, all of the form `col IN ('Y','N')` |
| Foreign keys | 96, all on one column, all to the primary key of their target, all `DEFERRABLE INITIALLY DEFERRED` |
| — internal (target in the subset) | 36, to 10 of the 22 tables (14 of them to `A_ASSET`), including 1 self-reference: `A_ASSET.A_PARENT_ASSET_ID → A_ASSET` |
| — external | 60, to 32 tables outside the subset (most referenced: `C_BPARTNER` 6, `C_ELEMENTVALUE` 4) |
| `ON DELETE CASCADE` | 3: `A_ASSET_ACCT → A_ASSET`, `A_ASSET_GROUP_ACCT → A_ASSET_GROUP`, `A_ASSET_DELIVERY → M_INOUTLINE`. All others are `NO ACTION` |

**Types.** Only five PostgreSQL types are used:

| Type | Columns | Use |
|---|---|---|
| `numeric(10,0)` | 300 | identifiers (`*_ID`, 174 columns) and integer values (years, months, units…) |
| `character varying(n)` | 160 | text, from `varchar(2)` (list codes) to `varchar(2000)` (`HELP`); `UUID` is `varchar(36)` |
| `character(n)` | 85 | 82 `char(1)` flags (`Y`/`N`, 57 of them with a `CHECK`), 3 `char(2)` |
| `numeric` (no precision) | 81 | amounts, quantities, percentages |
| `timestamp without time zone` | 78 | dates, including `CREATED` and `UPDATED` |

There is no boolean, date or integer type: booleans are `char(1)` with `Y`/`N`, dates are timestamps, and integers are `numeric(10,0)`, as in the rest of ADempiere, which also supports Oracle.

**Naming conventions.**

- Every table name starts with `A_` (the entity type of the fixed-assets module). The primary key is `<TABLE>_ID`, except for `A_ASSET_INFO_OTH`.
- 8 technical columns appear in all 22 tables: `AD_CLIENT_ID`, `AD_ORG_ID`, `ISACTIVE`, `CREATED`, `CREATEDBY`, `UPDATED`, `UPDATEDBY`, `UUID`.
- Every FK column ends with `_ID`. For 78 of the 96 FK, the column has the name of the target primary key. The 18 others (13 distinct column names) use a role name: `A_PARENT_ASSET_ID` (in `A_ASSET` and `A_ASSET_CHANGE`) and `A_ASSET_TRADE_ID` (to `A_ASSET`), `LEASE_BPARTNER_ID` and `C_BPARTNERSR_ID` (to `C_BPARTNER`), `USER1_ID` to `USER4_ID` (to `C_ELEMENTVALUE`), `AD_ORGTRX_ID` (to `AD_ORG`), and `A_DEPRECIATION_F_ID`, `A_DEPRECIATION_METHOD_F_ID`, `A_DEPRECIATION_CONV_ID`, `A_DEPRECIATION_CONV_F_ID` in `A_ASSET_ACCT` and `A_ASSET_GROUP_ACCT` (to `A_DEPRECIATION`, `A_DEPRECIATION_METHOD` and `A_DEPRECIATION_CONVENTION`). These are the cases a name-based heuristic (H1, step 1.4) has to handle.
- FK constraints are named `<TARGET>_<TABLE>` without underscores, truncated to 30 characters (the old Oracle limit), with a digit to tell apart the names that become equal (`ADEPRECIATIONTABLEHEADER_AASS2`, `…_AASS3`). PK constraints are named `<table>_pkey`, except `A_ASSET_PRODUCT_KEY`. `CHECK` constraints have the default PostgreSQL name `<table>_<column>_check`, up to 48 characters.

**Pointers for the FK inference (step 1.4).** These are observations, not results of step 1.4:

- 56 `*_ID` columns that are not a primary key have no declared FK, among them `AD_CLIENT_ID` and `AD_ORG_ID` in every table, and `A_ASSET_ID` in `A_ASSET_INFO_INS`, `A_ASSET_INFO_OTH` and `A_ASSET_INFO_TAX`. These three tables have no FK at all, whereas `A_ASSET_INFO_FIN` and `A_ASSET_INFO_LIC` have one to `A_ASSET`.
- The 32 accounting columns `*_ACCT` (in `A_ASSET_ACCT`, `A_ASSET_GROUP_ACCT`, `A_ASSET_CHANGE` and `A_DEPRECIATION_EXP`) have no declared FK, and no FK of the subset targets `C_VALIDCOMBINATION`.

### Anomaly: the primary key of `A_ASSET_INFO_OTH` is `AD_CLIENT_ID`

The primary key of `A_ASSET_INFO_OTH` is `a_asset_info_oth_pkey PRIMARY KEY (ad_client_id)` in the dump, although the table has a column `A_ASSET_INFO_OTH_ID NOT NULL`. As a consequence, the database accepts **at most one row per client** in this table. The table is empty in the seed.

The cause is in migration `migration/340s-351a/postgresql/186_fixedAssetsIntegration.sql` (2008), which created the table. ADempiere creates a table from the dictionary column by column: the first `CREATE TABLE` only holds the first column and its key (line 17548), and the other columns are added by `ALTER TABLE … ADD COLUMN`:

```sql
CREATE TABLE A_Asset_Info_Oth (AD_Client_ID NUMERIC(10) NOT NULL, CONSTRAINT A_Asset_Info_Oth_Key PRIMARY KEY (AD_Client_ID))
```

In the dictionary of the dump, no column of `A_Asset_Info_Oth` has `IsKey = 'Y'`, including `A_Asset_Info_Oth_ID` (`AD_Column_ID` 55930), so nothing told the generator which column was the key. `db/ddlutils/model/A_ASSET_INFO_OTH.xml` has the same error (`AD_CLIENT_ID primaryKey="true"`). In the dump, the constraint has another name (`a_asset_info_oth_pkey`), so it was recreated or renamed after migration 186, but it is still on `AD_CLIENT_ID`.

This matters for three later steps: H1 assumes that the primary key is `<TABLE>_ID` (step 1.4); the logical schema keeps `AD_CLIENT_ID` as the identifier, because the database enforces it (step 1.5); and it is an error of the schema to report in step 4. The script reports it on each run (`note:` line) instead of failing.

### DDL for DB-Main

The five `ps_dbmain*.sql` files are generated by a single function from the extracted rows, so they cannot drift apart. Rules:

- Upper-case names, no schema prefix, tables sorted by name, columns in their physical order.
- The column name `TEXT` (in `A_ASSET_INFO_INS`, `A_ASSET_INFO_LIC`, `A_ASSET_INFO_OTH`, `A_DEPRECIATION` and `A_DEPRECIATION_METHOD`) needs two versions. The SQL parser of DB-Main reads `TEXT` as a type name and loses the rest of the table, so `ps_dbmain_import.sql` writes it between double quotes, `"TEXT"`. SQLInspect has the opposite problem: with `"TEXT"`, it loses this column and every column after it (asset run with `--schema`: 675 columns instead of 704, test of 17.12.2026). The other four files, and SQLInspect (step 2.1), therefore keep `TEXT` unquoted. The list of quoted names is `DBMAIN_RESERVED` in `extract_ps.py`; `check_ddl.py` accepts both forms.
- Types translated to standard SQL: `numeric(p,0)` → `NUMERIC(p)`, `numeric` → `NUMERIC`, `character varying(n)` → `VARCHAR(n)`, `character(n)` → `CHAR(n)`, `timestamp without time zone` → `TIMESTAMP`. Any other type stops the script.
- `NOT NULL`, the primary key and the `CHECK` constraints are written inside the `CREATE TABLE`. The `CHECK` constraints are rewritten from `col = ANY (ARRAY['Y'::bpchar, 'N'::bpchar])` to `COL IN ('Y','N')`; `--checks drop` leaves them out if DB-Main cannot read them.
- The unique index `A_ASSET_VALUE` is written as `CONSTRAINT A_ASSET_VALUE UNIQUE (AD_CLIENT_ID, VALUE)`, so that DB-Main shows it as a secondary identifier. In PostgreSQL, a `UNIQUE` constraint and a unique index enforce the same rule; the difference is only that the dump declares an index, which `primary_keys.csv` keeps (`kind = UNIQUE INDEX`).
- The FK are added at the end with `ALTER TABLE … ADD CONSTRAINT … FOREIGN KEY`, so that the order of the tables does not matter.
- Left out of the DDL, but kept in the CSV files: the `DEFAULT` values (PostgreSQL casts such as `NULL::numeric`, and `now()`), `DEFERRABLE INITIALLY DEFERRED` and `ON DELETE CASCADE`.

**External FK.** `ps_dbmain.sql` keeps the 36 internal FK, so the DB-Main schema only shows the 22 tables. The 60 external FK stay in `foreign_keys.csv` (`internal = false`). `ps_dbmain_with_stubs.sql` gives the other view: the 96 FK, and 32 stub tables that only hold the primary key of each external target, to show the dependencies of the module on the rest of ADempiere (steps 2 and 3). Step 1.4 evaluates the FK inference on both scopes: all 96 FK, and the 36 internal ones (decided on 02.12.2026, see [`ROADMAP_FK.md`](../foreign-key-inference/ROADMAP_FK.md)).

**Test of the import.** `ps_dbmain_test_a_asset.sql` holds `A_ASSET` alone: its 70 columns use the 5 types, it has 5 `CHECK`, the columns `VALUE`, `NAME` and `HELP` (possible reserved words), the unique index and the self-reference. Expected in DB-Main: (1) the import works without error; (2) 70 columns with the right types and nullability; (3) primary identifier `A_ASSET_ID`; (4) secondary identifier `(AD_CLIENT_ID, VALUE)`; (5) the self-referencing FK; (6) what DB-Main does with the `CHECK` constraints, and with constraint names longer than 30 characters (the longest `CHECK` name has 48).
First result (02.12.2026, DB-Main 11.0.2, in a Windows 11 ARM virtual machine with UTM): the import of `ps_dbmain_test_a_asset.sql` runs, and `A_ASSET` has its 70 columns, the right nullability and its primary identifier. Two problems remain: `TIMESTAMP` columns are shown as `num (6)`, and with `ps_dbmain.sql`, 5 tables are incomplete (`A_DEPRECIATION`, `A_DEPRECIATION_METHOD`, `A_ASSET_INFO_INS`, `A_ASSET_INFO_LIC`, `A_ASSET_INFO_OTH`), so 9 of the 36 FK are not linked. `check_ddl.py` confirms that the DDL contains all 22 PK and all columns: the cause is in the import into DB-Main. Cause found by testing the import of one of these tables: the 5 tables are exactly the ones with a column named `TEXT`, which DB-Main reads as a type name, so it loses the rest of the table (its columns, its primary key, and the FK towards it). With the name between double quotes, or with another name, the table is complete. Since then, `ps_dbmain_import.sql` writes `"TEXT"` and is the file to import into DB-Main (see the rules above).

### Decisions

| Decision | Choice | Reason |
|---|---|---|
| Output directory | `01-schema-reconstruction/physical-schema/` | Existing directory of the PS, next to section 1.2 |
| Access to PostgreSQL from Python | `psql --csv` through `subprocess` | Standard library only, like the other scripts; no port to expose |
| Container | `ps-check`, the same as `REPRODUCE.md` 1.2 (e); `PS_CONTAINER` read by both scripts | One database for both sections, created by `restore_dump.sh` in both |
| PostgreSQL image | `postgres:15@sha256:91b9edc40277…` (15.20), pinned by digest | `postgres:15` is a moving tag; same major version as the dump (`pg_dump` 15.1) |
| Failed run | Nothing is written | The CSV and DDL files are written only after every check passed, so they always come from the same run |
| `indexes.csv` | With the 22 PK indexes | Complete view of the indexes; `is_primary` tells them apart |
| `CHECK` in the DDL | Rewritten as `IN ('Y','N')` | Standard SQL; `--checks drop` if the DB-Main test fails on them |
| External FK | Internal FK in `ps_dbmain.sql`, all FK with stubs in `ps_dbmain_with_stubs.sql` | Both views from the same function |
| CSV layout | One row per column of a key, index or FK, with a `position` column | Same layout in every file; multi-column keys keep their order |

How the import was checked ?
first by hand in DB-Main, the 22 tables are present and the 5 tables that were incomplete before now have their column `TEXT`, end with `UUID` and have their primary identifier. Then by counting the objects in the saved project (`Adempiere.lun`, a text file where each object starts with a marker line): 22 tables (`*4`), 704 columns (`*7`), 59 groups (`*10`: 22 primary keys, 1 secondary identifier, 36 FK) and 57 `CHECK` (`*25`), as in `ps_dbmain_import.sql`.