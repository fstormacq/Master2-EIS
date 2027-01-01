# Reproducing the analysis

This file lists, in order, **every command used to produce the results** in this repository. Running them from a fresh clone must give the same outputs.

Each step's README gives the details (options, known issues, how to read the results). This file is the single entry point.

## Rules for adding a command

When you produce or regenerate a result, add an entry to the matching section **in the same commit** as the result:

- **Command:** run from the repository root. Prefer a script in `tools/` over a long inline command.
- **Output:** the files written by the command.
- **Tool version:** if a third-party tool is involved.
- **Both files:** add the command here and, as an executed block, to [`REPRODUCE.qmd`](REPRODUCE.qmd) (see the [README](README.md#reproducing-with-quarto)).
- **Notes:** anything needed to interpret or reproduce it (manual step, nondeterminism, known limitation).

A result without an entry here is not considered reproducible. Manual steps (DB-Main, diagrams) are also listed, with the input and how the output was checked. Every use of an LLM is documented in [`AI_USAGE.md`](AI_USAGE.md) (model, date, prompt, how the output was checked).

## 0. Setup

Requirements: Git, Docker ([Docker Desktop](https://www.docker.com/products/docker-desktop/) on macOS/Windows, Docker Engine on Linux), [uv](https://docs.astral.sh/uv/) for the Python scripts, [cloc](https://github.com/AlDanial/cloc) for step 1.1.

```bash
git clone --recurse-submodules --shallow-submodules https://github.com/fstormacq/Master2-EIS.git
cd Master2-EIS

# Check the analysed ADempiere version
git submodule status
# expected: 4ae098fd18065f1a658ff56de3b90e63aabfecb2 target

# Create the Python environment (optional: uv run does it automatically)
uv sync

# Build the SQLInspect image and check it works (first run: a few minutes)
./tools/sqlinspect/sqlinspect.sh -help
```

| Tool | Version | How it is pinned |
|---|---|---|
| ADempiere (analysed system) | `develop` @ `4ae098f` | Git submodule `target/` |
| SQLInspect | `0.4.2.v20241021-1301` | `docker/sqlinspect/Dockerfile` (SHA-256 checked) |
| Java (for SQLInspect) | Temurin 21 JRE | Docker base image `eclipse-temurin:21-jre` |
| Python (for `tools/**/*.py`) | ≥ 3.9, standard library only, except `matplotlib` for step 2.4 (installed by `uv`) | `pyproject.toml` / `uv.lock`, run with `uv run` |
| cloc (step 1.1) | 2.12 | Not pinned. Distribution packages are often older (Ubuntu: 2.06), and other versions give slightly different counts: install 2.12 from the [release page](https://github.com/AlDanial/cloc/releases/tag/v2.12) if needed (a single Perl script, for example in `~/.local/bin`) |
| PostgreSQL (steps 1.2 and 1.3) | 15 (same major version as the dump, `pg_dump` 15.1) | Docker image `postgres:15@sha256:91b9edc40277…` (PostgreSQL 15.20), pinned by digest in `tools/physical_schema/restore_dump.sh` |
| Pandoc and LuaLaTeX (report) | Pandoc 3.14, TeX Live 2026 | Docker image `pandoc/latex:3.14-ubuntu@sha256:c5c67780fcdd…`, pinned by digest in `tools/report/build_report.sh` |

## 1. Schema reconstruction

### 1.1 Application overview

Details and interpretation: [`01-schema-reconstruction/application-overview/README.md`](01-schema-reconstruction/application-overview/README.md).

| Result | Command | Output | Notes |
|---|---|---|---|
| Size of the whole ADempiere code | `cloc target/ --exclude-dir=.git --quiet --csv --out=01-schema-reconstruction/application-overview/cloc_total.csv` | `application-overview/cloc_total.csv` | cloc 2.12. About 25 s. The header line holds the run time (`T=…`), which changes on every run |
| Size of the asset module | `cloc target/org.adempiere.asset/ --quiet --csv --out=01-schema-reconstruction/application-overview/cloc_asset.csv` | `application-overview/cloc_asset.csv` | cloc 2.12 |
| Java lines of code per top-level folder | Loop below | `application-overview/structure_folder.txt` | cloc 2.12 |
| Java files that mention one of the 22 tables | Commands below | `application-overview/asset_related_files.txt` (138 files) | Whole-word match, with optional `I_` / `X_` prefix. `LC_ALL=C` makes the sort order identical on every machine |

```bash
# Java lines of code per top-level folder
for d in target/*/; do
  n=$(cloc "$d" --quiet --include-lang=Java --csv 2>/dev/null | awk -F, '$2=="Java"{print $5}')
  printf "%-45s %s\n" "$d" "${n:-0}"
done | LC_ALL=C sort -k2 -rn > 01-schema-reconstruction/application-overview/structure_folder.txt

# Java files that mention one of the 22 studied tables
tables=$(grep -oE '^A_[A-Z_]+' database-scope/studied-tables.txt | LC_ALL=C sort -u)
pattern=$(echo "$tables" | sed -E 's/.*/(^|[^A-Za-z0-9_])(I_|X_)?&([^A-Za-z0-9_]|$)/' | paste -sd'|' -)
grep -rliE "$pattern" target --include='*.java' | LC_ALL=C sort \
  > 01-schema-reconstruction/application-overview/asset_related_files.txt
```

The `grep` commands that support the *Application dictionary* section (`I_A_Asset`, `X_A_Asset`, `MAsset`) are read-only checks, listed in the README of the folder.

### 1.2 Source of the physical schema

Details and interpretation: [`01-schema-reconstruction/physical-schema/README.md`](01-schema-reconstruction/physical-schema/README.md).

Checks (a) to (e) are read-only and produce no file in the repository: they support the choice of the PostgreSQL seed dump as the source of the physical schema, and show that no migration has to be applied on top of it. Step (f) writes the three CSV files of section 1.2. Expected results are given after each block. Run them from the repository root, in order.

| Check | Expected result | Notes |
|---|---|---|
| (a) The seed jar did not change since release 3.9.4 | Same blob `c55e6e08…` at tag `3.9.4` and at `HEAD`, a different one in November 2022 | Needs some Git history (the submodule is cloned shallow) |
| (b) Migrations added after the dump | 18 XML files in `migration/394lts-3.9.4.001/`, plus `build.gradle` and `build.properties` | The 2 build files do not touch the schema |
| (c) None of the migrations applied after the dump references one of the 22 tables | Highest `SeqNo` of the dump = 9900, the same 18 files as in (b), `0` for each file | XML parsing, by table name, `AD_Table_ID` and `AD_Column_ID` |
| (d) Virtual columns in the migration scripts | 8 in `979_FA_Stabilization.sql`, 2 of them set back to physical by `980_armen_fix_dictionary.sql` | |
| (e) Same check in the restored database | 22 tables, exactly 6 virtual columns, 0 extra column | PostgreSQL 15 in Docker (pinned image). Restore takes about 30 s |
| (f) Inventory of the sources and origin of each table | `table_sources.csv`, `column_counts.csv` and `table_origin.csv` in `01-schema-reconstruction/physical-schema/`, 22 tables each | `grep`, `find` and `awk` on `target/` and on the dump of (a). About 15 s |

#### (a) and (b): date of the dump and later migrations

The submodule is cloned with `--shallow-submodules`, so it contains a single commit: `git log -- <file>` then attributes every file to that commit and cannot date anything. The first command fetches the history since October 2022 (enough to cover the dump) without changing the checked-out commit. `git log` is still unreliable at the edges of a shallow history, so we compare the *content* of the jar (its blob hash) between revisions instead, and list later migrations with `git diff` between two trees, which needs no history.

```bash
git -C target fetch --shallow-since=2022-10-01

# (a) Blob hash of the jar: identical at tag 3.9.4 (2023-01-24) and at HEAD, different before
for rev in ff9e4ef1 3.9.4 HEAD; do
  echo "$rev $(git -C target rev-parse "$rev:data/seed/Adempiere_pg.jar") $(git -C target log -1 --format=%ad --date=short "$rev")"
done

# Content of the jar and header of the dump (pg_dump 15.1, plain SQL, schema adempiere)
unzip -l target/data/seed/Adempiere_pg.jar
mkdir -p workspace/ps && unzip -p target/data/seed/Adempiere_pg.jar Adempiere_pg.dmp > workspace/ps/dump.sql
head -6 workspace/ps/dump.sql

# (b) Migration files added (A) or modified (M) between the dump and the analysed commit
git -C target diff --name-status 3.9.4 HEAD -- migration/
```

Always give the entry name `Adempiere_pg.dmp` to `unzip -p`. Without it, `META-INF/MANIFEST.MF` is written in front of the dump and the restore fails on its first statement (`syntax error at or near "Manifest"`).

#### (c): do the post-dump migrations touch our tables?

**Which migrations.** The dump records the migrations already applied in the table `adempiere.ad_migration`. Its highest `SeqNo` is 9900 (*Synchronize DB version and date version on seed with code*). The script scans every `migration/**/*.xml` (978 files, of which 6 `build.xml` files have no `<Migration>`) and keeps those whose `<Migration SeqNo="…">` is higher than 9900. It then checks that this selection is exactly the content of `394lts-3.9.4.001/`. The scope is therefore deduced from the dump, and confirms the Git result of step (b) by another way.

**How a migration can touch a table without naming it.** An XML migration of type `AD` changes the application dictionary record by record:

- a new column is an `AD_Column` record that only contains the numeric ID of its table (`<Data Column="AD_Table_ID">53137</Data>`);
- an update of an existing column (`<PO Table="AD_Column" Action="U" Record_ID="56816">`) only contains the ID of the column, neither the name nor the ID of its table.

We therefore search by name, by `AD_Table_ID` **and** by `AD_Column_ID`. A plain `grep` on the IDs gives false positives: for example, `539` (the ID of `A_Asset`) matches the milliseconds of timestamps in `09970_Add_Import_Requisition.xml`:

```bash
grep -nw 539 target/migration/394lts-3.9.4.001/09970_Add_Import_Requisition.xml | head -2
# <Data AD_Column_ID="12960" Column="Created">2021-10-29 09:27:25.539</Data>  -> false positive
```

The script [`tools/physical_schema/scan_migrations.py`](tools/physical_schema/scan_migrations.py) parses each selected file as XML and reports four kinds of matches:

1. the value of an `AD_Table_ID` field that is one of our tables, with the `Table` of the record that contains it (so that a reference from `AD_Tab`, `AD_Process` or `AD_Ref_Table` can be told apart from a new column);
2. a record of `AD_Table` itself whose `Record_ID` is one of our tables;
3. the name of one of our tables as a whole word, in any text or attribute (SQL steps included);
4. a record of `AD_Column` whose `Record_ID` is a column of one of our tables.

The IDs come from the `COPY` blocks of `adempiere.ad_table`, `adempiere.ad_column` and `adempiere.ad_migration` in the dump (data rows only, never the DDL). Rule 4 only knows the columns that exist in the dump: a column created by a migration and updated later in it is not mapped, but its creation is already found by rule 1. The script needs `workspace/ps/dump.sql` from step (a) and takes about 2 s. Script AI-generated (see [`AI_USAGE.md`](AI_USAGE.md#12-source-of-the-physical-schema)), then corrected after a review by the group.

```bash
# Main check. Expected:
#   22 AD_Table_ID and 710 AD_Column_ID found (710 = number of COLUMNNAME_* constants, see (e))
#   Highest SeqNo in adempiere.ad_migration: 9900 (Synchronize DB version and date version on seed with code)
#   18 files with a Migration SeqNo > 9900; same set as 394lts-3.9.4.001/ (18 files): yes
#   0 for each of the 18 files, then "0 of 18 files reference the tables", exit code 0
uv run tools/physical_schema/scan_migrations.py

# Positive controls: the same search on tables that the migrations do modify.
# By ID (rules 1 and 4). Expected: 1 file, 09930_4179_AddingBusinessPartnerLocationRequisitionLine.xml,
# with 2 matches: the new column 100917 (AD_Table_ID=703 in PO AD_Column 100917)
# and the update of the existing column 56816 (M_RequisitionLine.C_BPartner_ID, Action=U)
uv run tools/physical_schema/scan_migrations.py --names M_REQUISITIONLINE
# By name (rule 3). Expected: 2 files, 09990_Fix_Lenght_for_Employee_Validation_Code.xml
# and 10000_4086_Add_Garden_World_Test_Data.xml
uv run tools/physical_schema/scan_migrations.py --names HR_EMPLOYEE
```

The number at the start of each line is the number of *distinct* matches, listed after the file name. In `09930_4179`, the same file also updates the length of the new column 100917 (`FieldLength` 22 → 10). This update is not counted: column 100917 does not exist in the dump (see the limit of rule 4 above).
Exit codes: `0` if no file references the tables, `1` otherwise (expected for the positive controls), `2` if the result cannot be trusted (dump missing, table not found in it, XML file that cannot be parsed). Options: `--tables`, `--dump`, `--migrations` (root directory, searched recursively) and `--expected-dir` change the inputs (`--help` for the defaults).

#### (d): virtual columns in the migration scripts

A virtual column is an `AD_Column` record with a non-NULL `ColumnSQL`: the application computes it at query time, and it does not exist in the database. The 6 columns of the `I_*.java` interfaces that are missing from the dump are defined in migration 979. This migration also declares `Processed` virtual in `A_Asset_Info_Fin` (`AD_Column_ID` 59319) and `A_Asset_Info_Lic` (59320), and migration 980 turns them back into physical columns:

The `INSERT INTO AD_Column` statements are positional: `ColumnSQL` only appears in the column list, and its value in `VALUES (...)`. In migration 979, the 8 statements that set `ColumnSQL` all share the same column list, which starts with `AD_Client_ID, AD_Column_ID, AD_Element_ID, AD_Org_ID, AD_Reference_ID, AD_Table_ID, ColumnName, ColumnSQL`. The first command keeps those whose `ColumnSQL` value starts with a quote (that is, is not `NULL`) and prints `AD_Column_ID`, `AD_Table_ID` and `ColumnName`.

```bash
M=target/migration/370lts-380lts/postgresql

# Expected: 8 rows. AD_Table_ID 53116 = A_Depreciation_Workfile (4), 53137 = A_Asset_Addition (2),
# 53132 = A_Asset_Info_Fin and 53134 = A_Asset_Info_Lic (Processed)
grep -oE "^INSERT INTO AD_Column \(AD_Client_ID,AD_Column_ID,AD_Element_ID,AD_Org_ID,AD_Reference_ID,AD_Table_ID,ColumnName,ColumnSQL,.* VALUES \(0,[0-9]+,[0-9]+,0,[0-9]+,[0-9]+,'[A-Za-z_]+','" \
  $M/979_FA_Stabilization.sql | grep -oE "VALUES .*"

# No UPDATE of migration 979 sets a non-NULL ColumnSQL (expected: 0)
grep -c "UPDATE AD_Column SET.*ColumnSQL='" $M/979_FA_Stabilization.sql

# Migration 980 sets ColumnSQL back to NULL for the two Processed columns (expected: lines 62 and 70)
grep -nE 'AD_Column_ID=(59319|59320)$' $M/980_armen_fix_dictionary.sql
```

#### (e): same check in the restored database

The dump grants rights to a role `adempiere`, which must exist before the restore. The restore uses `psql -f` (the dump is plain SQL, not a `pg_restore` archive), with `ON_ERROR_STOP` so that it stops at the first SQL error. The image is the one pinned in section 1.3 (`postgres:15` is a moving tag). The server is ready only after the line `PostgreSQL init process complete`: before it, `pg_isready` already answers for the temporary server that the image starts to run its init scripts.

Section 1.3 automates these steps in `tools/physical_schema/restore_dump.sh`; running it instead gives the same container.

```bash
docker rm -f ps-check 2>/dev/null || true   # start from a fresh container
docker run -d --name ps-check -e POSTGRES_PASSWORD=check -e POSTGRES_DB=adempiere \
  -v "$PWD/workspace/ps/dump.sql:/dump.sql:ro" postgres:15@sha256:91b9edc40277faf94bc1e3d7ae621b185fa70f3099b94309c4731a8296114870
until docker logs ps-check 2>&1 | grep 'PostgreSQL init process complete' >/dev/null &&
      docker exec ps-check pg_isready -U postgres -d adempiere -q; do sleep 1; done
docker exec ps-check psql -U postgres -d adempiere -q -c 'CREATE ROLE adempiere'
docker exec ps-check psql -U postgres -d adempiere -q -v ON_ERROR_STOP=1 -f /dump.sql > workspace/ps/restore.log 2>&1
grep -c ERROR workspace/ps/restore.log   # expected: 0
```

Then query the catalogue. `TABLES` holds the 22 table names, comma-separated. The function `psql_ps` runs `psql` in the container and passes `TABLES` as the psql variable `:'tables'`. A function is used rather than a variable such as `PSQL="docker exec …"`, because zsh (the default shell on macOS) does not split `$PSQL` into words and fails with `file name too long`. The commands work the same in bash and zsh.

```bash
TABLES=$(grep -oE '^A_[A-Z_]+' database-scope/studied-tables.txt | paste -sd, -)
psql_ps() { docker exec -i ps-check psql -U postgres -d adempiere -At -F, -v tables="$TABLES" "$@"; }

# Number of tables found in the database (expected: 22)
psql_ps <<'EOF'
SELECT count(*) FROM information_schema.tables
WHERE table_schema = 'adempiere' AND upper(table_name) = ANY (string_to_array(:'tables', ','));
EOF

# Virtual columns of the 22 tables, and whether they physically exist
# (expected: 6 rows, the 6 columns of section (d) without Processed, all with physical = 0)
psql_ps <<'EOF'
SELECT t.tablename, c.columnname,
       (SELECT count(*) FROM information_schema.columns ic
        WHERE ic.table_schema = 'adempiere' AND ic.table_name = lower(t.tablename)
          AND ic.column_name = lower(c.columnname)) AS physical
FROM adempiere.ad_column c JOIN adempiere.ad_table t USING (ad_table_id)
WHERE upper(t.tablename) = ANY (string_to_array(:'tables', ',')) AND c.columnsql IS NOT NULL
ORDER BY 1, 2;
EOF
```

Finally, compare the `COLUMNNAME_*` constants of the 22 interfaces with the columns of the database. The interface files use mixed case (`I_A_Asset_Info_Fin.java`), hence the case-insensitive `grep -ix` to find them. `LC_ALL=C` is required for `sort` and `comm` to use the same order.

```bash
export LC_ALL=C
D=target/base/src/org/adempiere/core/domains/models
for t in $(echo "$TABLES" | tr , ' '); do
  f=$(ls $D | grep -ix "I_$t.java")
  grep -oE 'COLUMNNAME_[A-Za-z0-9_]+ *= *"[^"]+"' "$D/$f" | sed -E 's/.*"(.*)"/\1/' | awk -v t=$t '{print t"\t"tolower($0)}'
done | sort -u > workspace/ps/java_cols.tsv
psql_ps -F$'\t' <<'EOF' | sort -u > workspace/ps/db_cols.tsv
SELECT upper(table_name), column_name FROM information_schema.columns
WHERE table_schema = 'adempiere' AND upper(table_name) = ANY (string_to_array(:'tables', ','));
EOF
wc -l workspace/ps/java_cols.tsv workspace/ps/db_cols.tsv     # expected: 710 and 704
comm -23 workspace/ps/java_cols.tsv workspace/ps/db_cols.tsv  # in Java, not in the DB: the 6 virtual columns
comm -13 workspace/ps/java_cols.tsv workspace/ps/db_cols.tsv  # in the DB, not in Java: expected empty

docker rm -f ps-check   # when done (section 1.3 restores it again with tools/physical_schema/restore_dump.sh)
```

#### (f): inventory of the sources and origin of each table

These commands write the three CSV files of section 1.2. They need `workspace/ps/dump.sql` from step (a), but not the database. Rules:

- **`table_sources.csv`**: a table is in a source if the source has its file (DDLUtils, Java interface), a `name="<TABLE>"` (`adempiere-model.xml`) or a `CREATE TABLE` on it (`Adempiere.sql`, dump). `migration_files` counts the files of `migration/`, Oracle versions included, that name the table as a whole word, in any case.
- **`column_counts.csv`**: `COLUMNNAME_*` constants of the Java interface, `<column>` elements of the DDLUtils file, and lines of the `CREATE TABLE` in the dump without the constraints. `awk` compares the whole line `CREATE TABLE adempiere.<table> (`, so it does not take the DDL strings of the `COPY` blocks for definitions; the total, 704, is the one of the restored database (e).
- **`table_origin.csv`**: files with a `CREATE TABLE` or an `ALTER TABLE` on the table, `/oracle/` folders excluded, in alphabetical order of path. `not found` = no `CREATE TABLE` in the migrations, so the table comes from the initial schema. The table name can be followed by `[[:space:]]`, not only by a space: some scripts have Windows line endings, and a name at the end of a line is then followed by `\r`, which `$` does not match.

```bash
export LC_ALL=C
DUMP=workspace/ps/dump.sql
OUT=01-schema-reconstruction/physical-schema
grep -oE '^A_[A-Z_]+' database-scope/studied-tables.txt | sort -u > workspace/ps/tables.txt

# table_sources.csv: in which source each table is defined
{
  echo "table,ddlutils_xml,adempiere_model_xml,adempiere_sql,seed_dump,java_interface,migration_files"
  while read t; do
    x=$([ -f "target/db/ddlutils/model/$t.xml" ] && echo yes || echo no)
    m=$(grep -qiE "name=\"$t\"" target/db/ddlutils/adempiere-model.xml && echo yes || echo no)
    s=$(grep -qiE "CREATE TABLE +\"?$t\"? *\(" target/db/database/Create/Adempiere.sql && echo yes || echo no)
    d=$(grep -qiE "CREATE TABLE +([a-z_]+\.)?\"?$t\"? *\(" "$DUMP" && echo yes || echo no)
    j=$([ -n "$(find target/base -iname "I_$t.java")" ] && echo yes || echo no)
    g=$(grep -rliw "$t" target/migration | wc -l | tr -d ' ')
    echo "$t,$x,$m,$s,$d,$j,$g"
  done < workspace/ps/tables.txt
} > "$OUT/table_sources.csv"

# column_counts.csv: number of columns in the Java interface, the DDLUtils file and the dump
{
  echo "table,java_columns,xml_columns,dump_columns"
  while read t; do
    jf=$(find target/base -iname "I_$t.java" | head -1)
    if [ -n "$jf" ]; then j=$(grep -c "String COLUMNNAME_" "$jf"); else j=NA; fi
    xf="target/db/ddlutils/model/$t.xml"
    if [ -f "$xf" ]; then x=$(grep -c "<column " "$xf"); else x=NA; fi
    lt=$(echo "$t" | tr 'A-Z' 'a-z')
    d=$(awk -v t="$lt" '$0 == "CREATE TABLE adempiere." t " (" {f=1; next} f && /^\);/ {f=0} f' "$DUMP" | grep -vcE "^\s*(CONSTRAINT|$)")
    echo "$t,$j,$x,$d"
  done < workspace/ps/tables.txt
} > "$OUT/column_counts.csv"

# table_origin.csv: migration script that creates each table, and the ALTER TABLE scripts (Oracle excluded)
{
  echo "table,created_in,alter_files,first_alter,last_alter"
  while read t; do
    c=$(grep -rliE "CREATE TABLE +\"?$t\"?([[:space:](]|$)" target/migration | grep -v "/oracle/" | sort | head -1)
    a=$(grep -rliE "ALTER TABLE +\"?$t\"?([[:space:]]|$)" target/migration | grep -v "/oracle/" | sort)
    n=$(printf "%s" "$a" | grep -c .)
    f=$(printf "%s\n" "$a" | head -1)
    l=$(printf "%s\n" "$a" | tail -1)
    echo "$t,${c:-not found},$n,${f:-},${l:-}"
  done < workspace/ps/tables.txt
} | sed 's|target/migration/||g' > "$OUT/table_origin.csv"

wc -l "$OUT"/table_sources.csv "$OUT"/column_counts.csv "$OUT"/table_origin.csv   # expected: 23 each
# Number of "yes" per source (expected: ddlutils_xml 19, adempiere_model_xml 19, adempiere_sql 8, seed_dump 22, java_interface 22)
for c in 2 3 4 5 6; do head -1 "$OUT/table_sources.csv" | cut -d, -f$c | tr '\n' ' '; cut -d, -f$c "$OUT/table_sources.csv" | grep -c yes; done
# Total columns in Java and in the dump (expected: 710 704, as in (e))
awk -F, 'NR>1 {j+=$2; d+=$4} END {print j, d}' "$OUT/column_counts.csv"
# Where the tables are created (expected: 11 186_fixedAssetsIntegration.sql, 5 979_FA_Stabilization.sql, 6 not found)
cut -d, -f2 "$OUT/table_origin.csv" | tail -n +2 | sed 's|.*/||' | sort | uniq -c
# Determinism: the files are identical to the committed ones (expected: empty)
git status --short "$OUT"/table_sources.csv "$OUT"/column_counts.csv "$OUT"/table_origin.csv
```

### 1.3 Physical schema extraction

Details and interpretation: [`01-schema-reconstruction/physical-schema/README.md`](01-schema-reconstruction/physical-schema/README.md#physical-schema-ps), section *Physical schema (PS)*.

| Result | Command | Output | Notes |
|---|---|---|---|
| Restored seed dump | `tools/physical_schema/restore_dump.sh` | `workspace/ps/dump.sql`, `workspace/ps/restore.log` (ignored by Git), container `ps-check` | PostgreSQL 15.20 in Docker, image pinned by digest. About 30 s the first time (01.12.2026, Linux); a second run does nothing if the restore is complete. Container name: `PS_CONTAINER`, read by both scripts (default `ps-check`). |
| PS of the 22 tables (CSV) and DDL for DB-Main | `uv run tools/physical_schema/extract_ps.py` | `01-schema-reconstruction/physical-schema/{columns,primary_keys,foreign_keys,indexes,check_constraints}.csv` and `ps_dbmain*.sql` | Reads the catalogue of `ps-check` (or `$PS_CONTAINER`), about 2 s. Deterministic: a second run gives identical files. Writes nothing if a check fails. Script AI-generated (see [`AI_USAGE.md`](AI_USAGE.md#13-physical-schema-extraction)). |

```bash
tools/physical_schema/restore_dump.sh
# Expected, last lines:
#   [restore_dump] tables in schema adempiere: 1177 (expected: 1177)
#   [restore_dump] done
#   (and an "image: postgres:15@sha256:91b9edc4…" line: the image is pinned by digest)
# A container ps-check created from another image (for example by hand with the
# moving tag postgres:15), or without the completion marker, is removed and restored again.

uv run tools/physical_schema/extract_ps.py
# Expected output:
#                 tables: 22  (expected 22)
#                columns: 704  (expected 704)
#           primary keys: 22  (expected 22)
#     unique constraints: 0  (expected 0)
#         unique indexes: 1  (expected 1)
#           foreign keys: 96  (expected 96)
#  internal foreign keys: 36  (expected 36)
#      check constraints: 57  (expected 57)
#    external FK targets: 32 tables
# note: primary key of A_ASSET_INFO_OTH is (AD_CLIENT_ID), not A_ASSET_INFO_OTH_ID
# Java check: 710 COLUMNNAME_* constants - 6 virtual columns = 704 columns in the database: ok
# 01-schema-reconstruction/physical-schema/ps_dbmain.sql: 22 CREATE TABLE, 36 FOREIGN KEY, 57 CHECK
# 01-schema-reconstruction/physical-schema/ps_dbmain_nofk.sql: 22 CREATE TABLE, 0 FOREIGN KEY, 57 CHECK
# 01-schema-reconstruction/physical-schema/ps_dbmain_with_stubs.sql: 54 CREATE TABLE, 96 FOREIGN KEY, 57 CHECK
# 01-schema-reconstruction/physical-schema/ps_dbmain_test_a_asset.sql: 1 CREATE TABLE, 1 FOREIGN KEY, 5 CHECK
# 01-schema-reconstruction/physical-schema/ps_dbmain_import.sql: 22 CREATE TABLE, 36 FOREIGN KEY, 57 CHECK
# DDL check: the 5 files load in an empty database: ok
# written: 5 CSV and 5 DDL files in 01-schema-reconstruction/physical-schema
# Exit code 0. Exit code 2 and an "ERROR:" line if a check fails; the files are then left unchanged.

# Determinism: a second run must not change any file
uv run tools/physical_schema/extract_ps.py > /dev/null && git status --short 01-schema-reconstruction/physical-schema/
# expected: empty

# Only FK lines differ between the DDL with and without FK
# (expected: the title line, the "-- Foreign keys" header and the 36 ALTER TABLE lines)
diff 01-schema-reconstruction/physical-schema/ps_dbmain.sql 01-schema-reconstruction/physical-schema/ps_dbmain_nofk.sql | grep -c '^<'
# expected: 40 (1 title + 3 header lines + 36 FK)
```

Line counts of the CSV files (header included): `columns.csv` 705, `primary_keys.csv` 25 (22 PK on one column + 1 unique index on two columns), `foreign_keys.csv` 97 (96 FK on one column), `indexes.csv` 25 (23 indexes: 22 PK indexes + 1 unique index on two columns), `check_constraints.csv` 58.

`extract_ps.py` checks itself and stops with exit code 2 if: a table of `database-scope/studied-tables.txt` is missing; the columns of a table differ from the `COLUMNNAME_*` constants of its `I_*.java` minus its virtual columns; a count differs from the values above (`--no-expected` to run on another version, bonus A); a type, `CHECK` form or index is not supported by the DDL generator; PostgreSQL syntax (`::`, `ANY (`, `adempiere.`) is left in a DDL file; a DDL file does not load in an empty database (created and dropped as `ps_ddl_check` on the same server, `--no-ddl-check` to skip). Other options: `--checks drop` (no `CHECK` in the DDL), `--psql "<command>"` (another PostgreSQL server, for example `--psql "psql -h localhost -U postgres -d adempiere"`), `--out`, `--tables`, `--models` (`--help` for the defaults).

**Manual step: import in DB-Main.** *File → Extract → SQL* on `ps_dbmain_test_a_asset.sql` first, then on `ps_dbmain_import.sql` (`ps_dbmain.sql` with `"TEXT"` between double quotes; without them, DB-Main loses 5 tables). Done by the group with DB-Main 11.0.2: `ps_dbmain_import.sql` gives 22 complete tables and 36 linked FK (17.12.2026, see the [README](01-schema-reconstruction/physical-schema/README.md#ddl-for-db-main)). *Still to be filled in: what DB-Main did with the `CHECK` constraints.*

Command to check the import of .lun
```bash
F=01-schema-reconstruction/physical-schema/Adempiere.lun
for k in 4 7 10 25; do printf "*%s : " $k; tr -d '\r' < $F | grep -c "^\*$k$"; done
```

### 1.4 Foreign key inference

| Result | Command | Output | Notes |
|---|---|---|---|
| Candidate FKs of every heuristic, precision and recall, candidate implicit FKs | `uv run tools/fk_inference/fk_infer.py` | `01-schema-reconstruction/foreign-key-inference/{candidates_*,details_*,evaluation,implicit_candidates}.csv` (12 files) | Reads the CSVs of step 1.3 and the restored database (container `ps-check`, see 1.3). Deterministic: the CSVs are identical at every run. |
| Verdicts on the implicit FKs and their justification | Manual (step F) | `foreign-key-inference/implicit_verdicts.csv`, `foreign-key-inference/implicit_fks_justification.md` | Input: `implicit_candidates.csv`, plus 5 FKs found by hand. Decided by hand, group by group (see [`AI_USAGE.md`](AI_USAGE.md#14-foreign-key-inference)). Checked with the commands of `implicit_fks_justification.md`, which give the expected result of each check. |
| Confirmed implicit FKs | Command below | `foreign-key-inference/implicit_fks.csv` | The confirmed lines of `implicit_verdicts.csv`. Expected: 109 lines (header + 108 FKs). |

```bash
uv run tools/fk_inference/fk_infer.py
# Expected, last line: written: 12 files in 01-schema-reconstruction/foreign-key-inference
# Exit code 0. Exit code 2 and an "ERROR:" line if a check fails (counts of step 1.3,
# expected values of ROADMAP_FK.md, manual check of H1); the files are then left unchanged.

# Determinism: a second run must not change any file
uv run tools/fk_inference/fk_infer.py > /dev/null && git status --short 01-schema-reconstruction/foreign-key-inference/
# expected: empty

# Confirmed implicit FKs, from the manual verdicts
cd 01-schema-reconstruction/foreign-key-inference
awk -F, 'NR==1 || $7=="confirmed" {print $1","$2","$3","$4","$5}' implicit_verdicts.csv > implicit_fks.csv
wc -l implicit_fks.csv   # expected: 109
cd -

docker rm -f ps-check   # when every step that needs the database is done (1.3 and 1.4)
```

### 1.5 Logical schema

```bash
bash tools/logical_schema/make_ls_ddl.sh
# expected: 22 tables, 36 declared FK, 4 implicit FK (internal), 104 implicit FK (external), 40 FK in the LS
```

**Manual step.** `ls_dbmain_import.sql` is imported into DB-Main, see [`logical-schema/README.md`](01-schema-reconstruction/logical-schema/README.md#import-into-db-main).

### 1.6 Conceptual schema

**Manual step.** The 40 FK are transformed in DB-Main, see [`conceptual-schema/README.md`](01-schema-reconstruction/conceptual-schema/README.md#building-the-cs-in-db-main). The saved project is then checked:

```bash
CS=01-schema-reconstruction/conceptual-schema/Adempiere.lun
tr -d '\r' < $CS | grep -acx '\*5'   # relationship types, expected: 40
# Cardinalities of the 80 roles, expected: 19 0-1, 40 0-N, 21 1-1
tr -d '\r' < $CS | awk '$0=="*8"{getline; getline; getline; getline min; getline max; print min "-" max}' | sort | uniq -c
```

## 2. Database access analysis

### 2.1 SQLInspect

| Result | Command | Output | Notes |
|---|---|---|---|
| JDBC accesses of the asset module | `./tools/sqlinspect/run_sqlinspect_asset.sh` | `02-access-analysis/sqlinspect-results/raw/asset/adempiere-asset-*` | MySQL dialect (PostgreSQL unsupported). 8 hotspots, 8 queries, all `{{na}}`. About 3 s. |
| JDBC accesses of the core module `base/` | `./tools/sqlinspect/run_sqlinspect_base.sh` | `02-access-analysis/sqlinspect-results/raw/base/adempiere-base-*` | Same options. 620 hotspots, 633 queries, 598 `{{na}}`. About 40 s and 1 GB of memory. |
| Per-run query CSV and comparison table | `uv run tools/sqlinspect/sqlinspect_summary.py` | `02-access-analysis/sqlinspect-results/filtered/<run>-queries.csv`, `filtered/summary.md` | Reads every run in `raw/`. Run after the two commands above. Script AI-generated (see [`AI_USAGE.md`](AI_USAGE.md)), outputs checked against `raw/`. |

For all SQLInspect runs: entry order varies between runs, content does not, with one exception seen on 17.12.2026: for a query that can be reached by several callers, the `<Call>` shown in `*-queries.xml` can change (`ColumnEncryption` in `base-schema`). The CSVs of `filtered/` are sorted by file and line, so only their `id` column (SQLInspect's own numbering of the queries) changes; `summary.md` changes only in its *Run time* row. `*-SQLInspect.stats` holds timings and changes every run. The `*.log` files are ignored by Git. What each output file contains is explained in [`SQLINSPECT_OUTPUTS.md`](02-access-analysis/sqlinspect-results/SQLINSPECT_OUTPUTS.md).

Underlying SQLInspect command (inside the container, working directory = repository root), with `<run>` = `asset` (`-projectdir target/org.adempiere.asset`) or `base` (`-projectdir target/base`):

```bash
sqlinspect -projectname adempiere-<run> \
  -projectdir <projectdir> \
  -hotspotfinder JDBCHotspotFinder \
  -dialect MySQL \
  -outdir 02-access-analysis/sqlinspect-results/raw/<run>
```

#### Re-run with the physical schema (`-schema`)

| Result | Command | Output | Notes |
|---|---|---|---|
| Check of the DDL given to SQLInspect | `uv run tools/physical_schema/check_ddl.py` | None (terminal only) | Compares `ps_dbmain.sql` (or the file given as argument) with `columns.csv` and `primary_keys.csv`. Expected: `22 studied tables checked, 0 with errors`, exit code 0. Run it before the two commands below. |
| Asset module with the schema | `./tools/sqlinspect/run_sqlinspect_asset.sh --schema` | `02-access-analysis/sqlinspect-results/raw/asset-schema/adempiere-asset-*` | Same options as the run without schema, plus `-schema 01-schema-reconstruction/physical-schema/ps_dbmain.sql`. About 3 s. |
| Core module with the schema | `./tools/sqlinspect/run_sqlinspect_base.sh --schema` | `02-access-analysis/sqlinspect-results/raw/base-schema/adempiere-base-*` | Same. About 50 s and 1 GB of memory. |

Expected results (checks below, from the repository root):

```bash
R=02-access-analysis/sqlinspect-results/raw
for s in asset base; do
  grep -c '<Table '  $R/$s-schema/adempiere-$s-schema.xml          # 22: the schema was read
  grep -c '<Column ' $R/$s-schema/adempiere-$s-schema.xml          # 704
  diff $R/$s/adempiere-$s-Model.stats $R/$s-schema/adempiere-$s-Model.stats   # no output: same hotspots and queries
  f=$R/$s-schema/adempiere-$s-taa.xml
  grep -c 'Path="01-schema' $f                                      # 22: the CREATE TABLE of the schema file
  grep -c 'Path="/repo/target' $f                                   # asset: 0, base: 35 (the resolved queries)
  grep -c '<Table ' $f                                              # asset: 22, base: 22 (only the CREATE TABLE; no query of the code is mapped to a studied table)
done
```

With `-schema`, `*-taa.xml` also lists the `CREATE TABLE` statements of the schema file; only entries whose path starts with `/repo/target/` come from the code. The `*.log` files contain thousands of `WARN` (imports not resolved, as without schema) and some `MethodSlicer` `ERROR` (Java statements the tool does not support); none is about the schema. The number of these `ERROR` lines can change between runs (53 and 60 for `base`) without changing the results.

### 2.2 Accesses not detected by SQLInspect

| Step | Command | Output | Notes |
|---|---|---|---|
| Candidate accesses | `uv run tools/access_detection/find_accesses.py` | `02-access-analysis/other-accesses/candidates.csv` and a summary on stdout | Python standard library only (`python3 tools/access_detection/find_accesses.py` also works). Scans every Java file of `target/` (tests and generated `I_*`/`X_*` excluded). The file is overwritten on every run: manual corrections go to `accesses_other.csv`, never to `candidates.csv`. |
| Reviewed inventory | see *From candidates to `accesses_other.csv`* below | `02-access-analysis/other-accesses/accesses_other.csv` | 134 accesses: 152 candidates minus 13 constructors, the 2 rows of one split query merged (08.12.2026), minus 5 rows of commented-out code, plus 1 access added by hand (30.12.2026). |

**Expected summary** (run of 08.12.2026, Linux): 22 studied tables, 3460 Java files scanned, 17 ORM classes mapped, **152 candidates**.

| By mechanism | | By operation | |
|---|---|---|---|
| `PO` | 100 | `SAVE` | 66 |
| `QUERY_API` | 29 | `SELECT` | 62 |
| `SQL` | 20 | (unknown) | 13 |
| `JDBC_HELPER` | 3 | `UPDATE` | 8 |
| | | `DELETE` | 3 |

By module: `org.adempiere.asset` 143, `serverApps` 5, `base` 4. Tables never found (5/22): the five `A_ASSET_INFO_*` tables.

A SQL query split over several lines (`"SELECT …"` then `+ "FROM A_… "`) is handled by the script: when the line naming the table has no operation, it looks at most 5 lines above, within the same statement (it stops at a line ending with `;`, `{` or `}`). Those rows carry the note `operation found on a previous line` (4 rows).

#### From candidates to `accesses_other.csv`

The 13 rows with an unknown operation are all `PO` rows with the note `other constructor` (for example `new MAssetAddition(matchInvoice)`). Such a constructor fills an object in memory and sends no query: the access is the `save` that writes the object. Rule: **a constructor is not an access; the access is the `save` that follows it or that it contains.** Each of the 13 was checked by hand in `target/` before being removed:

| Constructor (file:line) | Where the object is saved | `save` already in the CSV |
|---|---|---|
| `MAsset.java:665` | `assetacct.saveEx()`, `MAsset.java:667` | yes |
| `MAsset.java:670` | `assetwk.saveEx()`, `MAsset.java:676` | yes |
| `MAssetAddition.java:141` | `assetAddition.saveEx()`, `:154` | yes |
| `MAssetAddition.java:166` | `assetAddition.saveEx()`, `:175` | yes |
| `MAssetAddition.java:188` | `assetAddition.saveEx()`, `:209` | yes |
| `MAssetAddition.java:226` | `asset.saveEx()`, `:227` | yes |
| `MAssetAddition.java:237` | `asset.saveEx()`, `:238` | yes |
| `MAssetAddition.java:769` | `assetwk.saveEx()`, `:793` | yes |
| `FixedAsset.java:223` | `asset.saveEx(…)`, `:224` | yes |
| `AssetDelivery.java:155` | `assetDelivery.saveEx()`, `:160` | yes |
| `MAssetAddition.java:244` | no `save` below: `createAsset()` returns the asset, and its caller `createAsset(project, product)` saves it, `MAssetAddition.java:201` | yes |
| `MAssetDisposed.java:54` | no `save` below: the private constructor `MAssetDisposed(MInvoiceLine)` calls `saveEx()` itself, `MAssetDisposed.java:71` | yes |
| `AssetServlet.java:346` | no `save` below: the constructor `MAssetDelivery(asset, request, userId)` calls `saveEx()` itself, `MAssetDelivery.java:95` | yes |

The last three show that an ORM access is not always next to the creation of the object: it can be in the caller or hidden in the constructor.

Commands (from the repository root):

```bash
uv run tools/access_detection/find_accesses.py
cp 02-access-analysis/other-accesses/candidates.csv 02-access-analysis/other-accesses/accesses_other.csv
cd 02-access-analysis/other-accesses

# The 3 saves that are not right below their constructor are in the CSV (expected: 3 rows, PO,SAVE)
grep -E 'MAssetAddition.java,201,|MAssetDisposed.java,71,|MAssetDelivery.java,95,' accesses_other.csv | cut -d, -f1-5

# Remove the 13 constructors (expected count: 13)
grep -c ',script,other constructor' accesses_other.csv
grep -v ',script,other constructor' accesses_other.csv > tmp.csv && mv tmp.csv accesses_other.csv

# Checks
wc -l accesses_other.csv   # expected: 140 (139 accesses + header)
python3 -c "import csv; r=list(csv.DictReader(open('accesses_other.csv'))); print([x['line'] for x in r if not x['operation'] or not x['tables']])"   # expected: []
```

The CSV is written by Python's `csv` module, with Windows line endings (`\r\n`): a `grep` pattern ending with `$` does not match (the `\r` comes before the end of line), hence the pattern without `$`.

#### Precision sample

```bash
cd 02-access-analysis/other-accesses
tail -n +2 accesses_other.csv | shuf -n 20 --random-source=<(yes) > sample.csv
```

Fixed random source: the same 20 rows on every run (with GNU `shuf`). Review and result (20/20 correct): [`sample_review.md`](02-access-analysis/other-accesses/sample_review.md).

#### Merge of a split query

The sample above was drawn from the 139-row file; this last step comes after it, so that the same 20 rows still come out (neither merged row is in the sample). `MIssueProject.java:132-133` is one query (`SELECT * FROM A_Asset a WHERE EXISTS (SELECT * FROM A_Asset_Group ag …)`) split over two lines, each naming a studied table: the script wrote two rows. They were merged **by hand** in `accesses_other.csv`, with a text editor:

1. in the row `base/src/org/compiere/model/MIssueProject.java,132,…`, set `tables` to `A_ASSET;A_ASSET_GROUP` and `note` to `same query as line 133, merged by hand`;
2. delete the row `base/src/org/compiere/model/MIssueProject.java,133,…`.

```bash
wc -l accesses_other.csv   # expected: 139 (138 accesses + header)
```

For the full re-run, the same edit as a command (it gives a file identical to the one edited by hand):

```bash
sed -i -E '/^base\/src\/org\/compiere\/model\/MIssueProject\.java,133,/d; s#^(base/src/org/compiere/model/MIssueProject\.java,132,SQL,SELECT,)A_ASSET,(.*,script,)\r$#\1A_ASSET;A_ASSET_GROUP,\2"same query as line 133, merged by hand"\r#' accesses_other.csv
```

It is the only such case: no other pair of `SQL` / `JDBC_HELPER` rows of the same file is less than 6 lines apart.

#### Correction after step 3

The scenarios of step 3 revealed two errors in the inventory (30.12.2026): a missing access, `MProduct.java:515`, and a row of commented-out code, `MInOut.java:2111`. A check of all the rows gave four more rows of commented-out code. Since then, `find_accesses.py` marks these 5 rows with the note `in a block comment`. It still writes them, so that the sample above is drawn from the same 139 rows; they are removed here. Explanation: [`other-accesses/README.md`](02-access-analysis/other-accesses/README.md#correction-after-step-3-30122026).

```bash
# Remove the 5 rows of commented-out code (expected count: 5)
grep -c 'in a block comment' accesses_other.csv
grep -v 'in a block comment' accesses_other.csv > tmp.csv && mv tmp.csv accesses_other.csv

# Add the access missed by the script, before the other row of MProduct.java
sed -i '/MProduct\.java,720,/i base/src/org/compiere/model/MProduct.java,515,PO,SELECT,A_ASSET_GROUP,"PO assetGroup = MTable.get(getCtx(), ""A_Asset_Group"").getPO(pc.getA_Asset_Group_ID(), get_TrxName());",manual,missed by the script and found in step 3 (S01)\r' accesses_other.csv

wc -l accesses_other.csv   # expected: 135 (134 accesses + header)
```

### 2.3 Structured access inventory

The inventory is made of two files with the same columns (`file,line,mechanism,operation,tables,snippet,detected_by,note`), one per source, as the statement asks: [`accesses_other.csv`](02-access-analysis/other-accesses/accesses_other.csv) (step 2.2) and `accesses_sqlinspect.csv`, which adds `in_scope` and `sql`.

| Step | Command | Output | Notes |
|---|---|---|---|
| SQLInspect inventory | `uv run tools/sqlinspect/make_inventory.py` | `02-access-analysis/sqlinspect-results/accesses_sqlinspect.csv` | Reads `filtered/asset-schema-queries.csv` and `filtered/base-schema-queries.csv` (step 2.1). Keeps **all** the queries, with `in_scope = yes` when the query names a studied table. Python standard library only. |

Expected result: **641** queries (8 + 633); operation empty for 606 (`{{na}}`), `SELECT` 27, `UPDATE` 8; `in_scope = yes` for **0** of them.

```bash
python3 -c "
import csv; from collections import Counter
r=list(csv.DictReader(open('02-access-analysis/sqlinspect-results/accesses_sqlinspect.csv')))
print(len(r), Counter(x['operation'] for x in r), Counter(x['in_scope'] for x in r))"
```

### 2.4 Statistics

| Step | Command | Output | Notes |
|---|---|---|---|
| Statistics and figures | `uv run tools/statistics/access_stats.py` | `02-access-analysis/statistics/figures/*.png` (4 figures, 200 dpi), `tables/complexity.csv`, `tables/summary.csv`, `stats.md` | Reads `accesses_other.csv` (2.2), `accesses_sqlinspect.csv` (2.3) and `database-scope/studied-tables.txt`, never writes them. Needs `matplotlib` (in `pyproject.toml`). Deterministic. Counting rules and comments on the figures: [`02-access-analysis/statistics/README.md`](02-access-analysis/statistics/README.md). |

The script first checks its inputs: 134 accesses, 641 SQLInspect rows, 22 tables, and no table outside the 22. If a check fails, it stops (exit code 1) with a message that names the file and the count it found. Expected output, one line:

```
134 accesses, 641 SQLInspect hotspots, 22 tables: 4 figures, 2 tables and stats.md written to 02-access-analysis/statistics/
```

Expected results (figure titles and `stats.md`):

- **F1:** 64% of the accesses go through the ORM (`PO` 86, `QUERY_API` 27, `SQL` 18, `JDBC_HELPER` 3). Largest cell: `PO` × `SAVE` = 64.
- **F2:** 135 table uses (one access, `MIssueProject.java:132`, spans 2 tables). `A_ASSET` gets 32 (24%). The 5 `A_ASSET_INFO_*` tables get 0.
- **F3:** 35 files. The top 5 hold 61 accesses (46%). By module: `org.adempiere.asset` 127, `serverApps` 4, `base` 3.
- **F4:** 641 hotspots, 35 resolved, 0 on the 22 tables (`in_scope` and the regex check agree), against 134 in our inventory.
- **T1:** 45 accesses with SQL text: 0 joins, 2 with a subquery, 5 with an aggregate, 0 with `GROUP BY`, 39 concatenated or dynamic.

```bash
wc -l 02-access-analysis/statistics/tables/*.csv   # expected: 46 complexity.csv (45 + header), 116 summary.csv
```

### 2.5 Used logical subschema

| Step | Command | Output | Notes |
|----|---------|-------------|---------------------------------|
| Columns used by the code | `uv run tools/column_usage/column_usage.py` | `02-access-analysis/logical-subschema/`: `column_usages.csv`, `used_columns.csv`, `used_tables.csv` | Reads `target/`, the CSV files of 1.3 and `accesses_other.csv` (2.2). Standard library only, about 10 s. Deterministic. Rule, results and limits: [`02-access-analysis/logical-subschema/README.md`](02-access-analysis/logical-subschema/README.md). |
| Figures | `uv run tools/column_usage/usage_figures.py` | `02-access-analysis/logical-subschema/figures/*.png` (3 figures, 200 dpi) | Reads the three CSV files above. Needs `matplotlib`; the style comes from `tools/statistics/access_stats.py`. Deterministic. |

The script first checks that `columns.csv` has 22 tables and 704 columns. If not, it stops (exit code 1).

```bash
uv run tools/column_usage/column_usage.py
# expected: 1798 uses found, 17 / 22 tables and 455 / 704 columns (64.6 %) in the LSS
# used 292, key 53, technical 110, copied 60, ambiguous 0, unused 189
wc -l 02-access-analysis/logical-subschema/{column_usages,used_columns,used_tables}.csv   # expected: 1799 column_usages.csv, 705 used_columns.csv, 23 used_tables.csv
```

```bash
uv run tools/column_usage/usage_figures.py   # expected: written: 3 figures in 02-access-analysis/logical-subschema/figures
ls 02-access-analysis/logical-subschema/figures/   # expected: the 3 PNG files
```

Expected figure titles:

- **`subschema_per_table`:** 65% of the columns are in the used subschema.
- **`most_used_columns`:** A_CREATEASSET is the most used column (37 uses).
- **`columns_per_kind`:** the SQL text alone reveals 13% of the used columns (36 of 285).

SQL of the LSS, without the unused tables and columns:

```bash
uv run tools/logical_schema/make_lss_ddl.py
# expected: 17 tables, 455 columns, 35 FK (34 declared, 1 implicit)
```

**Manual step.** `02-access-analysis/logical-subschema/lss_dbmain_import.sql` is imported into DB-Main to draw the diagram (not done yet).

## 3. What-if analysis

### 3.1 Impact of a change

The script of 2.5, with a table or a column, prints the code impacted by a change. It writes no file.

```bash
uv run tools/column_usage/column_usage.py A_ASSET.A_ASSET_GROUP_ID
# expected: 23 uses in 8 files, 32 accesses to A_ASSET in 16 files, 2 generated classes, 3 SQL views
```

The scenarios have *no command yet*.

## 4. Quality assessment

*No command yet.*

## Bonus A. Version evolution

*No command yet.* Results produced on another ADempiere version must state the commit used (see the main [README](README.md#analysed-version)).

## Report

| Step | Command | Output | Notes |
|----|---------|-------------|---------------------------------|
| Figure 1 | `uv run tools/report/simplified_cs.py` | `report/figures/simplified_cs.png` | Reads the CSV files of 1.3 and 1.4. Stops if the lines drawn are not the 40 relationship types of these files. Needs `matplotlib`. |
| PDF of the report | `./tools/report/build_report.sh` | `report/report.pdf` | Reads `report/report.md`, the figures of `report/figures/` and those of 2.4 and 2.5. Runs Pandoc and LuaLaTeX in Docker, image pinned by digest. The PDF contains no date, so two runs give the same file. |

```bash
uv run tools/report/simplified_cs.py   # expected: 22 entity types, 40 relationship types: report/figures/simplified_cs.png
./tools/report/build_report.sh         # expected: written: report/report.pdf
```

## Full re-run

Commands to regenerate every result, in order, from the repository root. Keep this list in sync with the sections above. The same steps, executed with their output, are in [`REPRODUCE.qmd`](REPRODUCE.qmd) (see the [README](README.md#reproducing-with-quarto)). It takes a few minutes, most of it for `cloc` and SQLInspect on `base/`. Manual steps (DB-Main import, review of the precision sample) are not repeated.

```bash
# 0. Setup
git submodule status                      # expected: 4ae098f… target
uv sync
./tools/sqlinspect/sqlinspect.sh -help    # builds the SQLInspect image

# 1.1 Application overview
cloc target/ --exclude-dir=.git --quiet --csv --out=01-schema-reconstruction/application-overview/cloc_total.csv
cloc target/org.adempiere.asset/ --quiet --csv --out=01-schema-reconstruction/application-overview/cloc_asset.csv
for d in target/*/; do
  n=$(cloc "$d" --quiet --include-lang=Java --csv 2>/dev/null | awk -F, '$2=="Java"{print $5}')
  printf "%-45s %s\n" "$d" "${n:-0}"
done | LC_ALL=C sort -k2 -rn > 01-schema-reconstruction/application-overview/structure_folder.txt
tables=$(grep -oE '^A_[A-Z_]+' database-scope/studied-tables.txt | LC_ALL=C sort -u)
pattern=$(echo "$tables" | sed -E 's/.*/(^|[^A-Za-z0-9_])(I_|X_)?&([^A-Za-z0-9_]|$)/' | paste -sd'|' -)
grep -rliE "$pattern" target --include='*.java' | LC_ALL=C sort \
  > 01-schema-reconstruction/application-overview/asset_related_files.txt

# 1.2 Source of the physical schema: read-only checks (a) to (e), then the CSV files (f). Expected results in section 1.2.
#     (a) to (e) need the network (git fetch) and Docker, and write only to workspace/ (ignored by Git).
git -C target fetch --shallow-since=2022-10-01

# (a) Blob hash of the jar: identical at tag 3.9.4 (2023-01-24) and at HEAD, different before
for rev in ff9e4ef1 3.9.4 HEAD; do
  echo "$rev $(git -C target rev-parse "$rev:data/seed/Adempiere_pg.jar") $(git -C target log -1 --format=%ad --date=short "$rev")"
done

# Content of the jar and header of the dump (pg_dump 15.1, plain SQL, schema adempiere)
unzip -l target/data/seed/Adempiere_pg.jar
mkdir -p workspace/ps && unzip -p target/data/seed/Adempiere_pg.jar Adempiere_pg.dmp > workspace/ps/dump.sql
head -6 workspace/ps/dump.sql

# (b) Migration files added (A) or modified (M) between the dump and the analysed commit
git -C target diff --name-status 3.9.4 HEAD -- migration/

grep -nw 539 target/migration/394lts-3.9.4.001/09970_Add_Import_Requisition.xml | head -2
# <Data AD_Column_ID="12960" Column="Created">2021-10-29 09:27:25.539</Data>  -> false positive

# Main check. Expected:
#   22 AD_Table_ID and 710 AD_Column_ID found (710 = number of COLUMNNAME_* constants, see (e))
#   Highest SeqNo in adempiere.ad_migration: 9900 (Synchronize DB version and date version on seed with code)
#   18 files with a Migration SeqNo > 9900; same set as 394lts-3.9.4.001/ (18 files): yes
#   0 for each of the 18 files, then "0 of 18 files reference the tables", exit code 0
uv run tools/physical_schema/scan_migrations.py

# Positive controls: the same search on tables that the migrations do modify.
# By ID (rules 1 and 4). Expected: 1 file, 09930_4179_AddingBusinessPartnerLocationRequisitionLine.xml,
# with 2 matches: the new column 100917 (AD_Table_ID=703 in PO AD_Column 100917)
# and the update of the existing column 56816 (M_RequisitionLine.C_BPartner_ID, Action=U)
uv run tools/physical_schema/scan_migrations.py --names M_REQUISITIONLINE
# By name (rule 3). Expected: 2 files, 09990_Fix_Lenght_for_Employee_Validation_Code.xml
# and 10000_4086_Add_Garden_World_Test_Data.xml
uv run tools/physical_schema/scan_migrations.py --names HR_EMPLOYEE

M=target/migration/370lts-380lts/postgresql

# Expected: 8 rows. AD_Table_ID 53116 = A_Depreciation_Workfile (4), 53137 = A_Asset_Addition (2),
# 53132 = A_Asset_Info_Fin and 53134 = A_Asset_Info_Lic (Processed)
grep -oE "^INSERT INTO AD_Column \(AD_Client_ID,AD_Column_ID,AD_Element_ID,AD_Org_ID,AD_Reference_ID,AD_Table_ID,ColumnName,ColumnSQL,.* VALUES \(0,[0-9]+,[0-9]+,0,[0-9]+,[0-9]+,'[A-Za-z_]+','" \
  $M/979_FA_Stabilization.sql | grep -oE "VALUES .*"

# No UPDATE of migration 979 sets a non-NULL ColumnSQL (expected: 0)
grep -c "UPDATE AD_Column SET.*ColumnSQL='" $M/979_FA_Stabilization.sql

# Migration 980 sets ColumnSQL back to NULL for the two Processed columns (expected: lines 62 and 70)
grep -nE 'AD_Column_ID=(59319|59320)$' $M/980_armen_fix_dictionary.sql

docker rm -f ps-check 2>/dev/null || true   # start from a fresh container
docker run -d --name ps-check -e POSTGRES_PASSWORD=check -e POSTGRES_DB=adempiere \
  -v "$PWD/workspace/ps/dump.sql:/dump.sql:ro" postgres:15@sha256:91b9edc40277faf94bc1e3d7ae621b185fa70f3099b94309c4731a8296114870
until docker logs ps-check 2>&1 | grep 'PostgreSQL init process complete' >/dev/null &&
      docker exec ps-check pg_isready -U postgres -d adempiere -q; do sleep 1; done
docker exec ps-check psql -U postgres -d adempiere -q -c 'CREATE ROLE adempiere'
docker exec ps-check psql -U postgres -d adempiere -q -v ON_ERROR_STOP=1 -f /dump.sql > workspace/ps/restore.log 2>&1
grep -c ERROR workspace/ps/restore.log   # expected: 0

TABLES=$(grep -oE '^A_[A-Z_]+' database-scope/studied-tables.txt | paste -sd, -)
psql_ps() { docker exec -i ps-check psql -U postgres -d adempiere -At -F, -v tables="$TABLES" "$@"; }

# Number of tables found in the database (expected: 22)
psql_ps <<'EOF'
SELECT count(*) FROM information_schema.tables
WHERE table_schema = 'adempiere' AND upper(table_name) = ANY (string_to_array(:'tables', ','));
EOF

# Virtual columns of the 22 tables, and whether they physically exist
# (expected: 6 rows, the 6 columns of section (d) without Processed, all with physical = 0)
psql_ps <<'EOF'
SELECT t.tablename, c.columnname,
       (SELECT count(*) FROM information_schema.columns ic
        WHERE ic.table_schema = 'adempiere' AND ic.table_name = lower(t.tablename)
          AND ic.column_name = lower(c.columnname)) AS physical
FROM adempiere.ad_column c JOIN adempiere.ad_table t USING (ad_table_id)
WHERE upper(t.tablename) = ANY (string_to_array(:'tables', ',')) AND c.columnsql IS NOT NULL
ORDER BY 1, 2;
EOF

export LC_ALL=C
D=target/base/src/org/adempiere/core/domains/models
for t in $(echo "$TABLES" | tr , ' '); do
  f=$(ls $D | grep -ix "I_$t.java")
  grep -oE 'COLUMNNAME_[A-Za-z0-9_]+ *= *"[^"]+"' "$D/$f" | sed -E 's/.*"(.*)"/\1/' | awk -v t=$t '{print t"\t"tolower($0)}'
done | sort -u > workspace/ps/java_cols.tsv
psql_ps -F$'\t' <<'EOF' | sort -u > workspace/ps/db_cols.tsv
SELECT upper(table_name), column_name FROM information_schema.columns
WHERE table_schema = 'adempiere' AND upper(table_name) = ANY (string_to_array(:'tables', ','));
EOF
wc -l workspace/ps/java_cols.tsv workspace/ps/db_cols.tsv     # expected: 710 and 704
comm -23 workspace/ps/java_cols.tsv workspace/ps/db_cols.tsv  # in Java, not in the DB: the 6 virtual columns
comm -13 workspace/ps/java_cols.tsv workspace/ps/db_cols.tsv  # in the DB, not in Java: expected empty

docker rm -f ps-check   # when done (section 1.3 restores it again with tools/physical_schema/restore_dump.sh)

# (f) Inventory of the sources and origin of each table (rules in section 1.2)
export LC_ALL=C
DUMP=workspace/ps/dump.sql
OUT=01-schema-reconstruction/physical-schema
grep -oE '^A_[A-Z_]+' database-scope/studied-tables.txt | sort -u > workspace/ps/tables.txt

# table_sources.csv: in which source each table is defined
{
  echo "table,ddlutils_xml,adempiere_model_xml,adempiere_sql,seed_dump,java_interface,migration_files"
  while read t; do
    x=$([ -f "target/db/ddlutils/model/$t.xml" ] && echo yes || echo no)
    m=$(grep -qiE "name=\"$t\"" target/db/ddlutils/adempiere-model.xml && echo yes || echo no)
    s=$(grep -qiE "CREATE TABLE +\"?$t\"? *\(" target/db/database/Create/Adempiere.sql && echo yes || echo no)
    d=$(grep -qiE "CREATE TABLE +([a-z_]+\.)?\"?$t\"? *\(" "$DUMP" && echo yes || echo no)
    j=$([ -n "$(find target/base -iname "I_$t.java")" ] && echo yes || echo no)
    g=$(grep -rliw "$t" target/migration | wc -l | tr -d ' ')
    echo "$t,$x,$m,$s,$d,$j,$g"
  done < workspace/ps/tables.txt
} > "$OUT/table_sources.csv"

# column_counts.csv: number of columns in the Java interface, the DDLUtils file and the dump
{
  echo "table,java_columns,xml_columns,dump_columns"
  while read t; do
    jf=$(find target/base -iname "I_$t.java" | head -1)
    if [ -n "$jf" ]; then j=$(grep -c "String COLUMNNAME_" "$jf"); else j=NA; fi
    xf="target/db/ddlutils/model/$t.xml"
    if [ -f "$xf" ]; then x=$(grep -c "<column " "$xf"); else x=NA; fi
    lt=$(echo "$t" | tr 'A-Z' 'a-z')
    d=$(awk -v t="$lt" '$0 == "CREATE TABLE adempiere." t " (" {f=1; next} f && /^\);/ {f=0} f' "$DUMP" | grep -vcE "^\s*(CONSTRAINT|$)")
    echo "$t,$j,$x,$d"
  done < workspace/ps/tables.txt
} > "$OUT/column_counts.csv"

# table_origin.csv: migration script that creates each table, and the ALTER TABLE scripts (Oracle excluded)
{
  echo "table,created_in,alter_files,first_alter,last_alter"
  while read t; do
    c=$(grep -rliE "CREATE TABLE +\"?$t\"?([[:space:](]|$)" target/migration | grep -v "/oracle/" | sort | head -1)
    a=$(grep -rliE "ALTER TABLE +\"?$t\"?([[:space:]]|$)" target/migration | grep -v "/oracle/" | sort)
    n=$(printf "%s" "$a" | grep -c .)
    f=$(printf "%s\n" "$a" | head -1)
    l=$(printf "%s\n" "$a" | tail -1)
    echo "$t,${c:-not found},$n,${f:-},${l:-}"
  done < workspace/ps/tables.txt
} | sed 's|target/migration/||g' > "$OUT/table_origin.csv"

wc -l "$OUT"/table_sources.csv "$OUT"/column_counts.csv "$OUT"/table_origin.csv   # expected: 23 each
# Number of "yes" per source (expected: ddlutils_xml 19, adempiere_model_xml 19, adempiere_sql 8, seed_dump 22, java_interface 22)
for c in 2 3 4 5 6; do head -1 "$OUT/table_sources.csv" | cut -d, -f$c | tr '\n' ' '; cut -d, -f$c "$OUT/table_sources.csv" | grep -c yes; done
# Total columns in Java and in the dump (expected: 710 704, as in (e))
awk -F, 'NR>1 {j+=$2; d+=$4} END {print j, d}' "$OUT/column_counts.csv"
# Where the tables are created (expected: 11 186_fixedAssetsIntegration.sql, 5 979_FA_Stabilization.sql, 6 not found)
cut -d, -f2 "$OUT/table_origin.csv" | tail -n +2 | sed 's|.*/||' | sort | uniq -c
# Determinism: the files are identical to the committed ones (expected: empty)
git status --short "$OUT"/table_sources.csv "$OUT"/column_counts.csv "$OUT"/table_origin.csv

# 1.3 Physical schema extraction
tools/physical_schema/restore_dump.sh
uv run tools/physical_schema/extract_ps.py

# 1.4 Foreign key inference (needs the container of 1.3), then the confirmed implicit FKs
uv run tools/fk_inference/fk_infer.py
awk -F, 'NR==1 || $7=="confirmed" {print $1","$2","$3","$4","$5}' \
  01-schema-reconstruction/foreign-key-inference/implicit_verdicts.csv \
  > 01-schema-reconstruction/foreign-key-inference/implicit_fks.csv
docker rm -f ps-check

# 1.5 Logical schema (then a manual import into DB-Main; 1.6 is done in DB-Main)
bash tools/logical_schema/make_ls_ddl.sh

# 2.1 SQLInspect (the runs with --schema need the DDL of 1.3)
./tools/sqlinspect/run_sqlinspect_asset.sh
./tools/sqlinspect/run_sqlinspect_base.sh
uv run tools/physical_schema/check_ddl.py
./tools/sqlinspect/run_sqlinspect_asset.sh --schema
./tools/sqlinspect/run_sqlinspect_base.sh --schema
uv run tools/sqlinspect/sqlinspect_summary.py

# 2.2 Accesses not detected by SQLInspect
uv run tools/access_detection/find_accesses.py
cd 02-access-analysis/other-accesses
cp candidates.csv accesses_other.csv
grep -v ',script,other constructor' accesses_other.csv > tmp.csv && mv tmp.csv accesses_other.csv
tail -n +2 accesses_other.csv | shuf -n 20 --random-source=<(yes) > sample.csv
sed -i -E '/^base\/src\/org\/compiere\/model\/MIssueProject\.java,133,/d; s#^(base/src/org/compiere/model/MIssueProject\.java,132,SQL,SELECT,)A_ASSET,(.*,script,)\r$#\1A_ASSET;A_ASSET_GROUP,\2"same query as line 133, merged by hand"\r#' accesses_other.csv
grep -v 'in a block comment' accesses_other.csv > tmp.csv && mv tmp.csv accesses_other.csv
sed -i '/MProduct\.java,720,/i base/src/org/compiere/model/MProduct.java,515,PO,SELECT,A_ASSET_GROUP,"PO assetGroup = MTable.get(getCtx(), ""A_Asset_Group"").getPO(pc.getA_Asset_Group_ID(), get_TrxName());",manual,missed by the script and found in step 3 (S01)\r' accesses_other.csv
cd ../..

# 2.3 Structured access inventory
uv run tools/sqlinspect/make_inventory.py

# 2.4 Statistics
uv run tools/statistics/access_stats.py

# 2.5 Used logical subschema
uv run tools/column_usage/column_usage.py
uv run tools/column_usage/usage_figures.py
uv run tools/logical_schema/make_lss_ddl.py

# 3, 4: no command yet

# Report
uv run tools/report/simplified_cs.py
./tools/report/build_report.sh

# Expected: only files whose content legitimately changes on every run
# (SQLInspect timings and entry order, see 2.1)
git status --short
```
