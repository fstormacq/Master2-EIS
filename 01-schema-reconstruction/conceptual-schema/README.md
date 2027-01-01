# conceptual-schema

The conceptual schema is the schema implemented by the LS. The constructs that are specific to the relational model are replaced by their meaning in the Entity-Relationship model. For a standard foreign key, the FK becomes a relationship type between the two entity types and the FK column disappears.

The CS is built from the LS ([`logical-schema/`](../logical-schema/README.md)): 22 tables and 40 FK.

## Approach

The 22 tables of the LS become 22 entity types. Their columns stay as attributes, technical columns included, except the FK columns, which are replaced by relationship types.
Each of the 40 FK of the LS becomes one relationship type. We derived the cardinalities by hand before transforming the schema in DB-Main by looking at each FK in the table that contains it and asking two questions:
- **Is the FK column mandatory?** If it is `NOT NULL` the cardinality on the side of that table is 1-1 (each row is linked to exactly one row of the target), if it accepts null (`[0-1]` in DB-Main) it is 0-1.
- **Is the FK column also an identifier (id or id')?** If not the cardinality on the side of the target is 0-N (a row of the target can be referenced by any number of rows), if it is, the relationship is one to one and that side is 0-1.

None of the 40 FK columns is an identifier so all the 40 relationship types are 0-N on the side of the target. We never use 1-N because it would mean that every row of the target is referenced at least once and nothing in the database or in the code enforces that.

| Side of the table with the FK | Side of the target | Relationship types |
|:-:|:-:|---:|
| 1-1 | 0-N | 21 |
| 0-1 | 0-N | 19 |
| | **Total** | **40** |

## Particular cases

**The relationship from `A_ASSET` to itself.** `A_ASSET.A_PARENT_ASSET_ID` references `A_ASSET`. It is the only cyclic relationship type of the schema. Both sides are the same entity type so they are named by their role: child (0-1) and parent (0-N). The code makes an asset without a parent point to itself (`MAsset.java:523-525` and `641-645`), so a self-reference means "no parent" (reflexive FK, lecture 5). A real parent is set when an asset is split (`MAssetSplit.java:562`).

**`A_ASSET` and the five `A_ASSET_INFO_*` tables: 0-N.** `A_ASSET_INFO_FIN`, `_INS`, `_LIC`, `_OTH` and `_TAX` look like extensions of `A_ASSET`. If that were the case, each asset would have at most one row in each table and the relationship would be one to one but nothing enforces it. `A_ASSET_ID` is not unique in these tables neither in the database nor in the ADempiere model files and no code of Adempiere reads them apart from the generated classes. An asset can therefore have several rows in each table so we keep 0-N on the side of `A_ASSET` like for other FK.

**Tables `A_ASSET_ACCT` and `A_ASSET_GROUP_ACCT`: 0-N.** These tables hold the accounting parameters of an asset (or asset group): accounts, depreciation method, etc. One could expect one row per asset. The code shows the opposite: it searches the rows of an asset by posting type and by date, and keeps the most recent one. An asset can therefore have several accounting rows and the relationship is a normal 1-1 / 0-N one. For a group, the code searches by group and posting type only (`MAssetGroupAcct.java:62-66`) and fails if it finds two rows. A group can still have one row per posting type, so the relationship is also 1-1 / 0-N.

**The identifier of `A_ASSET_INFO_OTH`: `AD_CLIENT_ID`**. Since AD_CLIENT_ID is the identifier, each client can have only one row in this table, which is probably an error (see [`physical-schema/README.md`](../physical-schema/README.md#anomaly-the-primary-key-of-a_asset_info_oth-is-ad_client_id)). We keep it because the CS describes what the database implements and we report it in the quality assessment.

**FK towards the tables outside the subset.** As in the LS, the 164 FK that point outside the 22 tables are not taken into account because their target is not in the schema and their columns stay attributes. Though, they are still listed in [`foreign_keys.csv`](../physical-schema/foreign_keys.csv) and [`implicit_fks.csv`](../foreign-key-inference/implicit_fks.csv).

## Building the CS in DB-Main

The CS is built in the DB-Main project:
1. The LS was copied into a new schema CS so that the LS stays unchanged. 
2. In CS, each of the 40 FK was transformed into a relationship type. DB-Main removes the FK column and its ref and sets the cardinalities from the column: 1-1 or 0-1 on the side of the table that held the FK, 0-N on the side of the target.
3. Each relationship type is named after the FK it comes from so that every relationship type of the CS can be traced back to its FK in the LS. Some of these are truncated because it is 30 characters max in the database.
4. Two roles of the cyclic relationship type were named parent and child as explained above.
5. The cardinalities set by DB-Main were compared, one by one, with the ones we had derived by hand before the transformation: all 40 match.

The CS was then checked by counting its objects in the saved project: it has 40 relationship types (21 in 1-1 / 0-N, 19 in 0-1 / 0-N) and no FK left. The commands are in [`REPRODUCE.md`](../../REPRODUCE.md#16-conceptual-schema).

## Diagram

The CS in DB-Main (*Graph Standard* view): ![conceptual schema](cs.png). 