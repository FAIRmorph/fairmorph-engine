# Data contracts and publication formats

## 1. Contract model

FAIRmorph separates **physical input representation** (CSV/JSON/Parquet), **field meanings and transformation decisions** (rule files), **execution evidence** (RUN) and **export decisions** (Darwin Core mapping in the rule file, approved dataset metadata). Each layer is validated separately. Schema validity does not imply scientific correctness or review approval.

## 2. Versioned JSON Schemas

All contracts are located in `src/fairmorph_engine/contracts/` and are packaged with the Engine.

| Contract | Purpose |
| --- | --- |
| `import.schema.json` | Immutable source import evidence |
| `rules.schema.json` | Rule file: field definitions (Table Schema with a `fairmorph` extension), steps with purpose and allowlisted operators, export mappings |
| `run.schema.json` | RUN manifest, status and artifact declarations |
| `run-summary.schema.json` | `audit/summary.json`, the machine-readable result of a RUN (`fairmorph.run-summary/1`) |
| `run-values.schema.json` | Table Schema of `audit/values.parquet`, the individual audit entries (`fairmorph.run-values/1`) |
| `dataset-metadata.schema.json`, `dataset-metadata-approval.schema.json` | Dataset metadata (title, abstract, language, licence, creators, contacts) and its separate approval |
| `export.schema.json` | Export manifest: source RUN, profile, dataset metadata revision, artifacts and hashes |

**Backward compatibility is not required before a stable public release.** **The current executable schema** is authoritative for required fields, enumerations and additional-properties rules.

## 3. Rule files

A rule file (`schema_version = fairmorph.rules/1`) declares `resources` (each name bound to one imported `resource_id` and its format), `fields`, `steps`, the published `outputs` and optional export `mappings`. Field definitions exist only in rule files.

- **Fields** are Table Schema field descriptors (`name`, `type` – `string`, `integer`, `number`, `boolean` or `date` –, `description`, `constraints`, `missingValues`) bound to a resource, with a `fairmorph` object for the status (`defined` or `unresolved`), unit or counting unit, meaning of zero, meaning of each missing-value token, conversions, basis and the origin of a suggestion. A conversion (`conversions`, number fields only) names a source token and the value it stands for with its meaning, for example `{"": {"value": 0, "meaning": "no pups present"}}`; a token is either in `missingValues` or converted, never both, and each converted cell is a recorded change. A field is addressed as `<resource>/<name>`; its revision is the SHA-256 of its canonical definition.
- **Steps** use only the allowlisted operators `table.select/1`, `table.filter/1`, `table.join/1`, `table.unpivot/1`, `table.derive/1` and `table.distinct/1`; every step states its `purpose` and the fields it `uses`. The Engine executes no user code.
- **Mappings** (`mappings.dwca`) map published outputs to Darwin Core: one `core` and optional `extensions`, each with a `row_type` (`Event` or `Occurrence`), the output `table`, the `id` column (the record identifier in the core, the core record identifier in an extension) and `terms`, a map from Darwin Core term names to output columns. A value computed from the data, such as an identifier, is produced by a step; the mapping only names columns. `occurrenceStatus` is neither mapped nor derived by a step: for an Occurrence table that maps `individualCount`, the export sets `absent` for `0` and `present` above `0` for values whose source field has the confirmed meaning of zero `absence`, and sets no status for values from other fields. Mappings belong to the rule set revision and are confirmed with it.

Registration stores the rule file content-addressed under `configurations/rules/<sha256>.json`; it never changes. `select-rules` pins one revision in `project.json`. Confirmations are append-only catalogue records for one field revision or for the rule set revision (the rule file without fields, title and parent: resources, steps, outputs and mappings); they carry over to later rule files that contain the same revision. A RUN needs a confirmed rule set and confirmed revisions of every field a step uses; otherwise it stops with `approval_required`. Only confirmed field definitions are applied to the data. CSV sources whose rows do not match the header are rejected with the line number.

See the [User Guide](USER-GUIDE.md) for a worked example.

## 4. RUN artifacts

`runs/<run_id>/manifest.json` records `schema_version = fairmorph.run/1`, `run_id`, `status = completed`, execution metadata, `transformation_version = fairmorph.rules/1`, `configuration_sha256` (the rule file), `input_snapshot_sha256` and artifact paths, sizes and SHA-256 hashes.

Named output Parquet tables are published. The audit has two artefacts:

