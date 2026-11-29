# Architecture

**Status:** Engine vertical proof of concept, Python package `0.1.0`. Core technical capabilities are tested with synthetic data; the separately pinned CS-PHOC case provides additional, bounded real-data validation. This is not a complete product. [Binding pre-1.0 rules](SCOPE-AND-DEVELOPMENT.md).

## 1. System boundary and trust model

The headless Python Engine provides a Typer CLI (NDJSON result/progress events), project and source catalogue, declarative Polars processing, rule files with confirmed field definitions, materialized Parquet RUNs and exports from verified RUNs (Data Package; Darwin Core Archive with EML). No persistent production Workbench IPC protocol, remotely accessible service or automatic scientific interpretation is claimed.

```text
Unchanged CSV / Parquet input files
              |
         Import + SHA-256 object store
              |
       Rule file (field definitions + steps), content-addressed
              |  append-only confirmations of field and rule set revisions (SQLite)
              |  approved dataset metadata revision
              |
       Confirmed field definitions, then the allowlisted Polars steps
              |
        Project-selected RUN/2 (immutable published artifacts)
         |            |               |
   Named Parquet  Rule/count audit   Input/config/decision snapshots
   outputs        + value audit      + checksummed manifest
              |
      Verification/reconstruction
              |
      Exports from one verified RUN (Data Package, DwC-A + EML)
```

There is one RUN path: a registered and confirmed rule file produces named tables, `audit/values.parquet` and `audit/summary.json`.

## 2. Responsibilities

| Component | Responsibility |
| --- | --- |
| `core.project`, `core.project_execution` | Initialize/select a project; SHA-256 import identities; select a pinned rule file |
| `core.rules`, `core.canonical`, `core.field_values` | Rule files, field, rule set and file revisions, append-only confirmations; typed reading of confirmed fields with rejections and limit findings |
| `core.pipeline`, `core.change_audit`, `core.pipeline_run` | Allowlisted declarative operators with source-row lineage, value audit with source locations, immutable published RUN/2 and replay verification |
| `core.project_metadata` | Dataset metadata for EML (title, people, abstract, licence): staged revision, separate approval, RUN snapshot |
| `core.export`, `core.run_recovery` | Artifact/checksum verification, Data Package export of RUN outputs, explicit indexed-RUN reconciliation |
| `core.dwca_export`, `core.run_view` | Darwin Core Archive with EML from a verified RUN, its rule file mapping and the approved dataset metadata; readable RUN view with confirmations, counts and audit entries |
| Workbench / website | Separate frontend and product surfaces; the CS-PHOC automated test does **not** exercise the Workbench |

## 3. Project and RUN filesystem

```text
<project>/
  project.json
  catalog/catalog.sqlite                 # sources, rule file index, confirmations, dataset metadata
  objects/sha256/ab/<sha256>              # immutable original object
  imports/<import_id>/manifest.json
  packages/<package_id>/virtual-descriptor.json
  configurations/rules/<sha256>.json
  runs/<run_id>/
    manifest.json
    inputs.snapshot.json                 # source pins, confirmations, dataset metadata
    configuration.snapshot.json
    outputs/<named>.parquet              # published output tables
    audit/values.parquet                 # changed, rejected and out-of-limit values
    audit/summary.json                   # counts per field and step
    reports/quality.json
  exports/<export_id>/                    # export manifest and package (Data Package or dwca.zip)
```

## 4. Scientific and schema invariants

- **No inferred semantics.** The Engine does not guess field meanings from names or values; field definitions are written and confirmed by people.
- **Source bytes do not mutate.** An imported object has a SHA-256 content address; resource/import identity and field meaning are separate.
- **Explicit confirmation.** Field revisions, the rule set revision and dataset metadata revisions require explicit responsible-user action; a second independent reviewer is not mandatory.
- **No confusion between zero and missing.** A real numeric `0` remains a data value; only a field's declared missing-value tokens are read as missing.
- **Independent versioning.** Input objects, field revisions, rule set revisions, rule files and RUNs are separately addressable; a completed RUN/2 pins the exact reproducible state.

## 5. Audit, integrity and operations

A RUN applies the confirmed field definitions to the original cells (type, missing values, limits) and then the declarative steps; it hashes the inputs, configuration and output artifacts. `audit/values.parquet` records every changed value, every value that could not be converted to its field type and every value outside a confirmed limit, each with source object, source row and source column. Each table carries the source row of every record (`__fm_row__<resource>` columns, removed from outputs), so a value changed after a join or wide-to-long step is still located in the original file. Values passed through unchanged get no entry. A value derived from several columns has no single source value and is counted, not listed. A conversion in a confirmed field definition (an empty cell read as `0`) is a change and is listed like any other. `audit/summary.json` counts per field and per step and names the source column of every output column, which the Darwin Core export uses to set `occurrenceStatus` from the confirmed meaning of zero.

RUN creation uses staging and publication, and `verify-project` replays the generic DAG and validates its output, value audit, confirmations, dataset metadata snapshot and manifests. SQLite and `project.json` do not share a single atomic commit; `reconcile-runs` is an explicit index recovery mechanism, **not** a substitute for tested full-power-loss recovery or backup/restore. SHA-256 detects modified bytes; it is not an authenticated signature or publication approval.

## 6. Validated coverage and remaining work

The current Engine implements project/import, rule files with confirmations, the RUN with its value audit, dataset metadata and the Data Package and Darwin Core Archive (with EML) exports in a bounded technical proof of concept. The ordinary Engine CI exercises generic technical behavior with synthetic inputs. The independent [CS-PHOC validation repository](https://github.com/FAIRmorph/fairmorph-validations/blob/main/docs/CS-PHOC-REPRODUCTION-AND-RESULTS.md) checks real research input against a **pinned** Engine version, including a generic RUN/2, but its DwC-A/TSV/GeoJSON test exporters are **dataset-specific code outside the Engine**.

Open implementation and assurance work includes the guided field dialog in the Workbench, a domain model with mappings derived from confirmed answers, further export profiles, additional independent datasets, spatial-specialist validation, backups/recovery, multiwriter safety, distribution, and a stable migration/security model. A fully reviewed and approved scientific publication has not been demonstrated by the CS-PHOC test.

Before a stable public release, experimental contracts and APIs can evolve together with tests and documentation. Immutable source objects and completed RUN records must not be silently rewritten.

See [project scope](SCOPE-AND-DEVELOPMENT.md), [operations](OPERATIONS.md), [user guide](USER-GUIDE.md) and [API reference](API-REFERENCE.md).
