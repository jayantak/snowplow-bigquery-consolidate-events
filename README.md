# snowplow-bigquery-consolidate-events

A command that prints a BigQuery view of your [Snowplow](https://snowplow.io) events table. The view
merges the columns that hold different versions of one context into a single column.

## The problem

Older versions of the Snowplow BigQuery Loader write each version of a context (also called an
entity) to its own column. When the `user` context gains a `plan` field, the table has two columns:

| event_id | contexts_com_acme_user_1_0_0 | contexts_com_acme_user_1_0_1 |
|---|---|---|
| e1 | `[{id: u1}]` | `[]` |
| e2 | `[]` | `[{id: u4, plan: pro}]` |

Every query over the full history has to read both columns, and has to change when a third version
arrives. The view has one column instead:

| event_id | contexts_com_acme_user_1 |
|---|---|
| e1 | `[{id: u1, plan: NULL}]` |
| e2 | `[{id: u4, plan: pro}]` |

## Do you need it?

BigQuery Loader 2.x writes one column for each major version, such as `contexts_com_acme_user_1`, so
minor versions no longer add columns.
[It leaves the old columns as they are](https://docs.snowplow.io/docs/api-reference/loaders-storage-targets/bigquery-loader/upgrade-guides/2-0-0-upgrade-guide/)
and stops writing to them.

This tool is useful if you do not use dbt, or you need every entity in the array, and one of these is
true:

- Your table has full-version columns such as `_1_0_0`, from Loader 1.x or from the legacy column
  mode of Loader 2.x.
- You want to read several major versions, such as `_1` and `_2`, as one column.

Use something else in these cases:

- **You run Snowplow's dbt packages.** Their models already read `_1_0_0` and `_1` columns together.
- **You use dbt and need a few fields from the first entity.** Use the
  [`combine_column_versions`](https://github.com/snowplow/dbt-snowplow-utils/tree/main/macros/utils/bigquery/combine_column_versions)
  macro in `snowplow_utils`. It returns one expression per field, for one position in the array, and
  finds new versions each time dbt runs. Its
  [license](https://github.com/snowplow/dbt-snowplow-utils/blob/main/LICENSE) covers non-commercial
  use only.
- **Loader 2.x wrote your whole table and you use one major version.** You already have one column.

## Try it without a Google Cloud account

You need Python 3.11 or later.

```sh
git clone https://github.com/jayantak/snowplow-bigquery-consolidate-events.git
cd snowplow-bigquery-consolidate-events
python3 -m venv .venv
.venv/bin/pip install .
.venv/bin/snowplow-bigquery-consolidate-events \
  --schema-file examples/added_field/schema.json \
  -p my-project -d snowplow -t events -c contexts_com_acme_user_1
```

The command prints this statement:

```sql
CREATE OR REPLACE VIEW `my-project.snowplow.consolidated_events` AS (
SELECT
  e.`event_id`,
  e.`collector_tstamp`,
  ARRAY_CONCAT(
    ARRAY(
      SELECT AS STRUCT
        item_0.`id` AS `id`,
        CAST(NULL AS STRING) AS `plan`
      FROM UNNEST(e.`contexts_com_acme_user_1_0_0`) AS item_0 WITH OFFSET AS item_0_offset
      ORDER BY item_0_offset
    ),
    ARRAY(
      SELECT AS STRUCT
        item_0.`id` AS `id`,
        item_0.`plan` AS `plan`
      FROM UNNEST(e.`contexts_com_acme_user_1_0_1`) AS item_0 WITH OFFSET AS item_0_offset
      ORDER BY item_0_offset
    )
  ) AS `contexts_com_acme_user_1`
FROM `my-project.snowplow.events` AS e
)
```

The other folders in [`examples`](examples) show nested fields, changed types, and self-describing
events. Each one has a schema, the view, input rows, and the rows that the view returns.

## Use it on your table

```sh
snowplow-bigquery-consolidate-events -p my-project -d snowplow -t events \
  -c contexts_com_acme_user_1 contexts_com_acme_cart > view.sql
bq query --project_id=my-project --use_legacy_sql=false < view.sql
```

The first command only reads the table's schema. Read `view.sql` before you run the second command,
because it replaces any existing view named `consolidated_events` in the same dataset.

| Flag | Value |
|---|---|
| `-p`, `--project` | Project of the events table |
| `-d`, `--dataset_id` | Dataset of the events table |
| `-t`, `--table_id` | Name of the events table. The view is named `consolidated_<table>` |
| `-c`, `--contexts` | One or more contexts to merge |
| `--schema-file` | Read the schema from this file instead of BigQuery |

Write a context as its column name without some or all of the version:

| Context | Columns it merges |
|---|---|
| `contexts_com_acme_user_1` | `..._user_1`, `..._user_1_0_0`, `..._user_1_0_1` |
| `contexts_com_acme_user` | The same columns, and those of every other major version |

Both also merge the `_recovered_` columns that the loader adds after an incompatible schema change.
Columns for self-describing events, such as `unstruct_event_com_acme_click_1`, work the same way.

### Authentication and permissions

The tool uses
[Application Default Credentials](https://cloud.google.com/docs/authentication/application-default-credentials).
Run `gcloud auth application-default login`, or set `GOOGLE_APPLICATION_CREDENTIALS` to the path of a
key file.

The tool needs only the `bigquery.tables.get` permission on the events table. The BigQuery Metadata
Viewer role (`roles/bigquery.metadataViewer`) includes it. You can grant the role on that one table,
and it does not give access to the rows. Creating the view needs more, such as BigQuery Data Editor on
the dataset, but the tool never does that itself.

To avoid credentials here altogether, export the schema and pass it with `--schema-file`:

```sh
bq show --schema --format=prettyjson my-project:snowplow.events > schema.json
```

### Docker

```sh
docker build -t snowplow-bigquery-consolidate-events .
docker run --rm -v "$PWD/secrets:/secrets:ro" snowplow-bigquery-consolidate-events \
  -p my-project -d snowplow -t events -c contexts_com_acme_user_1
```

The container reads its key from `secrets/service-account.json`.

## What the view does

- **Fields.** The merged column has every field from every version, in table order. A field that a
  version does not have is `NULL`, or an empty array if the field is repeated.
- **Changed types.** If a field has different types, the view converts it. Numbers become the wider
  number type, other simple types become `STRING`, and anything else becomes `JSON`. The tool prints a
  warning for each one. A conversion from `INT64` to `FLOAT64` can lose digits in numbers above 2^53.
- **Other columns.** The view keeps every column that is not a `RECORD`. It leaves out contexts and
  events that you did not list, and prints a warning that names them.

## Limits

- The view does not find new columns by itself. Run the tool again when a new version arrives.
- A query on a merged column reads all of the columns behind it.
- A major version can change what a field means. The tool compares names and types only, so check the
  schemas before you merge major versions.
- The tests run the views on
  [bigquery-emulator](https://github.com/goccy/bigquery-emulator), not on BigQuery itself.

## Credits

[Akos Barabas](https://github.com/akosbarabas) added support for contexts that are not arrays, and
fixed the Docker image. Rahul Jain wrote the first explanation of the problem in this README.

Licensed under the [GNU General Public License v3.0](LICENSE).
