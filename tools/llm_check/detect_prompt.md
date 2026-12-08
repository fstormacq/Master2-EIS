Find the database accesses to the studied tables in the ADempiere (Java) files listed below.
The studied tables are listed in `database-scope/studied-tables.txt`.

An access is a line that reads or writes one of these tables: SQL executed through
`DB.*` or JDBC, a `new Query(...)` on the table, or a model object (`M*`, `X_A_*`)
loaded by id, saved or deleted. Getters and setters are not accesses.
Skip the generated files `I_*.java` and `X_*.java`.

Answer with CSV only, no other text, one row per access:
file,line,mechanism,operation,tables,quote
- `file`: path relative to `target/`; `line`: line of the call (for SQL: line of the string)
- `mechanism`: `SQL`, `QUERY_API`, `PO` or `JDBC_HELPER`
- `operation`: `SELECT`, `INSERT`, `UPDATE`, `DELETE`, or `SAVE` (a `save()` that can be an INSERT or an UPDATE)
- `tables`: studied tables accessed, upper case, separated by `;`
- `quote`: the code of that line, copied exactly

Files:
