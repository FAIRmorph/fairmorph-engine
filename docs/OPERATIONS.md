# Operations and verification

This document describes **current operational procedures** for the local Python Engine proof of concept, not an approval checklist tied to historical development branches. The system is **not** a production multiuser data service.

## Install, inspect and test

Requires Python **3.11+**. Use [installation instructions](../INSTALL.md) to create a virtual environment and install the Engine.

```bash
fairmorph-engine --help
fairmorph-engine handshake
python -m pytest
python -m ruff check src tests
python -m ruff format --check src tests
```

The standard pytest suite is configured under `tests/`. [Engine CI](https://github.com/FAIRmorph/fairmorph-engine/actions/workflows/test.yaml) runs it on Linux, Windows and macOS for every pull request and every push to `main`; the job summary of a run shows the line and branch coverage of its commit. A published release carries the test reports, the coverage and the real-data validation of its commit as release files ([release evidence](https://github.com/FAIRmorph/fairmorph-engine/actions/workflows/release.yaml)). A result belongs to the commit it ran on; **do not apply it to another commit**.

## Normal project lifecycle

1. **Create a project:** `init-project --project PATH`. Select a new path; existing source/project state should not be overwritten.
2. **Import original files:** `import-resource --project PATH --source FILE --role ROLE`. Record the real `resource_id` and SHA-256; technical import does not imply semantic approval.
3. **Write and confirm a rule file:** register it, confirm it and select its revision. Follow the [user guide](USER-GUIDE.md).
4. **Execute:** `run`; it stops with `approval_required` while a needed decision is unconfirmed. Capture the new `run_id`.
5. **Verify:** `verify-project --project PATH`. Check the returned result and the immutable `runs/<run-id>/manifest.json`.
6. **Export if appropriate:** `export-package` creates a Data Package from the output tables of a verified RUN; `export-dwca` creates a Darwin Core Archive with EML from a verified RUN whose rule file has a Darwin Core mapping, using the approved dataset metadata.

Handled CLI operations emit a newline-delimited JSON `result` with `status: "success"` or `status: "error"`; errors return a nonzero exit code. Machine-generated IDs vary across projects, so use returned values rather than copying examples.

## Technical verification vs. scientific approval

**A verified RUN** means configured object, manifest, artifact and reference integrity checks passed. **It does not mean** source authors reviewed AI-added descriptions, ecological interpretation is correct, the user approved field semantics, or the output is publication-ready.

A confirmation binds the decision to one immutable field revision or rule set revision and a named person. A field marked `unresolved` can be stored in a rule file but cannot be confirmed, and an unconfirmed field is not applied to the data.

## Backup and restore

FAIRmorph has no built-in backup. A project folder is self-contained, so a copy of it is a complete backup:

1. Make sure no Engine process writes to the project (no Workbench action and no command running on it).
2. Copy the whole project folder with your usual backup tool. A local file system is recommended as the project location; avoid folders that a synchronisation service changes while the Engine works.
3. After a restore, run `verify-project --project PATH` on the restored folder. It fails if a source object, a RUN or export artefact, a rule file, an import record or a catalogue reference (RUN index, imported source, confirmation) is missing or changed.

`tests/test_project_backup.py` copies a project with a RUN and an export, verifies the copy without the original and checks that each of these kinds of damage is detected.

## Interrupted RUNs and safe recovery

Never manually rewrite completed RUN manifests or imported source objects. When no project writer is active, use:

```bash
fairmorph-engine reconcile-runs --project PATH
fairmorph-engine verify-project --project PATH
```

Reconciliation checks completed RUN directories and can repair missing catalog references; it does **not** automatically promote unfinished `.pending-*` directories or guarantee atomic recovery across filesystem and SQLite. Preserve failed staging directories for diagnosis. For details, consult [RUN recovery](RUN-RECOVERY.md).

### Known operational limits

- No production-grade cross-process lock, multiwriter transaction model, or guaranteed fsync-level power-loss durability.
- No stable pre-1.0 migration compatibility contract for arbitrary older PoC project directories.
- Not every media, geographic, domain Entity type or publication workflow is implemented.
- The value audit lists changed, rejected and out-of-limit values only; unchanged values are reproducible from the pinned originals and the rule file.
- Verification checks are not a substitute for a scientist's review or publishing authority.

## Reproduce independent real-data checks

For the original public CS-PHOC research dataset, use the separate [fairmorph-validations reproduction guide](https://github.com/FAIRmorph/fairmorph-validations/blob/main/docs/CS-PHOC-REPRODUCTION-AND-RESULTS.md).

That external test pins the Engine revision and imports the original source bytes; the Engine's own commands produce the RUN and the Darwin Core Archive; the validation code only drives the CLI, recounts the original files and compares the archive with the one the authors published. Its decisions are confirmed under an automated test identity. The Workbench is not exercised. This is evidence of a bounded real-data technical test, not generic publication or biological approval.

For contracts and exports see [specification chapters 7 and 8](https://github.com/FAIRmorph/fairmorph-specification/blob/main/spec/07-contracts.md), and for what this prototype implements see [spec 1.4](https://github.com/FAIRmorph/fairmorph-specification/blob/main/spec/01-overview.md#14-scope).
