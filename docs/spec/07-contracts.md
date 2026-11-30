# 7. Contracts

A **contract** is the machine-readable definition of a record that FAIRmorph writes or reads: a project file, a manifest, a rule file, an audit artefact or a protocol message. Contracts make the records of a project readable and checkable without FAIRmorph ([2.13](02-principles.md#213-decisions-describe-the-data) (4)) and let other programs use the Engine without the Workbench ([4.1](04-architecture.md#41-components-and-responsibilities) (3)).

## 7.1 Form and ownership

1. Every contract has a name of the form `fairmorph.<contract>/<version>`, for example `fairmorph.run/1`. A JSON record names its contract in `schema_version`.
2. JSON records are defined by a JSON Schema (draft 2020-12) with the identifier `https://www.fairmorph.org/contracts/<contract>/<version>`. Tables stored as Parquet are defined by a Table Schema that carries the contract name as its title.
3. Contracts exist in exactly one place, the Engine package (`src/fairmorph_engine/contracts/`), and are installed with it ([4.7](04-architecture.md#47-contract-ownership)). The Engine resolves them locally and never downloads a schema ([4.8](04-architecture.md#48-security-boundaries) (2)).
4. The executable schema is authoritative for required properties, enumerations and additional properties. The specification describes what a record means; it does not repeat the schema.
5. The Engine checks records against their contracts at the points listed in [7.2](#72-index). A record that fails its check stops the operation with an error and is neither published nor repaired.
6. Schema validity says nothing about scientific correctness ([2.10](02-principles.md#210-evidence-means-what-it-says)).

## 7.2 Index

| Contract | Record | Location in the project ([4.3](04-architecture.md#43-project-storage)) | Schema | Checked |
|---|---|---|---|---|
| `fairmorph.project/1` | Project manifest: identity, name, catalogue version, RUNs, imported objects, selected rule file | `project.json` | `project.schema.json` | when a rule file is selected, a RUN is started, the RUNs are listed and the project is verified |
| `fairmorph.import/1` | Import record ([5.5](05-lifecycles.md#55-import) (1)) | `imports/<import-id>/manifest.json` | `import.schema.json` | when read for a RUN view and when the project is verified |
| `fairmorph.rules/1` | Rule file: resources, field definitions, steps, outputs, export mappings ([5.1](05-lifecycles.md#51-rule-file)) | `configurations/rules/<sha256>.json`; the copy pinned by a RUN in `configuration.snapshot.json` | `rules.schema.json` | when registered, and before every RUN and replay |
| `fairmorph.run/1` | RUN manifest: status, Engine version, input and configuration hashes, artefacts with size and SHA-256 | `runs/<run-id>/manifest.json` | `run.schema.json` | when written, verified and exported |
| `fairmorph.rules.inputs/1` | RUN input snapshot: bound source objects and the confirmations relied on | `runs/<run-id>/inputs.snapshot.json` | – | through its SHA-256 in the RUN manifest |
| `fairmorph.run-summary/1` | Audit summary, the machine-readable result of a RUN ([5.4](05-lifecycles.md#54-run-and-audit) (3)) | `runs/<run-id>/audit/summary.json` | `run-summary.schema.json` | when written and verified |
| `fairmorph.run-values/1` | Audit entries: one row per changed value, rejected value and finding (Table Schema) | `runs/<run-id>/audit/values.parquet` | `run-values.schema.json` | the columns are written from the schema; the file through its SHA-256 |
| `fairmorph.dataset-metadata/1` | Revision of the dataset description ([5.7](05-lifecycles.md#57-export) (3)) | `configurations/dataset-metadata/<sha256>.json` | `dataset-metadata.schema.json` | when staged and when read |
| `fairmorph.dataset-metadata-approval/1` | Approval of one revision by a named person | request file `configurations/drafts/dataset-metadata-approval.json`; the approval is a catalogue record | `dataset-metadata-approval.schema.json` | when approved |
| `fairmorph.export/1` | Export manifest ([5.7](05-lifecycles.md#57-export) (1)) | `exports/<export-id>/export-manifest.json` | `export.schema.json` | when written and when read |
| `fairmorph.ndjson/1` | Protocol messages of the one-shot command line ([4.2](04-architecture.md#42-process-model-and-protocol)) | stdout | – | by the client, against the protocol version in the handshake |

The catalogue (`catalog/catalog.sqlite`) is not a contract. Only the Engine reads and writes it ([4.1](04-architecture.md#41-components-and-responsibilities) (1)); its layout version is recorded in `project.json` (`catalog_schema_version`). Everything a program needs from it is available through Engine commands.

Not yet defined by a schema: the input snapshot and the protocol messages. Both are *Planned*: the input snapshot gets a schema; the protocol gets one with the move to JSON-RPC 2.0 ([4.2](04-architecture.md#42-process-model-and-protocol)).

*Planned* with the features of the MVP:

- `fairmorph.correction/1` – a manual correction or its retraction ([5.11](05-lifecycles.md#511-manual-corrections)), in `configurations/corrections/<sha256>.json`, checked when written and before every RUN; the input snapshot names the corrections a RUN applied.
- `fairmorph.rules/1` gains optional properties: the formats `xlsx` and `image-metadata` with sheet and header row, `parts` ([5.5](05-lifecycles.md#55-import) (8)–(11)), the survey description ([5.9](05-lifecycles.md#59-guided-dialog) (6)), and in field definitions the geographic role, the coordinate reference system and the time zone ([5.2](05-lifecycles.md#52-field-definitions) (3)). Resources lose `resource_id` when bindings move out of the rule file ([5.5](05-lifecycles.md#55-import) (4)); a valid rule file then becomes invalid, so the version changes to `fairmorph.rules/2` ([7.4](#74-versions) (1)).
- `fairmorph.run-values` gains the entry kind `corrected` and a column for the part of the source location that is neither row nor column – the sheet of a workbook, the tag of an image ([5.5](05-lifecycles.md#55-import) (8), (9)). Its version changes, because readers must know the new kind.
- The Python interface returns the results of the protocol and has no contract of its own ([4.10](04-architecture.md#410-python-interface)).

## 7.3 Standard schemas

Exports are checked against the schemas of the target standards, not against FAIRmorph contracts ([2.8](02-principles.md#28-standards-first) (3)). The Engine ships unchanged copies of them under `src/fairmorph_engine/standards/`, each with its source and version:

| Standard | Schema | Used for |
|---|---|---|
| EML 2.2.0 | `eml/2.2.0/*.xsd` | `eml.xml` in a Darwin Core Archive |
| Darwin Core text guide | `dwca/tdwg_dwc_text.xsd` | `meta.xml` in a Darwin Core Archive |

Frictionless Data Package and Table Schema validation of exports is *Planned* ([5.7](05-lifecycles.md#57-export) (7)). *Planned:* vocabulary extracts for the guided dialog, each with its source, version and SHA-256, in the same place ([5.13](05-lifecycles.md#513-vocabulary-references) (3)). Which checks an export ran is stated in its result.

## 7.4 Versions

1. The version of a contract is a whole number. It changes when a record that was valid becomes invalid or when the meaning of a property changes. Adding an optional property that older readers can ignore does not change it. A property is part of a FAIRmorph record, such as the audit summary; columns of research data and their field definitions are not versioned this way.
2. Contract versions are independent of each other, of the Engine package version and of the specification version ([1.7](01-overview.md#17-versioning)).
3. Until Spec 1.0, a new contract version replaces the old one. The Engine does not read or migrate records of earlier versions; a project that holds them no longer verifies and is created again ([3.2](03-development-policy.md#32-no-backward-compatibility-only-forward-consistency)). Original objects and completed RUNs are never rewritten to a new version.
4. A change of a contract changes code, schema, tests, fixtures, examples and documentation together ([3.2](03-development-policy.md#32-no-backward-compatibility-only-forward-consistency) (2)). Workbench and Validations follow it by pinning the Engine commit that contains it.
5. The handshake reports the protocol version and the contract versions a client needs to check. Today these are the project and RUN contracts; the full list is *Planned* with the session transport.
