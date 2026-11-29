# CLI and Python API

**Scope:** Current **Engine proof of concept**. Python implementation APIs are **not** a stable SemVer SDK, and this is not a complete product. Before a stable public release there is **no backward-compatibility obligation** for experimental PoC contracts; changes must be **forward-consistent** across schema, code, tests and docs. Current implementation authority is `src/fairmorph_engine/` and its tests. See [scope and development policy](SCOPE-AND-DEVELOPMENT.md).

## 1. CLI contract

Installed executable: `fairmorph-engine` (Typer). Success and error events are written as **newline-delimited JSON (NDJSON)** to stdout. A `result` event contains `status` and, depending on the command, `data` or `message`. Handled failures exit with code 1; not every possible Python exception is guaranteed to become a structured event.

| Command | Arguments | Purpose |
| --- | --- | --- |
| `init-project` | `--project PATH`, optional `--name TEXT` | Initialize project directories and SQLite |
| `import-resource` | `--project PATH --source FILE --role ROLE` | Import unchanged bytes; return `resource_id` |
| `register-rules` | `--project PATH --definition FILE` | Register a rule file (field definitions and steps); nothing is confirmed |
| `show-rules` | `--project PATH --rules-sha256 HASH` | Show a rule file with the revision and confirmation of the rule set and every field |
| `confirm-rules` | `--project PATH --rules-sha256 HASH --confirmed-by USER [--field RESOURCE/NAME ...]` | Confirm the rule set and all defined fields, or only the named fields |
| `inspect-field` | `--project PATH --rules-sha256 HASH --field RESOURCE/NAME` | Report a source column's cells, empty cells, cells holding zero and sample values; no suggested answer, nothing changes |
| `revise-field` | `--project PATH --rules-sha256 HASH --definition FILE` | Add or replace one field definition (JSON file) in a new rule file revision with `parent_sha256`; nothing is confirmed |
| `select-rules` | `--project PATH --rules-sha256 HASH` | Select a registered rule file revision |
| `run` | `--project PATH` | Run the selected rule file and publish RUN/2; stops with `code: approval_required` while a needed decision is unconfirmed |
| `export-package` | `--project PATH --run-id ID` | Export the output tables of a verified RUN as a Data Package |
| `verify-project` | `--project PATH` | Read-only integrity and index checks |
| `reconcile-runs` | `--project PATH` | Explicitly repair interrupted RUN publication |
| `stage-dataset-metadata` | `--project PATH` | Register the project's dataset metadata draft as a new, unapproved revision |
| `approve-dataset-metadata` | `--project PATH` | Approve the staged revision named in the project's approval file |
| `show-dataset-metadata` | `--project PATH` | Show the current approved dataset metadata |
| `handshake` | none | CLI/protocol capabilities |
| `poc` | `fairmorph-engine poc --help` | Separate legacy PoC command, not the generic RUN/2 workflow |

The publication adapters are Python APIs; `cli.py` does not expose a complete publication command family.

## 2. Project and import — `core.project`

- `initialize_project(project: Path, name: str = "FAIRmorph project") -> dict`: create directories and SQLite base schema; return project index.
- `import_resource(project: Path, source: Path, role: str) -> dict`: validate file/role, store SHA object, write import manifest, register source; result includes `resource_id`, `sha256`, `object_path` and `state`.
- `register_package(project: Path, package_id: str, resources: dict[str, dict]) -> dict`: register virtual package references without copying source bytes.
- `digest(path: Path) -> str`: file SHA-256.
- `write_json(path: Path, data: dict) -> None`: create a new JSON file; refuse overwrite.
- `connection(project: Path)`: SQLite connection with foreign keys enabled.
- `update_index(project: Path, object_entry=None, package_id=None) -> None`: replace `project.json` through a temporary file; not transactional with SQLite.

## 3. Canonical JSON — `core.canonical`

- `canonical_bytes(document) -> bytes`: sorted, deterministic JSON encoding (not a formal RFC 8785 guarantee).
- `digest(document) -> str`: SHA-256 of the canonical bytes; used for rule file, field and rule set revisions.

## 4. RUNs, exports and recovery

- `core.export.verified_run(project: Path, run_id: str) -> tuple[Path, dict]`: validate manifest, artifact bytes and paths, then replay the pinned pipeline (`verify_pipeline_run`).
- `core.export.export_data_package(project: Path, run_id: str, emit)`: write the output tables of a verified RUN as CSV resources with a Data Package 2.0 descriptor and an export manifest.
- `core.export.verify_project(project: Path) -> dict`: validate sources, imports, packages, indexed RUNs, SQLite references and exports; includes `completed_runs`, `exports`, `status`.
- `core.run_recovery.reconcile_runs(project: Path) -> dict`: validate completed RUN directories and repair missing SQLite/JSON index entries; includes `recovered`, `pending`, `status`. **Never run concurrently with writers.**

## 5. Rule files and confirmations

