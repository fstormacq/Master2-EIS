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