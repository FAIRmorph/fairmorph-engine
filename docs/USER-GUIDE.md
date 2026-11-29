# User guide

This guide demonstrates a **complete, locally executable CSV-to-verified-RUN workflow** with a declarative pipeline. It uses synthetic data so the expected results are transparent and reproducible. No external biodiversity interpretation or Workbench UI is needed.

**Before you start:** Install Python 3.11+ and the Engine using [INSTALL.md](../INSTALL.md), then run `fairmorph-engine --help`. Run all commands below from the same working directory. Field semantics, entity profiles and relations are described in [Generic project pipelines](project-driven-run.md).

## 1. Prepare and import a small CSV

Save this file as `survey.csv`:

```csv
site_id,oak_count,pine_count
S01,2,0
S02,0,3
S03,,1
```

Its source-grounded expectations are:

| Property | Expected |
| --- | ---: |
| Original CSV rows | 3 |
| Potential numeric count cells | 6 |
| Nonblank count cells | 5 |
| Explicit zeros | 2 |
| Blank cells | 1 |
| Sum of nonblank values | 6 |

A blank is **not** the number zero. Scientific meaning and units are decisions supplied explicitly by the operator, not inferred by the Engine.

```bash
fairmorph-engine init-project --project ./survey.fairmorph --name "Example Survey"
fairmorph-engine import-resource --project ./survey.fairmorph --source ./survey.csv --role survey
```

The import creates a project, stores unchanged source bytes under `objects/sha256/`, and emits a JSON-line result with `resource_id` and `sha256`. **Copy the returned `resource_id`.** A source import has no scientific approval and produces no transformed output.

## 2. Declare the pipeline

Create `pipeline.json` and replace `RESOURCE_ID` with the value returned above:

```json
{
  "schema_version": "fairmorph.pipeline/1",
  "resources": {"survey": {"resource_id": "RESOURCE_ID", "format": "csv"}},
  "steps": [
    {
      "id": "to-long",
      "operator": "table.unpivot/1",
      "inputs": ["survey"],
      "output": "long",
      "parameters": {
        "identifiers": ["site_id"],
        "columns": ["oak_count", "pine_count"],
        "variable": "source_column",
        "value": "count"
      }
    },
    {
      "id": "drop-empty",
      "operator": "table.filter/1",
      "inputs": ["long"],
      "output": "counts",
      "parameters": {"predicate": {"column": "count", "op": "is_not_null", "value": null}}
    }
  ],
  "outputs": ["counts"]
}
```

The pipeline uses only allowlisted operators; the Engine executes no user code. Leaving out the blank cell is the explicit step `drop-empty`, not an implicit default. The expected result is:

| `site_id` | `source_column` | `count` |
| --- | --- | ---: |
| `S01` | `oak_count` | 2 |
| `S02` | `oak_count` | 0 |
| `S01` | `pine_count` | 0 |
| `S02` | `pine_count` | 3 |
| `S03` | `pine_count` | 1 |

There is **no `S03 / oak_count` row**, because that source cell is blank. Both zeros are kept.

## 3. Register, select and run

```bash
fairmorph-engine register-pipeline --project ./survey.fairmorph --definition ./pipeline.json
fairmorph-engine select-pipeline --project ./survey.fairmorph --pipeline-sha256 PIPELINE_SHA256
fairmorph-engine run-pipeline --project ./survey.fairmorph
```

Use the `pipeline_sha256` returned by `register-pipeline`. Registration stores the pipeline content-addressed under `configurations/pipelines/`; selection pins exactly that revision in `project.json`. The run prints JSON-line progress and a final result containing a **new `run_id`** and the row count of each output (`counts`: 5 rows).

## 4. Verify, inspect and export

```bash
fairmorph-engine verify-project --project ./survey.fairmorph
fairmorph-engine export-package --project ./survey.fairmorph --run-id RUN_ID
fairmorph-engine verify-project --project ./survey.fairmorph
```

Replace `RUN_ID` with the actual run identifier. A successful verification returns `status: "verified"` inside the Engine's result data. The CLI emits **newline-delimited JSON**, normally with events shaped like:

```json
{"event": "result", "status": "success", "data": {"run_id": "GENERATED_RUN_ID"}}
```

The exact `data` shape varies by command; the example above illustrates the event envelope, not a promise about all fields.

The project contains, among other files:

```text
survey.fairmorph/
  project.json
  catalog/catalog.sqlite
  objects/sha256/<prefix>/<full-sha256>
  imports/...
  configurations/pipelines/<pipeline-sha256>.json
  runs/<run-id>/
    manifest.json
    inputs.snapshot.json
    configuration.snapshot.json
    outputs/counts.parquet
    audit/pipeline.json
    reports/quality.json
  exports/<export-id>/
    export-manifest.json
    package/datapackage.json
    package/counts.csv
```

`audit/pipeline.json` records the rows each step read and wrote (here 3 → 6 → 5); values changed by `table.derive/1` are listed individually in `audit/value_changes.parquet`. The manifest hashes every artefact, and `verify-project` re-runs the pinned pipeline to check them.

`export-package` writes the RUN's output tables as CSV resources of a Data Package with a basic Table Schema per resource. It is not yet validated with Frictionless and carries no field descriptions. It is **not** a Darwin Core Archive, EML submission or PANGAEA deposition.

## 5. Which workflow should I use?

| Goal | Entry point | What it demonstrates |
| --- | --- | --- |
| Import only | `init-project`, `import-resource` | Unchanged source identity and catalog |
| Reproducible transformations | `register-pipeline`, `select-pipeline`, `run-pipeline` | Declarative operators, immutable RUN/2, row counts and value-change audit |
| Data Package | `export-package` | Output tables of one verified RUN as CSV with a Data Package descriptor |
| Scientific entities | Pipeline plus `SourceFieldDefinition` approvals, installed profile bindings and `confirm-projection` | Semantic entity output with exact approved schema and revision pins |
| Publication-oriented materialization | Explicit publication profile, metadata, projection and integrity documents | Separate EML/DwC-A APIs; not a universal one-command exporter |

For entities, profiles and relations follow [project-driven RUN](project-driven-run.md), [contracts](DATA-CONTRACTS.md) and the [API reference](API-REFERENCE.md).

## 6. Common failures and operational limits

- **Changed input:** Import the new bytes as a *new* source and bind the pipeline to its `resource_id`. Do not rewrite a stored original.
- **Pipeline validation error:** Check operator names, parameters, column names against the original CSV header, and that every published output is produced by a step.
- **Malformed CSV:** A row with more or fewer fields than the header is rejected with its line number instead of being read as missing values.
- **Existing project directory:** `init-project` rejects overwriting. Use a new project location for a fresh demonstration.
- **Failed or interrupted RUN:** Do not delete partially written project state manually. Follow [RUN recovery](RUN-RECOVERY.md) and inspect `verify-project` / `reconcile-runs`.
- **Scientific interpretation:** A technically correct output is not a scientifically endorsed dataset or a permission to publish it.

## 7. Independent real-data evidence

For the pinned CS-PHOC research census reference, see the external [FAIRmorph validations reproduction and results guide](https://github.com/FAIRmorph/fairmorph-validations/blob/main/docs/CS-PHOC-REPRODUCTION-AND-RESULTS.md). That repository validates real source bytes, the generic Engine RUN and **dataset-specific test exports** with an independent file audit. It does **not** demonstrate a fully operational Workbench, generic PANGAEA/GeoJSON publication, or formal scientific approval of the imported field descriptions.
