# Where things are in the code

The architecture of FAIRmorph – components, process model, project storage, integrity and distribution – is defined in the [FAIRmorph Specification v0.2](https://github.com/FAIRmorph/fairmorph-specification/blob/main/spec/README.md), [chapter 4](https://github.com/FAIRmorph/fairmorph-specification/blob/main/spec/04-architecture.md). This page only maps it to the Engine's source code in `src/fairmorph_engine/`.

| Module | Implements |
| --- | --- |
| `cli` | The command line and its NDJSON messages (`fairmorph.ndjson/1`, [spec 4.2](https://github.com/FAIRmorph/fairmorph-specification/blob/main/spec/04-architecture.md#42-process-model-and-protocol)); `handshake` |
| `core.project` | Project creation, the object store and imports ([spec 4.3](https://github.com/FAIRmorph/fairmorph-specification/blob/main/spec/04-architecture.md#43-project-storage), [5.5](https://github.com/FAIRmorph/fairmorph-specification/blob/main/spec/05-lifecycles.md#55-import)) |
| `core.project_execution` | Selecting a rule file and starting a RUN from the project |
| `core.rules`, `core.canonical` | Rule files, field and rule set revisions, confirmations, *approval required* ([spec 5.1](https://github.com/FAIRmorph/fairmorph-specification/blob/main/spec/05-lifecycles.md#51-rule-file), [5.3](https://github.com/FAIRmorph/fairmorph-specification/blob/main/spec/05-lifecycles.md#53-confirmation)) |
| `core.field_commands` | `inspect-field` and `revise-field` ([spec 5.2](https://github.com/FAIRmorph/fairmorph-specification/blob/main/spec/05-lifecycles.md#52-field-definitions) (6), (7)) |
| `core.field_values` | Typed reading of confirmed fields: missing values, conversions, rejected values, findings ([spec 5.4](https://github.com/FAIRmorph/fairmorph-specification/blob/main/spec/05-lifecycles.md#54-run-and-audit) (1)) |
| `core.steps` | The allow-listed operators with source-row lineage ([spec 2.5](https://github.com/FAIRmorph/fairmorph-specification/blob/main/spec/02-principles.md#25-declarative-versioned-rules)) |
| `core.change_audit` | Changed values of steps with source locations, per-step counts and column origins ([spec 5.4](https://github.com/FAIRmorph/fairmorph-specification/blob/main/spec/05-lifecycles.md#54-run-and-audit)) |
| `core.run` | RUN publication with staging and atomic rename, and verification by re-execution ([spec 4.6](https://github.com/FAIRmorph/fairmorph-specification/blob/main/spec/04-architecture.md#46-integrity-recovery-and-backup)) |
| `core.run_recovery` | `reconcile-runs` for interrupted publication ([RUN recovery](RUN-RECOVERY.md)) |
| `core.run_view` | `show-run` and `list-runs` |
| `core.project_metadata` | Revisions and approval of the dataset description ([spec 5.7](https://github.com/FAIRmorph/fairmorph-specification/blob/main/spec/05-lifecycles.md#57-export) (3)) |
| `core.export` | RUN integrity checks, `verify-project` and the Data Package export ([spec 8.4](https://github.com/FAIRmorph/fairmorph-specification/blob/main/spec/08-exports.md#84-frictionless-data-package)) |
| `core.dwca_export` | Darwin Core Archive with EML ([spec 8.5](https://github.com/FAIRmorph/fairmorph-specification/blob/main/spec/08-exports.md#85-darwin-core-archive-with-eml)) |
| `core.sqlite_connection` | Catalogue connections with foreign keys and full synchronisation ([spec 4.6](https://github.com/FAIRmorph/fairmorph-specification/blob/main/spec/04-architecture.md#46-integrity-recovery-and-backup) (1)) |
| `contracts/` | The JSON Schemas and the Table Schema of the Engine contracts ([spec 7](https://github.com/FAIRmorph/fairmorph-specification/blob/main/spec/07-contracts.md)) |
| `standards/` | Unchanged copies of the EML 2.2.0 and Darwin Core text guide schemas ([spec 7.3](https://github.com/FAIRmorph/fairmorph-specification/blob/main/spec/07-contracts.md#73-standard-schemas)) |

Tests are in `tests/`; what they cover is listed in [spec 9.2](https://github.com/FAIRmorph/fairmorph-specification/blob/main/spec/09-quality-and-evidence.md#92-tests), how to run them in [operations](OPERATIONS.md).
