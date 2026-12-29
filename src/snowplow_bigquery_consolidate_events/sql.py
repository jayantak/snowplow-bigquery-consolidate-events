"""Build the consolidated view from a table schema. Nothing here talks to BigQuery."""

from __future__ import annotations

import logging
import re
from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, replace
from textwrap import indent

logger = logging.getLogger(__name__)

# The API reports legacy type names. Types not listed here have the same name in both.
STANDARD_TYPES = {
    "INTEGER": "INT64",
    "FLOAT": "FLOAT64",
    "BOOLEAN": "BOOL",
    "RECORD": "STRUCT",
}

# Each type coerces to the ones after it, per BigQuery's supertype rules.
NUMERIC_TYPES = ("INT64", "NUMERIC", "BIGNUMERIC", "FLOAT64")

# Types that always survive CAST(x AS STRING). BYTES fails on invalid UTF-8.
STRING_CASTABLE = {*NUMERIC_TYPES, "STRING", "BOOL", "DATE", "DATETIME", "TIME", "TIMESTAMP"}

# contexts_com_acme_user_1, contexts_com_acme_user_1_0_2 or
# contexts_com_acme_user_1_0_2_recovered_9999999
VERSIONED_COLUMN = re.compile(
    r"(?P<base>.+?)_(?P<major>\d+)(?P<minor>_\d+_\d+)?(?:_recovered_\w+)?", re.IGNORECASE
)


class SchemaError(ValueError):
    """The requested view cannot be built from this schema."""


@dataclass(frozen=True)
class Field:
    name: str
    type: str
    repeated: bool = False
    fields: tuple[Field, ...] = ()

    @classmethod
    def from_api(cls, raw: dict) -> Field:
        """Read a field in the JSON form that the BigQuery API and `bq show --schema` use."""
        type_ = raw["type"].upper()
        return cls(
            name=raw["name"],
            type=STANDARD_TYPES.get(type_, type_),
            repeated=raw.get("mode", "NULLABLE").upper() == "REPEATED",
            fields=tuple(cls.from_api(child) for child in raw.get("fields", ())),
        )

    @property
    def sql_type(self) -> str:
        type_ = self.type
        if self.fields:
            type_ += f"<{', '.join(f'`{f.name}` {f.sql_type}' for f in self.fields)}>"
        return f"ARRAY<{type_}>" if self.repeated else type_


def build_view(
    schema: Sequence[Field], contexts: Sequence[str], project: str, dataset: str, table: str
) -> str:
    """Return a CREATE OR REPLACE VIEW statement with one merged column per context."""
    repeats = [name for name, n in Counter(c.lower() for c in contexts).items() if n > 1]
    if repeats:
        raise SchemaError(f"context given more than once: {', '.join(repeats)}")

    versions = {context: find_versions(schema, context) for context in contexts}
    merged = {column for columns in versions.values() for column in columns}
    dropped = [f.name for f in schema if f.type == "STRUCT" and f not in merged]
    if dropped:
        logger.warning(
            "the view leaves out these RECORD columns, which no context matches: %s",
            ", ".join(dropped),
        )

    columns = [f"e.`{f.name}`" for f in schema if f.type != "STRUCT"]
    columns += [merge_columns(context, found) for context, found in versions.items()]
    return (
        f"CREATE OR REPLACE VIEW `{project}.{dataset}.consolidated_{table}` AS (\n"
        f"SELECT\n{_lines(columns)}\n"
        f"FROM `{project}.{dataset}.{table}` AS e\n"
        ")"
    )


def find_versions(schema: Iterable[Field], context: str) -> list[Field]:
    """Return the columns that hold a version of the context, in table order."""
    wanted = context.lower()
    found = []
    bases = set()
    for column in schema:
        name = column.name.lower()
        base, prefixes = name, {name}
        if match := VERSIONED_COLUMN.fullmatch(name):
            base = match["base"]
            major = f"{base}_{match['major']}"
            prefixes |= {base, major, major + (match["minor"] or "")}
        if wanted in prefixes:
            found.append(column)
            bases.add(base)

    if not found:
        raise SchemaError(f"no column in the table is a version of '{context}'")
    names = ", ".join(column.name for column in found)
    if len(bases) > 1:
        raise SchemaError(f"'{context}' matches columns of more than one schema: {names}")
    if any(column.type != "STRUCT" for column in found):
        raise SchemaError(f"'{context}' matches a column that is not a RECORD: {names}")
    if len({column.repeated for column in found}) > 1:
        raise SchemaError(f"'{context}' matches both REPEATED and NULLABLE columns: {names}")
    return found


