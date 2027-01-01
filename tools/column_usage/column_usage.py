#!/usr/bin/env python3
"""Steps 2.5 and 3.1: where the hand-written Java code uses the columns of the studied tables.

Usage (from the repository root):
    uv run tools/column_usage/column_usage.py
        Step 2.5: search the 22 tables and write the CSV files of
        02-access-analysis/logical-subschema/.
    uv run tools/column_usage/column_usage.py A_ASSET
    uv run tools/column_usage/column_usage.py A_ASSET.A_ASSET_GROUP_ID
        Step 3.1: print the code impacted by a change of this table or column.

Only the Python standard library is used. The rules are explained in
02-access-analysis/logical-subschema/README.md.
"""

import argparse
import bisect
import csv
import re
import sys
from collections import Counter
from dataclasses import dataclass
from operator import itemgetter
from pathlib import Path

REPOSITORY = Path(__file__).resolve().parents[2]
JAVA_ROOT = REPOSITORY / "target"
GENERATED_MODELS = JAVA_ROOT / "base/src/org/adempiere/core/domains/models"
SQL_VIEWS = JAVA_ROOT / "db/ddlutils/postgresql/views"
PHYSICAL_SCHEMA = REPOSITORY / "01-schema-reconstruction/physical-schema"
ACCESS_INVENTORY = REPOSITORY / "02-access-analysis/other-accesses/accesses_other.csv"
OUTPUT_FOLDER = REPOSITORY / "02-access-analysis/logical-subschema"

EXPECTED_TABLES = 22
EXPECTED_COLUMNS = 704
TECHNICAL_COLUMNS = {"AD_CLIENT_ID", "AD_ORG_ID", "ISACTIVE", "CREATED",
                     "CREATEDBY", "UPDATED", "UPDATEDBY", "UUID"}
CHECKED_BY_HAND = {("A_ASSET_GROUP", "ISONEASSETPERUOM"),
                   ("A_ASSET_DISPOSED", "A_ASSET_STATUS"),
                   ("A_ASSET_ADDITION", "CURRENCYRATE"),
                   ("A_ASSET_GROUP_ACCT", "USELIFEMONTHS"),
                   ("A_ASSET_GROUP_ACCT", "USELIFEMONTHS_F"),
                   ("A_ASSET_GROUP_ACCT", "A_DEPRECIATION_MANUAL_PERIOD"),
                   ("A_ASSET_ACCT", "A_DEPRECIATION_MANUAL_PERIOD")}

USAGE_FIELDS = ["table", "column", "file", "line", "method", "kind",
                "operation", "confidence", "snippet"]
COLUMN_FIELDS = ["table", "column", "status", "in_lss", "reads", "writes",
                 "references", "copies", "ambiguous"]
STATUSES = ["used", "key", "technical", "copied", "ambiguous", "unused"]
LSS_STATUSES = ["used", "key", "technical"]
TABLE_FIELDS = ["table", "accesses", "columns", *STATUSES, "in_lss"]

GENERIC_CLASSES = {"", "PO", "GridTab", "SetGetModel", "SetGetUtil", "UseLife",
                   "UseLifeImpl", "Model"}
TEXT_CLASSES = {"String", "StringBuffer", "StringBuilder"}

STRING_OR_COMMENT = re.compile(
    r'"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])*\'|//[^\n]*|/\*.*?\*/', re.DOTALL)
STRING_LITERAL = re.compile(r'"(?:\\.|[^"\\\n])*"')
MODEL_CLASS = re.compile(r"\bclass\s+(\w+)\s+extends\s+X_(A_\w+)")
DECLARATION = re.compile(
    r"\b([A-Z]\w*)(?:<([\w\s,.?]*)>)?(?:\s*\[\s*\])*\s+(\w+)\s*(?=[=;:,)])")
METHOD = re.compile(
    r"\b([A-Z]\w*|void|int|boolean|long|double)(?:<[^<>;(){}]*>)?(?:\s*\[\s*\])*"
    r"\s+(\w+)\s*\([^(){};]*\)\s*(?:throws\s+[\w\s,.]+)?\{")
CONSTRUCTOR = re.compile(
    r"\b(?:public|protected|private)\s+()([A-Z]\w*)\s*\([^(){};]*\)\s*(?:throws\s+[\w\s,.]+)?\{")
ACCESSOR = re.compile(r"(?<!\w)(get|set|is)([A-Z]\w*)\s*\(")
NAMED_ACCESSOR = re.compile(
    r'(?<!\w)(get|set|is)(?:_Value|_AttrValue|Value)\w*\s*\(\s*(?:\w+\s*,\s*)?"(\w+)"')
COPY_CALL = re.compile(r"\bcopyValues\s*\(\s*(\w+)\s*,\s*(\w+)\s*[,)]")
COLUMN_CONSTANT = re.compile(r"(?:\b(\w+)\s*\.\s*)?\bCOLUMNNAME_(\w+)")
TABLE_CONSTANT = re.compile(r"(?:\b(\w+)\s*\.\s*)?\bTable_Name\b")
SQL_KEYWORD = re.compile(r"\b(SELECT|UPDATE|INSERT|DELETE|FROM|JOIN)\b", re.IGNORECASE)
SQL_TABLE = re.compile(
    r"\b(?:FROM|JOIN|UPDATE|INTO)\s+(?!SET\b|WHERE\b)(\w+)(?:\s+(?:AS\s+)?(\w+))?", re.IGNORECASE)
