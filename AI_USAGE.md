# AI usage

This file lists every use of an AI model in this project: the model, the date, the prompt, what was produced and how it was checked against the source code or the raw results.

Files written by an AI also say so in their header (`Author: Claude Opus 5.5 (AI-generated), <date>`).

## 1.2 Source of the physical schema

### Check that no migration has to be applied on top of the seed dump

| | |
|---|---|
| Model | Claude Opus 5.5 (Claude Code) |
| Date | 24.11.2026 |
| Output | The checks of [`REPRODUCE.md`](REPRODUCE.md#12-source-of-the-physical-schema), section 1.2 (commands and expected results), the script [`tools/physical_schema/scan_migrations.py`](tools/physical_schema/scan_migrations.py) (search of the post-dump XML migrations, step (c); header `Author: Claude Opus 5.5`), and the section *Source of the physical schema* of [`01-schema-reconstruction/physical-schema/README.md`](01-schema-reconstruction/physical-schema/README.md). No result file was produced. |
| Check | Every command of `REPRODUCE.md` section 1.2 re-run, and its output compared with the expected results. Line numbers and IDs quoted in the README (`979_FA_Stabilization.sql`, `980_armen_fix_dictionary.sql` lines 62, 66, 70 and 74, `AD_Column_ID` 59319 and 59320) opened in `target/`. False positive of the plain `grep` (`539` in `09970_Add_Import_Requisition.xml`) checked by hand. `scan_migrations.py` reviewed by the group (see *Review of `scan_migrations.py`* below), then run on the 22 tables (highest `SeqNo` 9900, 0 hits in 18 files) and on two positive controls, `M_RequisitionLine` (2 matches, by `AD_Table_ID` and `AD_Column_ID`) and `HR_Employee` (2 files, by name), with the matches checked in the XML files. The error cases (XML file that cannot be parsed, selection different from `394lts-3.9.4.001/`, comment at the end of a line in the table list) tested on a modified copy of the migrations. |

**Why we used an AI for this step.** The check means reading a lot of material for a yes/no answer: a 260 MB SQL dump, 978 XML migration files, 18 of them applied after the dump (14,367 lines for `09970_Add_Import_Requisition.xml` alone), a 40,000-line migration script (`979_FA_Stabilization.sql`), and 22 Java interfaces with 710 column constants. Reading them by hand was not realistic, and simple text searches are unreliable here: an XML migration can refer to a table only through its numeric `AD_Table_ID`, and a search for these numbers matches unrelated values such as timestamps. We used the model to write and run targeted searches (XML parsing instead of `grep`, positive controls, comparison with the restored database catalogue), so that we only had to read the relevant lines and could rule out false positives.

**Review.** We reviewed this work closely, and the model was told not to modify any file without our agreement. The review changed the result: the hypothesis in our prompt said 6 virtual columns, defined in migration 979. The model found 8 in that migration and showed that 2 of them are made physical again by migration 980. We checked this in both files before accepting it. The model also corrected its own first commands: `git log` is unreliable on the shallow submodule (replaced by a comparison of blob hashes), `unzip -p` without an entry name corrupts the dump, and a first version of the command that lists virtual columns returned nothing because `INSERT` statements are positional.

Prompt (original, in French; the context and part 1 of a two-part prompt. Part 2, the extraction pipeline, is documented in its own entry):

```md
Contexte : projet universitaire INFOM218 (reverse engineering de base de données).
Repo `Master2-EIS`, avec ADempiere en submodule figé sur le commit `4ae098f`.
Sous-ensemble : 22 tables de la gestion des immobilisations, listées dans
`database-scope/studied-tables.txt`.

IMPORTANT : je veux écrire le code moi-même. Tu peux lire le repo, lancer des
commandes de vérification et me montrer de petits extraits (<=15 lignes) pour
illustrer un point. Tu n'écris PAS le script complet et tu ne modifies aucun
fichier sans que je le demande. Avance étape par étape et attends ma validation
avant de passer à la suivante.

## Partie 1 : vérifier que les migrations ne sont pas nécessaires

Hypothèse à confirmer ou réfuter, preuves à l'appui :
- La source du schéma physique (PS) est le dump PostgreSQL
  `data/seed/Adempiere_pg.jar` (pg_dump 15.1 en SQL texte, schéma `adempiere`,
  daté de janvier 2023).
- Les seules migrations postérieures au dump sont des XML dans
  `migration/394lts-3.9.4.001/`, et aucune ne touche nos 22 tables.
- 6 colonnes présentes dans les interfaces `I_*.java` mais absentes du dump
  (2 dans `A_ASSET_ADDITION`, 4 dans `A_DEPRECIATION_WORKFILE`) sont des
  colonnes virtuelles : `AD_Column.ColumnSQL` non NULL. Elles sont définies dans
  `migration/370lts-380lts/postgresql/979_FA_Stabilization.sql`.

Vérifie :
1. Avec `git log`, la date du dernier changement du jar seed, et tous les
   fichiers de `migration/` ajoutés ou modifiés depuis.
2. Pour chacun de ces fichiers, s'il touche une de nos tables. Teste par le
   nom de table ET par l'`AD_Table_ID`, car une migration XML de type AD ajoute
   une colonne via un enregistrement `AD_Column` qui ne contient que l'ID de la
   table. Méfie-toi des faux positifs (ex. `AD_Column_ID="53265"` qui matche un
   motif numérique).
3. Que les 6 colonnes ont bien un `ColumnSQL`, d'abord dans la migration 979,
   puis dans la base restaurée.
4. Donne-moi les commandes exactes pour que je puisse tout refaire, ainsi qu'un
   paragraphe pour `01-schema-reconstruction/physical-schema/README.md` qui justifie le choix de la
   source.

Si quelque chose contredit l'hypothèse, arrête-toi et explique-le.
```

The model stopped once, because `git log` cannot date a file in the shallow submodule, and proposed three ways to get the history. We chose to fetch the history since October 2022 (`git fetch --shallow-since=2022-10-01`, now the first command of `REPRODUCE.md` section 1.2). 

**Review of `scan_migrations.py`.** The group reviewed the script. The conclusion was right (0 of 18 files touch our tables), but the review found gaps in the method, which the model then corrected in a targeted way, without rewriting the script:

- *Blind spot.* An update of an existing column (`<PO Table="AD_Column" Action="U" Record_ID="…">`) holds neither the name nor the ID of its table, and was not detected. Rule 4 now maps every `AD_Column_ID` of the dump to its table.
- *Unjustified scope.* The directory `394lts-3.9.4.001/` was hard-coded. The scope is now deduced: highest `SeqNo` of `adempiere.ad_migration` in the dump (9900), then every `migration/**/*.xml` with a higher `SeqNo`, checked against that directory.
- *Minor points.* Comments at the end of a line in the table list are ignored. The number of matches counts distinct matches, so it agrees with the list printed. A file that cannot be parsed is reported instead of stopping the script. Rule 1 prints the type of the record that holds the `AD_Table_ID`.

While applying the review, the model checked its expectations against the files and corrected one of them. The review expected the 2 matches for `M_RequisitionLine` to be the creation of column 100917 and the update of its `FieldLength`. In fact, column 100917 is created by the migration and is not in the dump, so rule 4 cannot map its update. The second match is the update of the existing column 56816 (`C_BPartner_ID`). This limit is documented in the script, in `REPRODUCE.md` and in the README. The model also replaced the positive control `AD_TabCustom`: the new message of rule 1 showed that its match was a reference list (`AD_Ref_Table`), not a schema change.

## 1.3 Physical schema extraction

### Scripts `restore_dump.sh` and `extract_ps.py`, CSV files and DDL

| | |
|---|---|
| Model | Claude Opus 5.5 (Claude Code) |
| Date | 29.11.2026 |
| Specification | [`ROADMAP_PS.md`](01-schema-reconstruction/physical-schema/ROADMAP_PS.md), written by the group on 24.11.2026: deliverables, open decisions, expected values, pitfalls, tests and order of work. The prompt below only asked the model to carry out this plan. |
| Output | [`tools/physical_schema/restore_dump.sh`](tools/physical_schema/restore_dump.sh) and [`tools/physical_schema/extract_ps.py`](tools/physical_schema/extract_ps.py) (header `Author: Claude Opus 5.5`); the files they generate in [`01-schema-reconstruction/physical-schema/`](01-schema-reconstruction/physical-schema/) (5 CSV, 4 `ps_dbmain*.sql`); the sections *Physical schema (PS)* and the file list of its README; section 1.3 of `REPRODUCE.md`; the ticks and corrections in `ROADMAP.md` and `ROADMAP_PS.md`. Nothing was pushed by the model: every change was handed to the group for review. |
| Check (by the model) | Every value of the oracle of `ROADMAP_PS.md` checked in the catalogue before writing the script, then by the script itself. The 96 FK names compared with the `-- Name: …; Type: FK CONSTRAINT` headers of the dump (identical). Columns compared with the 22 `I_*.java` interfaces (710 − 6 virtual = 704). Two runs give byte-identical files. The 4 DDL files load in an empty database; `ps_dbmain.sql` and `ps_dbmain_nofk.sql` differ only by FK lines; no `::`, `ANY (` or `adempiere.` left. Error cases tested: missing table, wrong database, missing `psql`, a Java constant changed on a copy of the interfaces (each gives exit code 2 and a message). |
| Check (by the group) | Review of both scripts and re-run of `REPRODUCE.md` 1.3 with the real Docker (01.12.2026, PostgreSQL 15.20): regenerated files byte-identical to the commit; README figures and the `A_ASSET_INFO_OTH` anomaly checked. Small fixes after the review (pinned image, shared container name, no output written when a check fails). *To do: DB-Main import test by Nathan.* |

**Limits of the model's checks.** Docker Hub was not reachable from the model's environment, so the restore ran on a local PostgreSQL **16** instead of the `postgres:15` container. `restore_dump.sh` was run through a small stand-in for the `docker` command (first restore, second run that does nothing, stopped container, container without the completion marker), and `extract_ps.py` was also run with its default `--psql` (`docker exec … psql`) through the same stand-in, with identical output. The group then ran them with the real Docker and PostgreSQL 15 (see *Check (by the group)* above). DB-Main was not available: the DDL was only checked against PostgreSQL.

**What the model found that the plan did not expect.** The primary key of `A_ASSET_INFO_OTH` is `AD_CLIENT_ID`, not `A_ASSET_INFO_OTH_ID` (the oracle said "22 PK, all on `<TABLE>_ID`"). The model traced it to migration `186_fixedAssetsIntegration.sql` and to `IsKey = 'N'` on every column of the table in the dictionary; we checked both (see the README, *Anomaly*). A first version of `indexes.csv` listed the PK index of `A_ASSET` twice, because the self-referencing FK points to the same index (`pg_constraint.conindid`); the model found it on the output and restricted the join to PK/UNIQUE constraints.

**Decisions.** The open decisions of `ROADMAP_PS.md` were proposed by the model with their recommended option and accepted by us before the code was written (output directory, `psql --csv` through `subprocess`, container `ps-check`, PK indexes kept in `indexes.csv`, `CHECK` rewritten, internal FK in the main DDL plus a variant with stubs). The last two stay provisional until Nathan's DB-Main test.

Prompt (in French):

```md
Réalise l'extraction du schéma physique en suivant le roadmap du Physical Schema (1.3) dans la section 01-schema-reconstruction.

Attention: ne pousse rien sur le dépôt, ne modifie aucun fichier sans que je sache quoi et où, et détaille ensuite les ajouts que tu as faits.
```

The model first asked whether it should write the code itself, because `ROADMAP_PS.md` said that the group would write it with the model as a guide, and whether the recommended decisions were fine. We answered yes to both. The detailed plan it followed is [`ROADMAP_PS.md`](01-schema-reconstruction/physical-schema/ROADMAP_PS.md).

### Fix of the DDL for DB-Main (`TEXT` between double quotes)

| | |
|---|---|
| Model | Claude Opus 5.5 (Claude) |
| Date | 17.12.2026 |
| Input | The cause found by the group: the 5 incomplete tables in DB-Main all have a column named `TEXT`; with the name between double quotes, the import is complete. |
| Output | In `extract_ps.py`: the set `DBMAIN_RESERVED`, the function `ident()` and the option `quote` of `ddl()`, used only for the new file `ps_dbmain_import.sql`; in `check_ddl.py`: the quotes are removed before the comparison with `columns.csv`; the README of 1.3 and the expected output in `REPRODUCE.md` and `REPRODUCE.qmd`. |
| Check (by the model) | The DDL rebuilt from the CSV files with the new `ddl()`: `ps_dbmain.sql`, `ps_dbmain_nofk.sql` and `ps_dbmain_test_a_asset.sql` are byte-identical to `main`; `ps_dbmain_import.sql` differs from `ps_dbmain.sql` only by its title and the 5 `TEXT` lines; it loads in PostgreSQL 16, and `check_ddl.py` gives 0 errors on it. |
| Check (by the group) | A first version quoted `TEXT` in every DDL file. The group checked it with SQLInspect (asset run with `--schema`): 675 columns instead of 704, the 29 missing ones being `"TEXT"` and every column after it in the 5 tables. Hence the separate file for DB-Main. Re-run of `extract_ps.py` with `ps-check` (the 4 existing `.sql` files unchanged, one new file) and new import of `ps_dbmain_import.sql` into DB-Main: 22 complete tables, 36 FK linked. |

## 1.4 Foreign key inference

Before this section, an exploratory conversation with Claude (Claude Opus 5.5, in the Claude app, 21.11 to 02.12.2026) produced throw-away prototypes of the heuristics. They read the text of the dump and are not in the repository; their results only serve as expected values (the "oracle") in the plan below.

### Plan `01-schema-reconstruction/foreign-key-inference/ROADMAP_FK.md`

| | |
|---|---|
| Model | Claude Opus 5.5 (Claude app) |
| Date | 02.12.2026 |
| Output | [`ROADMAP_FK.md`](01-schema-reconstruction/foreign-key-inference/ROADMAP_FK.md) |
| Check | Read and validated by Louca on 02.12.2026. Decisions: both scopes (96 and 36 FKs), H4 in this pass, H3 optional, Jaro-Winkler dropped. |

No single prompt: the plan was drafted in the conversation above, at Louca's request, and revised after his remarks.

### Python script `tools/fk_inference/fk_infer.py`

| | |
|---|---|
| Model | Claude Opus 5.5 (Claude app) |
| Date | 03.12.2026 |
| Output | [`tools/fk_inference/fk_infer.py`](tools/fk_inference/fk_infer.py) and the CSVs of [`01-schema-reconstruction/foreign-key-inference/`](01-schema-reconstruction/foreign-key-inference/) |
| Check | Checks run by the model: the expected values of the plan are found again (one error in the plan corrected: 152 examined columns, not 146); two runs give identical files. Checks by the group: H1 computed by hand on `A_ASSET_GROUP` and `A_ASSET_SPLIT` (02.12.2026) from `columns.csv` and `foreign_keys.csv`: same TP / FP / FN as the script (2 / 2 / 0 and 8 / 3 / 5); script re-run on our machine (03.12.2026): same results. |

Prompt (in French): *"Réalise `ROADMAP_FK.md` de la branche `fk-1.4`, étapes A à E, sur ta copie du dépôt à jour et avec une base restaurée de ton côté. Après chaque étape, lance son test et compare avec l'oracle. Si une valeur diffère, arrête-toi et montre-moi la différence sauf pour H4 dont les valeurs sont à confirmer. Ne fais pas l'étape F : prépare seulement `implicit_candidates.csv`. N'écris rien dans le dépôt GitHub : livre-moi le script et les CSV, je les copierai et vérifierai moi-même. Vérifie aussi que H1 donne TP 2 / FP 2 / FN 0 sur `A_ASSET_GROUP` et 8 / 3 / 5 sur `A_ASSET_SPLIT` pour voir si ça concorde avec la vérification faite manuellement."*

### Implicit foreign keys (step F): `implicit_verdicts.csv`, `implicit_fks.csv`, `implicit_fks_justification.md`

| | |
|---|---|
| Model | Claude Opus 5.5 (Claude app) |
| Date | 07-08.12.2026 |
| Output | [`implicit_verdicts.csv`](01-schema-reconstruction/foreign-key-inference/implicit_verdicts.csv), [`implicit_fks.csv`](01-schema-reconstruction/foreign-key-inference/implicit_fks.csv), [`implicit_fks_justification.md`](01-schema-reconstruction/foreign-key-inference/implicit_fks_justification.md) |
| Check | The verdicts were decided by us, group by group, in a guided conversation: the model proposed the checks (SQL queries on the restored database, searches in the Java code at `4ae098f`) and drafted the justifications; we ran the commands on our machine and discussed each verdict. During this review the verdict rule was made stricter (the dictionary is not independent evidence for the candidates of H4; new verdict "undetermined"), 2 lines were downgraded from confirmed to probable, and several justifications were corrected after a second check (overstated claims, wrong line numbers). Final check (08.12.2026): every command of `implicit_fks_justification.md` run by Louca, with outputs matching the file. The model assembled the two CSV files from the verdicts. |

No single prompt: the work was done in the same conversation as the plan.

### Note `01-schema-reconstruction/foreign-key-inference/README.md`

| | |
|---|---|
| Model | Claude Opus 5.5 (Claude app) |
| Date | 09.12.2026 |
| Output | [`README.md`](01-schema-reconstruction/foreign-key-inference/README.md) of step 1.4: method, results, error analysis, implicit FKs, findings for step 4 |
| Check | Every figure taken from `evaluation.csv`, `details_*.csv` and `implicit_verdicts.csv`, and checked again by the model on the pushed files; read and corrected by us. The removal of H4_TABLES was decided during this review: the fixed dictionary types are now measured from the column `rule` of `details_H4.csv`. External review (09.12.2026): another AI assistant, with read access to the branch, re-ran the script and checked the figures and the evidence; its remarks, checked again by the model, led to the H3 decision being written the same way in every document, the design bias of H1b in the limits, a corrected sentence in the justification (3D), and the expected values of H4 and H1b+H4 in the script checks. |

## 1.5 Logical schema

The script `tools/logical_schema/make_ls_ddl.sh` has been made by AI. It builds ls_dbmain_import.sql from the PS and the FK of the `implicit_fks.csv`. We checked its output with the counts it prints, with the import into DB-Main, and by counting the tables, columns and keys in the saved DB-Main project file (Adempiere.lun).

## 1.6 Conceptual schema

The LLM suggested where to look in the ADempiere code to check whether the FK of the A_ASSET_INFO_* and _ACCT tables are one-to-one (ddlutils model files, generated classes, MAssetAcct) because we asked ourselves if `A_ASSET_ID` was unique and the commands to count the relationship types and roles in the .lun file. The cardinalities of the 40 FK were derived by hand, the transformation was done in DB-Main and we ran the searches and counts ourselves; the README states only what they showed.

## 2.1 SQLInspect analysis

### Python script `tools/sqlinspect/sqlinspect_summary.py`

| | |
|---|---|
| Model | Claude Opus 5.5 (Claude Code) |
| Date | 23.11.2026 |
| Output | [`tools/sqlinspect/sqlinspect_summary.py`](tools/sqlinspect/sqlinspect_summary.py) |
| Check | Figures compared with `*-Model.stats` and `*-javametrics.xml` of each run (hotspots, queries, SELECT/UPDATE counts) and with `grep` on `*-queries.xml`. Edge cases inspected by hand: 3 partially resolved queries, 1 empty query. |

Prompt:

```md
Generate a Python script to analyse one or more raw SQLInspect runs, producing one CSV file per run, as well as a comprehensive comparative summary table.

- **Input:** One or more directories under `raw/<run>`.
- **One CSV per run:** `filtered/<run>-queries.csv`, containing the following columns: `run`, `id`, `file`, `line`, `class`, `method`, `exec_string`, `resolved`, `operation`, `tables_in_scope`, `sql`. Each row represents one query.
- **Comparative Markdown summary:** `filtered/summary.md`, containing a comprehensive comparison across all runs, including:
  - Hotspots.
  - Total number of queries.
  - Number of `{{na}}` entries.
  - Number of resolved queries, broken down by operation.
  - Number of queries involving the 22 target tables.
  - Hotspots in files related to fixed assets (based on the list from section 1.1).
  - Run duration.
```

### Note `02-access-analysis/sqlinspect-results/SQLINSPECT_OUTPUTS.md`

| | |
|---|---|
| Model | Claude Opus 5.5 (Claude Code) |
| Date | 23.11.2026 |
| Output | [`SQLINSPECT_OUTPUTS.md`](02-access-analysis/sqlinspect-results/SQLINSPECT_OUTPUTS.md): description of each file generated by SQLInspect |
| Check | Each file description compared with the actual files in `raw/asset/` and `raw/base/`. The explanation of `{{na}}` was checked in `target/base/src/org/compiere/util/DB.java:742` and `target/base/src/org/adempiere/excel/SmjReportLogic.java:46-47`. |

Prompt (translated from French): *"Add a markdown note that explains what SQLInspect generates"*

### Wrapper scripts `tools/sqlinspect/sqlinspect.sh` and `tools/sqlinspect/run_sqlinspect_asset.sh`

Written with Claude Opus 5.5 (header `Author: Claude Opus 5.5`). Checked by running the full chain on Linux on 23.11.2026 (`REPRODUCE.md`, "Full re-run"): the results were identical to the previous runs, except for the timings.

### Section "2.1 SQLInspect analysis > Approach" of `02-access-analysis/README.md`

| | |
|---|---|
| Model | Claude Opus 5.5 (Claude Code) |
| Date | 23.11.2026 |
| Output | Section *Approach* of [`02-access-analysis/README.md`](02-access-analysis/README.md), and the TODO outline of the following sections (the text of those sections is written by the group) |
| Check | Options compared with `tools/sqlinspect/run_sqlinspect_*.sh` and `./tools/sqlinspect/sqlinspect.sh -help` (supported dialects). File and line references checked in `target/`. |

Prompt (translated from French): *"Check section 1 and add section 2. Prepare sections 3, 4, 5 and 6, which I will write and you will review."*

### Section "Limitations" and review of `02-access-analysis/README.md`

| | |
|---|---|
| Model | Claude Opus 5.5 (Claude Code) |
| Date | 23.11.2026 |
| Output | List of limitations of SQLInspect (section *Limitations*), then a review of the sections written by the group, with factual and language corrections applied |
| Check | Each limitation checked against the code (`DB.java:742`, `Query` API usage) and the results (`filtered/summary.md`). The explanation of `{{na}}` was checked on all 35 resolved queries: each one passes its SQL string directly to a JDBC method (`conn.prepareStatement(sql)` or `stmt.executeQuery(sql)`). |

Prompts (translated from French): no prompt were given, but the model provided the text limitations based on the results and the ADempiere codebase.

### Python script `tools/physical_schema/check_ddl.py` (check of the DDL before the SQLInspect re-run)

| | |
|---|---|
| Model | Claude Opus 5.5 (Claude Code) |
| Date | 02.12.2026 |
| Role of the model | **Guide and reviewer, not author of the logic.** The model explained the approach, the format of `ps_dbmain.sql` and the pitfalls (order of the tests, `CONSTRAINT` lines taken for columns, composite PK). Florian wrote `read_reference`, `read_ddl` and the comparison. The model then reviewed each part. |
| Output | Refactoring of `read_reference` (`setdefault`, PK sorted by position). In `main`: the whole terminal output (one line per table with status, columns found / expected and PK, details of each problem, summary line, colours only on a terminal and without `NO_COLOR`). Extra columns in the DDL counted as errors, not as information. Module docstring. |
| Check (by the model) | Run on `ps_dbmain.sql`, `ps_dbmain_nofk.sql` and `ps_dbmain_with_stubs.sql`: 22 tables, 0 errors, exit code 0 (32 stub tables reported as information for the last one). Run on a copy of `ps_dbmain.sql` broken on purpose (column `UUID` removed from `A_ASSET_INFO_LIC`, PK of `A_DEPRECIATION` removed, extra column in `A_ASSET_SPLIT`, table `A_ASSET_TYPE` removed): the 4 problems reported, exit code 1. |
| Check (by the group) | Reviewed by Florian, 02.12.2026. |

Prompts (in French, summarised): guide me to write the script simply and efficiently, step by step (reading the CSV, reading the DDL, comparison), without writing it for me; then "review what I did, take care of the display and the terminal output, add this to AI_USAGE".

### Commands to test the runs with schema (`run_sqlinspect_*.sh --schema`)

| | |
|---|---|
| Model | Claude Opus 5.5 (Claude Code) |
| Date | 02.12.2026 |
| Output | The command lines below, given by the model to test both scripts and their outputs at once. Run by Florian. |
| Results | Exit code 2 for the four wrong calls; 22 tables and 704 columns in both `*-schema.xml`; only `WARN` lines about unresolved imports in the logs; old runs unchanged; `Model.stats` identical with and without schema; `taa.xml`: `asset` 22 statements (22 from the schema, 0 from the Java code), `base` 57 (22 from the schema, 35 from the Java code); no table mapped to the Java statements. |

```bash
R=02-access-analysis/sqlinspect-results/raw

for s in asset base; do
  ./tools/sqlinspect/run_sqlinspect_$s.sh --foo;          echo "$s --foo: exit=$?"
  ./tools/sqlinspect/run_sqlinspect_$s.sh --schema extra; echo "$s --schema extra: exit=$?"
done

./tools/sqlinspect/run_sqlinspect_asset.sh --schema > /dev/null
time ./tools/sqlinspect/run_sqlinspect_base.sh --schema > /dev/null

for s in asset base; do
  echo "$s: $(grep -c '<Table ' $R/$s-schema/adempiere-$s-schema.xml) tables, $(grep -c '<Column ' $R/$s-schema/adempiere-$s-schema.xml) colonnes"
done

for s in asset base; do
  echo "== $s"; grep -v " DEBUG " $R/$s-schema/adempiere-$s.log | grep -i "error\|warn\|exception" | head -5
done

git status --short $R/asset $R/base

for s in asset base; do diff $R/$s/adempiere-$s-Model.stats $R/$s-schema/adempiere-$s-Model.stats && echo "$s: Model.stats identique"; done

for s in asset base; do
  f=$R/$s-schema/adempiere-$s-taa.xml
  echo "$s: $(grep -c '<Statement' $f) statements, dont $(grep -c 'Path="01-schema' $f) du schéma et $(grep -c 'Path="/repo/target' $f) du code Java"
done

grep -A3 'Path="/repo/target' $R/base-schema/adempiere-base-taa.xml | grep -o 'name="[^"]*"' | sort | uniq -c
```

## 2.2 Accesses not detected by SQLInspect

### Python script `tools/access_detection/find_accesses.py`

| | |
|---|---|
| Model | Claude Opus 5.5 (Claude Code) |
| Date | 03.12.2026 and 08.12.2026 |
| Output | Command-line skeleton (argparse, CSV header), refactoring and fixes of the script written by Florian (header of the script). On 08.12.2026: the function `operation_above`, which finds the operation of a SQL query split over several lines (up to 5 lines above, within the same statement). |
| Check | Script re-run on `target/`: still 152 candidates with the same files, lines and mechanisms; only the 4 rows of split queries changed (`CalloutAsset.java:138`, `MAssetGroup.java:95`, `FixedAsset.java:458` and `:482`), each opened in `target/` to check that the `SELECT` is on the line above. |

## 2.4 Statistics

### Python script `tools/statistics/access_stats.py`, figures, tables and `02-access-analysis/statistics/README.md`

| | |
|---|---|
| Model | Claude Opus 5.5 (Claude Code) |
| Date | 08.12.2026 |
| Output | The script (header `Author: Claude Opus 5.5 (AI-generated)`) and everything it generates: the 4 figures, `tables/complexity.csv`, `tables/summary.csv` and `stats.md`. Also the README of `02-access-analysis/statistics/` (counting rules, comments on the figures, tables), section 2.4 of `REPRODUCE.md` and this entry. Added `matplotlib` with `uv add` (`pyproject.toml`, `uv.lock`). |
| Check | See below. |

**Way of working.** The model wrote the script and ran it, then showed us the 4 PNGs. It wrote the README only after we approved the rendering. After the first review we asked for PNG only, with no SVG, and for the F1 heatmap to be centred horizontally in its figure.

**Checks made.**
- *Inputs.* The script checks 138 / 641 rows and 22 tables, and that no table outside the 22 appears. The failure path was tested by changing an expected value: exit code 1 with a message naming the file. No input file is modified (`git status`).
- *Figures.* Each PNG was opened and checked for labels that overlap, cut-off text, and numbers in titles that match the tables. The first rendering had:
  - the F2 title and the `A_ASSET` label cut off;
  - two class names overlapping their package in F3;
  - inconsistent cell borders in F1.

  All three were fixed (wider common left margin, shorter title, no border on empty cells).
- *Numbers.* The titles were checked against the tables: 87/138 = 63% (F1), 33/138 = 24% (F2), (24+12+10+10+7)/138 = 46% (F3).
- *SQLInspect cross-check.* The `in_scope` column of `accesses_sqlinspect.csv` (0) agrees with a regex search for the 22 table names in the 35 resolved queries (0).
- *README comments.* Claims were checked against the data. One claim in the first draft was wrong and was corrected: it said the asset module had no direct JDBC call. It has 8 SQLInspect hotspots (`CalloutAsset`, `MDepreciationMethod`, ...), all `{{na}}`.

**Known limits, stated in the README.**
- T1 is a regex on the snippet, which is often only a fragment of the query: its counts are lower bounds.
- In F3, 5th place is a tie at 7 accesses (`ImportFixedAsset`, `MAssetSplit`), broken alphabetically.

Prompt (original, in French):

> Tâche : étape 2.4, statistiques commentées sur les accès
>
> Entrées (lecture seule, ne jamais les modifier)
> 02-access-analysis/other-accesses/accesses_other.csv : 138 accès trouvés par notre script (file,line,mechanism,operation,tables,snippet,detected_by,note).
> 02-access-analysis/sqlinspect-results/accesses_sqlinspect.csv : 641 hotspots SQLInspect (colonnes en plus : in_scope, sql).
> database-scope/studied-tables.txt : les 22 tables ; les commentaires # donnent les sous-domaines.
>
> Sorties
> Script : tools/statistics/access_stats.py, lancé par uv run tools/statistics/access_stats.py. Ajoute matplotlib avec uv add. En-tête : Author: Claude Opus 5.5 (AI-generated), \<date\>.
> Figures : 02-access-analysis/statistics/figures/\*.png (200 dpi) et \*.svg.
> Tableaux : 02-access-analysis/statistics/tables/\*.csv, plus leur version Markdown dans le README.
> 02-access-analysis/statistics/README.md (en anglais, comme le reste du repo) : comment régénérer, puis pour chaque figure l'image, un commentaire de 3 à 5 phrases (ce qu'on voit, ce que ça révèle d'ADempiere, la limite), et les tableaux.
> Section 2.4 de REPRODUCE.md (commande et résultats attendus), entrée 2.4 dans AI_USAGE.md (modèle, date, ce prompt, vérifications faites).
>
> Règles de comptage (à écrire aussi dans le README)
> On compte des sites d'appel, pas des exécutions.
> SAVE reste une catégorie à part : c'est un INSERT ou un UPDATE, et on ne peut pas le savoir statiquement. Ne jamais le répartir.
> Un accès sur plusieurs tables compte une fois par table dans le graphe des tables (un seul cas aujourd'hui : MIssueProject.java:132). Le dire.
> Lecture = SELECT ; écriture = SAVE, UPDATE, DELETE, INSERT.
> Aucun chiffre en dur : tout est calculé depuis les CSV. Le script vérifie les totaux (138 et 641 lignes, 22 tables) et échoue avec un message clair sinon. Les chiffres cités dans les titres et annotations viennent des données.
>
> Style graphique : sobre, façon Apple
>
> Principe : un message par graphe, et le graphe le montre sans qu'on lise la légende. Tout est gris, sauf ce qu'il faut remarquer.
>
> Fond blanc, pas de cadre : retirer les spines haut et droite (et gauche pour les barres horizontales). Pas de grille, ou une grille 1 px très claire (#E5E5EA) sur l'axe des valeurs seulement.
> Police : "SF Pro Display", "Helvetica Neue", "Helvetica", "Arial", "DejaVu Sans" (première disponible). Texte #1D1D1F, texte secondaire #86868B. Pas de gras sauf le titre.
> Couleurs : neutre #D2D2D7 pour le contexte, un seul accent #0071E3 pour ce qui compte, et sa version foncée #004A99 si un graphe a besoin de deux niveaux d'accent. Pas d'autres couleurs. Aucune couleur ne porte seule l'information : chaque élément en accent a aussi un label ou une annotation.
> Titre = la conclusion, aligné à gauche, en phrase (ex. « 63 % des accès passent par l'ORM »), avec un sous-titre gris d'une ligne qui dit ce qui est mesuré (« 138 sites d'appel vers les 22 tables, commit 4ae098f »).
> Labels de valeur directement au bout des barres, en gris secondaire, en #1D1D1F pour les barres en accent. Pas de légende quand un label direct suffit.
> Annotations : texte court en gris ou accent, avec un trait fin (0,8 px) ou une accolade, jamais de flèche épaisse ni d'encadré.
> Barres fines avec de l'air entre elles (height≈0.6), coins droits, pas d'ombre, pas de dégradé, pas de 3D.
> Même taille pour toutes les figures (environ 8 × 5 pouces, plus haute pour les 22 tables), mêmes marges, réglages communs dans une fonction apply_style().
>
> Les quatre figures
> F1 mechanism_operation : comment le code accède à la base. Heatmap 4 × N : mécanismes en lignes (PO, QUERY_API, SQL, JDBC_HELPER, triés par total), opérations en colonnes (SELECT, SAVE, UPDATE, DELETE, plus INSERT seulement s'il apparaît). Cellules : le compte en chiffre ; échelle d'une seule teinte (blanc → #0071E3) ; cellules à 0 laissées blanches avec un « – » gris. Totaux de ligne et de colonne en gris à droite et en bas. Highlight : contour accent sur la cellule maximale (PO × SAVE) et annotation « les sauvegardes via l'ORM : invisibles pour SQLInspect ». Titre : la part de l'ORM (PO) dans le total.
>
> F2 accesses_per_table : quelles tables sont utilisées. Barres horizontales pour les 22 tables, zéros compris, groupées par sous-domaine dans l'ordre de studied-tables.txt (nom du groupe en petit gris au-dessus de chaque groupe, un peu d'espace entre les groupes), triées par total à l'intérieur d'un groupe. Chaque barre est empilée lecture (teinte claire) / écriture (teinte foncée), 2 px de blanc entre les segments, mini-légende « lecture / écriture » en haut à droite. Highlight : A_ASSET en accent (#0071E3 / #004A99), les autres en gris (#D2D2D7 / #A1A1A6). Les 5 A_ASSET_INFO_\* à 0 : label « 0 » et accolade « 5 tables jamais accédées → retirées du LSS (2.5) ». Titre : du genre « A_ASSET concentre X % des accès ; 5 tables ne sont jamais lues ni écrites ».
>
> F3 accesses_per_file : où sont les accès dans le code. Barres horizontales des 15 fichiers avec le plus d'accès (nom de la classe, sans le chemin), plus une dernière barre « N autres fichiers » en gris clair. Package court (asset.model, asset.process, asset.model.validator, wstore, base.model…) en petit texte gris à droite du nom : pas de couleur par package. Highlight : les 5 premiers fichiers en accent, avec une accolade « 5 fichiers sur 36 = X % des accès ». Une phrase en sous-titre pour les modules (org.adempiere.asset / serverApps / base), pas de graphe pour ça.
>
> F4 sqlinspect_vs_script : ce que chaque méthode voit. Deux groupes de barres horizontales sur la même échelle : SQLInspect, en gris : hotspots (641) → requêtes résolues (SQL ≠ {{na}}) → requêtes sur nos 22 tables (0) ; notre script : accès aux 22 tables (138), en accent. Le « 0 » est écrit en grand à côté de la barre vide, en accent. Annotation courte : SQLInspect ne suit que JDBC ; ADempiere passe par l'ORM et l'API Query. Titre : « SQLInspect ne trouve aucun accès à nos tables ; le script en trouve 138 ».
>
> Tableaux (pas de graphe)
> 1. T1 complexity : pour les accès SQL et QUERY_API dont le texte est disponible (snippet) : nombre de jointures, sous-requêtes, agrégats (COUNT, SUM…), GROUP BY, SQL concaténé ou dynamique. Mesure simple par regex sur le snippet ; dire dans le README que le snippet ne contient parfois qu'un morceau de la requête, et qu'un accès PO n'a pas de complexité mesurable (le SQL est généré par l'ORM).
> 2. T2 summary : les comptes bruts derrière F1 à F4.
>
> Resume l'ensemble des stats dans un markdown.
>
> Façon de travailler
> - Écris le script, lance-le, puis montre-moi les 4 PNG avant d'écrire le README. J'attends ma validation sur le rendu.
> - Vérifie chaque figure toi-même avant de me la montrer : labels qui se chevauchent, texte coupé, chiffres des titres cohérents avec les tableaux.
> - Ensuite seulement : README, REPRODUCE.md, AI_USAGE.md. Ne touche à aucun fichier hors de tools/statistics/, 02-access-analysis/statistics/, REPRODUCE.md, AI_USAGE.md, pyproject.toml et uv.lock. Pas de commit sans mon accord.

## 2.5 Used logical subschema

### Python script `tools/column_usage/column_usage.py`, CSV files and `02-access-analysis/logical-subschema/README.md`

| | |
|---|---|
| Model | Claude Opus 5.5 (Claude Code) |
| Date | 17.12.2026 |
| Output | The script, also used for the impact analysis of step 3.1; the three CSV files and the README of `02-access-analysis/logical-subschema/`; sections 2.5 and 3.1 of `REPRODUCE.md`; this entry |
| Check | Plan validated before the code was written. Check of the 20 rows of `sample.csv` by Florian: done (18/20 correct), check of the script. Checks run by the model: two runs give identical files; the full Quarto render gives the expected figures; 24 uses drawn at random and all the ambiguous ones read; the lines that name an unused column without a detected use listed and read, which added four patterns (SQL built with `append`, aliases, generic objects, `PO.copyValues`) and the two columns of `CHECKED_BY_HAND` |

**Why we used an AI for this step.** This step fell during the study period before the exams (*blocus*), when we had little time for the project. The analysis is also large: 704 columns in 22 tables, to search in about 3,460 Java files. Names such as `getName()` exist in most classes, so the class of the object has to be found for each call. The script was first planned as about a day of work by hand.

**Plan first.** A first prompt asked what the script would involve. The model answered with a plan: content of the script, main difficulty (names shared by many classes), rule "a column is used if…" and reuse for step 3.1. A second prompt asked for the steps in detail. The code was written only after that.

### Python script `tools/column_usage/usage_figures.py` and the 3 figures

| | |
|---|---|
| Model | Claude Opus 5.5 (Claude Code) |
| Date | 17.12.2026 |
| Output | The script, the 3 PNG files of `02-access-analysis/logical-subschema/figures/`, their comments in the README of that folder and their commands in section 2.5 of `REPRODUCE.md` |
| Check | The figures were proposed by the model, then accepted by Florian. Checks run by the model: each figure opened (labels, cut text); two runs give identical files; the numbers are computed from the CSV files, none is written by hand in the script |

## 3.1 What-if analysis: preparation

### Plan of the scenarios and template

| | |
|---|---|
| Model | Claude Opus 5.5 (Claude) |
| Date | 21.12.2026 |
| Output | [`03-what-if-analysis/ROADMAP_WHATIF.md`](03-what-if-analysis/ROADMAP_WHATIF.md) (choice of the 10 scenarios, plus 2 optional ones, and their measured impact) and [`03-what-if-analysis/TEMPLATE.md`](03-what-if-analysis/TEMPLATE.md). The scenarios follow the list of `ROADMAP.md`, except S06: the tables `A_ASSET_INFO_*` are not in the LSS (0 of their 98 columns), so S06 merges the 3 depreciation tables instead, and the merge of the `A_ASSET_INFO_*` becomes the optional S12. |
| Check (by the model) | Every element checked in `used_columns.csv` and `used_tables.csv` (step 2.5): all in the LSS, except the optional S12. Impact figures given by `column_usage.py` on ADempiere `4ae098f`. Roles of the 3 tables of S06 read in the headers of `MDepreciation`, `MDepreciationMethod` and `MDepreciationConvention`. No index on `A_ASSET.A_ASSET_GROUP_ID` in `indexes.csv` (S11). `MProduct.java:515` checked to be missing from `accesses_other.csv` (S01). |
| Check (by the group) | Scenarios reviewed and validated by the group. |

## 3.2 and 3.3 What-if analysis: scenarios and summary

### Scenarios S01 to S06 and S11, `03-what-if-analysis/README.md` and section 3.2 of `REPRODUCE.md`

| | |
|---|---|
| Model | Claude Opus 5.5 (Claude) |
| Date | 21.12.2026 to 27.12.2026 |
| Output | The 7 scenario files of [`03-what-if-analysis/`](03-what-if-analysis/) (`S01_…` to `S06_…`, `S11_…`), drafted by the model from the outputs of `column_usage.py`, `grep` and queries on the seed database; the [`README.md`](03-what-if-analysis/README.md) of that folder (method, summary table, findings for steps 2 and 4); section 3.2 of `REPRODUCE.md` and `REPRODUCE.qmd`; this entry |
| Check (by the model) | Each line number quoted in a scenario read in the ADempiere sources (`4ae098f`). Each "not seen by the compiler: 0" backed by searches with no match: SQL strings and `get_Value` in the Java code, source files of the views, SQL of the dictionary (`AD_Val_Rule`, `AD_Ref_Table`, `AD_Tab`, `AD_Column.ColumnSQL`), database functions and files that are not Java. Raw `grep` next to the script in every scenario, which found a line missed by the script (`Doc_AssetSplit.java:149`, a lambda parameter without a type). Claim on the views of S02 tested on a local PostgreSQL (a `RENAME COLUMN` updates the views of the database, not their source files) |
| Check (by Louca) | Every command run by Louca on his machine, and every figure taken from his outputs: the model only read a copy of the public repository and of the ADempiere sources, with no write access and no access to the database. Each scenario and the README read and questioned before being kept. Several questions changed the result: the empty seed database (17 of 22 tables) led to the rule "the data impact is reasoned from the code" in S03 to S05 and S11; "how can you know that nothing is missed?" led to the searches of the dictionary SQL, the database functions and the non-Java files; the comparison of the 7 files added the bullet *Other sources of the schema* to S03, S04 and S05 |
| Check (by the group) | review of the scenarios and of the README |

**Why we used an AI for this step.** Each scenario needs the same long search: the output of the impact script, a raw search to find what it misses, the reading of every line found, the dictionary and the other sources of the schema. The model proposed the commands for each scenario, We ran them and sent the outputs back, and the model drafted the file from these outputs. The plan of the scenarios had been made in step 3.1 (entry above).

**Review.** The model corrected its own work several times during the review:

- S03 first missed `Doc_AssetSplit.java:149`, found by the raw `grep` of S05; the line was added and every later scenario includes a raw `grep`;
- S02 first said that the 3 views would fail after the rename; a test showed that PostgreSQL updates them, and the sentence now says that only their source files are out of date;
- the plan said that the merge of S06 would be "more costly in the code"; the scenario showed that 2 of the 3 classes are used nowhere, and the remark of `ROADMAP_WHATIF.md` was corrected;
- the first query of S06 in `REPRODUCE.md` also counted 2 FK to another table; the run of the section by Louca showed it, and the filter was corrected;
- S06 first missed 9 text columns that point to the catalogues without a declared FK (step 1.4, group 5b), and their 14 values in the seed database; S01 did not count the 7 lines of `MAssetGroup.java` itself. Both were raised by a review of the step by another model, then checked by Louca with a query on the dictionary and by the model in the code, before the scenarios, the README and `REPRODUCE.md` were corrected.

## 4.1 Schema quality
 
### `04-quality-assessment/schema_quality.md` and section 4.1 of `REPRODUCE.md`
 
| | |
|---|---|
| Model | Claude Opus 5.5 (Claude) |
| Date | 30.12.2026 |
| Output | [`04-quality-assessment/schema_quality.md`](04-quality-assessment/schema_quality.md) (6 merits, 10 weaknesses, a recommendation for each weakness), drafted by the model from the READMEs and CSV files of steps 1 to 3; section 4.1 of `REPRODUCE.md` and `REPRODUCE.qmd`; the `README.md` of `04-quality-assessment/`; this entry |
| Check (by the model) | Each figure taken from a README checked in that README; the figures not given by steps 1 to 3 (technical columns, flags without `CHECK`, FK without index, columns shared by `A_ASSET_ACCT`, `A_ASSET_GROUP_ACCT` and `A_ASSET_CHANGE`, misspelled names) computed from the CSV files of step 1.3 and step 2.5; uses of `A_ACCOUNT_NUMBER_ACCT` and `A_TIP_FINANTARE` checked in the code |
| Check (by Louca) | The block of section 4.1 of `REPRODUCE.md` run on his machine, with the expected output; 4 pieces of evidence checked at random in the CSV files and the code (primary key of `A_ASSET_INFO_OTH`, 108 implicit FK, status of the columns of the LSS, `int getConventionType()`); the file read and discussed before being kept |
| Check (by the group) | review of the file |
 
**Why we used an AI for this step.** The material of step 4.1 already existed in the results of steps 1 to 3; the work was to gather it, to count the few figures that were missing, and to write each finding with its evidence and a recommendation. The model did the gathering and the first draft; the findings, the evidence and the recommendations were then read and checked by the group.

## 4.2 Access code quality

### `04-quality-assessment/access_code_quality.md`

| | |
|---|---|
| Model | Claude Opus 5.6 (plan), Claude Opus 5.6 in Claude Code (first draft) |
| Date | 01.01.2027 |
| Output | The structure and a first draft of the file |
| Check (by Florian) | The draft was then rewritten by Florian |