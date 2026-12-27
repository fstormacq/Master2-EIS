# Roadmap : analyse what-if (étape 3)

Plan de travail de l'[étape 3 du ROADMAP général](../ROADMAP.md#étape-3--analyse-what-if).

## Objectif

Au moins 10 scénarios d'évolution du schéma physique **utilisé** (PSS). Pour chacun : le code (classes, méthodes, lignes) qui devrait être adapté. On prépare l'évolution, on ne la réalise pas.

## Outil

L'analyse d'impact utilise le script de l'étape 2.5 (voir [`02-access-analysis/logical-subschema/README.md`](../02-access-analysis/logical-subschema/README.md), *Reuse in step 3.1*) :

```bash
uv run tools/column_usage/column_usage.py A_ASSET_GROUP              # une table
uv run tools/column_usage/column_usage.py A_ASSET.A_ASSET_GROUP_ID   # une colonne
```

Il liste les usages dans le code Java écrit à la main, les accès de l'inventaire de la 2.2, les classes générées à régénérer et les vues SQL.

Trois limites :
- sur une table, il ne liste pas les colonnes FK des autres tables qui pointent vers elle : on le lance aussi sur ces colonnes ([`foreign_keys.csv`](../01-schema-reconstruction/physical-schema/foreign_keys.csv), [`implicit_fks.csv`](../01-schema-reconstruction/foreign-key-inference/implicit_fks.csv)) ;
- il ne connaît que les 22 tables : une colonne d'une autre table se cherche avec `grep` ;
- il rattache un appel à une table d'après le type déclaré de la variable : un paramètre de lambda sans type lui échappe (`Doc_AssetSplit.java:149`, trouvé en S03). Chaque scénario est donc aussi contrôlé par une recherche brute (`grep`) des accesseurs et du nom.

## Choix des scénarios

Chaque scénario porte sur des tables et des colonnes du LSS (`in_lss = yes` dans [`used_columns.csv`](../02-access-analysis/logical-subschema/used_columns.csv)) : sur un élément jamais utilisé, l'impact est nul.

Les 5 tables `A_ASSET_INFO_*` ne sont pas dans le LSS (0 colonne utilisée sur 98) : la fusion de ces tables n'est donc pas un des 10 scénarios, mais un scénario facultatif hors PSS (S12), qui montre un impact limité au dictionnaire.

Chiffres obtenus avec `column_usage.py` sur ADempiere `4ae098f` (usages = lignes de code Java écrit à la main ; accès = inventaire de la 2.2) :

| # | Scénario | Éléments | Impact mesuré |
|---|---|---|---|
| S01 | Renommer la table `A_ASSET_GROUP` | `A_ASSET_GROUP` ; 7 FK vers elle : `A_ASSET`, `A_ASSET_GROUP_ACCT`, et 5 tables hors des 22 (`C_INVOICELINE`, `GL_JOURNALLINE`, `I_ASSET`, `I_FIXEDASSET`, `M_PRODUCT_CATEGORY`) | 52 usages dans 9 fichiers ; 9 accès dans 6 fichiers |
| S02 | Renommer la colonne `A_ASSET.A_ASSET_GROUP_ID` | `A_ASSET.A_ASSET_GROUP_ID` | 23 usages dans 8 fichiers ; 3 vues SQL |
| S03 | Supprimer la colonne `A_ASSET.INVENTORYNO` | `A_ASSET.INVENTORYNO` | 15 usages dans 4 fichiers |
| S04 | Ajouter une colonne `NOT NULL` à `A_ASSET` | `A_ASSET` | les créations d'actifs, parmi 33 accès dans 17 fichiers |
| S05 | Changer le type de `A_ASSET.INVENTORYNO` | `A_ASSET.INVENTORYNO` | les mêmes 15 usages que S03 |
| S06 | Fusionner `A_DEPRECIATION`, `A_DEPRECIATION_METHOD` et `A_DEPRECIATION_CONVENTION` | les 3 tables ; 12 colonnes FK dans `A_ASSET_ACCT` et `A_ASSET_GROUP_ACCT`, et 9 colonnes texte sans FK déclarée | 14 usages ; 6 accès ; plus les colonnes FK |
| S07 | Découper `A_ASSET` : la localisation dans une table à part | `A_ASSET.C_LOCATION_ID`, `A_ASSET.C_BPARTNER_LOCATION_ID` | à mesurer |
| S08 | Passer `A_ASSET` → `A_ASSET_GROUP` de 1-N à N-N | `A_ASSET.A_ASSET_GROUP_ID` | même recherche que S02 |
| S09 | Supprimer la table `A_ASSET_TYPE` | `A_ASSET_TYPE` ; FK : `A_ASSET.A_ASSET_TYPE_ID`, `A_ASSET_GROUP.A_ASSET_TYPE_ID` | 11 usages dans 1 fichier ; 2 accès ; plus les colonnes FK |
| S10 | Déclarer une FK implicite de l'étape 1.4 | par exemple `A_ASSET_ACCT.A_ASSET_ACCT` → `C_VALIDCOMBINATION` | à mesurer, plus les données orphelines |
| S11 *(facultatif, physique)* | Ajouter un index sur `A_ASSET.A_ASSET_GROUP_ID` | `A_ASSET.A_ASSET_GROUP_ID` (FK sans index : `indexes.csv`) | aucune ligne à changer ; les usages de S02 montrent les requêtes qui en profitent |
| S12 *(facultatif, hors PSS)* | Fusionner les 5 `A_ASSET_INFO_*` dans `A_ASSET` | aucun élément du LSS | 0 usage, 0 accès |

Chaque scénario suit le gabarit [`TEMPLATE.md`](TEMPLATE.md) et est écrit dans un fichier `SXX_<nom>.md`.

## Étapes

### 3.1 Préparation
- [x] Choix des scénarios (ce fichier)
- [x] Gabarit commun (`TEMPLATE.md`)

### 3.2 Scénarios
- [x] S01 à S06
- [ ] S07 à S10
- [x] *(facultatif)* S11 (physique)
- [ ] *(facultatif)* S12 (hors PSS)

### 3.3 Synthèse
- [ ] Tableau récapitulatif dans `README.md` : scénario, niveau, classe, fichiers et lignes touchés, part non vue par le compilateur, difficulté
- [ ] Constats pour l'étape 4

### Documentation
- [ ] `REPRODUCE.md` et `REPRODUCE.qmd` : les commandes de chaque scénario
- [ ] `AI_USAGE.md`
- [ ] Cases de l'étape 3 du `ROADMAP.md`

## Remarques

- S06 : les 3 tables ont la même structure (un code de type, un nom, une description, un texte). Leurs classes `MDepreciationMethod` et `MDepreciationConvention` ne sont utilisées nulle part dans le code : la fusion coûte peu en code, mais oblige à renuméroter les identifiants (les 3 tables commencent toutes à 50000) et à modifier les références du dictionnaire, ainsi que 9 colonnes texte qui pointent vers les catalogues sans FK déclarée.
- S01 : `MProduct.java:515` ouvre `A_Asset_Group` avec `MTable.get(getCtx(), "A_Asset_Group")`. Cette ligne n'est pas dans l'inventaire de la 2.2 (`accesses_other.csv`), donc pas dans les accès que donne `column_usage.py` : elle est à ajouter à la main dans S01.