SQL_WORD = re.compile(r"(?:\b(\w+)\.)?\b([A-Za-z]\w*)\b")
SQL_SET_CLAUSE = re.compile(r"\bSET\b(.*?)(?:\bWHERE\b|$)", re.IGNORECASE | re.DOTALL)
CALL_NAME = re.compile(r"(\bnew\s+)?([\w.]+)$")
CAST = re.compile(r"\s*\(\s*(\w+)\s*\)")
TABLE_WITH_ALIAS = re.compile(r"\b(A_\w+)\s+(?:AS\s+)?(\w+)\b", re.IGNORECASE)
LAST_IDENTIFIER = re.compile(r"(\w+)$")
IDENTIFIER = re.compile(r"\b[A-Za-z_]\w*\b")


@dataclass
class Schema:
    columns: dict
    keys: dict
    class_tables: dict
    return_types: dict
    shared_return_types: dict
    exclusive_columns: dict


@dataclass
class JavaFile:
    path: str
    class_name: str
    text: str
    code: str
    skeleton: str
    line_starts: list
    separators: list
    declarations: dict
    methods: list


class CheckError(Exception):
    pass


def read_csv(path):
    """
    Read a CSV file.

    Parameters
    ----------
    path : Path
        File to read.

    Return
    ------
    list of dict
        One dictionary per row.
    """
    with path.open(newline="", encoding="utf-8") as csv_file:
        return list(csv.DictReader(csv_file))


def write_csv(path, fields, rows):
    """
    Write rows to a CSV file.

    Parameters
    ----------
    path : Path
        File to write.
    fields : list of str
        Columns of the file, in order.
    rows : list of dict
        Rows to write.

    Return
    ------
    None
    """
    with path.open("w", newline="", encoding="utf-8") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def replace_by_spaces(text):
    """
    Replace every character by a space, except the line breaks.

    Parameters
    ----------
    text : str

    Return
    ------
    str
        Text of the same length, so that positions and lines do not move.
    """
    return re.sub(r"[^\n]", " ", text)


def hide_comment(match):
    """
    Hide a comment and keep a string literal.

    Parameters
    ----------
    match : re.Match
        Match of STRING_OR_COMMENT.

    Return
    ------
    str
    """
    if match.group().startswith("/"):
        return replace_by_spaces(match.group())
    return match.group()


def hide_string_content(match):
    """
    Hide the content of a string literal and keep its quotes.

    Parameters
    ----------
    match : re.Match
        Match of STRING_OR_COMMENT.

    Return
    ------
    str
    """
    quote = match.group()[0]
    return quote + replace_by_spaces(match.group()[1:-1]) + quote


def find_declarations(skeleton):
    """
    Find the variables, parameters and fields declared with a class.

    Parameters
    ----------
    skeleton : str
        Java code without comments and string contents.

    Return
    ------
    dict
        Variable name -> list of (position, class name, element class name).
        The element class is the one between < >, for example in List<MAsset>.
    """
    declarations = {}
    for match in DECLARATION.finditer(skeleton):
        class_name, element_class, variable = match.groups()
        declaration = (match.start(), class_name, (element_class or "").strip())
        declarations.setdefault(variable, []).append(declaration)
    return declarations


def find_closing(skeleton, opening_position):
    """
    Find the brace that closes a block.

    Parameters
    ----------
    skeleton : str
        Java code without comments and string contents.
    opening_position : int
        Position of the opening brace.

    Return
    ------
    int
        Position of the closing brace, or the end of the code.
    """
    depth = 0
    for match in re.compile(r"[{}]").finditer(skeleton, opening_position):
        depth += 1 if match.group() == "{" else -1
        if depth == 0:
            return match.start()
    return len(skeleton)


def find_methods(skeleton):
    """
    Find the methods and constructors with the extent of their body.

    Parameters
    ----------
    skeleton : str
        Java code without comments and string contents.

    Return
    ------
    list of tuple
        (start, end, name), sorted by start.
    """
    methods = []
    for pattern in (METHOD, CONSTRUCTOR):
        for match in pattern.finditer(skeleton):
            end = find_closing(skeleton, match.end() - 1)
            methods.append((match.start(), end, match.group(2)))
    return sorted(methods)


def load_java_file(path):
    """
    Read a Java file and prepare the views of its code used by the searches.

    Parameters
    ----------
    path : Path
        Java file, inside JAVA_ROOT.

    Return
    ------
    JavaFile
        text: original content; code: without comments; skeleton: without
        comments and string contents. The three have the same length.
    """
    text = path.read_text(encoding="utf-8", errors="replace")
    code = STRING_OR_COMMENT.sub(hide_comment, text)
    skeleton = STRING_OR_COMMENT.sub(hide_string_content, code)
    line_starts = [0]
    for match in re.finditer(r"\n", text):
        line_starts.append(match.end())
    separators = []
    for match in re.finditer(r"[;{}]", skeleton):
        separators.append(match.start())
    return JavaFile(path=path.relative_to(JAVA_ROOT).as_posix(), class_name=path.stem,
                    text=text, code=code, skeleton=skeleton, line_starts=line_starts,
                    separators=separators, declarations=find_declarations(skeleton),
                    methods=find_methods(skeleton))


def list_java_files():
    """
    List the hand-written Java files.

    Return
    ------
    list of Path
        Sorted files, without the tests and the generated I_* and X_* classes.
    """
    java_files = []
    for path in JAVA_ROOT.rglob("*.java"):
        folders = path.relative_to(JAVA_ROOT).parts
        is_test = "test" in folders or "tests" in folders
        if not is_test and GENERATED_MODELS not in path.parents:
            java_files.append(path)
    return sorted(java_files)