- `core.rules.register_rules(project, config) -> dict`: validate and store a rule file content-addressed; returns `rules_sha256`. `core.pipeline_run.register_pipeline` is the same entry point used by the CLI.
- `core.rules.load_rules(project, sha) -> dict`: load a stored rule file and verify its checksum.
- `core.rules.confirm(project, sha, confirmed_by, field_keys=None) -> dict`: confirm the rule set and all defined fields, or only the given fields.
- `core.rules.approval_status(project, sha) -> dict`: revisions and confirmations of the rule set and every field.
- `core.field_commands.inspect_field(project, sha, key) -> dict`: facts about the source column of field `key` (`<resource>/<column>`): `cells`, `empty`, `zero`, `distinct_values`, the ten most frequent `samples`, and the field's current definition, revision and confirmation if it has one. No suggested answer.
- `core.field_commands.revise_field(project, parent_sha, definition) -> dict`: write a new rule file with one added or replaced field definition and `parent_sha256 = parent_sha`; returns `rules_sha256`, `parent_sha256`, the field's new revision and the rule set status. An unchanged definition is refused. The rule set revision and the other field revisions stay the same, so their confirmations carry over.
- `core.project_execution.select_project_rules(project, rules_sha256)`: pin one registered rule file in `project.json`.
- `core.pipeline_run.execute_pipeline_run(project, sha, emit=...)`: produce a RUN/2 with outputs, value audit, snapshots and checksums.

The `--confirmed-by` argument is a user identity, not a four-eyes or external-review requirement. See [project-driven RUNs](project-driven-run.md).

## 6. Field definitions and value audit

- `core.field_values.read_source(name, path, fmt, fields, object_sha)`: read one CSV source with its confirmed fields: missing-value tokens become missing, other cells are converted to the field type (or rejected), limits produce findings; adds the `__fm_row__<resource>` source-row column.
- `core.pipeline.execute_pipeline(config, resources, on_step=...)`: run the allowlisted operators; source-row columns are carried through every operator.
- `core.change_audit.ChangeAudit`: track the source column of every table column (including after joins and wide-to-long steps), record each value a `table.derive/1` step changes with its source location, and count rows per step.
- `core.pipeline_run.execute_pipeline_run`: check confirmations, apply fields and steps, write outputs, `audit/values.parquet` and `audit/summary.json`.
- `core.pipeline_run.verify_pipeline_run`: replay the pinned rule file and reject modified outputs, audit entries, summaries or confirmation records, including after a forged audit file hash.

A value derived from several columns (for example a concatenated identifier) has no single source value; the summary counts such fields under `derived_fields` with `baseline: null`.

## 7. Dataset metadata — `core.project_metadata`

- `stage_dataset_metadata(project) -> dict`: read `configurations/drafts/dataset-metadata.json` and register an immutable, unapproved revision.
- `approve_dataset_metadata(project) -> dict`: read the separate approval file and approve the staged revision it names.
- `show_dataset_metadata(project) -> dict`: the current approved revision.
- `dataset_metadata_snapshot(project, revision_sha256=None) -> dict | None`: the revision a RUN pins.

## 8. Publication APIs

These functions consume **explicit external** profiles and metadata; they do not infer Darwin Core semantics.

| Function | Parameters and responsibility |
| --- | --- |
| `publication.validate_publication_intent` | `(project, run_id, profile_file, metadata_file) -> dict`; validate intent, metadata, format and RUN pin |
| `publication_projection.validate_publication_projection` | `(project, run_id, plan_file) -> dict`; verify pinned Parquet columns/types |
| `publication_bindings.validate_publication_binding_columns` | `(project, run_id, profile_file, metadata_file, projection_file) -> dict`; verify declared DwC source columns |
| `publication_integrity.validate_publication_integrity` | `(project, run_id, profile_file, metadata_file, projection_file, integrity_file) -> dict`; verify identifiers/relationships |
| `publication_materialize.materialize_publication_tables` | `(project, run_id, profile_file, metadata_file, projection_file, integrity_file, destination) -> dict`; write sorted CSV tables and manifest |
| `publication_adapters.export_eml` | `(project, run_id, profile_file, metadata_file, schema_file, destination) -> dict`; compile EML and validate against local XSD |
| `publication_adapters.export_dwca` | `(project, run_id, profile_file, metadata_file, projection_file, integrity_file, destination) -> dict`; create Darwin Core Archive |
| `publication_adapters.validate_dwca_archive` | `(archive, schema_file=DWCA_META_XSD) -> dict`; validate DwC-A ZIP and `meta.xml` |
| `eml_compiler.compile_eml_xml` | `(meta: ProjectMetadata, publication_date: str | None = None)`; compile EML XML |

A preflight or materialization result with `publication_ready: false` is not a final publication approval.

## 9. Error handling

Typical errors include `ValueError` (invalid rule files, unconfirmed revisions, integrity failures), `OSError` (filesystem), SQLite exceptions, JSON Schema `ValidationError` and missing optional processing dependencies. Integrations should inspect `result` events, avoid manual edits to RUNs, and use recovery only after stopping writers.
