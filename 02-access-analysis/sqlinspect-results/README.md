# sqlinspect-results

Step 2.1 (SQLInspect runs) and the SQLInspect half of the step 2.3 inventory. Commands: [`REPRODUCE.md`](../../REPRODUCE.md#21-sqlinspect) (2.1) and [`REPRODUCE.md`](../../REPRODUCE.md#23-structured-access-inventory) (2.3).

| Path | Content |
|---|---|
| [`raw/`](raw/) | Raw SQLInspect outputs, one folder per run (`asset`, `base`, `asset-schema`, `base-schema`). Explained in [`SQLINSPECT_OUTPUTS.md`](SQLINSPECT_OUTPUTS.md) |
| [`filtered/`](filtered/) | One CSV per run (`<run>-queries.csv`) and a comparison of the runs (`summary.md`), written by `tools/sqlinspect/sqlinspect_summary.py` |
| [`accesses_sqlinspect.csv`](accesses_sqlinspect.csv) | **Inventory of step 2.3**: the 641 queries of the two final runs (`asset-schema`, `base-schema`), in the same columns as [`../other-accesses/accesses_other.csv`](../other-accesses/accesses_other.csv), plus `in_scope` and `sql`. Written by `tools/sqlinspect/make_inventory.py`; generated, do not edit by hand |

`accesses_sqlinspect.csv` keeps all the queries, not only those on the studied tables: `in_scope = yes` for **none** of them, so a filtered file would be empty. 606 of the 641 queries are `{{na}}` (SQL not rebuilt), hence an empty `operation`. Why SQLInspect finds nothing on our tables: [`../README.md`](../README.md#21-sqlinspect-analysis).