def merge_columns(context: str, versions: Sequence[Field]) -> str:
    target = merge_fields(versions, context)
    if target.repeated:
        # ARRAY() is never NULL. ARRAY_CONCAT returns NULL if any argument is NULL.
        function = "ARRAY_CONCAT"
        values = [_convert_array(v, target, f"e.`{v.name}`") for v in versions]
    else:
        function = "COALESCE"
        values = [_convert(v, target, f"e.`{v.name}`") for v in versions]
    return f"{function}(\n{_lines(values)}\n) AS `{context}`"


def merge_fields(versions: Sequence[Field], path: str) -> Field:
    """Return one field that can hold the values of every version."""
    first = versions[0]
    types = {f.type for f in versions}

    if len({f.repeated for f in versions}) > 1:
        merged = Field(first.name, "JSON")
    elif types == {"STRUCT"}:
        children: dict[str, list[Field]] = {}
        for version in versions:
            for child in version.fields:
                children.setdefault(child.name.lower(), []).append(child)
        return replace(
            first,
            fields=tuple(merge_fields(c, f"{path}.{c[0].name}") for c in children.values()),
        )
    elif len(types) == 1:
        return first
    elif types <= set(NUMERIC_TYPES):
        merged = replace(first, type=max(types, key=NUMERIC_TYPES.index))
    elif types <= STRING_CASTABLE:
        merged = replace(first, type="STRING")
    else:
        merged = replace(first, type="JSON", fields=())

    logger.warning(
        "%s has a different type in some versions (%s), so the view converts it to %s",
        path,
        ", ".join(dict.fromkeys(f.sql_type for f in versions)),
        merged.sql_type,
    )
    return merged


def _convert(source: Field | None, target: Field, path: str, depth: int = 0) -> str:
    """Return an expression that reads `path`, a `source`, as the type of `target`."""
    if source is None:
        return f"{target.sql_type}[]" if target.repeated else f"CAST(NULL AS {target.sql_type})"
    if source.sql_type == target.sql_type:
        return path
    if source.repeated and target.repeated:
        return _convert_array(source, target, path, depth)
    if target.type == "JSON":
        # TO_JSON turns a SQL NULL into a JSON null, which COALESCE and IS NULL do not skip.
        return f"IF({path} IS NULL, NULL, TO_JSON({path}))"
    if target.type == "STRUCT":
        return (
            f"IF({path} IS NULL, NULL, STRUCT(\n"
            f"{_lines(_convert_children(source, target, path, depth))}\n"
            "))"
        )
    return f"CAST({path} AS {target.type})"


def _convert_array(source: Field, target: Field, path: str, depth: int = 0) -> str:
    item = f"item_{depth}"
    if target.type == "STRUCT":
        select = "SELECT AS STRUCT\n" + _lines(_convert_children(source, target, item, depth + 1))
    else:
        element = _convert(
            replace(source, repeated=False), replace(target, repeated=False), item, depth + 1
        )
        select = f"SELECT {element}"
    # Without ORDER BY, BigQuery does not promise to keep the order of the elements.
    query = (
        f"{select}\n"
        f"FROM UNNEST({path}) AS {item} WITH OFFSET AS {item}_offset\n"
        f"ORDER BY {item}_offset"
    )
    return f"ARRAY(\n{indent(query, '  ')}\n)"


def _convert_children(source: Field, target: Field, path: str, depth: int) -> list[str]:
    children = {child.name.lower(): child for child in source.fields}
    expressions = []
    for child in target.fields:
        found = children.get(child.name.lower())
        child_path = f"{path}.`{found.name if found else child.name}`"
        expressions.append(f"{_convert(found, child, child_path, depth)} AS `{child.name}`")
    return expressions


def _lines(expressions: Iterable[str]) -> str:
    return indent(",\n".join(expressions), "  ")
