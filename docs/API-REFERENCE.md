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
| `show-run` | `--project PATH --run-id ID [--limit N]` | Verify a RUN and show its confirmations, counts per field and step, up to `N` (default 1000) audit entries with source file, row and column, and its exports |
| `list-runs` | `--project PATH` | List all RUNs in the order they were made, each with rule file, rule set revision, the revision and counts of every field (answer revisions) and audit counts; checks artefact checksums, does not re-execute |
| `export-package` | `--project PATH --run-id ID` | Export the output tables of a verified RUN as a Data Package |
| `export-dwca` | `--project PATH --run-id ID` | Export a verified RUN as a Darwin Core Archive with EML metadata, using the rule file's `mappings.dwca` and the approved dataset metadata; sets `occurrenceStatus` from the confirmed meaning of zero and reports it in `derived_terms` |
| `verify-project` | `--project PATH` | Read-only integrity and index checks |
| `reconcile-runs` | `--project PATH` | Explicitly repair interrupted RUN publication |
| `stage-dataset-metadata` | `--project PATH` | Register the project's dataset metadata draft as a new, unapproved revision |
| `approve-dataset-metadata` | `--project PATH` | Approve the staged revision named in the project's approval file |
| `show-dataset-metadata` | `--project PATH` | Show the current approved dataset metadata |
| `handshake` | none | CLI/protocol capabilities |
| `poc` | `fairmorph-engine poc --help` | Separate legacy PoC command, not the generic RUN/2 workflow |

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
- `core.dwca_export.export_dwca(project: Path, run_id: str, emit) -> dict`: write `exports/<export-id>/package/dwca.zip` from a verified RUN (see section 8).
- `core.run_view.show_run(project: Path, run_id: str, limit: int = 1000) -> dict`: verify a RUN and return its manifest facts, confirmations, sources with original file names, field and step counts (with field definitions), audit entries with decoded `before`/`after` values, `entries_total` and the exports made from it.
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
- `show_dataset_metadata(project) -> dict`: the current approved revision, with its descriptive `metadata`.
- `approved_dataset_metadata(project) -> dict`: the current approved revision in full, used for EML.
- `dataset_metadata_snapshot(project, revision_sha256=None) -> dict | None`: the revision a RUN pins.

## 8. Darwin Core Archive and EML — `core.dwca_export`

The archive is derived only from confirmed decisions: the RUN's output tables, the Darwin Core mapping in its rule file (`mappings.dwca`, part of the rule set revision) and the approved dataset metadata. The Engine infers no Darwin Core term.

- `export_dwca(project, run_id, emit) -> dict`: write `dwca.zip` with one CSV per mapped table (`event.csv`, `occurrence.csv`), `meta.xml` and `eml.xml`. Core identifiers must be present and unique; extension records must refer to core records. Returns `export_id`, `archive_path`, `archive_sha256`, the rows per table and the dataset metadata revision.
- `compile_eml(metadata, manifest, config, approval, summary) -> bytes`: EML 2.2.0 with title, creators, contacts, abstract, licence and a `methods` section that names the RUN, the rule file and rule set revision, every confirmed field with its answer revision and counts (values, zeros, missing, rejected, findings), every step with its purpose and the audit totals; the RUN step names the FAIRmorph Engine with its version and licence as `software`. It names no person who confirmed a decision. Validated against the bundled EML 2.2.0 schema.
- `methods_paragraphs(manifest, config, approval, summary) -> list`: the method steps as text.
- `validate_dwca_archive(archive) -> None`: validate `meta.xml` against the bundled TDWG text schema and every file reference and column index inside the ZIP.

Not checked: Darwin Core term names against the term list, GBIF profiles, Frictionless validation of the tables.
