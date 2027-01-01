---
papersize: a4
title-meta: "Reverse Engineering and Assessment of the Fixed-Asset Database of ADempiere"
author-meta: "Nathan Lambrechts, Louca Mathieu, Florian Stormacq"
---

<!--
DRAFT, 01.01.2027. Written with Claude Opus 5.6 (AI-generated) from the READMEs and the CSV files of the
repository; to be reviewed by Nathan Lambrechts, Louca Mathieu and Florian Stormacq.
Every open point is marked [TODO: ...].
-->

```{=latex}
% Page 1 header band, drawn in the top margin (takes no room in the text):
% UNamur logo on the left, course on the right, vertically centred, thin rule below
\AddToHookNext{shipout/foreground}{%
  \put(2.5cm,-1.75cm){\includegraphics[height=0.8cm]{figures/logo_unamur.png}}%
  \put(\dimexpr\paperwidth-2.5cm\relax,-1.47cm){\makebox[0pt][r]{\small INFOM218 \textperiodcentered{} Software Evolution \textperiodcentered{} Group 4}}%
  \put(2.5cm,-1.95cm){\rule{\dimexpr\paperwidth-5cm\relax}{0.4pt}}}
```

```{=latex}
% Centred title block
\begin{center}
  {\Large\bfseries Reverse Engineering and Assessment\\[0.1cm] of the Fixed-Asset Database of ADempiere\par}
  \vspace{0.3cm}
  Nathan Lambrechts, Louca Mathieu, Florian Stormacq
\end{center}
```

## 1. Introduction

ADempiere is an open-source ERP (enterprise resource planning) software package written in Java. Companies use it to manage their sales, their stock and their accounting. This project studies the part of its database that manages fixed assets, the goods that a company keeps for several years, such as vehicles or computers. This part contains 22 tables.

The report answers three questions:

1. What does this database contain, including the links that it does not declare?
2. How does the Java code use it?
3. What must change in the code when the schema changes?

The answers come from the source code, from the database delivered with ADempiere, from SQLInspect (the analysis tool presented in the course) and from scripts written for the project.

The main result is that many links between the tables, and between the code and the tables, are implicit:

- **In the schema**, 96 foreign keys are declared on the 22 tables. The analysis confirmed 108 others that the database does not declare.
- **In the code**, SQLInspect finds no query on these tables. A script and a manual review found 134 accesses. In 84 % of them, ADempiere generates the SQL while the program runs.
- **When the schema changes**, the compiler finds most of the code to adapt, because the data access classes are generated. It does not see the table and column names written inside SQL strings.

Sections 3 to 6 follow the four steps of the project. Each section ends with links to its full results in the public repository, <https://github.com/fstormacq/Master2-EIS>. The file [`REPRODUCE.md`][reproduce] lists every command used.

## 2. ADempiere and the studied tables

The version studied is commit `4ae098f` of the `develop` branch. It contains 5,424 Java files and about 895,000 lines of Java code, of which 61 % are in `base/`, the core of ADempiere. Most of the code on fixed assets is in a separate module, `org.adempiere.asset`, with 77 files and about 9,300 lines.

### 2.1 How the code reaches a table

ADempiere describes its own tables in other tables, called the **application dictionary**. For example, `AD_Column` contains one row per column of the database. Java classes are generated from this description. The table `A_ASSET`, which stores the assets, has three classes:

- `I_A_Asset` is a generated interface, with one constant per column.
- `X_A_Asset` is a generated class, with a getter and a setter for each column.
- `MAsset` is written by hand. It extends `X_A_Asset` and contains the business rules.

`X_A_Asset` inherits from `PO` (persistent object), the class that turns Java objects into rows of the database. This mechanism is called object-relational mapping (ORM). To save an asset, the code only calls `asset.saveEx()`. `PO` then builds the SQL statement and sends it to the database.

### 2.2 The 22 tables

Table 1 gives the role of the 22 tables, and Figure 1 shows how they are linked. The teaching team validated this list on 2 November 2026.

