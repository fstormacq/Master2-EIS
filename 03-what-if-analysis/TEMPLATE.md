# SXX: <title of the change>

| | |
|---|---|
| Change | <one sentence> |
| Elements | <tables and columns concerned> |
| Level | <conceptual, logical or physical> |
| Class | <S+, S- or S=, and why in one sentence> |

## 1. Change in the schema

```sql
-- before
...
-- after
...
```

Data: <is a migration of the existing rows needed, and can information be lost?>

## 2. Impacted code

Command: `uv run tools/column_usage/column_usage.py <TABLE or TABLE.COLUMN>`

| File | Line | Method | Use | What to change |
|---|---|---|---|---|
| | | | | |

Seen by the compiler: <the lines with getters and setters>. Not seen: <the lines with the name inside an SQL string or a view>.

## 3. Outside the Java code

- Generated classes to regenerate: <`I_…`, `X_…`>
- SQL views: <names, or none>
- Application dictionary: <`AD_Table` / `AD_Column` records to change>
- Migration script: <what the file of `migration/` must do>

## 4. What to do

1. <step>
2. <step>

Automatic propagation: <possible or not, and why>.

## Summary

| Files | Lines | Not seen by the compiler | Difficulty |
|---|---|---|---|
| | | | <low, medium or high> |
