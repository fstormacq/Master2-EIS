# Roadmap : inférence des clés étrangères (étape 1.4)

Plan de travail détaillé pour la section [1.4 du ROADMAP général](../../ROADMAP.md#14-inférer-les-clés-étrangères). Premier jet rédigé avec Claude (02.12.2026) à partir des prototypes faits entre le 21.11 et le 02.12, relu et validé par Louca le 02.12.2026. Voir [`AI_USAGE.md`](../../AI_USAGE.md).

Prérequis, déjà fait (étape 1.3) : le schéma physique est extrait du dump restauré, et `foreign_keys.csv` contient les 96 FK déclarées. Voir le [README de la 1.3](../physical-schema/README.md).

---

## Objectif

La consigne demande, pour un schéma qui déclare ses FK :

1. **Évaluation** : dans quelle mesure peut-on retrouver les FK déclarées à partir du schéma physique ou des requêtes ? On les cache, on les devine avec des heuristiques, et on mesure la **précision** et le **rappel**.
2. **Découverte** : quelles FK existent sans être déclarées (**FK implicites**) ?

Les heuristiques ne lisent **jamais** les FK déclarées : elles ne servent qu'à l'évaluation.

## Livrables

| Fichier | Contenu |
|---|---|
| `tools/fk_inference/fk_infer.py` | Étapes A à D : lecture des entrées, heuristiques, évaluation, écriture des CSV |
| `candidates_<H>.csv` | FK devinées par l'heuristique H, avec la règle appliquée. **Format commun** à toutes les heuristiques, y compris H3 plus tard : `table,column,target_table,target_column,rule` |
| `details_<H>.csv` | Chaque FK devinée ou déclarée, étiquetée TP, FP ou FN, avec sa portée (interne/externe) |
| `evaluation.csv` | Pour chaque heuristique et chaque portée : devinées, déclarées, TP, FP, FN, précision, rappel |
| `implicit_candidates.csv` | Étape E : les FK devinées mais non déclarées, regroupées par famille, avec les preuves calculées automatiquement |
| `implicit_verdicts.csv` | Étape F : le verdict de chaque candidate (157 lignes : les 152 candidates et 5 FK trouvées à la main), avec son groupe d'analyse |
| `implicit_fks.csv` | Étape F : les FK implicites **confirmées** seulement (108 lignes), pour l'étape 1.5 |
| `implicit_fks_justification.md` | Étape F : la méthode, la justification de chaque verdict et les commandes pour retrouver chaque preuve |
| `README.md` | Méthode, résultats, analyse des erreurs, FK implicites |

Tous dans `01-schema-reconstruction/foreign-key-inference/`, sauf le script.

## Décisions (validées par Louca le 02.12.2026)

- [x] **Portée de l'évaluation** : les deux (toutes les FK qui partent des 22 tables : 96 ; FK internes : 36). Le README de la 1.3 dit « la vérité terrain de la 1.4, ce sont les 36 FK internes, à confirmer avec Nathan » : à mettre à jour.
- [x] **H4** : oui, dans cette passe (meilleur rappel, et meilleure preuve pour l'étape F).
- [x] **H3** (jointures dans les requêtes) : facultatif, non fait. L'énoncé demande l'inférence depuis le PS *ou* depuis les requêtes. SQLInspect ne relie aucune requête aux 22 tables (étape 2.1), et les jointures entre deux des 22 tables trouvées à l'étape 2.2 (3 vues `RV_ASSET_*`, `MIssueProject`) suivent des FK déclarées (voir le README, *Limits*).
- [x] **Colonnes examinées** par H1, H2 et H1b : seulement les colonnes `*_ID` qui ne sont pas la PK de leur table. H4, elle, examine toutes les colonnes que le dictionnaire décrit comme une référence.
- [x] **Heuristiques retenues** : H1, H2, H1b et H4. La combinaison H1b ∪ H4 est **facultative** : seulement si elle est simple à ajouter.

**Rappel « sur les FK détectables »** : inutile ici. Les 96 colonnes des FK déclarées finissent toutes par `_ID` (vérifié dans `foreign_keys.csv` le 02.12), donc ce rappel est égal au rappel normal. Une phrase dans le README suffit.

## Valeurs attendues (oracle)

Obtenues avec les prototypes (lecture du texte du dump, mêmes données). Le script final doit les retrouver **à partir de la 1.3 et du catalogue**.

| Élément | Attendu |
|---|---|
| Tables dans le schéma `adempiere` | 992 tables (et 185 vues, à exclure) |
| FK déclarées (vérité terrain) | 96, dont 36 internes |
| Colonnes `*_ID` examinées | 152 (colonnes `*_ID` des 22 tables, hors PK) ; H1b écarte en plus `A_ASSET_INFO_OTH_ID`, donc 151 *(corrigé le 03.12 : la première version indiquait 146 par erreur, c'est le nombre de FK devinées par H1b)* |

| Heuristique | Portée | Devinées | TP | FP | FN | Précision | Rappel |
|---|---|---|---|---|---|---|---|
| H1 | toutes | 132 | 78 | 54 | 18 | 0,59 | 0,81 |
| H1 | internes | 31 | 25 | 6 | 11 | 0,81 | 0,69 |
| H2 | identique à H1 | | | | | | |
| H1b | toutes | 146 | 91 | 55 | 5 | 0,62 | 0,95 |
| H1b | internes | 41 | 36 | 5 | 0 | 0,88 | 1,00 |
| H4 | toutes | 239 | 94 | 145 | 2 | 0,39 | 0,98 |
| H4 | internes | 42 | 35 | 7 | 1 | 0,83 | 0,97 |
| H1b ∪ H4 | toutes | 248 | 96 | 152 | 0 | 0,39 | 1,00 |
| H1b ∪ H4 | internes | 48 | 36 | 12 | 0 | 0,75 | 1,00 |

H4 et H1b ∪ H4 : valeurs mesurées par le script final le 03.12 (H4 identique au prototype).

(H1b s'appelait H1PLUS dans les prototypes.)

Détail attendu de H1b (portée « toutes ») : TP par règle = exact 78, suffixe 6 (dont 2 avec abréviation), abréviation 2, rôle en fin de nom 3, rôle en début de nom 2. Les 5 FN : `A_ASSET.LEASE_BPARTNER_ID` et `A_ASSET_SPLIT.USER1_ID` à `USER4_ID`.

---

## A. Lire les entrées

**Règle absolue** (comme en 1.3) : jamais de lecture du texte du dump.

- [x] Lire `database-scope/studied-tables.txt` (même logique que `load_tables` / `read_table_names`)
- [x] Colonnes et types des 22 tables : `physical-schema/columns.csv`
- [x] PK des 22 tables : `physical-schema/primary_keys.csv` (lignes `kind = PRIMARY KEY`)
- [x] **Vérité terrain** : `physical-schema/foreign_keys.csv` (colonnes `table_name`, `column_name`, `ref_table`, `ref_column`, `internal`). Lue **uniquement** à l'étape D.
- [x] Toutes les tables de la base, leur PK et le type de leur PK : requête sur le catalogue de la base restaurée (`pg_constraint`, `contype = 'p'`, une seule colonne ; `information_schema.columns` pour le type), avec le même accès que `extract_ps.py` (`--psql`, conteneur `$PS_CONTAINER`, `ps-check` par défaut)
- [x] Pour H4 : `ad_table`, `ad_column`, `ad_ref_table` dans la base restaurée

**Pièges**

- Les noms du catalogue sont en minuscules, ceux des CSV en majuscules : tout passer en majuscules.
- `information_schema.tables` compte aussi les vues (1 177 = 992 tables + 185 vues) : ne garder que `table_type = 'BASE TABLE'`.
- La PK de `A_ASSET_INFO_OTH` est `AD_CLIENT_ID` (anomalie de la 1.3) : sans règle particulière, H1 propose `A_ASSET_INFO_OTH_ID` comme FK vers sa propre table.

**Test**

- [x] 22 tables, 704 colonnes, 22 PK, 96 FK dont 36 internes (mêmes valeurs que la 1.3)
- [x] 992 tables de base dans le schéma `adempiere`

## B. Heuristiques fondées sur le schéma

Une candidate = (table, colonne, table cible, colonne cible, règle).

- [x] **H1, par le nom** (cours 1 et 2, *schema analysis*) : colonne `X_ID`, qui n'est pas la PK de sa table → table `X`, si `X` existe dans la base. La colonne cible est **la PK réelle de `X`**, lue dans le catalogue. Si `X` n'a pas de PK d'une seule colonne, garder la candidate avec la colonne cible vide et la règle `no_pk`, et l'afficher dans une ligne `note:` (jamais de `?` silencieux)
- [x] **H2, par le nom et le type** (cours 2 : « a et b ont le même type ») : H1, et même type que la PK de `X` (comparer `data_type`, `numeric_precision`, `numeric_scale`, `character_maximum_length`). Résultat attendu : identique à H1, car tous les identifiants sont `numeric(10,0)`. Le garder quand même : il coûte quelques lignes et le cours le demande
- [x] **H1b, H1 avec les noms de rôle** (cas particuliers listés dans le ROADMAP général), essayés dans cet ordre quand le nom exact échoue :

| Règle | Description | Exemple attendu |
|---|---|---|
| identifiant propre | une colonne `<TABLE>_ID` dans sa propre table n'est jamais une FK | `A_ASSET_INFO_OTH.A_ASSET_INFO_OTH_ID` écartée |
| suffixe | `X_F_ID` : retirer la lettre seule et réessayer | `A_DEPRECIATION_F_ID` → `A_DEPRECIATION` |
| abréviation | `X` est le début d'**un seul** nom de table ayant le même nombre de mots | `A_DEPRECIATION_CONV_ID` → `A_DEPRECIATION_CONVENTION` |
| rôle en fin de nom | la plus longue table dont le nom commence `X` (au moins 2 mots) | `C_BPARTNERSR_ID` → `C_BPARTNER`, `A_ASSET_TRADE_ID` → `A_ASSET`, `AD_ORGTRX_ID` → `AD_ORG` |
| rôle en début de nom | retirer les mots devant un nom de table, en gardant le préfixe de module ; ne retenir que si **une seule** table correspond | `A_PARENT_ASSET_ID` → `A_ASSET` |

**Pièges**

- `LEASE_BPARTNER_ID` : la règle « rôle en début de nom » trouve `C_BPARTNER` **et** la table d'import `I_BPARTNER`, donc ne choisit pas. Ne pas forcer : c'est un FN attendu et expliqué.
- `CR_ACCOUNT_ID` et `DR_ACCOUNT_ID` (`A_DEPRECIATION_EXP`) : la règle « rôle en début de nom » choisit `FM_ACCOUNT`, alors que le dictionnaire dit `C_VALIDCOMBINATION`. FP attendus, à commenter.
- La colonne `A_ASSET_CHANGE.A_ASSET_ACCT` est une colonne comptable, pas une référence à la table `A_ASSET_ACCT` : comme elle ne finit pas par `_ID`, H1 l'ignore, c'est voulu.

## C. Heuristique fondée sur le dictionnaire (H4)

Le dictionnaire d'ADempiere (`AD_COLUMN.AD_REFERENCE_ID`) dit quelles colonnes sont des références vers une autre table.

| Type (`AD_REFERENCE_ID`) | Table cible |
|---|---|
| Table Direct (19) | la table qui porte le nom de la colonne (`X_ID` → `X`) |
| Table (18), Search (30) avec `AD_REFERENCE_VALUE_ID` | la table de `AD_REF_TABLE` pour cette référence |
| Search (30) sans `AD_REFERENCE_VALUE_ID` | comme Table Direct |
| Account (25) | `C_VALIDCOMBINATION` |
| Locator (31) | `M_LOCATOR` |
| Product Attribute (35) | `M_ATTRIBUTESETINSTANCE` |
| Location (21) | `C_LOCATION` |

- [x] Requête SQL sur `ad_table`, `ad_column`, `ad_ref_table` pour les 22 tables, colonnes physiques seulement (ignorer les 6 colonnes virtuelles), hors PK
- [x] Une variante sans les types fixes (Account, Locator…) pour mesurer leur apport *(heuristique H4_TABLES retirée le 09.12 : la colonne `rule` de `details_H4.csv` donne déjà le type de chaque candidate, et suffit à mesurer cet apport : 4 TP et 49 FP)*

**Pièges**

- H4 trouve des références qui ne finissent pas par `_ID` : `CREATEDBY` et `UPDATEDBY` → `AD_USER` (44 colonnes), les 32 `*_ACCT`, et quelques colonnes texte comme `DEPRECIATIONTYPE` ou `CONVENTIONTYPE`. *(Corrigé le 03.12, d'après les données : ces colonnes ne contiennent pas un code mais l'identifiant de la cible écrit en texte, par exemple `'50000'`, et `AD_REF_TABLE.AD_KEY` est bien la PK de la cible. Ce sont des FK « non standard » (cours 5) par leur type : `varchar` vers `numeric`.)* Le dictionnaire décrit aussi des colonnes texte comme Account (`A_ASSET_ACCT.A_DISPOSAL_LOSS`, `varchar(40)`) : comparer les valeurs en texte.
- Les 2 FN attendus (`A_ASSET_CHANGE.A_ASSET_ADDITION_ID` et `A_ASSET_RETIREMENT_ID`) sont décrits comme de simples nombres dans le dictionnaire.

## D. Évaluation et écriture

- [x] Chaque heuristique écrit son `candidates_<H>.csv` ; l'évaluation **relit tous les `candidates_*.csv`** du dossier, sans liste d'heuristiques codée en dur. Une heuristique ajoutée plus tard (H3) n'a qu'à écrire son fichier dans le format commun
- [x] *(Facultatif)* La combinaison H1b ∪ H4 est l'union de deux fichiers, écrite à son tour en `candidates_H1b+H4.csv`
- [x] Une FK est identifiée par (table, colonne, table cible)
- [x] TP = devinée et déclarée ; FP = devinée seulement ; FN = déclarée seulement ; précision = TP / (TP + FP) ; rappel = TP / (TP + FN)
- [x] Deux portées : toutes (96) et internes (36)
- [x] Écrire les CSV avec `csv.writer(lineterminator="\n")`, lignes triées, pour des fichiers identiques à chaque exécution
- [x] Afficher le tableau d'évaluation en fin d'exécution

**Test**

- [x] Les valeurs de l'oracle (H4 confirmée et reportée le 03.12)
- [x] Deux exécutions de suite : `git diff` vide

## E. Candidates de FK implicites (automatique)

- [x] Rassembler les FP de H1b et H4 dans `implicit_candidates.csv`
- [x] Les regrouper par famille : `AD_CLIENT_ID`/`AD_ORG_ID`, `CREATEDBY`/`UPDATEDBY`, `*_ACCT`, `A_ASSET_ID` des `A_ASSET_INFO_*`, autres
- [x] Pour chaque candidate, calculer les preuves disponibles :
  - **dictionnaire** : le type de la colonne dans `AD_COLUMN`, et la table cible qu'il indique ;
  - **tables sœurs** : la même colonne est-elle déclarée comme FK dans une autre table du sous-ensemble ?
  - **type** : la colonne a-t-elle le même type que la colonne cible ?
  - **données** : nombre de lignes de la table, et nombre de valeurs orphelines (valeur non nulle absente de la table cible, comparée en texte). Attention : la plupart des 22 tables sont vides dans le seed ;
  - **code** : nombre de fichiers Java non générés (hors `X_*`, `I_*`) qui mentionnent la colonne.

## F. Verdict sur les FK implicites (manuel)

C'est la partie que l'outil ne peut pas faire seul.

- [x] Décider pour chaque famille (`AD_CLIENT_ID`/`AD_ORG_ID`, `CREATEDBY`/`UPDATEDBY`, `*_ACCT`, `A_ASSET_INFO_*.A_ASSET_ID`), en vérifiant la preuve sur chaque ligne (07-08.12)
- [x] Examiner les autres candidates : 35 lignes, regroupées en 4 sous-groupes (5a à 5d) (08.12)
- [x] Verdict, selon une règle fixée pendant l'analyse : **confirmée** (preuve sur cette colonne : code, données ou mécanisme commun à toutes les tables), **probable** (deux sources concordent, ou même schéma que des colonnes confirmées), **indéterminée** (une seule source, colonne jamais remplie ni utilisée), **cible corrigée**, **rejetée**. Le dictionnaire n'est pas une preuve indépendante pour les candidates de H4, qui en viennent
- [x] Écrire `implicit_verdicts.csv`, `implicit_fks.csv` et `implicit_fks_justification.md` (08.12). Bilan : 108 confirmées, 24 probables, 23 indéterminées, 2 cibles corrigées, aucune rejetée
- [ ] Transmettre les FK confirmées à l'étape 1.5 (schéma logique) : `implicit_fks.csv` est prêt

**Premiers constats (vérifiés dans le dictionnaire le 24.11)** : `A_ASSET_GROUP.AD_ORG_ID` (Table Direct) et `A_ASSET_PRODUCT.M_LOCATOR_ID` (Locator) sont des références ; `CR_ACCOUNT_ID` est une référence vers `C_VALIDCOMBINATION`, pas `FM_ACCOUNT` ; `A_ASSET_INFO_INS.A_ASSET_ID` est décrit comme un simple « ID », alors que `A_ASSET_INFO_FIN.A_ASSET_ID` est un « Search » : incohérence à examiner dans le code.

**À regarder aussi (constaté le 03.12)** : 5 colonnes `*_ACCT` de `A_ASSET_CHANGE` (`A_REVAL_*_ACCT`) sont décrites comme « Integer » dans le dictionnaire, donc ni H1b ni H4 ne les proposent et elles ne sont pas dans `implicit_candidates.csv`. Les colonnes du même nom dans d'autres tables sont de type Account : à décider avec la famille `*_ACCT`. *(Décidé le 08.12 : ajoutées à la main dans `implicit_verdicts.csv`, verdict probable.)*

---

## Contrôles finaux (dans le script, avec des `assert` et des messages explicites)

- [x] Le script ne lit jamais le texte du dump
- [x] 22 tables, 96 FK dont 36 internes dans la vérité terrain
- [x] Code de sortie 2 et aucun fichier écrit si un contrôle échoue (comme `extract_ps.py`)
- [x] Une ligne `note:` pour la PK de `A_ASSET_INFO_OTH`, sans erreur

## Ordre de travail

1. [x] Valider ce plan et trancher les décisions (02.12.2026)
2. [x] A, puis son test (03.12)
3. [x] B et D pour H1 et H2, comparer à l'oracle (03.12)
4. [x] B pour H1b, comparer à l'oracle (03.12)
5. [x] C (H4) et la combinaison H1b ∪ H4, valeurs reportées dans l'oracle (03.12)
6. [x] E (03.12) : 152 candidates dans `implicit_candidates.csv`
7. [x] F, à la main (07-08.12) : voir `implicit_fks_justification.md`
8. [x] Documentation :
   - [x] `REPRODUCE.md` section 1.4 (03.12)
   - [x] `AI_USAGE.md` : ce plan, la passe d'exécution, et une phrase sur la conversation préalable (03.12)
   - [x] `ROADMAP.md` : cocher la 1.4 (03.12)
   - [x] README de la 1.3 : mettre à jour la phrase sur la vérité terrain de la 1.4
   - [x] `AI_USAGE.md` : l'étape F
   - [x] README de la 1.4 : méthode, résultats, analyse des erreurs, FK implicites