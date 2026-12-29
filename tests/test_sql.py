import pytest
import sqlglot

from snowplow_bigquery_consolidate_events.sql import Field, SchemaError, build_view

EVENT_ID = Field("event_id", "STRING")
USER = "contexts_com_acme_user"


def context(name, *fields, repeated=True):
    return Field(name, "STRUCT", repeated, fields or (Field("id", "STRING"),))


def view(schema, *contexts):
    return build_view(schema, contexts, "p", "d", "events")


def merged_from(sql):
    """Return the version columns that the view reads, in order."""
    unnests = sqlglot.parse_one(sql, read="bigquery").find_all(sqlglot.exp.Unnest)
    return sorted({unnest.expressions[0].name for unnest in unnests})


@pytest.mark.parametrize(
    ("requested", "expected"),
    [
        (USER, ["_10_0_0", "_1_0_0", "_1_0_1_recovered_9999999", "_2"]),
        (f"{USER}_1", ["_1_0_0", "_1_0_1_recovered_9999999"]),
        (f"{USER}_1_0_0", ["_1_0_0"]),
        (f"{USER}_2", ["_2"]),
        (f"{USER.upper()}_2", ["_2"]),
    ],
)
def test_context_matches_only_its_own_versions(requested, expected):
    versions = ["_1_0_0", "_1_0_1_recovered_9999999", "_2", "_10_0_0", "_settings_1_0_0"]
    schema = [context(USER + version) for version in versions]
    schema.append(context("contexts_org_contexts_com_acme_user_1_0_0"))
    assert merged_from(view(schema, requested)) == [USER + version for version in expected]


def test_part_of_a_column_name_is_not_a_match():
    with pytest.raises(SchemaError, match="no column in the table is a version of 'user'"):
        view([EVENT_ID, context(f"{USER}_1_0_0")], "user")


def test_unmatched_context_is_an_error():
    schema = [EVENT_ID, context(f"{USER}_1_0_0")]
    with pytest.raises(SchemaError, match="contexts_com_acme_cart"):
        view(schema, f"{USER}_1", "contexts_com_acme_cart_1")


@pytest.mark.parametrize(
    ("schema", "contexts", "message"),
    [
        ([context(f"{USER}_1")], [f"{USER}_1", f"{USER.upper()}_1"], "more than once"),
        ([EVENT_ID], ["event_id"], "not a RECORD"),
        (
            [context(f"{USER}_1_0_0"), context(f"{USER}_1_0_1", repeated=False)],
            [f"{USER}_1"],
            "both REPEATED and NULLABLE",
        ),
        (
            # Version 1-0-0 of the schema "user", and version 2 of a schema named "user_1".
            [context(f"{USER}_1_0_0"), context(f"{USER}_1_2")],
            [f"{USER}_1"],
            "more than one schema",
        ),
    ],
)
def test_request_that_cannot_be_merged_is_an_error(schema, contexts, message):
    with pytest.raises(SchemaError, match=message):
        view(schema, *contexts)


def test_fields_keep_the_order_of_the_table():
    fields = [Field(name, "STRING") for name in "fbdace"]
    sql = view([context(f"{USER}_1_0_0", *fields)], f"{USER}_1")
    struct = (
        sqlglot.parse_one(sql, read="bigquery")
        .find(sqlglot.exp.Unnest)
        .find_ancestor(sqlglot.exp.Select)
    )
    assert struct.named_selects == list("fbdace")


@pytest.mark.parametrize(
    ("api_type", "sql_type"),
    [
        ("STRING", "STRING"),
        ("BYTES", "BYTES"),
        ("INTEGER", "INT64"),
        ("INT64", "INT64"),
        ("FLOAT", "FLOAT64"),
        ("NUMERIC", "NUMERIC"),
        ("BIGNUMERIC", "BIGNUMERIC"),
        ("BOOLEAN", "BOOL"),
        ("DATE", "DATE"),
        ("DATETIME", "DATETIME"),
        ("TIME", "TIME"),
        ("TIMESTAMP", "TIMESTAMP"),
        ("GEOGRAPHY", "GEOGRAPHY"),
        ("JSON", "JSON"),
    ],
)
def test_field_missing_from_a_version_is_a_typed_null(api_type, sql_type):
    added = Field.from_api({"name": "added", "type": api_type})
    schema = [context(f"{USER}_1_0_0"), context(f"{USER}_1_0_1", added)]
    assert f"CAST(NULL AS {sql_type}) AS `added`" in view(schema, f"{USER}_1")


@pytest.mark.parametrize(
    ("types", "expected"),
    [
        (("INT64", "NUMERIC"), "NUMERIC"),
        (("FLOAT64", "BIGNUMERIC"), "FLOAT64"),
        (("DATE", "TIMESTAMP"), "STRING"),
        (("BYTES", "STRING"), "JSON"),
    ],
)
def test_changed_type_is_converted_and_reported(types, expected, caplog):
    schema = [context(f"{USER}_1_0_{i}", Field("value", t)) for i, t in enumerate(types)]
    schema.append(context(f"{USER}_1_0_9", Field("other", "STRING")))
    assert f"CAST(NULL AS {expected}) AS `value`" in view(schema, f"{USER}_1")
    [warning] = caplog.messages
    assert f"{USER}_1.value" in warning
    assert warning.endswith(expected)


def test_field_names_that_differ_only_in_case_are_one_field():
    schema = [
        context(f"{USER}_1_0_0", Field("userId", "STRING")),
        context(f"{USER}_1_0_1", Field("userid", "STRING")),
    ]
    sql = view(schema, f"{USER}_1")
    assert sql.count("AS `userId`") == 2
    assert "CAST(NULL" not in sql


def test_record_columns_left_out_of_the_view_are_reported(caplog):
    schema = [EVENT_ID, context(f"{USER}_1"), context("contexts_com_acme_cart_1")]
    assert "contexts_com_acme_cart_1" not in view(schema, f"{USER}_1")
    [warning] = caplog.messages
    assert "contexts_com_acme_cart_1" in warning
    assert USER not in warning
