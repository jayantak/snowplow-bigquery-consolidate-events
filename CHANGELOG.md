# Changelog

## 0.7.0 (unreleased)

### Breaking changes

- `-c` matches whole column names without their version. It used to match any column that contained the
  text, so `contexts_com_acme_user_1` also merged `contexts_com_acme_user_10_0_0`. Shortened names such
  as `com_acme_user_1` are now an error.
- A context that matches no column is an error. It used to produce an empty `STRUCT()`.
- A self-describing event column is `NULL` for rows that have no such event. It used to be a `STRUCT`
  of `NULL` fields.
- The `Dockerfile` is at the root of the repository, and `make build` is gone. Use `docker build .`.
  `python/generate_sql.py` is now the command `snowplow-bigquery-consolidate-events`.

### Added

- `--schema-file` reads the schema from a file, with no credentials.
- Application Default Credentials. The Docker image still reads `/secrets/service-account.json`.
- Every BigQuery column type, nested records, and repeated fields.
- Tests, and CI on pull requests.

### Fixed

- Fields come out in table order. The order used to change between runs.
- A field whose type differs between versions appears once, converted to a type that holds all of its
  values. It used to appear twice, and BigQuery rejects that view.
- Entities keep their order within the array.
- Column names are quoted, so a field named `order` works.
- Warnings go to stderr, not into the SQL.
- The tool names the `RECORD` columns that it leaves out of the view.
- The README's `docker run` command mounts the local `secrets` folder.

### Removed

- The workflow that pushed a new version tag on every push to `master`.

## 0.6.0 (2020-05-17)

- Explained the purpose of the tool in the README. By Rahul Jain.

## 0.5.0 (2020-03-12)

- Support for contexts that are a single `STRUCT` instead of an array. By Akos Barabas.

## 0.4.0 (2020-03-09)

- Fixed the path of the service account key. By Akos Barabas.

## 0.3.0 (2020-03-09)

- Based the Docker image on Alpine, and removed the version from the key's path. By Akos Barabas.

## 0.2.0 (2020-03-03)

- First version of the script, its SQL template, and the Docker image.

## 0.1.0 (2020-03-03)

- Repository setup only.
