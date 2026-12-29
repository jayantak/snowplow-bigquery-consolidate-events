"""Command line entry point: read a table schema, then print the view statement."""

from __future__ import annotations

import argparse
import json
import logging
import sys
from collections.abc import Sequence

from google.api_core.exceptions import GoogleAPIError
from google.auth.exceptions import GoogleAuthError
from google.cloud import bigquery

from .sql import Field, SchemaError, build_view


def main(argv: Sequence[str] | None = None) -> None:
    args = parse_args(argv)
    # Only SQL goes to stdout, so the output is safe to pipe.
    logging.basicConfig(
        stream=sys.stderr, level=logging.WARNING, format="%(levelname)s: %(message)s"
    )
    try:
        if args.schema_file:
            schema = read_schema_file(args.schema_file)
        else:
            schema = fetch_schema(args.project, args.dataset_id, args.table_id)
        sql = build_view(schema, args.contexts, args.project, args.dataset_id, args.table_id)
    except (SchemaError, OSError, GoogleAPIError, GoogleAuthError) as error:
        sys.exit(f"ERROR: {error}")
    print(sql)


def parse_args(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="snowplow-bigquery-consolidate-events",
        description="Print a BigQuery view that merges the version columns of Snowplow contexts.",
    )
    parser.add_argument("-p", "--project", required=True, type=identifier)
    parser.add_argument("-d", "--dataset_id", required=True, type=identifier)
    parser.add_argument("-t", "--table_id", required=True, type=identifier)
    parser.add_argument(
        "-c",
        "--contexts",
        nargs="+",
        required=True,
        help="column names without some or all of the version, such as "
        "contexts_com_acme_user_1 or contexts_com_acme_user",
    )
    parser.add_argument(
        "--schema-file",
        help="read the schema from the JSON that `bq show --schema --format=prettyjson` "
        "prints, instead of from BigQuery",
    )
    return parser.parse_args(argv)


def identifier(value: str) -> str:
    if not value or any(c in "`\\" or not c.isprintable() for c in value):
        raise argparse.ArgumentTypeError(f"not a BigQuery name: {value!r}")
    return value


def read_schema_file(path: str) -> list[Field]:
    with open(path, encoding="utf-8") as file:
        try:
            return [Field.from_api(raw) for raw in json.load(file)]
        except (ValueError, KeyError, TypeError, AttributeError) as error:
            raise SchemaError(
                f"{path} is not the output of `bq show --schema --format=prettyjson`"
            ) from error


def fetch_schema(project: str, dataset: str, table: str) -> list[Field]:
    client = bigquery.Client(project=project)
    reference = bigquery.DatasetReference(project, dataset).table(table)
    return [Field.from_api(field.to_api_repr()) for field in client.get_table(reference).schema]