| Sub-domain | Tables | Content |
|:-------------------------|------:|:-------------------------------------------------------------|
| Asset and classification | 5 | The assets, with their group, class, type and products |
| Information records | 5 | Finance, insurance, licence, tax and other information |
| Asset movements | 5 | Additions, deliveries, disposals, splits and changes |
| Accounting | 2 | The accounting settings of an asset and of a group |
| Depreciation | 5 | Three catalogues of methods, the working file and the expenses |

: The five sub-domains of the studied tables.

**Example followed in the report.** Every asset belongs to a group. For example, a laptop can belong to a group of computer equipment. In the database, the column `A_ASSET_GROUP_ID` of the table `A_ASSET` contains the identifier of a row of `A_ASSET_GROUP`. The following sections show how this link is found, how the code uses it, and what happens if the column is renamed.

Full results: [`application-overview/`][overview].

## 3. Reconstructing the schemas (step 1)

This step produces three schemas, from the most technical to the most abstract:

| Schema | Content |
|:---------------------|:---------------------------------------------------------------------------|
| Physical (PS) | The tables, columns and constraints that the database really contains |
| Logical (LS) | The PS without its indexes, completed with the foreign keys that are not declared |
| Conceptual (CS) | The same information as entities and relationships, without the notion of table |

: The three schemas of step 1.

### 3.1 Which source to trust

The repository of ADempiere describes its tables in several places, which do not agree with each other. The 22 tables were therefore searched in each of them.

| Source | Tables found | Columns | Limit |
|:---------------------------|---------:|-------------:|:------------------------------------|
| Seed dump (PostgreSQL) | 22 | 704 | None for this project |
| Java interfaces (`I_*`) | 22 | 710 | Names only, without types or keys |
| DDLUtils model (XML) | 19 | 483 | Three tables and many columns missing |
| Script `Adempiere.sql` | 8 | not counted | Initial tables only |

: Content of each source for the 22 tables.

The **seed dump** was chosen. It is the backup that ADempiere uses to install a new database, and the only complete source that also gives types and keys. The six extra columns of the Java interfaces are not stored in the database, because ADempiere computes them with a query. The dump is older than the commit studied, so the migration scripts added since then were also checked. None of them changes the 22 tables.

The dump was restored in PostgreSQL 15. A script then read the schema from the catalogue of the database, which avoids interpreting the text of the dump.

**Origin of the tables.** The tables were created in three waves. Eight come from the initial script `Adempiere.sql`. Eleven were added in version 3.5.1 by the migration `186_fixedAssetsIntegration.sql`, and three in version 3.8.0 by `979_FA_Stabilization.sql`. The file [`table_origin.csv`][origin] gives the origin of each table.

### 3.2 The physical schema

The PS contains 22 tables, 704 columns, 22 primary keys and 96 foreign keys. Among these foreign keys, 36 link two of the studied tables. The 60 others point to the rest of ADempiere, for example to the business partners.

The names follow a convention, since the primary key of a table is named `<TABLE>_ID`. The only exception is `A_ASSET_INFO_OTH`, whose primary key is `AD_CLIENT_ID`, the identifier of the company that uses ADempiere. The table can therefore hold only one row per company. This is probably an error of the migration that created the table (Section 6.1).

### 3.3 Finding the foreign keys

A foreign key (FK) is a column whose value identifies a row of another table. Two questions were studied. Can the declared FKs be found again if they are hidden? Are there other FKs, which the database does not declare?

**Declared FKs.** The 96 declared FKs were hidden, then guessed with three heuristics:

- **Name**: a column `X_ID` points to the table `X`. This rule finds the link of the example, from `A_ASSET_GROUP_ID` to `A_ASSET_GROUP`.
- **Name and role**: the same rule also accepts abbreviations and names that contain a role. For example, `A_PARENT_ASSET_ID` points to `A_ASSET`.
- **Dictionary**: the application dictionary says which columns reference a table.

Precision is the share of the guesses that are declared FKs. Recall is the share of the declared FKs that are found.

| Heuristic | Precision (36 internal FKs) | Recall (36 internal FKs) | Precision (all 96 FKs) | Recall (all 96 FKs) |
|:-------------------------|-----------:|-----------:|-----------:|-----------:|
| Name (H1) | 0.81 | 0.69 | 0.59 | 0.81 |
| Name and role (H1b) | 0.88 | 1.00 | 0.62 | 0.95 |
| Dictionary (H4) | 0.83 | 0.97 | 0.39 | 0.98 |
| Name and role + dictionary | 0.75 | 1.00 | 0.39 | 1.00 |

