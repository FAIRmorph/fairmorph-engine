# Changelog

All notable changes of the FAIRmorph Engine. Versions follow the package version in `pyproject.toml`.

## 0.1.0 – 2026-11-29

First release. Implements the [FAIRmorph Specification v0.1](https://github.com/FAIRmorph/fairmorph-engine/blob/v0.1.0/docs/spec/README.md) as a proof of concept; not for productive use.

- Projects: content-addressed object store for unchanged originals, SQLite catalogue, project verification.
- Rule files (`fairmorph.rules/1`): Table Schema field definitions with the `fairmorph` extension, steps with purpose from an allow-list of operators, export mappings; append-only confirmations per field revision and rule set revision.
- Field inspection and revision (`inspect-field`, `revise-field`), conversions for tokens such as the empty cell.
- RUNs: typed reading with rejected values and limit findings, value audit with source locations (`audit/values.parquet`, `audit/summary.json`), verification by re-execution, recovery of interrupted publication.
- Exports: Darwin Core Archive with EML 2.2.0 (`export-dwca`), validated against the bundled schemas, with `occurrenceStatus` from the confirmed meaning of zero; Data Package descriptor (`export-package`, not validated).
- Command line with `fairmorph.ndjson/1`; dependencies installed from hashed locks.