def load_columns():
    """
    Read the physical schema of step 1.3.

    Return
    ------
    tuple of dict
        Table -> set of its columns, and table -> set of its key columns
        (primary key and declared foreign keys).
    """
    columns = {}
    for row in read_csv(PHYSICAL_SCHEMA / "columns.csv"):
        columns.setdefault(row["table_name"], set()).add(row["column_name"])
    keys = {}
    for table in columns:
        keys[table] = set()
    for row in read_csv(PHYSICAL_SCHEMA / "primary_keys.csv"):
        if row["kind"] == "PRIMARY KEY":
            keys[row["table_name"]].add(row["column_name"])
    for row in read_csv(PHYSICAL_SCHEMA / "foreign_keys.csv"):
        keys[row["table_name"]].add(row["column_name"])
    return columns, keys


def check_schema(columns):
    """
    Stop if the physical schema does not have the expected size.

    Parameters
    ----------
    columns : dict
        Table -> set of its columns.

    Return
    ------
    None
    """
    total = 0
    for table_columns in columns.values():
        total += len(table_columns)
    if len(columns) != EXPECTED_TABLES or total != EXPECTED_COLUMNS:
        raise CheckError(f"{len(columns)} tables and {total} columns in columns.csv, "
                         f"expected {EXPECTED_TABLES} and {EXPECTED_COLUMNS}")


def map_classes_to_tables(tables, java_paths):
    """
    Associate the ORM classes with the studied tables.

    Parameters
    ----------
    tables : iterable of str
    java_paths : list of Path
        Hand-written Java files.

    Return
    ------
    dict
        Class name -> table, for I_A_Asset, X_A_Asset and MAsset.
    """
    class_tables = {}
    for path in GENERATED_MODELS.glob("[IX]_A_*.java"):
        table = path.stem[2:].upper()
        if table in tables:
            class_tables[path.stem] = table
    for path in java_paths:
        if path.name.startswith("M"):
            match = MODEL_CLASS.search(path.read_text(encoding="utf-8", errors="replace"))
            if match and match.group(2).upper() in tables:
                class_tables[match.group(1)] = match.group(2).upper()
    return class_tables


def find_return_types(class_tables, java_paths):
    """
    Find which methods return an object, to follow chained calls.

    Parameters
    ----------
    class_tables : dict
        Class name -> table.
    java_paths : list of Path
        Hand-written Java files.

    Return
    ------
    tuple of dict
        (table, method) -> returned class, for the classes of the studied
        tables, and method -> returned class, for the getters of every
        generated class that return an object of a studied table.

    Note
    ----
    The second dictionary resolves invoiceLine.getA_Asset().getName():
    getA_Asset() returns an I_A_Asset in every class that has it.
    """
    signature = re.compile(r"\bpublic\s+(?:static\s+|final\s+)*([\w.]+)\s+(\w+)\s*\(")
    return_types = {}
    shared_return_types = {}
    model_paths = sorted(GENERATED_MODELS.glob("X_*.java"))
    for path in java_paths:
        if path.stem in class_tables:
            model_paths.append(path)
    for path in model_paths:
        text = path.read_text(encoding="utf-8", errors="replace")
        for returned_class, method in signature.findall(text):
            returned_class = returned_class.split(".")[-1]
            if path.stem in class_tables:
                return_types[(class_tables[path.stem], method)] = returned_class
            elif returned_class in class_tables:
                shared_return_types[method] = returned_class
    return return_types, shared_return_types


def find_exclusive_columns(columns):
    """
    Find the columns whose name exists only in the studied tables.

    Parameters
    ----------
    columns : dict
        Table -> set of its columns.

    Return
    ------
    dict
        Column -> list of the studied tables that have it.
    """
    constant = re.compile(r"\bCOLUMNNAME_(\w+)\s*=")
    other_columns = set()
    for path in GENERATED_MODELS.glob("I_*.java"):
        if path.stem[2:].upper() not in columns:
            text = path.read_text(encoding="utf-8", errors="replace")
            for column in constant.findall(text):
                other_columns.add(column.upper())
    exclusive_columns = {}
    for table in sorted(columns):
        for column in columns[table] - other_columns:
            exclusive_columns.setdefault(column, []).append(table)
    return exclusive_columns


def load_schema(java_paths):
    """
    Gather everything the searches need to know about the studied tables.

    Parameters
    ----------
    java_paths : list of Path
        Hand-written Java files.

    Return
    ------
    Schema
    """
    columns, keys = load_columns()
    check_schema(columns)
    class_tables = map_classes_to_tables(columns, java_paths)
    return_types, shared_return_types = find_return_types(class_tables, java_paths)
    return Schema(columns=columns, keys=keys, class_tables=class_tables,
                  return_types=return_types, shared_return_types=shared_return_types,
                  exclusive_columns=find_exclusive_columns(columns))


def find_declaration(java_file, variable, position):
    """
    Find the declaration of a variable that is valid at a position.

    Parameters
    ----------
    java_file : JavaFile
    variable : str
    position : int
        Position where the variable is used.

    Return
    ------
    tuple or None
        (position, class name, element class name) of the closest declaration
        above, or of the first one below (field declared after the method).
    """
    declarations = java_file.declarations.get(variable, [])
    closest = declarations[0] if declarations else None
    for declaration in declarations:
        if declaration[0] <= position:
            closest = declaration
    return closest


