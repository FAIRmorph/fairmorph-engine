# CLI and Python API

**Scope:** Current **Engine proof of concept**. Python implementation APIs are **not** a stable SemVer SDK, and this is not a complete product. Before a stable public release there is **no backward-compatibility obligation** for experimental PoC contracts; changes must be **forward-consistent** across schema, code, tests and docs. Current implementation authority is `src/fairmorph_engine/` and its tests. See [scope and development policy](SCOPE-AND-DEVELOPMENT.md).

## 1. CLI contract

Installed executable: `fairmorph-engine` (Typer). Success and error events are written as **newline-delimited JSON (NDJSON)** to stdout. A `result` event contains `status` and, depending on the command, `data` or `message`. Handled failures exit with code 1; not every possible Python exception is guaranteed to become a structured event.

| Command | Arguments | Purpose |
| --- | --- | --- |
| `init-project` | `--project PATH`, optional `--name TEXT` | Initialize project directories and SQLite |
| `import-resource` | `--project PATH --source FILE --role ROLE` | Import unchanged bytes; return `resource_id` |
| `register-pipeline` | `--project PATH --definition FILE` | Register a versioned declarative DAG and optional entity mappings |
| `confirm-projection` | `--project PATH --pipeline-sha256 HASH --confirmed-by USER` | Confirm exact field-revision pins and entity projection as the responsible user |
| `assert-relation` | `--project PATH --pipeline-sha256 HASH --predicate NAME --subject-id ID --object-id ID --confirmed-by USER --source-reference TEXT` | Register a user-confirmed append-only typed relation |
| `replace-relation` | `--project PATH --pipeline-sha256 HASH --relation-id ID --object-id ID --confirmed-by USER --source-reference TEXT` | Replace the target via a new assertion |
| `retract-relation` | `--project PATH --pipeline-sha256 HASH --relation-id ID --confirmed-by USER --source-reference TEXT` | Revoke current relation without erasing history |
| `show-relations` | `--project PATH --pipeline-sha256 HASH` | Inspect current confirmed relation snapshot and profile pins |
| `install-profile-contracts` | `--project PATH --confirmed-by USER` | Explicitly approve/install eight local domain schemas and the metadata envelope |
| `profile-bindings` | `--project PATH --entities SamplingEvent,MeasurementOrFact` | Return verified schema ID, SemVer and SHA pins to put in a pipeline |
| `record-metadata` | `--project PATH --pipeline-sha256 HASH --entity-type KIND --entity-id ID --attributes FILE --provenance FILE --source SOURCE --confirmed-by USER [--parent-revision-id ID]` | Append a reviewed domain metadata envelope revision |
| `show-metadata-snapshot` | `--project PATH --pipeline-sha256 HASH` | Inspect active pinned metadata revisions |
| `select-pipeline` | `--project PATH --pipeline-sha256 HASH` | Select a confirmed project DAG revision |
| `run-pipeline` | `--project PATH` | Run the selected pipeline and publish RUN/2 |
| `export-package` | `--project PATH --run-id ID` | Export the output tables of a verified RUN as a Data Package |
| `verify-project` | `--project PATH` | Read-only integrity and index checks |
| `reconcile-runs` | `--project PATH` | Explicitly repair interrupted RUN publication |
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

## 3. Versioned registry — `core.registry`

- `canonical_bytes(document: dict) -> bytes`: sorted, deterministic JSON encoding (not a formal RFC 8785 guarantee).
- `digest(document: dict) -> str`: SHA-256 of the canonical bytes.
- `define_field(project, resource_id, locator, definition, parent_revision_id=None) -> dict`: store an immutable schema-validated field revision.
- `review_field(project, revision_id, reviewer, decision) -> dict`: record `approved` or `rejected` by the confirming user; no separate reviewer is required.

## 4. RUNs, exports and recovery

- `core.export.verified_run(project: Path, run_id: str) -> tuple[Path, dict]`: validate manifest, artifact bytes and paths, then replay the pinned pipeline (`verify_pipeline_run`).
- `core.export.export_data_package(project: Path, run_id: str, emit)`: write the output tables of a verified RUN as CSV resources with a Data Package 2.0 descriptor and an export manifest.
- `core.export.verify_project(project: Path) -> dict`: validate sources, imports, packages, indexed RUNs, SQLite references and exports; includes `completed_runs`, `exports`, `status`.
- `core.run_recovery.reconcile_runs(project: Path) -> dict`: validate completed RUN directories and repair missing SQLite/JSON index entries; includes `recovered`, `pending`, `status`. **Never run concurrently with writers.**

## 5. Reviewed source semantics and Entity projection

- `core.pipeline_run.register_pipeline(project, config) -> dict`: validate and store a rule file (and optional `entities`); returns `rules_sha256`.
- `core.rules.confirm(project, sha, confirmed_by, field_keys=None) -> dict`: confirm the rule set and all defined fields, or only the given fields.
- `core.rules.approval_status(project, sha) -> dict`: revisions and confirmations of the rule set and every field.
- `core.entity_projection.confirm_projection(project, sha, confirmed_by) -> dict`: validate the exact `SourceFieldDefinition` revisions and field provenance, then store one revision-bound user confirmation in SQLite.
- `core.entity_projection.require_confirmation(project, sha) -> dict`: retrieve and validate the pinned confirmation/evidence.
- `core.project_execution.select_project_rules(project, rules_sha256)`: select a rule file; with `entities` only a confirmed semantic projection.
- `core.pipeline_run.execute_pipeline_run(project, sha, emit=...)`: produce RUN/2 materialized `SamplingEvent`, optional `Occurrence` and `MeasurementOrFact`, snapshots and checksums.

