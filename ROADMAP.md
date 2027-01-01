# Roadmap — Projet INFOM218 : reverse engineering d'ADempiere

**Groupe 4** : Louca Mathieu, Nathan Lambrechts, Florian Stormacq

| | |
|---|---|
| Application | [ADempiere](https://github.com/adempiere/adempiere), branche `develop` |
| Commit analysé | `4ae098fd18065f1a658ff56de3b90e63aabfecb2` |
| Sous-ensemble | Gestion des immobilisations : 22 tables, validé le 2 novembre 2026 |
| Exigence du prof | Pour chaque table retenue, indiquer d'où elle provient (code source, migrations…) et décrire une démarche **reproductible** |

> **Périmètre revu le 02.12.2026 d'après l'énoncé complet** (*Database Reverse Engineering and Assessment for Java Applications*, WebCampus). Chaque étape commence par ce que l'énoncé demande (**Énoncé**). Ce qui va au-delà est marqué *(facultatif)* : on ne le fait que s'il reste du temps. Rien n'a été supprimé, pour que chacun voie ce qui a changé.
>
> **Priorités données par le prof** (présentation du projet, 20.10.2026) : « le cœur du projet, c'est de **trouver des requêtes**, de trouver éventuellement des **clés étrangères**, et d'avoir un **regard critique** sur la façon dont le système est construit, dans son schéma et ses requêtes ». Il préfère qu'on s'investisse dans les **étapes 2 et 3** ; passer moins de temps sur la conceptualisation « n'est pas grave ». Les LLM sont permis, à condition de documenter la démarche, de **vérifier chaque résultat** et de tenir compte de leur **non-déterminisme**. Revu le même jour avec les notes de cours : chaque étape indique les cours de référence et ce qu'ils impliquent.

---

## Sommaire

- [Jalons](#jalons)
- [Phase 0 : mise en place](#phase-0--mise-en-place)
- [Étape 1 : schémas PS, LS, CS et clés étrangères](#étape-1--schémas-ps-ls-cs-et-clés-étrangères)
- [Étape 2 : localiser et analyser les accès à la base](#étape-2--localiser-et-analyser-les-accès-à-la-base)
- [Étape 3 : analyse what-if](#étape-3--analyse-what-if)
- [Étape 4 : évaluation de la qualité](#étape-4--évaluation-de-la-qualité)
- [Bonus](#bonus)
- [Livrables finaux](#livrables-finaux)
- [Répartition proposée](#répartition-proposée)
- [Pièges connus](#pièges-connus)

---

## Jalons

| Date | Jalon | Objectif du groupe |
|---|---|---|
| 24 novembre 2026 | **Checkpoint** | Étape 1 bien avancée, SQLInspect opérationnel, blocages identifiés |
| Fin novembre | — | Étape 1 terminée, étape 2 entamée |
| Mi-décembre | — | Étapes 2 et 3 terminées |
| Fin décembre | — | Étape 4, bonus, rédaction du rapport |
| Janvier 2027 (date à confirmer) | **Oral et remise** | Rapport PDF et lien de la repo envoyés à `maxime.derycke@unamur.be`, objet `INFOM218 project report - group 4` |

> La note du cours compte pour 40 % le projet et 60 % l'oral individuel, avec un minimum de 10/20 à l'oral. Chaque membre doit maîtriser **toutes** les étapes.

---

## Phase 0 : mise en place

- [x] Créer la repo et figer ADempiere comme submodule sur `4ae098f`
- [x] Mettre en place l'arborescence :

```
database-scope/
  studied-tables.txt         # les 22 tables, regroupées par sous-domaine

tools/                       # scripts d'extraction, d'inférence, de statistiques…

01-schema-reconstruction/
  physical-schema/           # schéma physique
  foreign-key-inference/     # inférence des FK, precision/recall
  logical-schema/            # schéma logique
  conceptual-schema/         # schéma conceptuel

02-access-analysis/
  sqlinspect-results/
    raw/                     # sorties brutes de SQLInspect
    filtered/                # sorties restreintes aux 22 tables
  other-accesses/            # accès non vus par SQLInspect (ORM PO, API Query, helpers JDBC…)
  statistics/                # statistiques et graphiques
  logical-subschema/         # schéma logique utilisé (LSS)

03-what-if-analysis/         # un fichier par scénario

04-quality-assessment/       # mérites, défauts et recommandations (schéma et code d'accès)

bonus-version-evolution/     # bonus A : comparaison entre trois versions d'ADempiere

report/                      # sources du rapport PDF et des slides

target/                      # code source d'ADempiere (submodule, lecture seule)
workspace/                   # workspace Eclipse pour SQLInspect (ignoré par Git)
```

- [ ] Un `README.md` par dossier : ce qu'il contient, et la commande pour le régénérer *(au 01.01.2027, il reste « Not implemented yet » dans `database-scope/`, `bonus-version-evolution/` et `report/`, ce dernier étant écrit dans la PR #11)*
- [ ] Convenir des conventions : noms de tables en MAJUSCULES, CSV séparés par `,`, encodage UTF-8
- [x] Installer les outils : Python 3, `cloc`, Docker (pour SQLInspect), DB-Main ou un outil de diagramme, éventuellement PostgreSQL via Docker
  - [x] Docker et SQLInspect, uv et Python (`pyproject.toml`, `uv.lock`), `cloc`
  - [x] DB-Main ou outil de diagramme, PostgreSQL éventuel : DB-Main 11.0.2 (import testé, voir 1.3), PostgreSQL 15 via Docker (`tools/physical_schema/restore_dump.sh`)

---

## Étape 1 : schémas PS, LS, CS et clés étrangères

> Cours de référence : 1 (*Introduction to DBRE* : extraction physique, extraction logique, conceptualisation ; techniques d'analyse du schéma, des données et des requêtes), 2 (*Dynamic Analysis for DBRE* : heuristiques de FK, precision et recall) et 5 (*Foreign Key Conceptualization* : patterns de FK)
>
> **Énoncé :** brève présentation du projet ; PS → LS (éventuellement enrichi) → CS. Comme le schéma a des FK explicites : (1) dans quelle mesure on peut les inférer depuis le PS **ou** depuis les requêtes (precision et recall), (2) s'il existe des FK implicites. Sorties : brève description du PS, résultats de l'analyse du schéma et des requêtes (FK implicites), les schémas PS, LS et CS.

### 1.1 Présenter l'application

> **Avancement déduit, à confirmer par Nathan.** Les cases ci-dessous sont cochées d'après le contenu de [`application-overview/README.md`](01-schema-reconstruction/application-overview/README.md) (commit `7a5cc07`). Les commandes de la 1.1 listées dans [`REPRODUCE.md`](REPRODUCE.md#11-application-overview), d'abord reconstituées à partir de ce README, ont été **vérifiées le 08.12.2026** par le rendu complet de `REPRODUCE.qmd` (cloc 2.12, checkout propre, tri en `LC_ALL=C`) : chiffres Java inchangés ; total toutes langues 6 012 067 et module asset 9 601 (les premiers chiffres comptaient des fichiers locaux hors submodule).

- [x] Décrire ADempiere en un paragraphe : un ERP open source, issu d'un fork de Compiere
- [x] Mesurer la taille du code : `cloc target/`, avec un tableau par langage
- [x] Décrire la structure : modules `base/`, `org.adempiere.asset/`, `client/`, `zkwebui/`, `migration/`, `db/`, `data/`…
- [x] Expliquer le fonctionnement du **dictionnaire applicatif** :
  - `AD_Table` et `AD_Column` décrivent le schéma ;
  - les classes `X_*` et `I_*` sont générées à partir de ce dictionnaire, dans `base/src/org/adempiere/core/domains/models/` ;
  - les classes `M*` contiennent la logique métier.
- [x] Situer le domaine des immobilisations : quels modules et quels packages le concernent ? (138 fichiers Java, `asset_related_files.txt`)

### 1.2 Identifier la source du schéma physique

> Non demandé par l'énoncé, mais répond à l'exigence du prof (origine des tables, démarche reproductible). Cases cochées d'après la section *Source and origin of the physical schema* du [README](01-schema-reconstruction/physical-schema/README.md) et [`REPRODUCE.md`](REPRODUCE.md#12-source-of-the-physical-schema) 1.2.

- [x] Choisir une source de référence et **justifier** ce choix : le dump seed PostgreSQL (`data/seed/Adempiere_pg.jar`), d'où proviennent les 22 tables
- [x] Vérifier que le dump est à jour au commit analysé : aucune des 18 migrations postérieures ne touche les 22 tables (`tools/physical_schema/scan_migrations.py`)
- [x] Comparer les colonnes avec les interfaces Java : 710 dans `I_A_*.java`, 704 en base, 6 colonnes virtuelles
- [x] Documenter les écarts entre sources (migrations 979/980, `db/ddlutils` pour `A_ASSET_INFO_OTH`) : observations pour l'étape 4
- [x] *(facultatif)* Inventorier toutes les sources candidates (`db/ddlutils/model/*.xml`, `db/database/Create/Adempiere.sql`, `migration/`) et vérifier, pour chacune des 22 tables, si chaque source la contient : `table_sources.csv` et `column_counts.csv` (dump et `I_*.java` 22/22, DDLUtils 19/22, `Adempiere.sql` 8/22)
- [x] *(facultatif)* Retracer, table par table, les migrations qui la créent ou la modifient : `table_origin.csv` (8 tables du schéma initial, 11 créées en 3.5.1, 3 en 3.8.0)
- [x] Rendre ces 3 CSV reproductibles : [`REPRODUCE.md`](REPRODUCE.md#f-inventory-of-the-sources-and-origin-of-each-table) 1.2 (f), commandes de Nathan. Le nombre de scripts `ALTER TABLE` de 6 tables a été corrigé ([issue #6](https://github.com/fstormacq/Master2-EIS/issues/6))

**Livrable :** la section *Source and origin of the physical schema* de `01-schema-reconstruction/physical-schema/README.md`

### 1.3 Extraire le schéma physique (PS)

> Plan détaillé : [`ROADMAP_PS.md`](01-schema-reconstruction/physical-schema/ROADMAP_PS.md). Commandes : [`REPRODUCE.md`](REPRODUCE.md#13-physical-schema-extraction).

- [x] Écrire un script `tools/…` qui extrait, pour les 22 tables (`tools/physical_schema/restore_dump.sh`, puis `tools/physical_schema/extract_ps.py`) :
  - tables et colonnes (type, nullabilité, valeur par défaut) ;
  - clés primaires et contraintes `UNIQUE` ;
  - contraintes `CHECK` ;
  - index ;
  - FK déclarées.
- [x] Produire les fichiers `columns.csv`, `primary_keys.csv`, `foreign_keys.csv`, `indexes.csv`, `check_constraints.csv` et le DDL pour DB-Main (`ps_dbmain.sql`, `ps_dbmain_nofk.sql`, `ps_dbmain_with_stubs.sql`, `ps_dbmain_test_a_asset.sql`, `ps_dbmain_import.sql`), à la place du `ps.sql` prévu
- [x] Rédiger une brève description du PS : nombre de tables, de colonnes et de FK (internes et externes au sous-ensemble), types utilisés, conventions de nommage (section *Physical schema (PS)* du [README](01-schema-reconstruction/physical-schema/README.md))
- [x] Mettre de côté `foreign_keys.csv` : c'est la **vérité terrain** pour la section 1.4 (96 FK, dont 36 internes, colonne `internal`)
- [x] Tester l'import dans DB-Main 11.0.2 (Nathan). `ps_dbmain_test_a_asset.sql` est importé le 02.12.2026. `ps_dbmain.sql` perdait 5 tables, à cause de la colonne `TEXT` ; avec `ps_dbmain_import.sql` (`"TEXT"` entre guillemets, 17.12.2026), les 22 tables sont complètes et les 36 FK liées
- [x] Décider du traitement des FK externes : 36 FK internes dans le DDL principal, les 96 dans `ps_dbmain_with_stubs.sql`
- [ ] Décider du traitement des `CHECK` : noter ce que DB-Main en fait. Constaté aussi à l'import : les `TIMESTAMP` apparaissent en `num (6)`

> **Anomalie trouvée, à reprendre en 1.4, 1.5 et 4** : la PK de `A_ASSET_INFO_OTH` est `AD_CLIENT_ID`, pas `A_ASSET_INFO_OTH_ID` (au plus une ligne par client). Origine : migration `186_fixedAssetsIntegration.sql`. Détails dans le [README](01-schema-reconstruction/physical-schema/README.md).

### 1.4 Inférer les clés étrangères

Le schéma déclare des FK explicites. Il faut donc :
1. évaluer dans quelle mesure on peut les **retrouver** en faisant comme si elles n'existaient pas ;
2. découvrir les FK **implicites**.

> **Avancement (17.12.2026)** : terminée par Louca, voir le [README](01-schema-reconstruction/foreign-key-inference/README.md) et [`REPRODUCE.md`](REPRODUCE.md#14-foreign-key-inference). Sur les 36 FK internes, H1b (H1 + noms de rôle) atteint 0,88 de precision et 1,00 de recall ; sur les 96 FK, 0,62 et 0,95. H1b+H4 retrouve les 96 FK. **108 FK implicites confirmées** (`implicit_fks.csv`), 24 probables. La proposition de simplification du 02.12.2026 est tranchée : H4 est faite, H3 et Jaro-Winkler sont écartées. Reste : ajouter les FK implicites au schéma enrichi (1.5).

- [x] **Heuristique H1, par le nom** : une colonne `X_ID` est candidate vers la PK de la table `X`. C'est l'analyse de schéma du cours 2 : la cible est une PK, le type est le même (H2), les noms se ressemblent
  - [ ] *(facultatif)* Similarité de noms graduée (Jaro-Winkler, comme dans le cours 2) et courbe precision/recall selon le seuil *(écartée le 02.12.2026, voir [`ROADMAP_FK.md`](01-schema-reconstruction/foreign-key-inference/ROADMAP_FK.md))*
  - [x] Gérer les cas particuliers : préfixes, alias comme `A_Parent_Asset_ID`, colonnes `*_Acct`, auto-références
- [x] **Heuristique H2, par le type** : la colonne doit avoir le même type que la PK cible
- [ ] *(facultatif, non fait : voir les Limits du README de la 1.4)* **Heuristique H3, par les requêtes** : extraire les conditions de jointure (`a.col = b.col`) du SQL trouvé à l'étape 2 (analyse de requêtes, cours 1 et 2)
- [x] *(facultatif)* **Heuristique H4, par le dictionnaire** : `AD_Column.AD_Reference_ID` ∈ {Table, TableDir, Search} combiné à `AD_Reference_Value_ID`. Ces données sont dans le dump seed.
- [x] Pour chaque heuristique, puis pour leurs combinaisons, calculer :
  - **Precision** = FK correctement inférées / FK inférées
  - **Recall** = FK correctement inférées / FK déclarées
  - pour H3, donner aussi le recall sur les FK **potentiellement détectables** (celles dont les deux tables apparaissent dans les requêtes trouvées), comme dans le cours 2 : une FK que rien n'exerce ne peut pas être trouvée par les requêtes
- [x] Analyser les faux positifs et faux négatifs : pourquoi l'heuristique se trompe-t-elle ? (quelques exemples commentés suffisent)
- [x] Lister les **FK implicites**, c'est-à-dire inférées avec confiance mais non déclarées. Pistes à examiner :
  - [x] les tables `A_ASSET_INFO_*` → `A_ASSET` ;
  - [x] `AD_CLIENT_ID` et `AD_ORG_ID`, présentes dans toutes les tables ;
  - [x] les colonnes `*_ID` sans contrainte.
- [x] *(facultatif)* Confirmer les FK implicites candidates par **analyse des données** (cours 1) : requête d'inclusion sur la base restaurée (`ps-check`), valeurs orphelines comprises (pattern « 99 % correct » du cours 5). Colonnes `n_rows`, `n_values` et `n_orphans` de `implicit_candidates.csv` ; portée limitée, car 17 des 22 tables sont vides dans le seed
- [x] Ajouter les FK implicites au schéma enrichi

**Livrables :** `01-schema-reconstruction/foreign-key-inference/` (script, candidats, matrice de confusion, tableau precision/recall, liste des FK implicites)

### 1.5 Schéma logique (LS)

- [x] Partir du PS, ajouter les FK implicites et les identifiants secondaires
- [x] Retirer les constructions physiques (index) : le LS ne garde que les tables, colonnes, identifiants et FK (cours 5)
- [x] Ajouter les 6 colonnes virtuelles (dans `I_*.java` mais pas en base, voir 1.2) ou justifier leur absence. La comparaison `I_*.java` ↔ base de la 1.2 est une **analyse du mapping ORM ↔ base** (cours 1) : la citer comme telle
- [x] Repérer les colonnes « techniques » communes à toutes les tables (`AD_Client_ID`, `AD_Org_ID`, `IsActive`, `Created`, `CreatedBy`, `Updated`, `UpdatedBy`, `UUID`) et décider comment les représenter
- [ ] *(facultatif)* Enrichir avec ce que révèle le code : domaines de valeurs (listes de référence), contraintes métier dans les classes `M*`
- [x] Dessiner le LS en notation GER (DB-Main) ou à défaut avec un outil équivalent, et exporter en PNG/SVG

### 1.6 Schéma conceptuel (CS)

> Le prof : la conceptualisation n'est pas le cœur du projet. Rester sobre, mais montrer qu'on comprend finement au moins une partie du schéma.

- [x] Abstraire le LS en entités, relations et attributs *(volontairement sobre : pas de sous-types ni de regroupement par domaine)* :
  - remplacer les FK par des types de relations ;
  - identifier les relations 1-1, par exemple entre `ASSET` et chaque fiche `INFO_*` ;
  - repérer les sous-types possibles ;
  - traiter les tables `_ACCT` (une ligne par schéma comptable) ;
  - séparer ce qui relève de la classification, des mouvements et de l'amortissement.
- [x] Interpréter les FK notables avec le **catalogue de patterns du cours 5** : fiches `A_ASSET_INFO_*` (1-1 ? identifiante ?), référence réflexive (ne pas lui inventer de sens sans preuve dans le code ou les données), tables `_ACCT`, PK anormale de `A_ASSET_INFO_OTH`
- [x] Documenter les principales décisions d'abstraction (transformation appliquée et justification)
- [x] Dessiner le CS

**Livrables de l'étape 1 :** description de l'application, PS, analyse des FK, LS, CS

> **Pour le checkpoint :** sections 1.1 à 1.4 terminées, brouillons du LS et du CS.

---

## Étape 2 : localiser et analyser les accès à la base

> Cours de référence : 1 (requêtes dynamiques et ORM comme défis du DBRE), 2 (*Dynamic Analysis for DBRE*), 3 (épisode DAHLIA+ : extraction statique des requêtes JDBC et ORM, tables et colonnes accédées, precision et recall de l'extraction) et la présentation de SQLInspect
>
> **Énoncé :** localiser et analyser les requêtes (SQLInspect, LLM ou tout autre outil). Sorties : (1) explication **détaillée** du processus et des outils ; (2) la liste des emplacements d'accès, y compris les accès JDBC « (potentiellement) » non détectés, dans un format structuré, avec **au moins** le fichier et la ligne de début et de fin **ou la ligne de l'appel**, en séparant ce qu'a trouvé SQLInspect du reste ; (3) des statistiques commentées (type, complexité, répartition dans le code) ; (4) le LSS. L'énoncé n'impose ni un outil par mécanisme, ni un parseur, ni l'exhaustivité.

### 2.1 SQLInspect

- [x] **À commencer immédiatement** : c'est le poste le plus susceptible de bloquer
- [x] Installer SQLInspect en ligne de commande : image Docker `linux/amd64` (`docker/sqlinspect/`, wrapper `tools/sqlinspect/sqlinspect.sh`), portable Linux / macOS (ARM émulé) / Windows
- [x] Le lancer sur `target/`, en commençant par les modules pertinents : `base/`, `org.adempiere.asset/` (runs `asset` : 8 hotspots ; `base` : 620 hotspots, 633 requêtes)
  - [ ] *(facultatif)* Sur d'autres modules (`client/`, `zkwebui/`…) : couverts par le script de la 2.2, qui parcourt tout `target/`
  - [x] Relancer avec `-schema` maintenant que le DDL de la 1.3 est prêt (`ps_dbmain.sql`), pour remplir `*-taa.xml` : DDL vérifié par `tools/physical_schema/check_ddl.py` (22 tables, toutes les colonnes et PK), runs `raw/asset-schema/` et `raw/base-schema/` (`run_sqlinspect_*.sh --schema`). Mêmes hotspots et requêtes ; `*-taa.xml` ne relie **aucune** requête du code aux 22 tables (il liste aussi les 22 `CREATE TABLE` du schéma)
- [x] Filtrer les résultats sur les requêtes qui touchent les 22 tables (`tools/sqlinspect/sqlinspect_summary.py`, `filtered/`) : **aucune requête** ne touche les 22 tables, 598/633 requêtes de `base` sont `{{na}}` (voir [`02-access-analysis/README.md`](02-access-analysis/README.md))
- [x] Sauvegarder les sorties brutes dans `02-access-analysis/sqlinspect-results/raw/` (un sous-dossier par run : `asset/`, `base/`)
- [x] Documenter la commande exacte, la version de l'outil et les éventuels problèmes rencontrés : `tools/sqlinspect/run_sqlinspect_*.sh`, [`REPRODUCE.md`](REPRODUCE.md#21-sqlinspect), [`SQLINSPECT_OUTPUTS.md`](02-access-analysis/sqlinspect-results/SQLINSPECT_OUTPUTS.md), analyse et limites dans [`02-access-analysis/README.md`](02-access-analysis/README.md)

### 2.2 Accès non détectés par SQLInspect

ADempiere passe majoritairement par des mécanismes que SQLInspect ne voit pas ou voit mal. Ordre de grandeur mesuré par `grep` dans `target/` (02.12.2026) : environ 23 appels `new Query` sur une table `A_*`, 49 constructeurs `new MAsset…`/`MDepreciation…`/`X_A_…`, 26 littéraux SQL `FROM/UPDATE/INTO/JOIN A_…` dans 14 fichiers, 17 lignes de `Views.sql`. Soit **une centaine d'accès**, sans compter les getters et setters.

> **Avancement (08.12.2026)** : terminée (PR #3). **152 candidats** dans [`candidates.csv`](02-access-analysis/other-accesses/candidates.csv) (100 `PO`, 29 `QUERY_API`, 20 `SQL`, 3 `JDBC_HELPER`), **134 accès** après relecture et correction du 30.12.2026 dans [`accesses_other.csv`](02-access-analysis/other-accesses/accesses_other.csv), précision de 20/20 sur l'échantillon. Il ne reste que des points facultatifs.

Mécanismes à couvrir :

- [x] **API `Query`** : `new Query(ctx, I_A_Asset.Table_Name, whereClause, trxName)`. La table est passée en paramètre, souvent par une constante (29 candidats)
- [x] **ORM `PO`** : constructeurs `new MAsset(ctx, id, trxName)`, `save()`, `saveEx()`, `delete()` (100 candidats ; `save*()` noté `SAVE` = `INSERT` ou `UPDATE`, non décidable statiquement)
- [x] **Helpers JDBC** : `DB.getSQLValue*`, `DB.executeUpdate*`, `DB.prepareStatement`, `DB.getKeyNamePairs`… (3 candidats ; les autres appels `DB.*` avec SQL sont classés `SQL`)
- [x] **SQL en littéral ou concaténé** dans le code Java (`StringBuilder`, `+`) (20 candidats)
- [x] **Hors Java** : vues SQL : 4 vues PostgreSQL (`db/ddlutils/postgresql/views/`) lisent nos tables : `RV_ASSET_CUSTOMER`, `RV_ASSET_DELIVERY`, `RV_ASSET_SUMMONTH` (`A_ASSET`, `A_ASSET_DELIVERY`) et `RV_UNPOSTED` (`A_ASSET_ADDITION`). **Hors inventaire** : ce sont des objets du schéma, pas des accès du code (dit dans le README). Les jointures `A_Asset_ID` servent de preuve pour H3 (1.4)
- [ ] *(facultatif)* rapports Jasper, processus définis dans le dictionnaire

Démarche (environ 1 jour) :
- [x] **Un seul script** de candidats (`tools/access_detection/find_accesses.py`, regex simples, bibliothèque standard) qui parcourt **tout** `target/`, ce qui couvre aussi `client/`, `zkwebui/`… sans relancer SQLInspect. Il écrit une ligne par candidat : fichier, **ligne de l'appel**, mécanisme, extrait de code, et `operation`/`tables` quand une règle simple suffit (`new Query` → `SELECT`, `saveEx` → `SAVE`, constante `I_A_*.Table_Name` → table). `candidates.csv` est régénéré à chaque run : les corrections manuelles vont dans `accesses_other.csv` (2.3), jamais dans `candidates.csv`
- [x] Compléter à la main les `operation` manquantes : les 13 lignes sans opération sont des constructeurs `PO`, chacun vérifié à la main et retiré (un constructeur n'est pas un accès, l'accès est le `save`, déjà listé) ; la requête découpée de `MIssueProject.java:132-133` fusionnée en une ligne ; 138 accès dans `accesses_other.csv`. Détail et commandes : [`REPRODUCE.md`](REPRODUCE.md#from-candidates-to-accesses_othercsv)
- [x] Vérifier un échantillon à la main et estimer la **précision** du script : **20/20** corrects, aucun faux positif ([`sample_review.md`](02-access-analysis/other-accesses/sample_review.md)). Le **recall** n'est pas mesurable sans oracle (le cours 3 utilisait des tests exécutés) : le dire comme limite, ou l'estimer avec un LLM (A5, facultatif)
- [x] Rédiger [`other-accesses/README.md`](02-access-analysis/other-accesses/README.md) (démarche, règles de relecture, résultats, précision, limites) et justifier l'approche par le cours 3 : un accès ORM **compte comme une requête**, et sa table se déduit du mapping classe → table (`MAsset` → `A_ASSET`)
- [x] Documenter la commande dans [`REPRODUCE.md`](REPRODUCE.md#22-accesses-not-detected-by-sqlinspect)
- [ ] *(facultatif)* Analyse dynamique (cours 2) : traces SQL ou logs PostgreSQL en faisant tourner ADempiere. Lourd ; à citer comme piste et comme limite de l'analyse statique
- [ ] *(facultatif)* un script par mécanisme, ligne de fin (`end_line`), résolution automatique des `StringBuilder`, typage des variables pour savoir sur quel objet porte `saveEx()`, parseur Java (JavaParser)

### 2.3 Inventaire structuré des accès

- [x] Définir un format commun (colonnes retenues : `file,line,mechanism,operation,tables,snippet,detected_by,note` ; pas de `columns`, déterminées en 2.5), CSV ou JSON, par exemple :

| Champ | Exemple |
|---|---|
| `file` | `base/src/org/compiere/model/MAsset.java` |
| `line` (ligne de l'appel ; l'énoncé accepte la ligne de l'appel à la place du début et de la fin) | `412` |
| `mechanism` | `SQL` / `QUERY_API` / `PO` / `JDBC_HELPER` |
| `operation` | `SELECT` / `INSERT` / `UPDATE` / `DELETE` |
| `tables` | `A_ASSET;A_ASSET_GROUP` |
| `columns` *(facultatif : les colonnes utilisées pour le LSS sont déterminées en 2.5)* | `A_ASSET.A_ASSET_ID;…` |
| `detected_by` | `SQLInspect` / `script:<nom>` / `manual` / `LLM` |

- [x] Créer **deux fichiers séparés** (`tools/sqlinspect/make_inventory.py` pour le premier), comme exigé par l'énoncé :
  - `accesses_sqlinspect.csv` (`sqlinspect-results/`, 641 requêtes, 0 dans le périmètre)
  - `accesses_other.csv` (`other-accesses/`, 134 accès)
- [ ] *(facultatif)* Dédupliquer les accès communs aux deux sources. Les fichiers sont séparés par source, et SQLInspect ne trouve aucun accès aux 22 tables : en pratique, rien à dédupliquer
- [x] Décider si `accesses_sqlinspect.csv` contient toutes les requêtes de SQLInspect ou seulement celles du périmètre (décision : toutes, avec une colonne `in_scope`, sinon le fichier serait vide)

### 2.4 Statistiques commentées

> **Avancement (17.12.2026)** : statistiques faites par Florian, voir le [README](02-access-analysis/statistics/README.md) et [`REPRODUCE.md`](REPRODUCE.md#24-statistics) (`tools/statistics/access_stats.py`). 134 accès dans 35 fichiers, dont 64 % par l'ORM (`PO`) et 95 % dans `org.adempiere.asset` ; `A_ASSET` en reçoit 24 %, les 5 tables `A_ASSET_INFO_*` aucun. Restent deux points partiels : les colonnes et les vues.

- [x] Répartition par type d'opération (SELECT, INSERT, UPDATE, DELETE…) : figure F1 (59 `SELECT`, 64 `SAVE`, 8 `UPDATE`, 3 `DELETE`)
- [x] Répartition par mécanisme (SQL brut vs ORM vs API Query) : figure F1
- [x] Répartition dans le code : par module, par package, par classe : figure F3 et tableaux T2
- [x] Tables et colonnes les plus accédées : figure F2 pour les tables, README de `logical-subschema/` pour les colonnes (mesurées avec la 2.5)
- [ ] Complexité des requêtes : nombre de jointures, sous-requêtes, agrégats, requêtes dynamiques (sur le SQL disponible : littéraux, `whereClause` de `Query`, vues) *(fait sur l'extrait de code des 48 accès `SQL` et `QUERY_API`, tableau T1 ; les vues et le contenu des `whereClause` passées en variable ne sont pas mesurés)*
- [x] 3 à 4 graphiques (opérations, mécanismes, répartition par classe ou package, tables les plus accédées), avec un **commentaire pour chacun** : que révèle-t-il du système ? Le reste en tableaux
- [x] Comparer SQLInspect aux autres méthodes : qu'est-ce que chacune détecte ou rate ? (un paragraphe ; le prof a cité cette comparaison comme un plus)

### 2.5 Schéma logique utilisé (LSS)

- [x] Fixer la règle « une colonne est utilisée si… » (un getter ou setter de `X_A_*` appelé suffit-il ?) et la justifier : README de `logical-subschema/`
- [x] Déterminer les colonnes utilisées avec un petit script (`tools/column_usage/column_usage.py`) : pour chaque colonne des 22 tables, chercher dans le code son nom dans du SQL, `getX`/`setX` et `COLUMNNAME_X`. Plus simple et plus fiable que de déduire les colonnes accès par accès
- [x] Retirer du LS les tables et colonnes jamais accédées : 5 tables et 249 colonnes retirées, SQL dans `lss_dbmain_import.sql`
- [ ] Produire le LSS sous forme de diagramme, avec la liste des éléments retirés *(liste faite, dans le README de `logical-subschema/` ; il reste le diagramme DB-Main, demandé à Nathan dans la PR #8)*
- [x] Chiffrer la proportion du LS réellement utilisée (le prof a cité ce chiffre comme particulièrement intéressant) : 455 colonnes sur 704 (64,6 %), 17 tables sur 22
- [x] Vérifier un échantillon de `column_usages.csv`, comme en 2.2 : **18/20** ([`sample_review.md`](02-access-analysis/logical-subschema/sample_review.md))

### 2.6 Usage d'un LLM (facultatif)

> **En cours (17.12.2026)** : prompts et script de lancement sur la branche `step-2.6-llm-check`, pas encore de résultats.

- [ ] Documenter le modèle, les prompts et les dates d'exécution
- [ ] Vérifier **chaque** résultat dans le code source
- [ ] **Si un LLM sert à détecter des accès** : le lancer plusieurs fois et noter les divergences. Le prof insiste sur le non-déterminisme ; c'est alors une partie de la méthode, pas un bonus. Sans objet si le LLM ne sert qu'à écrire ou relire du code

**Livrables de l'étape 2 :** processus et outils documentés, deux inventaires structurés, statistiques commentées, LSS

---

## Étape 3 : analyse what-if

> Cours de référence : 6 (*Data-Intensive System Evolution using Transformation* : analyse d'impact, modifications conceptuelles / logiques / physiques, classes S+ / S- / S=, co-transformations) et 7 (*… using Generation* : une couche générée entre le programme et la base absorbe une partie des changements)
>
> **Énoncé :** au moins 10 scénarios d'évolution du **schéma physique utilisé (PSS)**, c'est-à-dire la partie du PS qui correspond au LSS de la 2.5. Pour chacun : description complète et impact sur les programmes (quels fragments de code changer : classes, méthodes, lignes) pour garder la cohérence.

> **Avancement (01.01.2027)** : préparation terminée, **7 scénarios écrits** (S01 à S06, et S11 facultatif) par Louca, avec le tableau récapitulatif et les constats dans le [README](03-what-if-analysis/README.md) (PR #9). Chiffres de S01 et S04 mis à jour avec l'inventaire corrigé de la 2.2. Restent S07 à S10 (Nathan).

### 3.1 Préparation

- [x] Écrire un petit script d'**analyse d'impact** (celui de la 2.5, avec une table ou une colonne en argument) : pour une table ou une colonne, il cherche dans le code son nom (SQL), `getX`/`setX`, `COLUMNNAME_X` et `I_X.Table_Name`, et s'appuie sur l'inventaire de l'étape 2. Pas d'outil générique
- [x] Choisir des scénarios sur des tables et colonnes **du LSS** : sur un élément jamais utilisé, l'impact est nul et le scénario n'apprend rien
- [x] Varier les niveaux et les classes (le prof veut des scénarios variés). Une modification **physique** (ajout d'un index) ne change aucune requête (cours 6) : au plus un scénario pour le montrer
- [ ] On **prépare** l'évolution, on ne la réalise pas (le prof). *(facultatif)* Demander à un LLM le code adapté pour un scénario et juger le résultat
- [x] Définir un gabarit commun, `03-what-if-analysis/TEMPLATE.md`

### 3.2 Scénarios (au moins 10, variés)

- [x] S01 : renommer une table
- [x] S02 : renommer une colonne très utilisée (par exemple `A_ASSET.A_ASSET_GROUP_ID`)
- [x] S03 : supprimer une colonne
- [x] S04 : ajouter une colonne `NOT NULL`
- [x] S05 : changer le type d'une colonne (précision numérique, longueur de `varchar`)
- [x] S06 : fusionner `A_DEPRECIATION`, `A_DEPRECIATION_METHOD` et `A_DEPRECIATION_CONVENTION`
- [ ] S07 : découper une table (par exemple séparer la localisation de `A_ASSET`)
- [ ] S08 : transformer une relation 1-N en N-N (table de liaison)
- [ ] S09 : supprimer une table (par exemple `A_ASSET_TYPE`)
- [ ] S10 : déclarer une FK implicite, ou rendre une colonne obligatoire
- [x] (optionnel) S11 : ajouter un index sur `A_ASSET.A_ASSET_GROUP_ID` (physique)
- [ ] (optionnel) S12 : fusionner les `A_ASSET_INFO_*` dans `A_ASSET` (hors PSS)

### 3.3 Contenu de chaque scénario

- [ ] Description précise de la modification (DDL avant et après)
- [ ] Niveau de la modification : conceptuel, logique ou physique (cours 6)
- [ ] Classe sémantique : S+, S- ou S=
- [ ] *(facultatif, une phrase au maximum)* Impact sur les données : migration nécessaire, perte d'information éventuelle
- [ ] **Impact sur le code** : liste des fichiers, classes, méthodes et lignes concernés, issue de l'inventaire
- [ ] Impact sur les artefacts générés et le dictionnaire : `X_*`, `I_*`, `AD_Column`, migrations, vues (une ligne : dans ADempiere, c'est souvent l'impact principal)
- [ ] Adaptations nécessaires pour garder la cohérence, si c'est possible
- [ ] Propagation automatisable ? Une ligne : une co-transformation n'existe que pour S= (cours 6) ; pour S+ et S-, adaptation à la main
- [ ] Rôle de la couche générée (cours 7) : les `X_*`/`I_*` sont générés à partir du dictionnaire ; un changement passe par le dictionnaire et la régénération, et le compilateur signale une partie du code touché, mais pas le SQL en chaîne de caractères

**Livrable de l'étape 3 :** un fichier par scénario, plus un tableau récapitulatif (scénario, classe, nombre de fichiers et de lignes impactés, difficulté)

---

## Étape 4 : évaluation de la qualité

> **Énoncé :** liste documentée des mérites et des défauts (1) du schéma et (2) du code d'accès, et pour chaque (type de) défaut, des recommandations concrètes.

Chaque constat doit s'appuyer sur une **preuve** tirée des étapes 1 à 3 (chiffre, exemple de code, scénario).

> **Avancement (01.01.2027)** : 4.1 faite par Louca ([`schema_quality.md`](04-quality-assessment/schema_quality.md) : 6 mérites, 10 défauts), 4.2 faite par Florian ([`access_code_quality.md`](04-quality-assessment/access_code_quality.md) : 2 mérites, 6 défauts). Chaque défaut a sa recommandation (4.3). À compléter si S07 à S10 apportent d'autres constats.

### 4.1 Schéma de la base

- [x] Mérites : conventions de nommage, PK systématiques, FK en grande partie déclarées…
- [x] Inconvénients, pistes à vérifier :
  - FK manquantes ;
  - colonnes techniques dupliquées dans toutes les tables ;
  - redondances (par exemple entre `A_ASSET_ACCT` et `A_ASSET_GROUP_ACCT`) ;
  - types peu précis ;
  - colonnes jamais utilisées (d'après le LSS) ;
  - incohérences entre les sources du schéma.

### 4.2 Code d'accès à la base

- [x] Mérites : couche persistante générée à partir du dictionnaire (cours 7), API Query…
- [x] Inconvénients, pistes à vérifier :
  - mélange de mécanismes d'accès ;
  - SQL concaténé (maintenance, risque d'injection) ;
  - dispersion des accès ;
  - couplage fort avec les noms de colonnes ;
  - coût d'évolution révélé par l'étape 3 ;
  - incohérences du mapping ORM ↔ base (cours 1) : colonnes virtuelles des `I_*`, PK de `A_ASSET_INFO_OTH` ;
  - requêtes cachées (concaténation, ORM, `DB.*`) qui empêchent l'analyse automatique et la propagation des changements (cours 6) : les 598 `{{na}}` de SQLInspect en sont une preuve.

### 4.3 Recommandations

- [x] Au moins une recommandation **concrète** par type d'inconvénient
- [ ] *(facultatif)* Les classer par priorité, selon l'effort et le gain

**Livrable de l'étape 4 :** liste documentée des mérites, des inconvénients et des recommandations

---

## Bonus

### Bonus A : évolution entre versions

> Cours de référence : 3 (*Analyzing Data-Intensive System Evolution*)
>
> **Énoncé :** au moins 3 versions (début, milieu, récente) ; évolution du schéma **et/ou** des requêtes ; commentaire sur la qualité ; description illustrée. Bonus : seulement s'il reste du temps après les étapes 1 à 4.

- [ ] Choisir 3 versions : une ancienne (3.5.x), une intermédiaire (3.8 LTS), et la version actuelle (`4ae098f`)
- [ ] Extraire le schéma des 22 tables pour chaque version (les dossiers `migration/` donnent les deltas)
- [ ] Comparer les tables et colonnes ajoutées, supprimées ou modifiées, et l'évolution des FK (comme DAHLIA, cours 3). Piège : distinguer une colonne **supprimée** d'une colonne **renommée**
- [ ] *(facultatif)* Comparer les requêtes (étape 2 relancée sur les anciennes versions) : l'énoncé dit « schéma et/ou requêtes », le schéma suffit
- [ ] Commenter l'évolution de la qualité, avec des illustrations (graphiques, diagrammes avant/après)

### Bonus B : autre périmètre

- [ ] Uniquement si l'équipe enseignante le demande : refaire l'étape 2 sur un autre projet ou un périmètre plus large

---

## Livrables finaux

### Repo GitHub (publique, documentée)

- [x] `README.md` principal : présentation, version analysée, plan de la repo, comment tout régénérer *(à tenir à jour jusqu'à la remise)*
- [ ] Tous les artefacts des étapes 1 à 4 (et des bonus)
- [ ] Documentation des outils et de l'usage des LLM
- [x] Repo **publique** et accessible à l'équipe enseignante

### Rapport PDF (concis)

- [ ] Méthodologie détaillée pour chaque étape
- [ ] Synthèse des résultats, avec **renvoi systématique** vers les fichiers de la repo
- [ ] Origine de chaque table et démarche reproductible (exigence du prof)
- [ ] Commit analysé indiqué clairement

### Présentation orale

- [ ] Slides pour 15 minutes, questions comprises
- [ ] Chaque membre prépare son oral individuel de 15 minutes sur **l'ensemble** du projet

---

## Répartition proposée

| Période | Personne A (Nathan) | Personne B (Florian) | Personne C (Louca) |
|---|---|---|---|
| → 24/11 | 1.1, 1.2, 1.3 | 2.1 (SQLInspect) | 1.4 (H1, H2, H4) |
| Fin novembre | 1.5, 1.6 | 2.2 | 1.4 (H3), précision et recall |
| Début décembre | 2.4 | 2.3, 2.5 | 3.1, scénarios S01 à S05 |
| Mi-décembre | Bonus A | Scénarios S06 à S10 | Étape 4 |
| Fin décembre | Rapport | README et relecture | Slides |
| Janvier | Révision commune de toutes les étapes pour l'oral | | |

> **Mise à jour (17.12.2026), répartition réelle :**
>
> - **Louca** a fait la 1.4 ;
> - **Nathan** est sur l'import DB-Main (1.3), puis les 1.5 et 1.6 ;
> - **Florian** a pris la 2.4 et termine l'étape 2 (2.5, et 2.6 facultative). Il prendra une grande partie du rapport et les slides.

> **Mise à jour (01.01.2027) :**
>
> - **Louca** a fait la 3.1, les scénarios S01 à S06 et S11, et la 4.1 ;
> - **Nathan** fait les scénarios S07 à S10 et le diagramme DB-Main du LSS (2.5) ;
> - **Florian** a fait la 2.5 et la 4.2, et s'occupe du premier jet du rapport (PR #11).

---

## Pièges connus

- **Le schéma n'a pas de source unique fiable** : vérifiez toujours en recoupant avec les interfaces `I_*.java`.
- **SQLInspect ne verra qu'une partie des accès**, à cause de l'ORM et de l'API Query. C'est attendu : le travail de l'étape 2.2 consiste justement à compléter.
- **Le SQL dynamique** rend la détection des tables et colonnes approximative. Documentez les limites.
- **Les tables `_ACCT`** et les colonnes `*_Acct` référencent des combinaisons comptables (`C_ValidCombination`), pas une table du même nom : attention à l'heuristique H1.
- **Une table hors sous-ensemble** peut être la cible d'une FK : distinguez les FK internes et externes dans les chiffres.
- **Reproductibilité** : chaque fichier généré doit pouvoir être reproduit par une commande documentée.
- **LLM** : non déterministe ; vérifier chaque ligne qu'il renvoie dans le code avant de la garder.
- **Ne pas en faire plus que l'énoncé** : avant d'ajouter un outil ou une analyse, vérifier qu'un livrable de l'énoncé le demande. Sinon, le marquer *(facultatif)*.