def find_opening(skeleton, closing_position):
    """
    Find the bracket that matches a closing one, going backwards.

    Parameters
    ----------
    skeleton : str
        Java code without comments and string contents.
    closing_position : int
        Position of a closing parenthesis or square bracket.

    Return
    ------
    int
        Position of the opening bracket, or 0.
    """
    depth = 0
    for position in range(closing_position, -1, -1):
        if skeleton[position] in ")]":
            depth += 1
        elif skeleton[position] in "([":
            depth -= 1
            if depth == 0:
                return position
    return 0


def class_of_call(java_file, schema, opening, closing):
    """
    Find the class of the object returned by a call, a cast or a constructor.

    Parameters
    ----------
    java_file : JavaFile
    schema : Schema
    opening, closing : int
        Positions of the parentheses of the call.

    Return
    ------
    str
        Class name, or "" if it is unknown.
    """
    before = java_file.skeleton[max(0, opening - 200):opening].rstrip()
    call = CALL_NAME.search(before)
    if not call:
        cast = CAST.match(java_file.skeleton[opening + 1:closing])
        return cast.group(1) if cast else ""
    is_constructor, name = call.groups()
    if is_constructor:
        return name.split(".")[-1]
    method = name.split(".")[-1]
    receiver_end = len(java_file.skeleton[:opening].rstrip()) - len(method)
    receiver = class_of_receiver(java_file, schema, receiver_end)
    table = schema.class_tables.get(receiver)
    if (table, method) in schema.return_types:
        return schema.return_types[(table, method)]
    if method == "get":
        variable = LAST_IDENTIFIER.search(name[:-len(".get")])
        declaration = variable and find_declaration(java_file, variable.group(1), opening)
        if declaration:
            return declaration[2]
    return schema.shared_return_types.get(method, "")


def class_of_receiver(java_file, schema, position):
    """
    Find the class of the object on which a method is called.

    Parameters
    ----------
    java_file : JavaFile
    schema : Schema
    position : int
        Position of the first letter of the method name.

    Return
    ------
    str
        Class name, or "" if it is unknown. Without receiver, the class of
        the file.
    """
    skeleton = java_file.skeleton
    end = len(skeleton[:position].rstrip())
    if end == 0 or skeleton[end - 1] != ".":
        return java_file.class_name
    end = len(skeleton[:end - 1].rstrip())
    if skeleton[end - 1] == ")":
        return class_of_call(java_file, schema, find_opening(skeleton, end - 1), end - 1)
    if skeleton[end - 1] == "]":
        end = len(skeleton[:find_opening(skeleton, end - 1)].rstrip())
    identifier = LAST_IDENTIFIER.search(skeleton[max(0, end - 200):end])
    if not identifier:
        return ""
    name = identifier.group(1)
    if name in ("this", "super"):
        return java_file.class_name
    declaration = find_declaration(java_file, name, position)
    if declaration:
        return declaration[1]
    return name if name[0].isupper() else ""


def is_method_declaration(java_file, position):
    """
    Tell if a method name is being declared and not called.

    Parameters
    ----------
    java_file : JavaFile
    position : int
        Position of the first letter of the method name.

    Return
    ------
    bool
    """
    previous_word = re.search(r"([\w>\]]+)\s+$", java_file.skeleton[max(0, position - 100):position])
    return bool(previous_word) and previous_word.group(1) not in ("return", "else", "case", "throw")


def column_of_accessor(table_columns, prefix, name):
    """
    Find the column read or written by a getter or a setter.

    Parameters
    ----------
    table_columns : set of str
    prefix : str
        get, set or is.
    name : str
        Rest of the method name, for example A_Asset_Group_ID.

    Return
    ------
    str or None

    Note
    ----
    isOwned() reads ISOWNED, isProcessed() reads PROCESSED and
    getA_Asset_Group(), which returns the object, reads A_ASSET_GROUP_ID.
    """
    candidates = [name.upper()]
    if prefix == "is":
        candidates.append("IS" + name.upper())
    if prefix == "get":
        candidates.append(name.upper() + "_ID")
    for candidate in candidates:
        if candidate in table_columns:
            return candidate
    return None


def method_at(java_file, position):
    """
    Find the method that contains a position.

    Parameters
    ----------
    java_file : JavaFile
    position : int

    Return
    ------
    str
        Method name, or "" outside of any method.
    """
    name = ""
    for start, end, method in java_file.methods:
        if start <= position <= end:
            name = method
    return name


def make_usage(java_file, position, table, column, kind, operation, confidence):
    """
    Describe one use of a column.

    Parameters
    ----------
    java_file : JavaFile
    position : int
        Position of the use in the file.
    table, column : str
    kind : str
        ACCESSOR, NAMED_ACCESSOR, CONSTANT, COPY, SQL, SQL_FRAGMENT or QUERY.
    operation : str
        READ, WRITE, COPY or REFERENCE (the name is used, the operation is
        unknown).
    confidence : str
        certain or ambiguous.

    Return
    ------
    dict
        Row with the fields USAGE_FIELDS.
    """
    line = bisect.bisect_right(java_file.line_starts, position)
    snippet = java_file.text[java_file.line_starts[line - 1]:].split("\n", 1)[0]
    return {"table": table, "column": column, "file": java_file.path, "line": line,
            "method": method_at(java_file, position), "kind": kind, "operation": operation,
            "confidence": confidence, "snippet": " ".join(snippet.split())[:160]}


