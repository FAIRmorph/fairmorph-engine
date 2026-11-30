# 10. Architecture decisions

This chapter records the decisions behind the architecture whose rationale stays relevant: decisions someone could seriously propose to reverse. Each record states the context, the decision, the alternatives that were rejected and the consequences. The normative rules themselves are in chapters 1–9; a record explains them and points to them.

Rules for this chapter:

1. It is the only series of architecture decision records of FAIRmorph. A later decision is added as a new record with the specification change that carries it.
2. A record is not edited to change its decision. A new record supersedes it; the superseded record stays, is marked *Superseded by ADR n* and keeps its text.
3. A decision about scientific meaning – what a field means, how a value is read – is never an architecture decision. It is made by the people who confirm it ([2.3](02-principles.md#23-people-decide-meaning)).

| ADR | Decision | Specification |
|---|---|---|
| [1](#adr-1--headless-engine-thin-workbench) | Headless Engine, thin Workbench | [4.1](04-architecture.md#41-components-and-responsibilities) |
| [2](#adr-2--local-offline-no-account) | Local, offline, no account | [2.1](02-principles.md#21-local-and-offline) |
| [3](#adr-3--one-protocol-two-transports) | One protocol, two transports; JSON-RPC 2.0 with the session transport | [4.2](04-architecture.md#42-process-model-and-protocol) |
| [4](#adr-4--object-store-sqlite-catalogue-parquet-and-json) | Object store, SQLite catalogue, Parquet and JSON | [4.3](04-architecture.md#43-project-storage), [4.4](04-architecture.md#44-data-layers) |
| [5](#adr-5--the-project-folder-is-not-a-data-package) | The project folder is not a Data Package | [4.3](04-architecture.md#43-project-storage) (3) |
| [6](#adr-6--field-definitions-are-table-schema-fields-only-in-rule-files) | Field definitions are Table Schema fields, only in rule files | [5.2](05-lifecycles.md#52-field-definitions) |
| [7](#adr-7--one-rule-file-confirmation-per-revision-bindings-outside) | One rule file; confirmation per revision; bindings outside | [5.1](05-lifecycles.md#51-rule-file)–[5.3](05-lifecycles.md#53-confirmation), [5.5](05-lifecycles.md#55-import) (4) |
| [8](#adr-8--allow-listed-operators-no-user-code-no-own-language) | Allow-listed operators, no user code, no own language | [2.5](02-principles.md#25-declarative-versioned-rules) |
| [9](#adr-9--people-decide-meaning-suggestions-never-confirm) | People decide meaning; suggestions never confirm | [2.3](02-principles.md#23-people-decide-meaning) |
| [10](#adr-10--missing-is-not-zero-a-conversion-belongs-to-the-field) | Missing is not zero; a conversion belongs to the field | [2.4](02-principles.md#24-missing-is-not-zero), [5.2](05-lifecycles.md#52-field-definitions) (3) |
| [11](#adr-11--sparse-audit-with-source-locations) | Sparse audit with source locations | [2.11](02-principles.md#211-every-change-is-traceable), [5.4](05-lifecycles.md#54-run-and-audit) |
| [12](#adr-12--immutable-runs-staging-and-atomic-rename) | Immutable RUNs; staging and atomic rename | [2.6](02-principles.md#26-reproducible-immutable-runs), [4.6](04-architecture.md#46-integrity-recovery-and-backup) |
| [13](#adr-13--one-decision-state-for-every-export-meaning-bearing-terms-are-derived) | One decision state for every export; meaning-bearing terms are derived | [2.8](02-principles.md#28-standards-first) (2), [8.3](08-exports.md#83-terms-from-confirmed-meanings) |
| [14](#adr-14--no-audit-and-no-person-in-exports) | No audit and no person in exports | [2.11](02-principles.md#211-every-change-is-traceable) (7), [5.7](05-lifecycles.md#57-export) (6) |
| [15](#adr-15--dataset-knowledge-is-input-not-product) | Dataset knowledge is input, not product | [2.12](02-principles.md#212-dataset-knowledge-is-input-not-product) |
| [16](#adr-16--no-entity-store-before-the-funded-development) | No entity store before the funded development | [6.1](06-domain-model.md#61-approach) |
| [17](#adr-17--backup-outside-fairmorph) | Backup outside FAIRmorph | [4.6](04-architecture.md#46-integrity-recovery-and-backup) (4) |
| [18](#adr-18--bundled-engine-one-pinned-commit-hashed-locks) | Bundled Engine, one pinned commit, hashed locks | [4.9](04-architecture.md#49-distribution), [9.4](09-quality-and-evidence.md#94-pins-and-reproducible-builds) |
| [19](#adr-19--vertical-slices-no-backward-compatibility-before-spec-10) | Vertical slices, no backward compatibility before Spec 1.0 | [3](03-development-policy.md) |
| [20](#adr-20--tables-from-workbooks-and-images-are-read-not-stored) | Tables from workbooks and images are read, not stored | [5.5](05-lifecycles.md#55-import) (8), (9) |
| [21](#adr-21--frictionless-checks-structure-typed-reading-checks-field-definitions) | Frictionless checks structure; typed reading checks field definitions | [5.5](05-lifecycles.md#55-import) (10) |
| [22](#adr-22--manual-corrections-are-located-project-records) | Manual corrections are located project records | [5.11](05-lifecycles.md#511-manual-corrections) |
| [23](#adr-23--the-engine-derives-steps-and-mappings-from-answers) | The Engine derives steps and mappings from answers | [5.9](05-lifecycles.md#59-guided-dialog) (5) |
| [24](#adr-24--the-python-interface-is-the-protocol) | The Python interface is the protocol | [4.10](04-architecture.md#410-python-interface) |
| [25](#adr-25--vocabulary-references-are-confirmed-properties-of-a-field-definition) | Vocabulary references are confirmed properties of a field definition | [5.13](05-lifecycles.md#513-vocabulary-references) |

Records 1–19 are accepted with Specification v0.1. Records 20–25 are accepted with Specification v0.2.

## ADR 1 – Headless Engine, thin Workbench

**Context.** Researchers need guided desktop software. Data stewards and developers need the same processing in scripts and pipelines. The results must be checkable without the user interface, and the rules that produce them must exist once.

**Decision.** All processing, decisions, verification and contracts belong to a headless Engine written in Python. The Workbench (Tauri, Rust, Svelte) guides the user and shows results; it delegates every operation to the Engine through its Rust layer ([4.1](04-architecture.md#41-components-and-responsibilities)).

**Rejected alternatives.**

- *Logic in the desktop application.* Processing in Rust or TypeScript would either bind it to the user interface or need a second implementation for command-line use.
- *A web service.* It needs a server, accounts and a network connection, which [ADR 2](#adr-2--local-offline-no-account) excludes.

**Consequences.** The Engine is usable on its own, from the command line and from Python. Every action of the Workbench is an Engine command that a script can repeat. The Engine owns the contracts ([4.7](04-architecture.md#47-contract-ownership)). Python gives access to Polars and the data and standards libraries of the field, at the price of a bundled runtime ([ADR 18](#adr-18--bundled-engine-one-pinned-commit-hashed-locks)).

## ADR 2 – Local, offline, no account

**Context.** Research data are often unpublished and may contain sensitive locations or names. Field stations and ships often have no network. Users should disclose as little as possible.

**Decision.** All processing runs on the user's computer, without an account, a server or a network connection. FAIRmorph sends no telemetry and checks for no updates. Network access happens only on explicit user action and only through the Engine; retrieved data are treated like an import ([2.1](02-principles.md#21-local-and-offline)).

**Rejected alternatives.**

- *A cloud service or cloud synchronisation.* It would require accounts, a hosted service and the transfer of research data, and it would make FAIRmorph's guarantees depend on an operator.

**Consequences.** The Workbench web view loads no remote content and is restricted by a Content Security Policy. People share work by passing on a project folder or an export. Multi-user operation and review by a second person are backlog ([1.4](01-overview.md#14-scope)). Updates are installed by hand.

## ADR 3 – One protocol, two transports

**Context.** Scripts need a command that runs once and exits. The Workbench needs progress messages now and, for the guided dialog of the funded development, many small requests, cancellation and one Engine process per open project.

**Decision.** The Engine exposes one message protocol with the same methods on every transport. Today it is `fairmorph.ndjson/1` on the one-shot command line. With the session transport (`serve`), the protocol moves to JSON-RPC 2.0 with error classes; both are made together in the funded development ([4.2](04-architecture.md#42-process-model-and-protocol)).

**Rejected alternatives.**

- *A long-lived Engine process now.* A process manager with restart and cancellation costs more than the demonstrator needs; one process per action is enough for it.
- *Keeping an own message envelope.* Request identifiers, errors and notifications are already defined by JSON-RPC 2.0, which other programs can use with existing libraries ([2.8](02-principles.md#28-standards-first) (1)).

**Consequences.** Every operation exists first as a command-line command, so it can be scripted and tested. Each Workbench action pays the start-up time of the Engine. Error classes are *Planned* until the move ([2.9](02-principles.md#29-problems-are-kept-not-hidden) (3)). The move is one change of the protocol contract, not two.

## ADR 4 – Object store, SQLite catalogue, Parquet and JSON

**Context.** Originals must stay byte for byte and be stored once. Decisions and confirmations need transactions. Research tables can have millions of rows. A project's records should be readable without FAIRmorph.

**Decision.** Originals are stored in a content-addressed object store (SHA-256). A SQLite catalogue holds identities, imports, confirmations and the indexes of rule files and RUNs. Polars reads and transforms tables; Parquet holds the result tables and the audit of a RUN. Manifests, rule files and snapshots are JSON documents defined by JSON Schema ([4.3](04-architecture.md#43-project-storage), [4.4](04-architecture.md#44-data-layers)).

**Rejected alternatives.**

- *DuckDB for processing and storage.* A second SQL engine next to SQLite enlarges the bundle and invites SQL as a rule language, which [ADR 8](#adr-8--allow-listed-operators-no-user-code-no-own-language) excludes.
- *Everything in SQLite.* One catalogue row per measurement makes the catalogue grow with the data; relations between large tables are better checked during processing than as foreign keys.

**Consequences.** The catalogue and the file system share no transaction ([ADR 12](#adr-12--immutable-runs-staging-and-atomic-rename)). Relations between tables are checked by the operators. The catalogue is not a contract and only the Engine reads it ([7.2](07-contracts.md#72-index)); everything else uses open formats that common tools read.

## ADR 5 – The project folder is not a Data Package

**Context.** It is tempting to describe the content of a project – imports and results – with Data Package descriptors, so that the folder looks portable. But a project holds originals, revisions, confirmations, RUNs and audits with lifecycles of their own. A descriptor next to them would be a second description that can drift and would suggest a validity that nothing checks.

**Decision.** The project folder is a FAIRmorph structure defined by Engine contracts. It contains no package descriptor. A Data Package exists only as an export materialised from one RUN ([4.3](04-architecture.md#43-project-storage) (3), [5.7](05-lifecycles.md#57-export)).

**Rejected alternatives.**

- *Virtual packages* that describe groups of imports and results inside the project.
- *The project folder as a Data Package.*

**Consequences.** Data leave a project through exports; a whole project is passed on or backed up as a folder copy ([ADR 17](#adr-17--backup-outside-fairmorph)). There are fewer contracts to keep consistent. The Data Package export is where the confirmed field definitions reach the standard ([8.4](08-exports.md#84-frictionless-data-package)).

## ADR 6 – Field definitions are Table Schema fields, only in rule files

**Context.** What a field means is the core of FAIRmorph. The description must reach the exports without loss, and it must exist once: a separate field registry next to the rule file had already diverged from it.

**Decision.** A field definition is a Table Schema field descriptor with an extension object `fairmorph` for what Table Schema lacks – unit or counting unit, meaning of zero, meaning of missing values, conversions, basis and the origin of a suggestion. Field definitions exist only in rule files. A field is identified by `<resource>/<name>`; its revision is the SHA-256 of its definition ([5.2](05-lifecycles.md#52-field-definitions)).

**Rejected alternatives.**

- *An own field-definition contract.* It would restate types, constraints and missing values that Table Schema defines and need a translation for every export.
- *Field definitions as catalogue entries.* They would not be readable without FAIRmorph and would be a second copy next to the rule file.

**Consequences.** A Data Package export can carry the confirmed definitions as they are, and the EML attribute list can be derived from them ([2.13](02-principles.md#213-decisions-describe-the-data) (5)). The extension stays small ([2.8](02-principles.md#28-standards-first) (4)). The domain model of the funded development builds on these fields ([ADR 16](#adr-16--no-entity-store-before-the-funded-development)).

## ADR 7 – One rule file; confirmation per revision; bindings outside

**Context.** A RUN must pin exactly one configuration. Changing one answer must not force people to confirm everything again, because confirming unchanged content again and again leads to confirming without reading. Running the same rules on next season's files must not invalidate what is confirmed.

**Decision.** All decisions of a configuration are in one content-addressed rule file. A confirmation applies to one field revision or to the rule set revision – the rule file without its fields, title and parent reference – and therefore carries over to later rule files that contain the same revision. Which import a resource reads is a binding in the project, not part of the rule file ([5.1](05-lifecycles.md#51-rule-file)–[5.3](05-lifecycles.md#53-confirmation), [5.5](05-lifecycles.md#55-import) (4)).

**Rejected alternatives.**

- *One confirmation per rule file.* Every change would require confirming everything again.
- *A separate file per field or step.* There would be no single configuration for a RUN to pin.

**Consequences.** Changing an answer requires confirming that field; adding or changing a step requires confirming the rule set. Bindings outside the rule file are *Planned* with the import of the MVP: today a resource names its import in the rule file, so binding other files needs a new confirmation of the rule set ([5.5](05-lifecycles.md#55-import) (4)).

## ADR 8 – Allow-listed operators, no user code, no own language

**Context.** Rules must be readable by people, reproducible, safe to run on any computer and audited value by value with source locations.

**Decision.** Steps use a small allow-list of versioned table operators – select, filter, derive, distinct, wide-to-long and join – with declarative parameters. FAIRmorph executes no user-supplied code, loads no plugins and accepts no query language. An operator is added only together with its audit and lineage ([2.5](02-principles.md#25-declarative-versioned-rules), [4.8](04-architecture.md#48-security-boundaries)).

**Rejected alternatives.**

- *Scripts in Python or R.* They are not safe to run, cannot be audited per value and are not readable by the people who confirm them.
- *SQL.* Values cannot be traced to their source cells through arbitrary queries, and it is a language users would have to learn.
- *OpenRefine operation histories as the rule format.* They follow OpenRefine's model and carry no field meaning; importing them stays backlog ([1.4](01-overview.md#14-scope)).
- *An own expression language.* It would grow into a programming language with the same problems.

**Consequences.** Some transformations cannot be expressed; they need a new operator through a specification change. Every operator carries the source row of each record, so the audit can locate values.

## ADR 9 – People decide meaning; suggestions never confirm

**Context.** What a field counts, its unit and what `0` or an empty cell means decide whether a result is right. Schema detection and AI assistance produce answers that are often plausible and sometimes wrong, and the responsibility for the data stays with the researchers.

**Decision.** The meaning of a field is confirmed by a named person before any step that depends on it. Suggestions – from documentation, codebooks, schema detection or AI assistance – are recorded with their origin and never count as confirmation. To prepare a question, the Engine reports facts about the source column and offers no suggested answer. An unresolved meaning blocks only the steps that depend on it ([2.3](02-principles.md#23-people-decide-meaning), [5.2](05-lifecycles.md#52-field-definitions) (6)).

**Rejected alternatives.**

- *Interpretation of data by AI* or automatic mapping of fields to target concepts.
- *Defaults that apply unless someone rejects them.*

**Consequences.** People answer more questions, so the guided dialog must ask each question once and in plain words. Prepared descriptions, including AI-assisted ones, enter only as suggestions with their origin and are confirmed by a person. FAIRmorph contains no AI interpretation of data.

## ADR 10 – Missing is not zero; a conversion belongs to the field

**Context.** In count data an empty cell (not counted) and `0` (counted, none found) mean different things. Common tools turn one into the other silently, by filling empty cells with zero or by dropping them.

**Decision.** Missing, empty, not applicable, unknown and `0` are distinct and never converted implicitly. Any conversion is a confirmed rule, and it is part of the field definition: a token, the value it stands for and the meaning that justifies it. It is confirmed with the field revision, and every converted cell is a recorded change. The meaning of zero is recorded per field ([2.4](02-principles.md#24-missing-is-not-zero), [5.2](05-lifecycles.md#52-field-definitions) (3)).

**Rejected alternatives.**

- *A global or per-project empty-cell rule.* One dataset's handling would become the handling of every field.
- *A conversion as a processing step.* The answer about one field would be separated from the field, would need a confirmation of the whole rule set and would appear in the audit as a step, not as the answer.

**Consequences.** Changing the meaning of empty cells creates a new field revision; a new RUN converts exactly those cells and records each one ([1.4](01-overview.md#14-scope), step 8). The value `0` is never changed by its meaning. Conversions are supported for number fields today.

## ADR 11 – Sparse audit with source locations

**Context.** A complete lineage of every cell through every step multiplies the stored data by the number of steps and is unreadable. A text log cannot be checked.

**Decision.** The audit counts, per field and per step, what was read, changed, rejected and left out, and records individually only changed values, rejected values and findings, each with its source object, row and column, carried through every operator. Values passed through unchanged get no entry; they are reproducible from the pinned originals and the declarative rules ([2.11](02-principles.md#211-every-change-is-traceable), [5.4](05-lifecycles.md#54-run-and-audit)).

**Rejected alternatives.**

- *Full cell lineage.* Its size grows with data and steps, and it adds nothing for values that did not change.
- *A text log.* It is neither machine-readable nor covered by verification.

**Consequences.** Operators carry the source row of every record. The audit is two Engine contracts, covered by the RUN's verification. A value built from several columns or from literals has no single source value; it is counted for its step, and an individual entry for built values is *Planned* ([5.4](05-lifecycles.md#54-run-and-audit) (4)).

## ADR 12 – Immutable RUNs; staging and atomic rename

**Context.** Evidence must not change after the fact. The catalogue and the file system share no transaction, so a crash during publication cannot be excluded.

**Decision.** A completed RUN never changes; new data or new decisions produce a new RUN. A RUN is written to a staging folder, checked and published with an atomic rename, then indexed. An interrupted publication stays a pending folder and never appears as completed; the Engine reconciles such remnants on explicit request. Verification re-executes the RUN from its pinned inputs and compares the result ([2.6](02-principles.md#26-reproducible-immutable-runs), [4.6](04-architecture.md#46-integrity-recovery-and-backup)).

**Rejected alternatives.**

- *Claimed atomicity across database and file system.*
- *RUNs updated in place.*

**Consequences.** A project grows with every RUN. Recovery is an explicit command. Projects should reside on a local file system. Verification costs a re-execution, which grows with the data.

## ADR 13 – One decision state for every export; meaning-bearing terms are derived

**Context.** FAIRmorph writes several standards – Darwin Core Archive, Darwin Core Data Package, Data Package, EML, GeoJSON. Questions and mappings per format would produce exports that contradict each other.

**Decision.** A RUN holds the result of one confirmed decision state, and every export reads one RUN. An export mapping only names which column holds which term. A term that states a meaning – such as `occurrenceStatus`, a unit or a counting unit – is set by the export from the confirmed definition of the field each value comes from, found through the column origins of the RUN ([2.7](02-principles.md#27-separate-lifecycles), [2.8](02-principles.md#28-standards-first) (2), [5.1](05-lifecycles.md#51-rule-file) (5), [8.3](08-exports.md#83-terms-from-confirmed-meanings)).

**Rejected alternatives.**

- *Questions and mappings per export format.*
- *Steps that write meaning-bearing terms as fixed values*, such as `absent` for every zero.

**Consequences.** A new standard adds a mapping and an export profile, not new questions. The RUN records the origin of every published column. Some terms are still built by steps today and are marked *Planned* in [8.3](08-exports.md#83-terms-from-confirmed-meanings).

## ADR 14 – No audit and no person in exports

**Context.** Exports go to portals and to the public. The audit is evidence for the project, with source locations in files that are not published. The names of people who confirmed decisions are personal data. Standard formats have no place for an audit, and provenance formats such as W3C PROV or RO-Crate are little supported by biodiversity portals.

**Decision.** A package carries no audit and names no person who confirmed a decision. It references the RUN and, where the format provides a place, summarises the processing in readable form, such as the EML `methods` section. The audit stays with its RUN ([2.11](02-principles.md#211-every-change-is-traceable) (7), [2.13](02-principles.md#213-decisions-describe-the-data) (5), [5.7](05-lifecycles.md#57-export) (6)).

**Rejected alternatives.**

- *The audit inside the package.* Portals ignore it, it enlarges the package and it publishes source locations.
- *A provenance export now.* RO-Crate and W3C PROV stay backlog ([1.4](01-overview.md#14-scope)); [8.10](08-exports.md#810-ro-crate) describes how RO-Crate fits without the audit.

**Consequences.** The way from an export to its evidence is the export manifest, which names the RUN and the SHA-256 of its manifest. Confirming persons are named only in the project and in test reports ([5.6](05-lifecycles.md#56-test-reports) (4)). The people a package names are the creators and contacts of the approved dataset description.

## ADR 15 – Dataset knowledge is input, not product

**Context.** FAIRmorph is developed with a real dataset, the CS-PHOC seal census. Its documented handling – which cells to drop, what a zero means – invites defaults that would turn FAIRmorph into a tool for one dataset and decide silently for every other one.

**Decision.** Engine and Workbench contain no rules, defaults, contracts, checks or texts specific to a dataset. A dataset's documentation is input that a person turns into confirmed decisions. Example projects ship their data and prepared rule file as example content. Validations use the authors' statements as assumptions against which FAIRmorph's results are checked ([2.12](02-principles.md#212-dataset-knowledge-is-input-not-product)).

**Rejected alternatives.**

- *Defaults derived from the first dataset* in the Engine.
- *Dataset profiles* shipped with the product.

**Consequences.** Every example has its own prepared rule file that a person confirms. Generic survey types are product content because they are not specific to a dataset ([6.4](06-domain-model.md#64-answers-record-types-and-standards) (4)). Real-data validations live in their own repository ([9.5](09-quality-and-evidence.md#95-real-data-validation)).

## ADR 16 – No entity store before the funded development

**Context.** An entity store – survey events, occurrences and measurements as Engine records, with relation statements and domain profiles – was used by neither the Workbench, the validations nor the demonstrator. It was a second field-definition mechanism next to the rule file.

**Decision.** There is no entity store. The domain model describes the published tables of a RUN: record types, identifiers and relations are columns built by declared steps. It is built in the funded development on the fields of the rule file, with mappings derived from the confirmed answers ([6.1](06-domain-model.md#61-approach), [2.8](02-principles.md#28-standards-first) (2)).

**Rejected alternatives.**

- *Keeping and extending the entity store.*
- *Relation statements as separate records.*

**Consequences.** Relations that no column holds, such as an image assigned to a survey event by hand, are an open question for the funded development ([6.6](06-domain-model.md#66-open-questions)). Today the record types of an export are given by the export mapping of the rule file ([6.5](06-domain-model.md#65-demonstrated-today)).

## ADR 17 – Backup outside FAIRmorph

**Context.** Research data must survive the loss of a disk. A built-in backup with scheduling, consistent database copies and restore is a product of its own and duplicates the backups of operating systems and institutions.

**Decision.** A project folder is self-contained. A copy taken while no Engine process writes to it is a complete backup. After a restore, project verification detects missing or changed objects, artefacts and catalogue references ([4.6](04-architecture.md#46-integrity-recovery-and-backup) (4)).

**Rejected alternatives.**

- *Built-in backup and restore.* It stays backlog ([1.4](01-overview.md#14-scope)).

**Consequences.** A project must not be copied while the Engine writes to it. A test copies a project folder and verifies the copy ([9.2](09-quality-and-evidence.md#92-tests)). Synchronised network folders are not recommended as project locations ([4.6](04-architecture.md#46-integrity-recovery-and-backup) (3)).

## ADR 18 – Bundled Engine, one pinned commit, hashed locks

**Context.** Researchers cannot be asked to install Python. A release must say exactly which Engine and which dependencies it contains, and a build must not change because a dependency was published in the meantime. A macOS desktop application needs a paid developer account, notarisation of the bundled Engine and a test device.

**Decision.** The Workbench bundles the Engine as a standalone executable built with PyInstaller. Each Workbench release pins exactly one Engine commit and records it. The Engine's dependencies are installed only from hashed locks valid for every supported Python version and platform, and only as published binary packages. Desktop platforms are Windows and Linux. For command-line and Python use the Engine is a Python package, published on PyPI from the funded development, built and uploaded only by the release workflow ([4.9](04-architecture.md#49-distribution), [9.4](09-quality-and-evidence.md#94-pins-and-reproducible-builds)).

**Rejected alternatives.**

- *A separate Python installation* for Workbench users.
- *A second bundle of the Engine with an embedded Python* besides the Workbench and the Python package.
- *Resolving version ranges at build time.*
- *A macOS desktop application now.* It is a candidate for the second funding stage.

**Consequences.** The Workbench packages are large. Builds are unsigned until code signing is in place, and the warnings on first start are documented. The Engine runs on macOS as a Python package, and its CI tests macOS. Changing the Engine of a release or a dependency is a reviewed change of a pin or a lock.

## ADR 19 – Vertical slices, no backward compatibility before Spec 1.0

**Context.** FAIRmorph is a prototype with one maintainer. Migration code for experimental formats costs more than it saves. At the same time, evidence that exists must never be reinterpreted silently.

**Decision.** Until Spec 1.0, FAIRmorph is developed as vertical slices that run end to end. Changes are forward-consistent: code, contracts, tests, examples and documentation change together. Earlier project files, contracts and commands are not read or migrated; originals and completed RUNs are never rewritten ([3](03-development-policy.md)).

**Rejected alternatives.**

- *Migrations now.*
- *Building features in breadth* before the path through them works.

**Consequences.** Projects made with an earlier release may no longer verify and are created again; release notes say so. What is open is stated as *Partial* or *Planned*. A compatibility and migration policy is defined with Spec 1.0 ([3.2](03-development-policy.md#32-no-backward-compatibility-only-forward-consistency) (4)).

## ADR 20 – Tables from workbooks and images are read, not stored

**Context.** The MVP imports Excel workbooks and image metadata. FAIRmorph reads a table from them, while the original must stay as imported ([2.2](02-principles.md#22-original-data-are-immutable)).

**Decision.** The table is derived from the stored original each time it is read, by the reader of the Engine version that the RUN records. It is not stored as a project record. Its values are located in the original – sheet, row and column, or image and tag ([5.5](05-lifecycles.md#55-import) (8), (9)).

**Rejected alternatives.**

- *Converting at import and storing a CSV copy.* An import would then interpret the file ([2.7](02-principles.md#27-separate-lifecycles)), the copy would be a second state to verify, and source locations would point into the copy instead of the original.
- *Asking people to export their workbooks to CSV first.* It loses the stored values behind the displayed ones and moves a step outside the audit.

**Consequences.** CSV, Excel and images follow one path: object, reader, typed reading. The reader is part of the Engine and changes with it ([3.2](03-development-policy.md#32-no-backward-compatibility-only-forward-consistency)). Reading many images is repeated in every RUN; its cost is measured ([9.6](09-quality-and-evidence.md#96-limits-and-performance)).

## ADR 21 – Frictionless checks structure; typed reading checks field definitions

**Context.** The funded plan imports files with Frictionless checks. Frictionless can also check types and constraints against a Table Schema, which the typed reading of a RUN already does with the confirmed field definitions ([5.4](05-lifecycles.md#54-run-and-audit) (1)).

**Decision.** Frictionless checks the structure of a bound file against its declared format, without field definitions, and validates exported Data Packages. Types, limits, missing values and conversions are checked only by typed reading, which records every result with its source location in the audit ([5.5](05-lifecycles.md#55-import) (10)).

**Rejected alternatives.**

- *Frictionless for types and limits as well.* Two implementations of the same field definitions could disagree, and Frictionless reports carry no audit kinds and no locations in Excel sheets or images.
- *No Frictionless at import.* Its structural checks are an established standard implementation that FAIRmorph would otherwise write again.

**Consequences.** A structural error and a value error are reported differently: the first makes a file unreadable for a resource, the second is a rejected value or a finding. Inferences of Frictionless are suggestions only ([ADR 9](#adr-9--people-decide-meaning-suggestions-never-confirm)).

## ADR 22 – Manual corrections are located project records

**Context.** The funded plan records manual corrections. A correction concerns one value of one file, while the rule file holds decisions that apply to every file of its kind ([ADR 7](#adr-7--one-rule-file-confirmation-per-revision-bindings-outside)).

**Decision.** A correction is a confirmed, append-only project record that names its source object, location, value before and after, reason and person. A RUN applies it before typed reading, records each corrected value in the audit and pins it in its input snapshot ([5.11](05-lifecycles.md#511-manual-corrections)).

**Rejected alternatives.**

- *Corrections in the rule file.* Every correction would change the rule set revision and require confirming it again, and re-application would carry corrections of other files.
- *Editing a copy of the original.* The change would leave the audit, and the source location would no longer point to the original.
- *Corrections as steps.* A step applies to all rows; a correction applies to one cell, and its reason belongs to that cell.

**Consequences.** Corrections are not carried over to new files. They are counted in exports and listed with their person only in the project ([ADR 14](#adr-14--no-audit-and-no-person-in-exports)). The before value protects against applying a correction to the wrong cell.

## ADR 23 – The Engine derives steps and mappings from answers

**Context.** In the guided dialog, answers about what a row is and how tables relate determine the reshaping, joins, identifiers and export mappings ([6.4](06-domain-model.md#64-answers-record-types-and-standards) (1)). These rules could live in the Workbench or in the Engine.

**Decision.** The Engine derives steps and mappings from confirmed answers with documented rules per survey type and writes them as a new rule file revision; every derived step names the answer it comes from. The person confirms them with the rule set revision ([5.9](05-lifecycles.md#59-guided-dialog) (5)).

**Rejected alternatives.**

- *Templates in the Workbench.* Scripts and other clients could not repeat the derivation, and the rules would exist outside the Engine ([ADR 1](#adr-1--headless-engine-thin-workbench)).
- *Writing steps by hand only.* People who do not program could not prepare their data, which is the purpose of FAIRmorph ([1.1](01-overview.md#11-purpose)).

**Consequences.** Survey types and their derivation rules are product content of the Engine ([2.12](02-principles.md#212-dataset-knowledge-is-input-not-product) (1)) and are tested on at least two datasets ([6.6](06-domain-model.md#66-open-questions)). A derived step that a person changes is a step like any other.

## ADR 24 – The Python interface is the protocol

**Context.** The Engine is to be usable through a Python interface. Its Python modules have changed with almost every consolidation step, and a second interface with its own semantics would need its own tests and documentation.

**Decision.** The supported Python interface is one module with one function per protocol method, with the same parameters, results and error classes as the protocol ([4.10](04-architecture.md#410-python-interface)). All other modules are internal.

**Rejected alternatives.**

- *A Python library of its own,* with objects for projects, rule files and RUNs. It would be a second interface to keep consistent with the protocol.
- *Only the command line,* called from Python as a subprocess. It works today, but every call starts a process and results cannot be returned as data frames.
- *Declaring the internal modules public.* They would freeze the Engine's structure before Spec 1.0.

**Consequences.** One set of tests covers every client. The interface changes exactly when the protocol changes ([3.2](03-development-policy.md#32-no-backward-compatibility-only-forward-consistency)).

## ADR 25 – Vocabulary references are confirmed properties of a field definition

**Context.** Data stewards, repositories and portals expect fields described by terms of shared vocabularies: units, properties, environments, taxa. FAIRmorph works offline, decides no meaning itself and keeps every decision as a revision. Vocabularies change over time.

**Decision.** A field definition can hold references to vocabulary terms – IRI, label, vocabulary and version – for its variable, its unit and its counting unit. They are confirmed with the field like every other property. The Engine resolves no IRI while it works; the guided dialog offers terms from bundled, versioned extracts. FAIRmorph publishes no vocabulary of its own: its own properties, such as the meaning of a missing value, are expressed with terms of existing standards where these have one. Exports write references where the format has a place for them ([5.13](05-lifecycles.md#513-vocabulary-references)).

**Rejected alternatives.**

- *Online lookup of terms while working.* It breaks the offline principle and makes results depend on a service ([2.1](02-principles.md#21-local-and-offline)).
- *References chosen automatically from column names.* A reference states a meaning, and meaning is decided by people ([2.3](02-principles.md#23-people-decide-meaning)).
- *A FAIRmorph term set with IRIs of its own.* It would compete with existing vocabularies ([2.8](02-principles.md#28-standards-first) (1)) and oblige the project to keep every IRI resolvable.
- *References required for every field.* Most source data have no such description yet; a missing reference must not block a RUN.

**Consequences.** Field definitions become readable by machines without changing how a RUN reads values. The Engine bundles vocabulary extracts with their source and checksum ([7.3](07-contracts.md#73-standard-schemas)). Properties for which no standard has a term stay values of the rule file contract with a readable explanation.