: Precision and recall of the heuristics. An internal FK links two of the 22 tables.

Names and roles are enough to find the 36 internal FKs. The dictionary is needed for names that say nothing about their target, such as `USER1_ID`, which points to `C_ELEMENTVALUE`. Comparing the types of the columns as well changes nothing, because all the identifiers have the same type.

**Undeclared FKs.** The precision on the 96 FKs is low because many guesses are real links that the database does not declare. Each of these guesses was checked by hand in the code, the data and the dictionary. This check confirmed **108 implicit FKs**:

- 87 come from four technical columns, such as `AD_CLIENT_ID` and `CREATEDBY`, which `PO` fills in every table.
- 11 link an accounting column to the table of accounts, `C_VALIDCOMBINATION`.
- 3 link an information record to its asset. The tables `A_ASSET_INFO_FIN` and `_LIC` declare this FK, but `_INS`, `_OTH` and `_TAX` do not.
- 7 concern other columns, such as the storage location of an asset (`M_LOCATOR_ID`).

Another 24 guesses are probable, but no direct evidence was found, so they were not kept. The queries of the code were not used as a heuristic, because the few joins found between the studied tables follow declared FKs.

### 3.4 The logical and conceptual schemas

The **LS** adds to the PS the implicit FKs that link two of the studied tables. There are only four of them, which gives 40 FKs. The 164 FKs, declared or implicit, that point to other tables are listed in the repository and left out of the diagram, to keep it readable.

In the **CS**, each table becomes an entity type and each FK a relationship type. The cardinalities come from the FK column. In the example, `A_ASSET_GROUP_ID` is mandatory, so each asset belongs to exactly one group (1-1). Nothing limits the number of assets in a group, which can also be empty (0-N). Figure 1 shows the 22 entity types and the 40 relationship types, without their attributes.

![Simplified conceptual schema. An arrow goes from the table that contains the FK to its target. The side of the target is always 0-N. AI-generated figure, drawn with matplotlib by a script written with Claude Opus 5.6.](figures/simplified_cs.png){width=100%}

One decision needs an explanation. The five tables `A_ASSET_INFO_*` look like extensions of `A_ASSET`, with one row per asset. However, neither the database nor the code prevents an asset from having several rows, so the cardinality 0-N was kept.

Full results: [`physical-schema/`][ps], [`foreign-key-inference/`][fk], [`logical-schema/`][ls], [`conceptual-schema/`][cs].

## 4. How the code accesses the database (step 2)

### 4.1 SQLInspect finds no query on the 22 tables

SQLInspect reads Java code without running it. It looks for the places that send SQL to the database, then tries to rebuild the text of each query. It was run on `org.adempiere.asset`, then on `base/`. It reported 641 queries and rebuilt the text of 35 of them. None of the 35 concerns a studied table.

The first explanation considered was that the asset module had been analysed without `base/`, which contains the database methods. The run on `base/` ruled this out, since 598 of its 633 queries were not rebuilt either. The code suggests two other causes:

- ADempiere sends its SQL through its own method, `DB.prepareStatement`. SQLInspect loses the text of the query there. In the 35 rebuilt queries, the text is passed directly to JDBC, the standard Java library for databases.
- A call such as `asset.saveEx()` contains no SQL at all, so there is no text to rebuild.

### 4.2 Finding the other accesses

A script was written to search the 3,460 hand-written Java files of ADempiere. It first links each class to its table, for example `MAsset` to `A_ASSET`. It then looks for four kinds of access:

| Mechanism | Example | Accesses |
|:---------------------------|:-------------------------------------------------|---------:|
| Persistent object (`PO`) | `asset.saveEx()` | 86 |
| `Query` class of ADempiere | `new Query(ctx, MAsset.Table_Name, where, trx)` | 27 |
| SQL text | `"SELECT * FROM A_Asset a WHERE …"` | 18 |
| JDBC helper | `DB.executeUpdate(sql, trx)` | 3 |
| **Total** | | **134** |

