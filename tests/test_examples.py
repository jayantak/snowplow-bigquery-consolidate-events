"""Each folder in examples/ holds a schema, the view it must produce, and rows to run it on."""

import json
import os
import re
import socket
import subprocess
import time
from pathlib import Path

import google.auth
import pytest
import sqlglot
from google.auth.credentials import AnonymousCredentials
from google.cloud import bigquery

from snowplow_bigquery_consolidate_events.cli import main

ROOT = Path(__file__).parent.parent
TABLE = ["-p", "my-project", "-d", "snowplow", "-t", "events"]
EXAMPLES = {
    "added_field": "contexts_com_acme_user_1",
    "changed_types": "contexts_com_acme_user_1",
    "incompatible_types": "contexts_com_acme_user_1",
    "nested_fields": "contexts_com_acme_user_1",
    "self_describing_event": "unstruct_event_com_acme_click_1",
}
each_example = pytest.mark.parametrize(("name", "context"), EXAMPLES.items())


def test_every_example_is_tested():
    assert {path.name for path in (ROOT / "examples").iterdir()} == set(EXAMPLES)


@each_example
def test_view_matches_the_expected_sql(name, context, capsys):
    folder = ROOT / "examples" / name
    main([*TABLE, "-c", context, "--schema-file", str(folder / "schema.json")])
    sql = capsys.readouterr().out
    assert sql == (folder / "view.sql").read_text()
    assert isinstance(sqlglot.parse_one(sql, read="bigquery"), sqlglot.exp.Create)


def test_readme_shows_the_real_output():
    blocks = re.findall(r"```sql\n(.*?)```", (ROOT / "README.md").read_text(), re.DOTALL)
    assert (ROOT / "examples/added_field/view.sql").read_text() in blocks


@pytest.fixture
def emulator():
    binary = os.environ.get("BIGQUERY_EMULATOR")
    if not binary:
        pytest.skip("set BIGQUERY_EMULATOR to a bigquery-emulator binary to run the views")
    port, grpc_port = free_port(), free_port()
    process = subprocess.Popen(
        [
            binary,
            "--project=my-project",
            "--dataset=snowplow",
            "--host=127.0.0.1",
            f"--port={port}",
            f"--grpc-port={grpc_port}",
        ]
    )
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv("BIGQUERY_EMULATOR_HOST", f"http://127.0.0.1:{port}")
        patch.setattr(google.auth, "default", lambda *_, **__: (AnonymousCredentials(), None))
        try:
            wait_for(port)
            yield bigquery.Client(project="my-project")
        finally:
            process.terminate()
            process.wait(timeout=10)


@each_example
def test_view_returns_the_expected_rows(name, context, emulator, capsys):
    folder = ROOT / "examples" / name

    def run(sql):
        # Without this, the client retries an emulator error for ten minutes.
        options = {"retry": None, "job_retry": None, "api_timeout": 10, "wait_timeout": 10}
        return emulator.query_and_wait(sql, **options)

    run(f"CREATE TABLE snowplow.events AS {(folder / 'rows.sql').read_text()}")
    main([*TABLE, "-c", context])  # No --schema-file, so this reads the schema over the API.
    view = capsys.readouterr().out
    assert view == (folder / "view.sql").read_text()

    run(view)
    rows = run("SELECT * FROM snowplow.consolidated_events ORDER BY event_id")
    actual = json.loads(json.dumps([dict(row) for row in rows], default=str))
    assert actual == json.loads((folder / "result.json").read_text())


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def wait_for(port: int) -> None:
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline:
        with socket.socket() as sock:
            if sock.connect_ex(("127.0.0.1", port)) == 0:
                return
        time.sleep(0.1)
    raise TimeoutError("bigquery-emulator did not start")
