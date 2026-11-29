# Data contracts and publication formats

## 1. Contract model

FAIRmorph separates **physical input representation** (CSV/JSON/Parquet), **scientific semantics** (field definitions), **transformation decisions** (pipelines), **execution evidence** (RUN) and **publication decisions** (profiles, metadata, projections). Each layer is validated separately. Schema validity does not imply scientific correctness or review approval.

## 2. Versioned JSON Schemas

All contracts are located in `src/fairmorph_engine/contracts/` and are packaged with the Engine.

| Contract | Purpose |
| --- | --- |
| `SourceFieldDefinition.schema.json` | Field semantics and revision content |
| `import.schema.json` | Immutable source import evidence |
| `virtual-package.schema.json` | Virtual package resource references |
| `pipeline.schema.json` | Declarative pipeline steps and allowlisted operators |
| `run-v2.schema.json` | RUN/2 manifest, status and artifact declarations |
| `publication-profile.schema.json` | Publication intent and output formats |
| `publication-projection.schema.json` | Publication table and column projection |
| `publication-integrity.schema.json` | Publication identifiers and integrity rules |

**Backward compatibility is not required before a stable public release.** **The current executable schema** is authoritative for required fields, enumerations and additional-properties rules.

## 3. Pipelines

A pipeline declares `schema_version = fairmorph.pipeline/1`, `resources` (each name bound to one imported `resource_id` and its format), `steps` and the published `outputs`. Steps use only the allowlisted operators `table.select/1`, `table.filter/1`, `table.join/1`, `table.unpivot/1`, `table.derive/1` and `table.distinct/1`; the Engine executes no user code. Registration stores the pipeline content-addressed under `configurations/pipelines/<sha256>.json`; `select-pipeline` pins one revision in `project.json`. CSV sources whose rows do not match the header are rejected with the line number.

See the [User Guide](USER-GUIDE.md) for a worked example.

## 4. RUN/2 artifacts

`runs/<run_id>/manifest.json` records `schema_version = fairmorph.poc.run/2`, `run_id`, `status = completed`, execution metadata, `transformation_version = fairmorph.pipeline/1`, `configuration_sha256`, `input_snapshot_sha256` and artifact paths, sizes and SHA-256 hashes.

Named output Parquet tables are published; `audit/pipeline.json` holds the versioned DAG, source bindings, per-step row counts and value-change totals. Only when a directly comparable derived value actually changes is `audit/value_changes.parquet` created. `inputs.snapshot.json` pins the source objects; on entity pipelines it also freezes confirmed SourceFieldDefinition evidence, the versioned relation snapshot, the approved domain and envelope schema IDs, versions and hashes, and an optional curated metadata revision snapshot. `configuration.snapshot.json` holds the pipeline. `verify-project` replays the pipeline and verifies these frozen dependencies.

**Semantic Entity profile rule:** `entities` without a full approved `profile_bindings` set is rejected during pipeline registration. Technical import or pure table DAGs can remain unprofiled. The local `profile-bundle.v012.json` contains eight v0.8 domain schema drafts plus an offline metadata-envelope with embedded provenance `$defs`. Canonical schema hashes of this bundle are not automatically byte-equal to separately published schema files.

RUN/2 verification checks source and registry references in addition to artifact bytes. Checksums alone cannot establish scientific validity.

## 5. Data Package

`export_data_package` (CLI `export-package`) verifies one RUN and writes each of its output tables as a CSV resource of `package/datapackage.json` (Data Package 2.0 descriptor), with a basic Table Schema derived from the column types; `export-manifest.json` pins the artifacts and the source RUN. The audit stays with the RUN. The package is not yet validated with Frictionless and carries no field descriptions; it is not a Darwin Core Archive.

The internal `project.json` and `packages/<id>/virtual-descriptor.json` are **FAIRmorph-specific project contracts**, not standard Data Packages. Planned Frictionless integration will describe and technically validate resources and exchange packages; Polars-based transformations, reviewed scientific meanings and RUN audits remain separate. [Implementation status and roadmap](https://www.fairmorph.org/guide/prototype-fund/).

## 6. Optional publication pipeline

Four externally supplied documents are kept separate:

1. **Publication profile:** requested formats (`eml/2.2.0`, `dwca/1`) and explicit Darwin Core bindings.
2. **Publication metadata:** descriptive metadata; EML requires an explicit `publication_date`.
3. **Projection plan:** RUN-pinned Parquet artifacts, row types, selected columns and optional expected types.
4. **Integrity rules:** identifiers, relationships and required key conditions.

The workflow is **intent validation → projection → bindings → integrity → materialization → adapter**. Materialization writes deterministically ordered CSV tables and a manifest. The EML adapter compiles XML and validates it against an official local EML 2.2.0 XSD. The DwC-A adapter creates a ZIP with `meta.xml` and declared core/extension tables; validation checks schema and archive references. Vendored schemas are located under `vendor/schemas/eml/2.2.0/` and `vendor/schemas/dwca/`.

Adapters neither infer scientific taxonomy nor publish to an external service.

## 7. Versioning and compatibility

Schema versions, transformation versions and documentation revisions are independent of the Python package version. The current vertical PoC uses `fairmorph.poc.run/2`. **There is no backward-compatibility or migration obligation for experimental PoC artifacts before a stable public release**. Every new change must update code, contracts, tests and documentation **forward-consistently**; completed valid RUN evidence and immutable source objects must not be silently rewritten. The local schema registry can add profile kinds without automatically migrating the SQLite core. See [scope and development policy](SCOPE-AND-DEVELOPMENT.md).
