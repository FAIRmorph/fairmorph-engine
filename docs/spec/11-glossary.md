# 11. Glossary

Terms as this specification uses them, in alphabetical order. The section in brackets defines the term normatively.

**Approval required** – The answer of the Engine when a step depends on a decision that is not confirmed in its current revision. It names what is unconfirmed and changes nothing ([5.3](05-lifecycles.md#53-confirmation) (4)).

**Architecture decision record (ADR)** – A record in [chapter 10](10-architecture-decisions.md) of a decision whose rationale stays relevant: its context, the decision, the rejected alternatives and the consequences. It is superseded by a later record, never edited.

**Assumption** – A statement from a dataset's documentation that a validation uses to check FAIRmorph's result. It lives in the validation repository and never acts as a rule ([2.12](02-principles.md#212-dataset-knowledge-is-input-not-product) (4), [9.5](09-quality-and-evidence.md#95-real-data-validation)).

**Audit** – The machine-readable record of what a RUN did: the summary (`summary.json`) and the individual entries for every changed value, rejected value and finding (`values.parquet`). It is part of the RUN ([2.11](02-principles.md#211-every-change-is-traceable), [5.4](05-lifecycles.md#54-run-and-audit) (3)).

**Basis** – The reason a field definition gives for its meaning, for example a quotation from the dataset's documentation ([5.2](05-lifecycles.md#52-field-definitions) (3)).

**Binding** – A project record that assigns an import to a resource of a rule file. It is not a decision about meaning and needs no confirmation ([5.5](05-lifecycles.md#55-import) (4)).

**Catalogue** – The SQLite database of a project: source objects, imports, bindings, the index of rule files, confirmations, dataset description approvals and the index of RUNs. It holds no research data row by row and no field definitions ([4.4](04-architecture.md#44-data-layers)).

**Column origin** – For each column of a published table, the source field its values come from, or the column that names the source field of each value after wide-to-long reshaping. Recorded in the audit summary ([5.4](05-lifecycles.md#54-run-and-audit) (3)).

**Confirmation** – An append-only record that a named person accepts one field revision or one rule set revision, with the time of the decision ([5.3](05-lifecycles.md#53-confirmation)).

**Contract** – The machine-readable definition of a record FAIRmorph writes or reads, named `fairmorph.<contract>/<version>` ([7](07-contracts.md)).

**Conversion** – Part of a field definition: a source token, such as the empty cell, with the value it stands for and the meaning that justifies it. Every converted cell is a recorded change ([5.2](05-lifecycles.md#52-field-definitions) (3)).

**Correction** – A confirmed, append-only record by which a person replaces one located value of a source object, or leaves out one row, with a reason. Every corrected value is a recorded change. *Planned* ([5.11](05-lifecycles.md#511-manual-corrections)).

**Dataset description** – Title, creators, abstract, licence and language of a dataset, stored as approved revisions. An input of exports, not of RUNs ([5.7](05-lifecycles.md#57-export) (3)).

**Demonstrated / Partial / Planned** – The status vocabulary for capabilities. *Demonstrated* means shown in the proof of concept and covered by tests, not ready for productive use ([1.6](01-overview.md#16-conventions)).

**Demonstrator** – The vertical proof of concept that accompanies Specification v0.1: one continuous path through the Workbench with the bundled CS-PHOC example ([1.4](01-overview.md#14-scope)).

**Engine** – The headless Python component that owns import, decisions, processing, RUNs, verification, exports and the contracts; usable from the command line and from Python ([4.1](04-architecture.md#41-components-and-responsibilities)).

**Export** – A package in a target format, derived from one completed RUN, with an export manifest. It never changes its RUN ([5.7](05-lifecycles.md#57-export)).

**Export mapping** – The part of a rule file that names which column of a published table holds which term of a standard ([5.1](05-lifecycles.md#51-rule-file) (5)).

**Field** – One column of a resource, identified as `<resource>/<name>` ([4.5](04-architecture.md#45-identity) (3)).

**Field definition** – What a field holds: a Table Schema field descriptor with the FAIRmorph extension for units, the meaning of zero, the meaning of missing values, conversions and basis ([5.2](05-lifecycles.md#52-field-definitions)).

**Field revision** – The SHA-256 of a canonical field definition. Confirmations apply to it ([5.2](05-lifecycles.md#52-field-definitions) (4)).

**Finding** – A value outside a confirmed limit. It is kept unchanged and recorded with its source location ([5.4](05-lifecycles.md#54-run-and-audit) (1)).

**Geographic role** – The part of a field definition that declares a field as latitude or longitude, with its coordinate reference system; the geographic checks apply to it. *Planned* ([5.12](05-lifecycles.md#512-geographic-and-metadata-checks)).

**Guided dialog** – The questions of the Workbench by which a person writes a rule file: facts first, then one question per part of a field definition; every answer is a field revision. *Planned* ([5.9](05-lifecycles.md#59-guided-dialog)).

**Handshake** – The command whose result reports the protocol version, the Engine version, contract versions and the available commands; clients check it before working with the Engine ([4.2](04-architecture.md#42-process-model-and-protocol)).

**Import** – Storing one file byte for byte in the object store with an import record. An import interprets nothing ([5.5](05-lifecycles.md#55-import)).

**Input snapshot** – The record of a RUN that pins the bound source objects and the confirmations it relied on ([4.3](04-architecture.md#43-project-storage)).

**Limit** – A constraint of a field definition (`required`, `unique`, `minimum`, `maximum`, `enum`, `pattern`). It describes what is valid and never changes data ([2.13](02-principles.md#213-decisions-describe-the-data) (2)).

**Meaning of zero** (`zero_meaning`) – What the value `0` of a field says: `measured_value`, `absence`, `not_applicable`, `unknown` or `other`. The value `0` is never changed by its meaning ([5.2](05-lifecycles.md#52-field-definitions) (3)).

**Missing value** – A cell that holds no value, as declared by the field's missing-value tokens (by default the empty cell). Missing is distinct from zero and from every other value ([2.4](02-principles.md#24-missing-is-not-zero)).

**Object store** – The folder of a project that holds every imported file byte for byte, addressed by its SHA-256 ([4.3](04-architecture.md#43-project-storage)).

**Part** – One of several imported files that a resource reads as one table, in the order of its binding. *Planned* ([5.5](05-lifecycles.md#55-import) (11)).

**Preview** – An application of the selected rule file, including unconfirmed revisions, that shows what a RUN would do and writes nothing into the project. It is not evidence. *Planned* ([5.10](05-lifecycles.md#510-preview)).

**Project** – One self-contained folder holding originals, decisions, RUNs and exports; written only by the Engine ([4.3](04-architecture.md#43-project-storage)).

**Published table** – A table a RUN writes as its result, named in the rule file's `outputs` ([5.1](05-lifecycles.md#51-rule-file) (5)).

**Python interface** – The module `fairmorph_engine.api`, with one function per protocol method and the same parameters, results and errors. *Planned* ([4.10](04-architecture.md#410-python-interface)).

**Re-application** – Running a confirmed rule file on other source files of the same kind. *Planned* ([5.8](05-lifecycles.md#58-re-application)).

**Rejected value** – A value that cannot be read as its field's type. The result holds it as missing; the audit keeps the original ([5.4](05-lifecycles.md#54-run-and-audit) (1)).

**Resource** – A named input of a rule file with its format, for example `events` ([5.1](05-lifecycles.md#51-rule-file) (5)).

**RO-Crate** – A way to describe a package of research data and its origin in one JSON-LD file. FAIRmorph would describe the RUN of a package in it, without audit and without persons. Backlog ([8.10](08-exports.md#810-ro-crate)).

**Rule file** – The JSON document holding all decisions a RUN depends on: resources, field definitions, steps, outputs and export mappings. Stored content-addressed and never changed ([5.1](05-lifecycles.md#51-rule-file)).

**Rule set revision** – The SHA-256 of a rule file without its fields, title and parent reference. Confirmations of the steps, outputs and mappings apply to it ([5.3](05-lifecycles.md#53-confirmation) (1)).

**RUN** – One immutable execution of a rule file on bound source objects, with its result tables, its audit and a manifest that makes it verifiable ([5.4](05-lifecycles.md#54-run-and-audit)).

**Source location** – Source object (SHA-256), row in the source file (header = row 1) and column name in the source file; carried through every step ([5.4](05-lifecycles.md#54-run-and-audit) (4)).

**Source object** – An imported file in the object store, identified by the SHA-256 of its unchanged bytes ([2.2](02-principles.md#22-original-data-are-immutable)).

**Step** – One declarative transformation in a rule file, using an allowlisted operator, with a readable purpose and the fields it uses ([5.1](05-lifecycles.md#51-rule-file) (5)).

**Structural check** – The check of a bound file against its declared format – encoding, header, row width, blank rows – made with Frictionless, without field definitions. *Planned* ([5.5](05-lifecycles.md#55-import) (10)).

**Suggestion** – A proposed answer from documentation, a codebook, schema detection or AI assistance. It is recorded with its origin and never counts as confirmation ([2.3](02-principles.md#23-people-decide-meaning) (2)).

**Survey description** – The part of a rule file that states the survey type, its scope (target taxa, area, time), its effort and whether absences are reported. *Planned* ([5.9](05-lifecycles.md#59-guided-dialog) (1), [8.7](08-exports.md#87-humboldt-extension)).

**Test report** – The presentation of one RUN for people, derived only from its audit ([5.6](05-lifecycles.md#56-test-reports)).

**Unresolved** – The state of a field definition whose meaning is not yet answered. It cannot be confirmed and blocks only the steps that use the field ([5.2](05-lifecycles.md#52-field-definitions) (5)).

**Verification** – The check that a project, a RUN or an export still matches its recorded inputs and outputs. It proves integrity, not scientific correctness ([2.6](02-principles.md#26-reproducible-immutable-runs) (3), [2.10](02-principles.md#210-evidence-means-what-it-says)).

**Vocabulary reference** – The IRI, label, vocabulary and version of a term that states what a field measures, its unit or its counting unit. Confirmed with the field ([5.13](05-lifecycles.md#513-vocabulary-references)).

**Workbench** – The desktop application (Tauri, Rust, Svelte) that guides people through questions, shows sources, decisions and results and collects explicit confirmations. It processes no data ([4.1](04-architecture.md#41-components-and-responsibilities)).