def find_accessor_usages(java_file, schema):
    """
    Find the getters and setters called on an object of a studied table.

    Parameters
    ----------
    java_file : JavaFile
    schema : Schema

    Return
    ------
    list of dict

    Note
    ----
    If the class of the object is unknown or generic (GENERIC_CLASSES), the
    call is kept as ambiguous, and only when the column name exists in no
    other table of ADempiere.
    """
    usages = []
    for match in ACCESSOR.finditer(java_file.skeleton):
        if is_method_declaration(java_file, match.start()):
            continue
        prefix, name = match.groups()
        operation = "WRITE" if prefix == "set" else "READ"
        receiver = class_of_receiver(java_file, schema, match.start())
        if receiver in schema.class_tables:
            table = schema.class_tables[receiver]
            column = column_of_accessor(schema.columns[table], prefix, name)
            if column:
                usages.append(make_usage(java_file, match.start(), table, column,
                                         "ACCESSOR", operation, "certain"))
        elif receiver in GENERIC_CLASSES:
            column = column_of_accessor(schema.exclusive_columns, prefix, name)
            for table in schema.exclusive_columns.get(column, []):
                usages.append(make_usage(java_file, match.start(), table, column,
                                         "ACCESSOR", operation, "ambiguous"))
    return usages


def find_named_accessor_usages(java_file, schema):
    """
    Find the columns accessed by name, as in set_Value("C_Project_ID", id).

    Parameters
    ----------
    java_file : JavaFile
    schema : Schema

    Return
    ------
    list of dict

    Note
    ----
    Same rule as find_accessor_usages for an object of unknown class, for
    example gridTab.setValue("UseLifeMonths", months).
    """
    usages = []
    for match in NAMED_ACCESSOR.finditer(java_file.code):
        prefix, name = match.groups()
        column = name.upper()
        operation = "WRITE" if prefix == "set" else "READ"
        receiver = class_of_receiver(java_file, schema, match.start())
        table = schema.class_tables.get(receiver)
        if table and column in schema.columns[table]:
            usages.append(make_usage(java_file, match.start(), table, column,
                                     "NAMED_ACCESSOR", operation, "certain"))
        elif receiver in GENERIC_CLASSES:
            for table in schema.exclusive_columns.get(column, []):
                usages.append(make_usage(java_file, match.start(), table, column,
                                         "NAMED_ACCESSOR", operation, "ambiguous"))
    return usages


def find_copy_usages(java_file, schema):
    """
    Find the columns copied from one record to another by PO.copyValues.

    Parameters
    ----------
    java_file : JavaFile
    schema : Schema

    Return
    ------
    list of dict

    Note
    ----
    copyValues(source, target) copies the columns that have the same name in
    both tables, except the keys and the technical columns. The code does not
    name them.
    """
    usages = []
    for match in COPY_CALL.finditer(java_file.skeleton):
        tables = []
        for variable in match.groups():
            declaration = find_declaration(java_file, variable, match.start())
            class_name = declaration[1] if declaration else ""
            if variable == "this":
                class_name = java_file.class_name
            tables.append(schema.class_tables.get(class_name))
        if None in tables:
            continue
        source, target = tables
        ignored_columns = TECHNICAL_COLUMNS | {"PROCESSING", source + "_ID"}
        copied_columns = schema.columns[source] & schema.columns[target] - ignored_columns
        for column in sorted(copied_columns):
            for table in sorted({source, target}):
                usages.append(make_usage(java_file, match.start(), table, column,
                                         "COPY", "COPY", "certain"))
    return usages


def find_constant_usages(java_file, schema):
    """
    Find the constants COLUMNNAME_* of the studied tables.

    Parameters
    ----------
    java_file : JavaFile
    schema : Schema

    Return
    ------
    list of dict
    """
    usages = []
    for match in COLUMN_CONSTANT.finditer(java_file.skeleton):
        class_name, column = match.groups()
        table = schema.class_tables.get(class_name or java_file.class_name)
        if table and column.upper() in schema.columns[table]:
            usages.append(make_usage(java_file, match.start(), table, column.upper(),
                                     "CONSTANT", "REFERENCE", "certain"))
    return usages


def keep_strings_only(code):
    """
    Keep the content of the string literals and hide the rest.

    Parameters
    ----------
    code : str
        Java code without comments.

    Return
    ------
    str
        Text of the same length.
    """
    strings_only = list(replace_by_spaces(code))
    for match in STRING_LITERAL.finditer(code):
        content = re.sub(r"\\[nrt]", "  ", match.group()[1:-1])
        strings_only[match.start() + 1:match.end() - 1] = content
    return "".join(strings_only)


def statement_bounds(java_file, position):
    """
    Find the Java statement that contains a position.

    Parameters
    ----------
    java_file : JavaFile
    position : int

    Return
    ------
    tuple of int
        Start and end of the statement.
    """
    index = bisect.bisect_left(java_file.separators, position)
    start = java_file.separators[index - 1] + 1 if index > 0 else 0
    end = java_file.separators[index] if index < len(java_file.separators) else len(java_file.code)
    return start, end