: The four access mechanisms and the number of places that use them.

The script proposed 152 candidates, which were then reviewed by hand. The review removed 13 constructors that only create an object in memory, merged two lines of the same query, and removed five lines of commented-out code. It also added one access found during step 3.

The quality of this list was only partly measured. In a random sample of 20 rows, all were real accesses. This sample was too small to reveal the five commented-out lines, which were found later. The number of accesses that are still missing is unknown, because there is no complete list to compare with.

### 4.3 What the accesses show

Figure 2 gives the distribution of the 134 accesses. Four observations can be made.

![Number of accesses by mechanism and operation. `SAVE` is an `INSERT` for a new object and an `UPDATE` for an existing one, which cannot be decided without running the program.](../02-access-analysis/statistics/figures/mechanism_operation.png){width=78%}

- **The SQL is rarely visible.** 113 accesses out of 134 (84 %) use `PO` or `Query`, which build the SQL at run time.
- **Writes are slightly more frequent than reads.** There are 59 reads and 75 writes, and 64 of the writes are calls to `save`.
- **The accesses are concentrated.** 95 % of them are in the module `org.adempiere.asset`, and the class `MAssetAddition` alone contains 22. The most used table is `A_ASSET`, with 32 accesses.
- **The visible queries are simple.** Among the 45 accesses made with SQL text or `Query`, none contains a join and two contain a subquery. However, 39 are assembled from several pieces at run time. Since the inventory only keeps the line of the call, these counts are minimum values.

### 4.4 The part of the schema that is used

The logical subschema (LSS) is the part of the LS that the code uses. A second script searches the code for each of the 704 columns. A column belongs to the LSS if hand-written code reads it, writes it or names it. The generated classes are ignored, because they contain every column. The keys and the technical columns of a used table are also kept, since `PO` needs them.

The LSS contains **17 of the 22 tables and 455 of the 704 columns (65 %)**. In the example, `A_ASSET.A_ASSET_GROUP_ID` is part of it, with 23 uses in 8 files. In a random sample of 20 uses found by the script, 18 were correct. Seven columns that the script could not link to a table were added after reading the code.

![Columns of each table that belong to the LSS (in blue).](../02-access-analysis/logical-subschema/figures/subschema_per_table.png){width=70%}

Figure 3 shows where the unused columns are. The five tables `A_ASSET_INFO_*` are never used by hand-written code. `A_ASSET_CHANGE`, the largest table, uses 28 of its 79 columns. In the two accounting tables, many columns are only copied from the group to the asset.

An unused column cannot be removed without another check. ADempiere builds its windows from the dictionary, so a user can fill a column that no Java code names.

[TODO: link to the DB-Main diagram of the LSS.]

Full results: [`sqlinspect-results/`][sqli], [`other-accesses/`][other], [`statistics/`][stats], [`logical-subschema/`][lss].

## 5. What happens if the schema changes? (step 3)

### 5.1 Method and scenarios

Each scenario changes one part of the used schema and lists the code to adapt. The script of Section 4.4 first gives the lines that use the table or the column. A text search then completes this list, and each line is read to decide whether it must change. No change was applied to ADempiere.

A change is classified by its effect on the information stored. It can preserve it (S=), add to it (S+), or remove or restrict it (S-).

| | Scenario | Class | Code to change | What the compiler does not see |
|:----|:-----------------------------------|:------|:-------------------------|:-----------------------------------|
| S01 | Rename the table `A_ASSET_GROUP` | S= | 48 lines | 6 SQL strings; a class found by its name |
| S02 | Rename the column `A_ASSET.A_ASSET_GROUP_ID` | S= | 22 lines, 3 views | 2 SQL strings, 3 views |
| S03 | Drop the column `A_ASSET.INVENTORYNO` | S- | 14 lines | Nothing |
| S04 | Add a mandatory column to `A_ASSET` | S+ | 4 constructors, or none with a default value | The 4 places that create an asset |
| S05 | Turn `A_ASSET.INVENTORYNO` from text into a number | S- | 8 lines | The conversion of the data |
| S06 | Merge the three depreciation catalogues | S= | 2 unused classes to remove | 9 identifiers to renumber |
| S07 | Move the location of an asset to its own table | | [TODO] | |
| S08 | Allow several groups per asset | | [TODO] | |
| S09 | Drop the table `A_ASSET_TYPE` | | [TODO] | |
| S10 | Declare an implicit FK | | [TODO] | |
| S11 | Add an index on `A_ASSET.A_ASSET_GROUP_ID` | S+ | None | Nothing |

