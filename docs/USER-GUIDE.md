# User guide

This guide demonstrates a **complete, locally executable CSV-to-verified-RUN workflow** with a rule file. It uses synthetic data so the expected results are transparent and reproducible. No external biodiversity interpretation or Workbench UI is needed.

**Before you start:** Install Python 3.11+ and the Engine using [INSTALL.md](../INSTALL.md), then run `fairmorph-engine --help`. Run all commands below from the same working directory. What the commands guarantee is defined in the [FAIRmorph Specification v0.2](https://github.com/FAIRmorph/fairmorph-specification/blob/main/spec/README.md), in particular [rule file, confirmation and RUN](https://github.com/FAIRmorph/fairmorph-specification/blob/main/spec/05-lifecycles.md).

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

## 2. Write the rule file

A rule file holds every decision a RUN depends on: what each field holds and which values are valid, and the transformation steps. Create `rules.json` and replace `RESOURCE_ID` with the value returned above:

```json
{
  "schema_version": "fairmorph.rules/1",
  "title": "Example survey",
  "resources": {"survey": {"resource_id": "RESOURCE_ID", "format": "csv"}},
  "fields": [
    {
      "resource": "survey",
      "name": "oak_count",
      "type": "integer",
      "description": "Number of oak trees counted at the site",
      "constraints": {"minimum": 0},
      "missingValues": [""],
      "fairmorph": {
        "status": "defined",
        "counting_unit": "tree",
        "zero_meaning": "absence",
        "missing_meanings": {"": "no count was made"}
      }
    },
    {
      "resource": "survey",
      "name": "pine_count",
      "type": "integer",
      "description": "Number of pine trees counted at the site",
      "constraints": {"minimum": 0},
      "missingValues": [""],
      "fairmorph": {
        "status": "defined",
        "counting_unit": "tree",
        "zero_meaning": "absence",
        "missing_meanings": {"": "no count was made"}
      }
    }
  ],
  "steps": [
    {
      "id": "to-long",
      "operator": "table.unpivot/1",
      "inputs": ["survey"],
      "output": "long",
      "purpose": "One row per site and tree type.",
      "uses": ["survey/oak_count", "survey/pine_count"],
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
      "purpose": "Leave out cells where no count was made.",
      "uses": ["survey/oak_count", "survey/pine_count"],
      "parameters": {"predicate": {"column": "count", "op": "is_not_null", "value": null}}
    }
  ],
  "outputs": ["counts"]
}
```

Field definitions follow [Table Schema](https://datapackage.org/standard/table-schema/) (`type`, `description`, `constraints`, `missingValues`); the `fairmorph` object adds what Table Schema does not cover, such as the counting unit and the meaning of zero and of each missing-value token. Each step states its `purpose` and the fields it `uses`, and uses only allowlisted operators; the Engine executes no user code. Leaving out the blank cell is the explicit step `drop-empty`, not an implicit default.

The expected result is:

| `site_id` | `source_column` | `count` |
| --- | --- | ---: |
| `S01` | `oak_count` | 2 |
| `S02` | `oak_count` | 0 |
| `S01` | `pine_count` | 0 |
| `S02` | `pine_count` | 3 |
| `S03` | `pine_count` | 1 |

There is **no `S03 / oak_count` row**, because that source cell is blank. Both zeros are kept.

## 3. Register, confirm and run

```bash
fairmorph-engine register-rules --project ./survey.fairmorph --definition ./rules.json
fairmorph-engine select-rules --project ./survey.fairmorph --rules-sha256 RULES_SHA256
fairmorph-engine run --project ./survey.fairmorph
```

Use the `rules_sha256` returned by `register-rules`. Registration stores the rule file content-addressed under `configurations/rules/`; selection pins exactly that revision in `project.json`. Nothing is confirmed yet, so `run` stops with `"code": "approval_required"` and names what is unconfirmed: the rule set and both fields.

```bash
fairmorph-engine show-rules --project ./survey.fairmorph --rules-sha256 RULES_SHA256
fairmorph-engine confirm-rules --project ./survey.fairmorph --rules-sha256 RULES_SHA256 --confirmed-by example-curator
fairmorph-engine run --project ./survey.fairmorph
```

`show-rules` lists the revision and confirmation of the rule set and of every field. `confirm-rules` records that the named person accepts the rule set and all defined fields; `--field survey/oak_count` confirms a single field instead. On real data, `--confirmed-by` must name the responsible person. A confirmation applies to a field revision, so it stays valid in later rule files in which that field is unchanged.

The run prints JSON-line progress and a final result with a **new `run_id`**, the row count of each output (`counts`: 5 rows) and the number of changed, rejected and out-of-limit values (all 0 here).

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
  configurations/rules/<rules-sha256>.json
  runs/<run-id>/
    manifest.json
    inputs.snapshot.json
    configuration.snapshot.json
    outputs/counts.parquet
    audit/values.parquet
    audit/summary.json
  exports/<export-id>/
    export-manifest.json
    package/datapackage.json   (Data Package)
    package/counts.csv
    package/dwca.zip           (Darwin Core Archive)
```

The audit has two parts. `audit/values.parquet` lists every value the RUN changed, could not convert to the field's type (*rejected*) or found outside a confirmed limit (*finding*), each with the source file (SHA-256), the row in that file (the header is row 1), the column and the value before and after; values passed through unchanged have no entry. `audit/summary.json` counts per field (read, missing, changed by a conversion, valid, rejected, findings) and per step (rows in and out, records left out: here `drop-empty` leaves out 1 of 6). `audit/summary.json` is the machine-readable result of the RUN (JSON Schema `fairmorph.run-summary/1`); scripts read it instead of parsing output. `inputs.snapshot.json` records the confirmations the RUN relied on. The manifest hashes every artefact, and `verify-project` replays the rule file to check them.

A value outside a limit is kept unchanged and only reported. A cell that cannot be read as the field's type is held as missing in the result and listed with its original text.

`export-package` writes the RUN's output tables as CSV resources of a Data Package with a basic Table Schema per resource. It is not yet validated with Frictionless and carries no field descriptions.

To inspect a RUN in readable form, `show-run --project ./survey.fairmorph --run-id RUN_ID` returns its confirmations, the counts per field (including how many values are zero and how many cells were missing) and per step, and the individual audit entries with source file, row and column.

### Darwin Core Archive with EML

A Darwin Core Archive needs two further decisions: which output columns are which Darwin Core terms, and who created the dataset. The first is part of the rule file. Add a step that gives every record an identifier, publish its output and map it:

```json
"steps": [
  "... the two steps above ...",
  {
    "id": "identify",
    "operator": "table.derive/1",
    "inputs": ["counts"],
    "output": "occurrences",
    "purpose": "Identify each count by site and tree type.",
    "uses": [],
    "parameters": {"expressions": {"occurrence_id": {"concat": [
      {"column": "site_id"}, {"literal": "-"}, {"column": "source_column"}]}}}
  }
],
"outputs": ["occurrences"],
"mappings": {"dwca": {"core": {
  "row_type": "Occurrence", "table": "occurrences", "id": "occurrence_id",
  "terms": {"occurrenceID": "occurrence_id", "locationID": "site_id", "individualCount": "count"}
}}}
```

The mapping belongs to the rule set revision, so the changed rule file needs a new `confirm-rules` before it runs. Register, select, confirm and run the changed rule file as in section 3.

The second decision is the dataset metadata. Create the folder `survey.fairmorph/configurations/drafts/` and write `dataset-metadata.json` there: `title` (5–255 characters), `creators` and `contacts` (each with at least a `surname`), optionally `abstract`, `language` and `license`; `parent_revision_sha256` is `null` for the first revision.

```json
{
  "schema_version": "fairmorph.dataset-metadata/1",
  "parent_revision_sha256": null,
  "title": "Example survey",
  "creators": [{"surname": "Example"}],
  "contacts": [{"surname": "Example"}]
}
```

`stage-dataset-metadata` registers it as an unapproved revision and returns its `revision_sha256`. Approving it is a separate decision: write `dataset-metadata-approval.json` in the same folder and call `approve-dataset-metadata`.

```json
{
  "schema_version": "fairmorph.dataset-metadata-approval/1",
  "revision_sha256": "REVISION_SHA256",
  "decision": "approve",
  "confirmed_by": "example-curator"
}
```

```bash
fairmorph-engine stage-dataset-metadata --project ./survey.fairmorph
fairmorph-engine approve-dataset-metadata --project ./survey.fairmorph
fairmorph-engine export-dwca --project ./survey.fairmorph --run-id RUN_ID
```

Use the `run_id` of the RUN made with the changed rule file. The export uses the dataset metadata approved at export time.

`exports/<export-id>/package/dwca.zip` contains `occurrence.csv`, `meta.xml` and `eml.xml`. The EML `methods` section names the RUN, the rule file and the answer revision of every confirmed field with its counts, describes each step by its purpose and names the FAIRmorph Engine version as `software`. It does not name the person who confirmed a decision. Because both count fields have the confirmed meaning of zero `absence`, the export adds `occurrenceStatus`: `absent` where the count is `0`, `present` above. A count from a field with another meaning of zero gets no status, and the result of `export-dwca` says so in `derived_terms`. `eml.xml` and `meta.xml` are validated against their official schemas; the archive is not checked against a GBIF profile.

## 5. Change the answer about a field

Every answer about a field is a revision of the rule file. Before answering, `inspect-field` reports what the source column holds – the number of cells, empty cells, cells holding zero and sample values. It offers no suggested answer and changes nothing:

```bash
fairmorph-engine inspect-field --project ./survey.fairmorph --rules-sha256 RULES_SHA256 --field survey/oak_count
```

Use the `rules_sha256` of the selected rule file. For `oak_count` it reports 3 cells, 1 empty and 1 zero.

Suppose the answer is that an empty `oak_count` cell means that no oaks were present. Write the field definition with that answer to `oak-answer.json`. The empty cell is no longer a missing-value token (`"missingValues": []`; without the property, `""` is missing by default) but a **conversion** with the value it stands for and the meaning that justifies it. A token is either missing or converted, never both; conversions are supported for number fields.

```json
{
  "resource": "survey",
  "name": "oak_count",
  "type": "integer",
  "description": "Number of oak trees counted at the site",
  "constraints": {"minimum": 0},
  "missingValues": [],
  "fairmorph": {
    "status": "defined",
    "counting_unit": "tree",
    "zero_meaning": "absence",
    "conversions": {"": {"value": 0, "meaning": "no oaks were present"}}
  }
}
```

```bash
fairmorph-engine revise-field --project ./survey.fairmorph --rules-sha256 RULES_SHA256 --definition ./oak-answer.json
fairmorph-engine select-rules --project ./survey.fairmorph --rules-sha256 NEW_RULES_SHA256
fairmorph-engine run --project ./survey.fairmorph
fairmorph-engine confirm-rules --project ./survey.fairmorph --rules-sha256 NEW_RULES_SHA256 --confirmed-by example-curator --field survey/oak_count
fairmorph-engine run --project ./survey.fairmorph
```

`revise-field` writes a new rule file that names the previous one as `parent_sha256` and returns its `rules_sha256` (`NEW_RULES_SHA256`); the previous rule file is unchanged. Only `oak_count` has a new revision: the rule set and `pine_count` keep their revisions and their confirmations. The first `run` therefore stops with `approval_required` for `survey/oak_count` alone; after the field is confirmed, the RUN publishes 6 rows instead of 5 and reports `"changed": 1`. `show-run` lists that one change: source row 4, column `oak_count`, empty before and `0` after, with the field revision as its rule.

The earlier RUNs stay as they were. `list-runs` lists every RUN with its rule file and the field revisions it used, so the RUNs with different answers can be told apart. Changing the answer again repeats these steps.

## 6. Which workflow should I use?

| Goal | Entry point | What it demonstrates |
| --- | --- | --- |
| Import only | `init-project`, `import-resource` | Unchanged source identity and catalog |
| Reproducible processing | `register-rules`, `select-rules`, `confirm-rules`, `run` | Confirmed field definitions and steps, immutable RUN, value-level audit |
| Data Package | `export-package` | Output tables of one verified RUN as CSV with a Data Package descriptor |
| Darwin Core Archive with EML | `mappings.dwca` in the rule file, approved dataset metadata, `export-dwca` | Archive and EML derived from one verified RUN; EML `methods` names the RUN and the answer revisions |
| Change an answer | `inspect-field`, `revise-field`, `confirm-rules --field` | A new field revision; only that field is confirmed again; each converted cell is in the audit |

Commands and options: [API reference](API-REFERENCE.md). Rules for revisions, confirmations and RUNs: [specification chapter 5](https://github.com/FAIRmorph/fairmorph-specification/blob/main/spec/05-lifecycles.md); contracts: [chapter 7](https://github.com/FAIRmorph/fairmorph-specification/blob/main/spec/07-contracts.md); exports: [chapter 8](https://github.com/FAIRmorph/fairmorph-specification/blob/main/spec/08-exports.md).

## 7. Common failures and operational limits

- **Changed input:** Import the new bytes as a *new* source and bind the rule file to its `resource_id`. Do not rewrite a stored original.
- **Rule file validation error:** Check operator names, parameters, field names against the original CSV header, that every step has a `purpose`, that `uses` names defined fields, and that every published output is produced by a step.
- **Approval required:** Confirm the rule set or the named fields with `confirm-rules`. A changed field definition is a new revision and needs a new confirmation.
- **Malformed CSV:** A row with more or fewer fields than the header is rejected with its line number instead of being read as missing values.
- **Existing project directory:** `init-project` rejects overwriting. Use a new project location for a fresh demonstration.
- **Failed or interrupted RUN:** Do not delete partially written project state manually. Follow [RUN recovery](RUN-RECOVERY.md) and inspect `verify-project` / `reconcile-runs`.
- **Scientific interpretation:** A technically correct output is not a scientifically endorsed dataset or a permission to publish it.

## 8. Independent real-data evidence

For the pinned CS-PHOC research census reference, see the external [FAIRmorph validations reproduction and results guide](https://github.com/FAIRmorph/fairmorph-validations/blob/main/docs/CS-PHOC-REPRODUCTION-AND-RESULTS.md). There the Engine's commands turn the published CS-PHOC files into a Darwin Core Archive, which is compared term by term with the one the authors published. It does **not** test the Workbench or give scientific approval of the prepared field descriptions.