def statements_of_text(java_file, variable, position):
    """
    Find the statements that build the text held by a variable.

    Parameters
    ----------
    java_file : JavaFile
    variable : str
    position : int
        Position where the variable is used.

    Return
    ------
    list of tuple
        (start, end) of the declaration and of the statements of the same
        method that append to the variable or assign it. Empty if the variable
        is not a text.
    """
    declaration = find_declaration(java_file, variable, position)
    if not declaration or declaration[1] not in TEXT_CLASSES:
        return []
    statements = [statement_bounds(java_file, declaration[0])]
    method_end = statements[0][1]
    for start, end, name in java_file.methods:
        if start <= declaration[0] <= end:
            method_end = end
    addition = re.compile(rf"(?<![\w.]){variable}\s*(?:\.\s*append\s*\(|\+=|=(?!=))")
    for match in addition.finditer(java_file.skeleton, statements[0][1], method_end):
        following_declaration = find_declaration(java_file, variable, match.start())
        if following_declaration == declaration:
            statements.append(statement_bounds(java_file, match.start()))
    return statements


def tables_of_constants(java_file, schema, statement):
    """
    Find the studied tables named by a constant such as MAsset.Table_Name.

    Parameters
    ----------
    java_file : JavaFile
    schema : Schema
    statement : str
        Code of one statement.

    Return
    ------
    set of str
    """
    tables = set()
    for match in TABLE_CONSTANT.finditer(statement):
        table = schema.class_tables.get(match.group(1) or java_file.class_name)
        if table:
            tables.add(table)
    return tables


def find_written_columns(sql):
    """
    Find the columns assigned by the SET clause of an UPDATE.

    Parameters
    ----------
    sql : str

    Return
    ------
    set of str
    """
    written_columns = set()
    for clause in SQL_SET_CLAUSE.findall(sql):
        for column in re.findall(r"(?:^|,)\s*(?:\w+\.)?(\w+)\s*=", clause):
            written_columns.add(column.upper())
    return written_columns


def find_columns_in_sql(java_file, schema, statements, constant_tables, kind):
    """
    Find the columns of the studied tables named in an SQL text.

    Parameters
    ----------
    java_file : JavaFile
    schema : Schema
    statements : list of tuple
        (start, end) of the Java statements that hold the SQL in their string
        literals.
    constant_tables : set of str
        Tables of the query that are named by a Java constant.
    kind : str
        SQL or QUERY.

    Return
    ------
    list of dict

    Note
    ----
    A column without alias is certain if the query uses a single table,
    and ambiguous if it uses several.
    """
    tables = set(constant_tables)
    aliases = {}
    written_columns = set()
    for start, end in statements:
        sql = keep_strings_only(java_file.code[start:end])
        written_columns |= find_written_columns(sql)
        for table, alias in SQL_TABLE.findall(sql):
            tables.add(table.upper())
            aliases[table.upper()] = table.upper()
            aliases[alias.upper()] = table.upper()
    confidence = "certain" if len(tables) == 1 else "ambiguous"
    usages = []
    for start, end in statements:
        for match in SQL_WORD.finditer(keep_strings_only(java_file.code[start:end])):
            alias, word = match.groups()
            column = word.upper()
            operation = "WRITE" if column in written_columns else "READ"
            position = start + match.start(2)
            if alias:
                table = aliases.get(alias.upper())
                if column in schema.columns.get(table, set()):
                    usages.append(make_usage(java_file, position, table, column,
                                             kind, operation, "certain"))
                continue
            for table in sorted(tables):
                if column in schema.columns.get(table, set()):
                    usages.append(make_usage(java_file, position, table, column,
                                             kind, operation, confidence))
    return usages


def find_sql_usages(java_file, schema):
    """
    Find the columns named in SQL statements written in string literals.

    Parameters
    ----------
    java_file : JavaFile
    schema : Schema

    Return
    ------
    list of dict
    """
    usages = []
    visited_statements = set()
    for match in STRING_LITERAL.finditer(java_file.code):
        if not SQL_KEYWORD.search(match.group()):
            continue
        start, end = statement_bounds(java_file, match.start())
        statement = java_file.skeleton[start:end]
        if start in visited_statements or "new Query" in statement:
            continue
        statements = [(start, end)]
        for declaration in DECLARATION.finditer(statement):
            statements = statements_of_text(java_file, declaration.group(3), end) or statements
        visited_statements.add(start)
        constant_tables = tables_of_constants(java_file, schema, statement)
        usages += find_columns_in_sql(java_file, schema, statements, constant_tables, "SQL")
    return usages


def find_sql_fragment_usages(java_file, schema, known_usages):
    """
    Find the columns named with an alias in separate pieces of SQL.

    Parameters
    ----------
    java_file : JavaFile
    schema : Schema
    known_usages : list of dict
        Uses already found in the file, which are not repeated.

    Return
    ------
    list of dict

    Note
    ----
    The search windows declare "A_ASSET a" in one string and "a.VersionNo" in
    another. Always ambiguous: the alias may have another meaning elsewhere in
    the file.
    """
    strings = keep_strings_only(java_file.code)
    aliases = {}
    for table, alias in TABLE_WITH_ALIAS.findall(strings):
        if table.upper() in schema.columns:
            aliases[alias.upper()] = table.upper()
    location = itemgetter("table", "column", "line")
    known_locations = set(map(location, known_usages))
    usages = []
    for match in SQL_WORD.finditer(strings):
        alias, word = match.groups()
        table = aliases.get((alias or "").upper())
        if table and word.upper() in schema.columns[table]:
            usage = make_usage(java_file, match.start(2), table, word.upper(),
                               "SQL_FRAGMENT", "READ", "ambiguous")
            if location(usage) not in known_locations:
                usages.append(usage)
    return usages