: The evolution scenarios and their impact on hand-written code. The generated classes and the dictionary must also be updated in every scenario except S11.

### 5.2 A detailed example: renaming a column (S02)

Suppose that `A_ASSET.A_ASSET_GROUP_ID` is renamed `A_ACCT_GROUP_ID`. Once the classes are generated again, the method `getA_Asset_Group_ID()` no longer exists in `X_A_Asset`. The compiler then reports 20 of the 22 lines to change. The two others contain the name in an SQL string, such as this one in `AssetDelivery.java`, line 100:

```java
whereClause.append("A_Asset_Group_ID = ?");
```

This line still compiles, and only fails when a user runs the process. Replacing the name everywhere in the code would not be correct either. Eight tables and three views have a column with this name, and only the one of `A_ASSET` changes.

### 5.3 What the scenarios show

The generated classes make most changes easier. In S01, S02, S03 and S05, the compiler reports 84 of the 92 lines to change. However, 40 of these lines are reported only after the class `MAssetGroup` has been renamed by hand (S01).

The remaining difficulties are of three kinds, which the compiler cannot detect:

- **Names in strings.** S01 and S02 contain eight SQL strings that must be corrected by hand.
- **Links by name.** ADempiere finds the class of a table from the name of the table. In S01, if the class `MAssetGroup` keeps its old name, the code compiles but fails at run time.
- **Data.** In S06, nine text columns refer to the catalogues without a declared FK. If the 14 values that they hold in the seed database are not updated, they will point to the wrong row without any error.

The class of a change does not predict its cost. S01 only renames a table and loses no information (S=), but it has the most lines to change. S03 removes information (S-), and it is one of the easiest.

Full results: [`03-what-if-analysis/`][whatif], with one file per scenario.

## 6. Quality assessment (step 4)

This section gives the main findings. The complete lists are in the repository, with 6 merits and 10 drawbacks for the schema, and 2 merits and 6 drawbacks for the access code.

### 6.1 The schema

The schema has two main merits:

- **Its names are regular.** 21 of the 22 primary keys are named `<TABLE>_ID`, and 78 of the 96 FK columns have the name of the key they reference. This is why a simple rule on names finds most of the links (Section 3.3).
- **Most links between the studied tables are declared**, 36 out of 40.

| Drawback | Evidence | Recommendation |
|:----------------------------|:-----------------------------------------|:-----------------------------------------|
| Missing FKs | 108 implicit FKs, 21 of them outside the technical columns | Declare these 21 first, after a search for rows without a target |
| Wrong primary key | `A_ASSET_INFO_OTH` accepts one row per company | Use `A_ASSET_INFO_OTH_ID` as the key, in the database and in the dictionary |
| Old columns kept next to new ones | The text column `CONVENTIONTYPE` is filled, but its replacement `A_DEPRECIATION_CONV_ID` is empty in the seed data | Move the values to the new column, then drop the old one |
| Unused columns | 5 tables, and 51 of the 79 columns of `A_ASSET_CHANGE` | Check their use in the windows, then remove or document them |
| Several descriptions of the same schema | The DDLUtils model misses 3 tables and 177 columns | Generate these files from the database, or delete them |
| Redundant tables | The three depreciation catalogues have the same structure | Merge them into one table (S06) |
| Imprecise types | 25 of the 82 yes/no columns accept any character | Add the missing `CHECK` constraints |
| FKs without an index | None of the 96 FK columns has an index | Start with `A_ASSET.A_ASSET_GROUP_ID` (S11), after measuring the effect on a filled database |

: Main drawbacks of the schema.

### 6.2 The data access code

The data access code also has two main merits:

- **The access classes are generated**, so the compiler reports most of the code affected by a change (Section 5.3).
- **The accesses are grouped.** 95 % of them are in one module, which limits the files to read before a change.