This is a **vertical proof of concept**, not a complete production schema or publication adapter. The `--confirmed-by` argument is a user identity, not a four-eyes or external-review requirement. See `docs/project-driven-run.md` and [generic project-driven RUN](project-driven-run.md).

## 6. Sparse changed-value audit for generic DAG RUN/2

- `core.pipeline.execute_pipeline(config, resources, on_step=...)`: optionally report each executed operator with input/output frames to an observer; does not change the registered DAG contract.
- `core.change_audit.ChangeAudit`: collect per-step row counts and differences of directly comparable `table.derive/1` values without materializing a source-cell table.
- `core.pipeline_run.execute_pipeline_run`: always write the checksummed `audit/pipeline.json` with `step_audit`; write `audit/value_changes.parquet` **only when actual differences occur**.
- `core.pipeline_run.verify_pipeline_run`: reconstruct the pinned source/DAG outputs, step counts and optional change events; reject modified data or audit entries, including after a forged audit file hash.

- `core.field_values.read_source(name, path, fmt, fields, object_sha)`: read one CSV source with its confirmed fields: missing-value tokens become missing, other cells are converted to the field type (or rejected), limits produce findings; adds the `__fm_row__<resource>` source-row column.
- `core.pipeline.execute_pipeline(config, resources, on_step=...)`: run the allowlisted operators; source-row columns are carried through every operator.
- `core.change_audit.ChangeAudit`: track the source column of every table column (including after joins and wide-to-long steps), record each value a `table.derive/1` step changes with its source location, and count rows per step.
- `core.pipeline_run.execute_pipeline_run`: check confirmations, apply fields and steps, write outputs, `audit/values.parquet` and `audit/summary.json`.
- `core.pipeline_run.verify_pipeline_run`: replay the pinned rule file and reject modified outputs, audit entries, summaries or confirmation records, including after a forged audit file hash.

## 7. Versioned domain relations

- `core.relation_assertions.relation_profile() -> dict`: load the installed, versioned `fairmorph.ecology.core/0.12-poc.1` predicate contract and content hash.
- `assert_relation(project, pipeline_sha256, predicate, subject_entity_id, object_entity_id, confirmed_by, source_reference, *, source_kind="user_confirmed", valid_from=None, valid_to=None) -> dict`: append one user-confirmed typed relation.
- `replace_relation(project, pipeline_sha256, relation_id, new_object_entity_id, confirmed_by, source_reference, *, source_kind="user_confirmed") -> dict`: append an assertion that supersedes the current assertion; the predicate and subject remain stable.
- `retract_relation(project, pipeline_sha256, relation_id, confirmed_by, source_reference) -> dict`: append a revocation and remove the active pointer.
- `relation_snapshot(project, pipeline_sha256, *, through_sequence=None, entity_frames=None) -> dict`: return a canonical, hash-pinned active assertion set as of the selected log sequence. The default is the current state.

SQLite stores the append-only assertion log and a transactionally maintained current projection. `execute_pipeline_run` embeds the relation snapshot in `inputs.snapshot.json`; `verify_pipeline_run` reconstructs the **historical** assertion state even after subsequent corrections. Only the declared entity kinds/predicates are supported in the vertical PoC; there is no mandatory reviewer separate from the user who confirms the relation. See [architecture](ARCHITECTURE.md).

## 8. Approved domain-profile selection and metadata revisions

- `core.domain_profiles.profile_bundle() -> dict`: resolve the installed offline JSON Schema Draft 2020-12 contracts from the locally versioned schema bundle.
- `install_builtin_profiles(project, confirmed_by) -> dict`: explicitly approve/install eight v0.8 ecological domain schemas and the v0.8 metadata-envelope contract into the existing project schema registry.
- `profile_bindings_for(project, entity_types) -> dict`: return a complete, explicitly pinned `profile_bindings` configuration fragment for previously approved schema versions.
- `resolve_profiles(project, config) -> dict`: verify exact schema ID, version, SHA-256 and approval state; no automatic `latest` resolution or remote schema fetch.
- `validate_entity_profiles(resolved, entity_frames)`: validate published semantic entity rows against the selected domain profile, separately from technical IDs and relation references.
- `core.metadata_revisions.register_metadata_revision(project, pipeline_sha256, *, entity_type, entity_id, attributes, field_provenance, source, confirmed_by, parent_revision_id=None) -> dict`: append a single approved, validated metadata envelope for a real projected entity.
- `metadata_snapshot(project, pipeline_sha256, *, through_sequence=None, entity_frames=None) -> dict`: resolve current or historically pinned metadata revision references and schema hashes.

**Entity profile rule:** An Entity pipeline **must** have explicit approved `profile_bindings`; unprofiled Entity configurations are rejected rather than silently upgraded. Technical imports and purely technical DAG processing need no domain profile. No preexisting user RUNs require migration. `RUN/2` freezes the selected schema versions plus an optional set of explicitly curated metadata revisions. This does not duplicate all observations as SQLite rows. See [data contracts](DATA-CONTRACTS.md).

## 9. Local schema registry — `core.schema_registry`

- `register_schema(project, *, schema_id, schema_version, kind, schema, status="draft", reviewer=None) -> dict`: validate Draft 2020-12, reject remote references and persist immutable content under SHA-256. Kinds: `core`, `source`, `export`, `extension`.
- `get_schema(project, *, schema_id, schema_version) -> tuple[dict, str]`: load only an exact version and verify its content pin.

## 10. Publication APIs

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

## 11. Error handling

Typical errors include `ValueError` (invalid pipelines, unapproved field revisions or projections, integrity failures), `OSError` (filesystem), SQLite exceptions, JSON Schema `ValidationError` and missing optional processing dependencies. Integrations should inspect `result` events, avoid manual edits to RUNs, and use recovery only after stopping writers.