def find_query_usages(java_file, schema):
    """
    Find the columns named in the clauses of the Query API.

    Parameters
    ----------
    java_file : JavaFile
    schema : Schema

    Return
    ------
    list of dict

    Note
    ----
    The where clause is often a variable: the statements that build each text
    variable of the call are searched too.
    """
    usages = []
    for match in re.finditer(r"\bnew\s+Query\s*\(", java_file.skeleton):
        start, end = statement_bounds(java_file, match.start())
        statement = java_file.skeleton[start:end]
        tables = tables_of_constants(java_file, schema, statement)
        if not tables:
            continue
        statements = [(start, end)]
        for variable in sorted(set(IDENTIFIER.findall(statement))):
            statements += statements_of_text(java_file, variable, start)
        usages += find_columns_in_sql(java_file, schema, statements, tables, "QUERY")
    return usages


def find_usages(java_paths, schema):
    """
    Find every use of a column of the studied tables.

    Parameters
    ----------
    java_paths : list of Path
        Hand-written Java files.
    schema : Schema

    Return
    ------
    list of dict
        Rows with the fields USAGE_FIELDS, sorted, without duplicates.
    """
    unique_usages = {}
    for path in java_paths:
        java_file = load_java_file(path)
        usages = (find_accessor_usages(java_file, schema)
                  + find_named_accessor_usages(java_file, schema)
                  + find_copy_usages(java_file, schema)
                  + find_constant_usages(java_file, schema)
                  + find_sql_usages(java_file, schema)
                  + find_query_usages(java_file, schema))
        usages += find_sql_fragment_usages(java_file, schema, usages)
        for usage in usages:
            identity = itemgetter("table", "column", "file", "line", "kind", "operation")(usage)
            if unique_usages.get(identity, usage)["confidence"] == "ambiguous":
                unique_usages[identity] = usage
            else:
                unique_usages.setdefault(identity, usage)
    return sorted(unique_usages.values(), key=itemgetter(*USAGE_FIELDS))


def count_table_accesses():
    """
    Count the accesses of the inventory of step 2.2 per table.

    Return
    ------
    Counter
        Table -> number of accesses.
    """
    accesses = Counter()
    for row in read_csv(ACCESS_INVENTORY):
        accesses.update(row["tables"].split(";"))
    return accesses


def summarise_columns(schema, usages, accesses):
    """
    Decide for each column if it belongs to the used logical subschema (LSS).

    Parameters
    ----------
    schema : Schema
    usages : list of dict
    accesses : Counter
        Table -> number of accesses in the inventory of step 2.2.

    Return
    ------
    list of dict
        Rows with the fields COLUMN_FIELDS, one per column.

    Note
    ----
    Status, first one that applies: used (a certain use, or a column of
    CHECKED_BY_HAND), key (primary or
    foreign key of a used table), technical (filled by PO in a used table),
    copied (only moved by PO.copyValues), ambiguous (only ambiguous uses),
    unused. The first three are in the LSS.
    """
    counts = Counter()
    used_tables = set(accesses)
    for usage in usages:
        measure = usage["operation"] if usage["confidence"] == "certain" else "AMBIGUOUS"
        counts[(usage["table"], usage["column"], measure)] += 1
        if usage["confidence"] == "certain":
            used_tables.add(usage["table"])
    rows = []
    for table in sorted(schema.columns):
        for column in sorted(schema.columns[table]):
            reads = counts[(table, column, "READ")]
            writes = counts[(table, column, "WRITE")]
            references = counts[(table, column, "REFERENCE")]
            copies = counts[(table, column, "COPY")]
            ambiguous = counts[(table, column, "AMBIGUOUS")]
            if reads + writes + references > 0 or (table, column) in CHECKED_BY_HAND:
                status = "used"
            elif table in used_tables and column in schema.keys[table]:
                status = "key"
            elif table in used_tables and column in TECHNICAL_COLUMNS:
                status = "technical"
            elif copies > 0:
                status = "copied"
            elif ambiguous > 0:
                status = "ambiguous"
            else:
                status = "unused"
            in_lss = "yes" if status in LSS_STATUSES else "no"
            rows.append({"table": table, "column": column, "status": status, "in_lss": in_lss,
                         "reads": reads, "writes": writes, "references": references,
                         "copies": copies, "ambiguous": ambiguous})
    return rows


def summarise_tables(column_rows, accesses):
    """
    Count the columns of each table per status.

    Parameters
    ----------
    column_rows : list of dict
        Rows of summarise_columns.
    accesses : Counter
        Table -> number of accesses in the inventory of step 2.2.

    Return
    ------
    list of dict
        Rows with the fields TABLE_FIELDS, one per table.
    """
    table_rows = {}
    for row in column_rows:
        table = row["table"]
        if table not in table_rows:
            table_rows[table] = dict.fromkeys(TABLE_FIELDS, 0)
            table_rows[table]["table"] = table
            table_rows[table]["accesses"] = accesses[table]
        table_rows[table]["columns"] += 1
        table_rows[table][row["status"]] += 1
        table_rows[table]["in_lss"] += row["in_lss"] == "yes"
    return list(table_rows.values())


def print_share(label, part, total):
    """
    Print a count with its share of a total.

    Parameters
    ----------
    label : str
    part, total : int

    Return
    ------
    None
    """
    print(f"  {label:<42} {part:>4} / {total:<4} {100 * part / total:5.1f} %")