- `audit/values.parquet` (columns described by the Table Schema `run-values.schema.json`): one row per changed value, rejected value (not convertible to the field type; held as missing in the result) and finding (outside a confirmed limit; kept unchanged), with `kind`, `rule` (`field:<key>` or `step:<id>`), `rule_revision`, `source_object` (SHA-256), `source_row` (row in the source file, header = 1), `source_column`, `before_json`, `after_json` and `message`. Values passed through unchanged have no entry.
- `audit/summary.json` (`schema_version = fairmorph.run-summary/1`, JSON Schema `run-summary.schema.json`, validated when written and when verified): the rule file and rule set revision, the bound source objects; per field the values read, missing, changed by a conversion, valid (for numbers also how many are zero in the source), rejected and findings and whether the field was confirmed; per step the rows in and out, records left out and changed values; the published outputs; and `column_origins`, per published table and column the source column its values come from (`{"source": "<resource>/<column>"}`), after `table.unpivot/1` the column naming each value's source (`{"source_by": <column>, "sources": {<label>: "<resource>/<column>"}}`), or `null`; and the totals per kind of audit entry. It is the machine-readable result of a RUN: a pipeline that uses the Engine without the Workbench reads it, and the RUN writes no second summary.

Columns without a field definition are read as text, unchanged; no type is inferred and nothing is checked. An empty cell is missing, as by the Table Schema default.

A RUN never changes after it is published; a new answer leads to a new RUN. `list-runs` lists all RUNs with their rule file, rule set revision and field revisions.

`inputs.snapshot.json` pins the source objects and the confirmations the RUN relied on. `configuration.snapshot.json` holds the rule file. `verify-project` replays the rule file and verifies outputs, audit and these frozen dependencies. The dataset metadata are an input of an export, not of a RUN: the export manifest pins the approved revision it used, and `verify-project` checks that this revision is unchanged.

RUN verification checks source and confirmation references in addition to artifact bytes. Checksums alone cannot establish scientific validity.

## 5. Data Package

`export_data_package` (CLI `export-package`) verifies one RUN and writes each of its output tables as a CSV resource of `package/datapackage.json` (Data Package 2.0 descriptor), with a basic Table Schema derived from the column types; `export-manifest.json` pins the artifacts and the source RUN. The audit stays with the RUN. The package is not yet validated with Frictionless and carries no field descriptions; it is not a Darwin Core Archive.

The project folder is not a Data Package: `project.json` and the import, RUN and export manifests are **FAIRmorph-specific project contracts**, and a Data Package exists only as an export. Planned Frictionless integration will describe and technically validate resources and exchange packages; Polars-based transformations, reviewed scientific meanings and RUN audits remain separate. [Implementation status and roadmap](https://www.fairmorph.org/guide/prototype-fund/).

## 6. Darwin Core Archive with EML

`export_dwca` (CLI `export-dwca`) verifies one RUN and writes `exports/<export-id>/package/dwca.zip` with an export manifest. It needs a `mappings.dwca` in the RUN's rule file and approved dataset metadata with at least one creator and one contact.

- One CSV per mapped table (`event.csv`, `occurrence.csv`); the identifier column comes first, rows are ordered by it. Core identifiers must be present and unique; every extension record must refer to a core record.
- `meta.xml` declares the core, the extensions and their terms and refers to `eml.xml`; it is validated against the TDWG text metafile schema.
- `eml.xml` (EML 2.2.0) carries the title, creators, contacts, abstract, language and licence from the dataset metadata and a `methods` section derived from the RUN: the RUN and rule file, every confirmed field with its answer revision (field revision) and counts, every step with its purpose and counts, and the audit totals; the RUN step names the FAIRmorph Engine with its version and licence as `software`. It names no person who confirmed a decision. It is validated against the EML 2.2.0 schema.

The archive does not contain the audit. Darwin Core term names are not checked against the term list, and the archive is not checked against a GBIF profile. Both schemas ship with the Engine under `src/fairmorph_engine/standards/` as unchanged upstream copies.

Exports never upload anything.

## 7. Versioning and compatibility

Schema versions, transformation versions and documentation revisions are independent of the Python package version. Every contract has the form `fairmorph.<contract>/<version>`; the RUN manifest is `fairmorph.run/1`. **There is no backward-compatibility or migration obligation for experimental PoC artifacts before a stable public release**. Every new change must update code, contracts, tests and documentation **forward-consistently**; completed valid RUN evidence and immutable source objects must not be silently rewritten. See [scope and development policy](SCOPE-AND-DEVELOPMENT.md).
