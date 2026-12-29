import json
import subprocess
import sys
from pathlib import Path

import pytest
from google.auth.exceptions import DefaultCredentialsError
from google.cloud import bigquery

from snowplow_bigquery_consolidate_events.cli import main

EXAMPLES = Path(__file__).parent.parent / "examples"
TABLE = ["-p", "my-project", "-d", "snowplow", "-t", "events"]
USER = "contexts_com_acme_user_1"


def test_warnings_do_not_mix_with_the_sql():
    folder = EXAMPLES / "changed_types"
    command = [
        sys.executable,
        "-c",
        "from snowplow_bigquery_consolidate_events.cli import main; main()",
    ]
    result = subprocess.run(
        [*command, *TABLE, "-c", USER, "--schema-file", folder / "schema.json"],
        capture_output=True,
        text=True,
        check=True,
    )
    assert result.stdout == (folder / "view.sql").read_text()
    assert "WARNING: contexts_com_acme_user_1.id has a different type" in result.stderr


@pytest.mark.parametrize(
    "flags", [["-p", "-d", "-t", "-c"], ["--project", "--dataset_id", "--table_id", "--contexts"]]
)
def test_flags_from_earlier_releases_read_the_table_from_bigquery(flags, monkeypatch, capsys):
    raw = json.loads((EXAMPLES / "added_field/schema.json").read_text())
    table = bigquery.Table(
        "my-project.snowplow.events", [bigquery.SchemaField.from_api_repr(field) for field in raw]
    )

    class Client:
        def __init__(self, project):
            assert project == "my-project"

        def get_table(self, reference):
            assert reference == table.reference
            return table

    monkeypatch.setattr(bigquery, "Client", Client)
    values = ["my-project", "snowplow", "events", USER]
    main([arg for pair in zip(flags, values, strict=True) for arg in pair])
    assert capsys.readouterr().out == (EXAMPLES / "added_field/view.sql").read_text()


def assert_fails(capsys, message, *argv):
    with pytest.raises(SystemExit) as error:
        main([*TABLE, "-c", USER, *argv])
    assert message in str(error.value)
    assert capsys.readouterr().out == ""


def test_missing_credentials_are_an_error_without_a_traceback(monkeypatch, capsys):
    def no_credentials(project):
        raise DefaultCredentialsError("no credentials")

    monkeypatch.setattr(bigquery, "Client", no_credentials)
    assert_fails(capsys, "ERROR: no credentials")


def test_missing_schema_file_is_an_error(capsys):
    assert_fails(capsys, "nowhere.json", "--schema-file", "nowhere.json")


@pytest.mark.parametrize("content", ["not json", '{"fields": []}', '["event_id"]', "[{}]", "7"])
def test_file_that_is_not_a_schema_is_an_error(content, tmp_path, capsys):
    path = tmp_path / "schema.json"
    path.write_text(content)
    assert_fails(capsys, "is not the output of `bq show", "--schema-file", str(path))


def test_name_that_would_end_the_quoting_is_rejected(capsys):
    with pytest.raises(SystemExit):
        main(["-p", "p", "-d", "d", "-t", "events` AS x", "-c", USER])
    assert "not a BigQuery name" in capsys.readouterr().err