def print_subschema(column_rows, table_rows, usages):
    """
    Print the summary of step 2.5.

    Parameters
    ----------
    column_rows, table_rows, usages : list of dict

    Return
    ------
    None
    """
    statuses = Counter()
    business_columns = 0
    used_business_columns = 0
    for row in column_rows:
        statuses[row["status"]] += 1
        if row["column"] not in TECHNICAL_COLUMNS:
            business_columns += 1
            used_business_columns += row["status"] == "used"
    used_tables = 0
    for row in table_rows:
        used_tables += row["in_lss"] > 0
    in_lss = 0
    for status in LSS_STATUSES:
        in_lss += statuses[status]
    print("Step 2.5: used logical subschema")
    print(f"  uses found: {len(usages)}")
    print_share("tables in the LSS", used_tables, len(table_rows))
    print_share("columns in the LSS", in_lss, len(column_rows))
    for status in STATUSES:
        print_share("  " + status, statuses[status], len(column_rows))
    print_share("non-technical columns used by the code", used_business_columns, business_columns)


def write_subschema(schema, usages):
    """
    Write and print the results of step 2.5.

    Parameters
    ----------
    schema : Schema
    usages : list of dict

    Return
    ------
    None
    """
    accesses = count_table_accesses()
    column_rows = summarise_columns(schema, usages, accesses)
    table_rows = summarise_tables(column_rows, accesses)
    write_csv(OUTPUT_FOLDER / "column_usages.csv", USAGE_FIELDS, usages)
    write_csv(OUTPUT_FOLDER / "used_columns.csv", COLUMN_FIELDS, column_rows)
    write_csv(OUTPUT_FOLDER / "used_tables.csv", TABLE_FIELDS, table_rows)
    print_subschema(column_rows, table_rows, usages)
    print(f"written: 3 CSV files in {OUTPUT_FOLDER.relative_to(REPOSITORY)}")


def find_views(table, column):
    """
    Find the SQL views that name a table, and a column if there is one.

    Parameters
    ----------
    table : str
    column : str
        "" to search the table only.

    Return
    ------
    list of str
        File names.
    """
    views = []
    for path in sorted(SQL_VIEWS.glob("*.sql")):
        text = path.read_text(encoding="utf-8", errors="replace")
        names_table = re.search(rf"\b{table}\b", text, re.IGNORECASE)
        names_column = re.search(rf"\b{column}\b", text, re.IGNORECASE)
        if names_table and names_column:
            views.append(path.name)
    return views


def print_code_locations(title, rows):
    """
    Print lines of code grouped by file.

    Parameters
    ----------
    title : str
    rows : list of tuple
        (file, line, description), sorted.

    Return
    ------
    None
    """
    files = set()
    for file, line, description in rows:
        files.add(file)
    print(f"\n{title}: {len(rows)} in {len(files)} files")
    previous_file = ""
    for file, line, description in rows:
        if file != previous_file:
            print(f"  {file}")
            previous_file = file
        print(f"    {line:>5}  {description}")


def print_impact(schema, usages, table, column):
    """
    Print the code impacted by a change of a table or a column (step 3.1).

    Parameters
    ----------
    schema : Schema
    usages : list of dict
    table : str
    column : str
        "" for the whole table.

    Return
    ------
    None
    """
    print(f"Step 3.1: impact of a change of {table}{'.' if column else ''}{column}")
    usage_rows = []
    for usage in usages:
        if usage["table"] == table and column in ("", usage["column"]):
            mark = " (ambiguous)" if usage["confidence"] == "ambiguous" else ""
            name = "" if column else usage["column"] + " "
            usage_rows.append((usage["file"], usage["line"],
                               f"{usage['method'] or '-'}: {name}{usage['operation']} "
                               f"{usage['kind']}{mark} | {usage['snippet']}"))
    print_code_locations("Uses of the columns", sorted(usage_rows))

    access_rows = []
    for access in read_csv(ACCESS_INVENTORY):
        if table in access["tables"].split(";"):
            access_rows.append((access["file"], int(access["line"]),
                                f"{access['operation']} {access['mechanism']} | {access['snippet']}"))
    print_code_locations(f"Accesses to {table} (inventory of step 2.2)", sorted(access_rows))

    print("\nGenerated classes to regenerate from the application dictionary")
    for class_name in sorted(schema.class_tables):
        if schema.class_tables[class_name] == table and class_name[:2] in ("I_", "X_"):
            print(f"  {class_name}.java")
    print("\nSQL views that name it")
    for view in find_views(table, column) or ["none"]:
        print(f"  {view}")


def parse_arguments():
    """
    Read the command line.

    Return
    ------
    argparse.Namespace
        element: "" for step 2.5, TABLE or TABLE.COLUMN for step 3.1.
    """
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("element", nargs="?", default="", metavar="TABLE[.COLUMN]",
                        help="print the impact of a change (step 3.1); "
                             "without it, write the results of step 2.5")
    return parser.parse_args()


def main():
    """
    Run step 2.5, or step 3.1 if a table or a column is given.

    Return
    ------
    None
    """
    table, dot, column = parse_arguments().element.upper().partition(".")
    java_paths = list_java_files()
    schema = load_schema(java_paths)
    if table and table not in schema.columns:
        raise CheckError(f"{table} is not a studied table")
    if column and column not in schema.columns[table]:
        raise CheckError(f"{table} has no column {column}")
    usages = find_usages(java_paths, schema)
    if table:
        print_impact(schema, usages, table, column)
    else:
        write_subschema(schema, usages)


if __name__ == "__main__":
    try:
        main()
    except CheckError as error:
        sys.exit(f"ERROR: {error}")