| Drawback | Evidence | Recommendation |
|:----------------------------|:-----------------------------------------|:-----------------------------------------|
| Mixed technologies | 8 of the 17 accessed tables use both the ORM and SQL, often for simple queries | Use the ORM by default, and keep SQL for complex queries |
| Writes that bypass the ORM | 10 of the 75 writes are in SQL, so the checks of the model are not executed | Use the ORM when a single row changes, and document the other cases |
| Names written by hand in SQL strings | 8 lines in S01 and S02 | Use the generated constants, as `MAssetGroup.java` already does at line 143 |
| Queries that tools cannot read | SQLInspect rebuilds 35 queries out of 641 | Write each query as one constant, with parameters for the values |
| Dead and duplicated code | `MDepreciationMethod` and `MDepreciationConvention` are never used; `MAsset` sets the inventory number twice | Remove the dead code, and keep one block for the inventory number |
| Late check of mandatory columns | `PO.isMandatoryOK()` exists but is never called (S04) | Call it before saving, once the default values of the database are also in the dictionary |

: Drawbacks of the data access code.

Full results: [`04-quality-assessment/`][quality].

## 7. Limitations

- **The program was never run.** The windows that ADempiere builds from its dictionary also read and write the tables, and this analysis does not see them. The used part of the schema may therefore be larger than 65 %.
- **Some accesses may be missing.** The script searches for text patterns and does not fully understand Java.
- **The recall of the "name and role" heuristic is optimistic.** Its rules were written while looking at the FKs that it had to find.
- **The seed database is almost empty.** 17 of the 22 tables have no row, so the effect of a scenario on the data was deduced from the code.
- **Only one version was studied.** The results may differ for other versions of ADempiere.

## 8. Conclusion

The fixed-asset database of ADempiere contains more links than it declares. 108 implicit foreign keys were confirmed in addition to the 96 declared ones, mostly thanks to regular names and to the application dictionary.

The code uses 17 of the 22 tables and 65 % of the columns. It rarely contains the SQL that it sends, which explains why SQLInspect finds no query on these tables and why another method was needed.

For the scenarios studied so far, a change is easy to follow when the code uses the generated classes. It is riskier when a name is written in a string, or when a link is not declared. The first improvements to make are therefore to declare the missing foreign keys and to replace the hand-written names with the generated constants.

## Use of AI

[TODO: based on AI_USAGE.md, explain briefly how AI was used in the projet, the complete details stay in AI_USAGE.md]

For more details, see [`AI_USAGE.md`][ai], which gives the models, the prompts and the checks made on their results.

<!-- Links -->

[reproduce]: https://github.com/fstormacq/Master2-EIS/blob/main/REPRODUCE.md
[ai]: https://github.com/fstormacq/Master2-EIS/blob/main/AI_USAGE.md
[overview]: https://github.com/fstormacq/Master2-EIS/tree/main/01-schema-reconstruction/application-overview
[origin]: https://github.com/fstormacq/Master2-EIS/blob/main/01-schema-reconstruction/physical-schema/table_origin.csv
[ps]: https://github.com/fstormacq/Master2-EIS/tree/main/01-schema-reconstruction/physical-schema
[fk]: https://github.com/fstormacq/Master2-EIS/tree/main/01-schema-reconstruction/foreign-key-inference
[ls]: https://github.com/fstormacq/Master2-EIS/tree/main/01-schema-reconstruction/logical-schema
[cs]: https://github.com/fstormacq/Master2-EIS/tree/main/01-schema-reconstruction/conceptual-schema
[sqli]: https://github.com/fstormacq/Master2-EIS/tree/main/02-access-analysis/sqlinspect-results
[other]: https://github.com/fstormacq/Master2-EIS/tree/main/02-access-analysis/other-accesses
[stats]: https://github.com/fstormacq/Master2-EIS/tree/main/02-access-analysis/statistics
[lss]: https://github.com/fstormacq/Master2-EIS/tree/main/02-access-analysis/logical-subschema
[whatif]: https://github.com/fstormacq/Master2-EIS/tree/main/03-what-if-analysis
[quality]: https://github.com/fstormacq/Master2-EIS/tree/main/04-quality-assessment
