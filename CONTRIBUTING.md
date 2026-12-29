# Contributing

You need [uv](https://docs.astral.sh/uv/). Run the checks that CI runs:

```sh
uv run ruff check .
uv run ruff format --check .
uv run pytest
```

## Run the views

By default, the tests compare SQL text. To run the views on real rows too, download a
[bigquery-emulator](https://github.com/goccy/bigquery-emulator/releases) binary. Then pass its path:

```sh
BIGQUERY_EMULATOR=/path/to/bigquery-emulator uv run pytest
```

CI always does this. Do it for any change to the SQL, because the parser that the other tests use
accepts some statements that BigQuery rejects.

## Add an example

Each folder in `examples` is also a test case. It holds `schema.json`, the expected `view.sql`, the
input `rows.sql`, and the expected `result.json`. Add the folder's name and context to `EXAMPLES` in
`tests/test_examples.py`. Use invented schema names.

If you change `examples/added_field/view.sql`, copy it into the README. A test compares them.

## Release

A merge to `master` does not release anything. To release:

1. In a pull request, set `version` in `pyproject.toml`, run `uv lock`, and put the date in
   `CHANGELOG.md`.
2. After the merge, tag that commit and push the tag:

   ```sh
   git tag -a v0.7.0 -m v0.7.0
   git push origin v0.7.0
   ```

3. Create a GitHub release from the tag, with the changelog entry as its text.
