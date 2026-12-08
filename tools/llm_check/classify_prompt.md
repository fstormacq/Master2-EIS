You check candidate database accesses found by a regex script in ADempiere (Java).
File paths are relative to `target/`. The studied tables are listed in
`database-scope/studied-tables.txt`.

For each candidate below, open the file at the given line and fill in:
- `is_access`: `yes` if this line reads or writes one of the studied tables, else `no`
- `operation`: `SELECT`, `INSERT`, `UPDATE`, `DELETE`, or `SAVE` (a `save()` that can be an INSERT or an UPDATE)
- `tables`: studied tables accessed, upper case, separated by `;`
- `end_line`: last line of the statement
- `quote`: the code of the given line, copied exactly

Answer with CSV only, no other text, one row per candidate, same `file` and `line` as the input:
file,line,is_access,operation,tables,end_line,quote

Candidates:
