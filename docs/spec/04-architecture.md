# 4. Architecture

## 4.1 Components and responsibilities

| Component | Owns | Does not |
|---|---|---|
| **Engine** (Python) | Import, profiling, structural and geographic checks, field definitions, mappings, approvals, manual corrections, previews, processing, RUNs, verification, exports, project catalogue, machine-readable contracts | Show a user interface; interpret data on its own |
| **Workbench** (Tauri, Rust, Svelte) | Guidance through questions, display of sources, decisions, previews, findings and results; collecting explicit approvals | Process data; write the project catalogue or project files directly |
| **Website** (Astro) | Publishing this specification, the Engine reference and user documentation | Define contracts or behaviour |
| **Validations** | Real datasets, their documentation, expectations derived from it, and reproducible checks of FAIRmorph's results | Supply rules, defaults or contracts to the product ([2.12](02-principles.md#212-dataset-knowledge-is-input-not-product)) |

Rules:

1. Every operation on a project MUST go through the Engine. The Engine is the only writer of a project's records. On the one-shot command line a client passes a larger request – a rule file to register, a field answer, a dataset description or its approval – as a file in `configurations/drafts/`; the Engine validates it and writes the record. A draft is a request, never a record: nothing reads it except the command it is passed to. *Planned* with JSON-RPC 2.0 ([4.2](#42-process-model-and-protocol)): a request carries its content in its parameters, and clients no longer write into the project folder.
2. In the Workbench, the Svelte front end MUST talk to the Engine only through the Rust layer, never directly.
3. The Engine MUST be fully usable without the Workbench.

## 4.2 Process model and protocol

The Engine exposes one message protocol. The demonstrator uses it over one transport, the one-shot command line; the session transport and the move to JSON-RPC 2.0 are *Planned* for the funded development and are made together.

**Current protocol (`fairmorph.ndjson/1`).** *Demonstrated.* `fairmorph-engine <command> [options]` runs one command, writes newline-delimited JSON objects (UTF-8) to stdout and exits:

| Message | Meaning |
|---|---|
| `{"event": "progress", …}` | Intermediate state of a long operation: stage, percentage and a message |
| `{"event": "result", "status": "success", "data": …}` | Final outcome; exactly one per command |
| `{"event": "result", "status": "error", "message": …, "code": …}` | Final failure, with exit code `1`. `code` is present where a client must react; today `approval_required` ([5.3](05-lifecycles.md#53-confirmation) (4)) |

The `handshake` command reports the protocol version, the Engine version, the versions of the project and RUN contracts and the available commands. This is the interface for scripts, pipelines and data stewards, and the Workbench starts one Engine process per action with it.

**Target protocol (JSON-RPC 2.0).** *Planned.* The protocol becomes [JSON-RPC 2.0](https://www.jsonrpc.org/specification), one message per line. A request carries `jsonrpc`, an `id`, a `method` (the command) and `params`.

| Message | Meaning |
|---|---|
| `progress` notification | Intermediate state of a long operation; its `params` carry the request `id` |
| Response with `result` | Final outcome; exactly one per request |
| Response with `error` | Final failure; replaces `result` |

Errors use JSON-RPC error objects. Malformed messages, unknown methods and invalid parameters use the standard JSON-RPC codes. All other failures carry an application code, and `error.data` names the FAIRmorph error class: **data** (a value or file cannot be processed), **validation** (a rule or contract is violated), **approval required** (a step depends on an unconfirmed decision, see [2.3](02-principles.md#23-people-decide-meaning)), **protocol** and **system** (storage, crash, resources).

- *Transport 1 – one-shot command line.* `fairmorph-engine <command> [options]` builds one request from its arguments, writes its notifications and its response to stdout and exits. Exit code `0` means success.
- *Transport 2 – session.* `fairmorph-engine serve` reads one request per line from stdin and writes notifications and responses to stdout until stdin closes. A session starts with a `handshake` request whose result reports the protocol version, the Engine version, the supported contract versions and the available commands. Requests are processed one at a time in the order received. A `cancel` notification naming a request `id` stops that operation at the next safe point; a cancelled operation leaves no partial result behind. The Workbench then keeps one Engine process per open project.

Rules for every protocol version and transport:

1. stdout carries only protocol messages; diagnostics go to stderr.
2. Transports MUST accept the same methods with the same parameters and produce the same messages.
3. Clients MUST check the protocol version in the handshake and refuse to work with an incompatible one.

The protocol is an Engine contract ([7. Contracts](07-contracts.md)).

## 4.3 Project storage

A project is one folder. The Engine creates and manages this layout:

```text
<project>/
├── project.json                      project identity, schema versions, selected rule file
├── catalog/catalog.sqlite            catalogue: sources, imports, bindings, confirmations, RUN index
├── objects/sha256/<aa>/<sha256>      original files, byte for byte, addressed by hash
├── imports/<import-id>/manifest.json one import record (5.5 (1))
├── configurations/
│   ├── rules/<sha256>.json           rule files, content-addressed and immutable
│   ├── dataset-metadata/<sha256>.json  revisions of the dataset description
│   ├── corrections/<sha256>.json     manual corrections (Planned, 5.11)
│   └── drafts/                       requests from a client (4.1 (1)); not records
├── runs/<run-id>/                    completed, immutable RUNs
│   ├── manifest.json                 status, Engine version, hashes and sizes of all artefacts
│   ├── inputs.snapshot.json          bound source objects and the confirmations relied on
│   ├── configuration.snapshot.json   the rule file
│   ├── outputs/                      result tables (Parquet)
│   └── audit/                        summary.json (counts, column origins) and values.parquet
└── exports/<export-id>/
    ├── export-manifest.json          source RUN, dataset description revision, artefacts and hashes
    └── package/                      the materialised export in its target format, e.g. a Data Package
                                      (Frictionless or Darwin Core) or a Darwin Core Archive
```

Rules:

1. A project folder MUST be self-contained: verifying it and re-running its RUNs needs nothing outside the folder. Original locations of imported files are recorded only as provenance.
2. Paths inside a project MUST be relative and normalised. The Engine MUST reject symbolic links as project folders and paths that leave the project.
3. The project's own records – project, import, RUN and export manifests, snapshots, rule files – are documented Engine contracts ([4.7](#47-contract-ownership)). The project folder is not a Data Package and contains no package descriptor; a Data Package exists only as a materialised export ([5.7](05-lifecycles.md#57-export)).

## 4.4 Data layers

| Layer | Holds | Does not hold |
|---|---|---|
| **Object store** (SHA-256) | Original bytes of every imported file | Anything derived |
| **SQLite catalogue** | Source objects, imports, bindings (*Planned*, [5.5](05-lifecycles.md#55-import) (4)), the index of rule files, confirmations, dataset description revisions and their approvals, the index of RUNs | Research data row by row; field definitions, rules and mappings (they are in the rule files); exports (each is described by its export manifest) |
| **Polars** | Reading, profiling, joining and transforming tables during processing | Persistent state |
| **Parquet** | Result tables and audit data of a RUN, each with a recorded hash | Originals |
| **Frictionless** | Checking the structure of bound files ([5.5](05-lifecycles.md#55-import) (10)) and validating exported Data Packages, including Darwin Core Data Packages. *Planned*: today the Engine writes Data Package descriptors without the Frictionless library and validates nothing with it ([8.4](08-exports.md#84-frictionless-data-package)) | Scientific meaning; types and limits of confirmed field definitions, which typed reading checks ([5.4](05-lifecycles.md#54-run-and-audit) (1)) |

A table with ten million measurements produces ten million Parquet rows, not ten million catalogue entries. Relations between large tables are checked during processing as key contracts, not as SQLite foreign keys.

## 4.5 Identity

1. Every source object, import occurrence, resource, field, revision, RUN and export has a technical identifier assigned by FAIRmorph.
2. Identifiers from the data (`eventID`, station codes, …) are attributes. They are never used as technical identifiers and MAY be missing or non-unique.
3. A field is identified by the resource of its rule file and its column name (`<resource>/<name>`). Equal column names in different resources are different fields. Its revision is identified by the SHA-256 of its definition ([5.2](05-lifecycles.md#52-field-definitions) (4)).

## 4.6 Integrity, recovery and backup

1. Writes to the catalogue are transactional. The Engine opens every connection with foreign keys enabled and full synchronisation.
2. The catalogue and the file system share no transaction. Files are therefore written to a staging location, verified and then published with an atomic rename. An interrupted RUN remains a pending directory and MUST NOT appear as completed; the Engine can list and reconcile such remnants.
3. Projects SHOULD reside on a local file system.
4. **Backup happens outside FAIRmorph.** Because a project is self-contained, a copy of the project folder taken while no Engine process writes to it is a complete backup. After a restore, project verification MUST detect missing or changed objects, artefacts and catalogue references.

## 4.7 Contract ownership

1. Machine-readable contracts – protocol messages, project, import, RUN and export manifests, snapshots, rule files with their field definitions, the RUN audit – exist in exactly one place: the Engine package (`src/fairmorph_engine/contracts/`).
2. The Workbench consumes the contract versions the Engine announces in the handshake. It MUST NOT keep competing copies.
3. The website renders documentation from the Engine repository; it MUST NOT define contracts.

## 4.8 Security boundaries

1. No execution of user-supplied code; rules are declarative ([2.5](02-principles.md#25-declarative-versioned-rules)).
2. Schema references are resolved only against the local registry; the Engine MUST NOT download schemas.
3. Path validation as in [4.3](#43-project-storage).
4. Workbench: Content Security Policy without remote sources; no updater, no telemetry.

## 4.9 Distribution

1. The Workbench ships with the Engine bundled as a standalone executable. Users MUST NOT need a separate Python installation.
2. Windows: installer and portable ZIP. Linux: `.deb` package and AppImage.
3. Each Workbench release bundles exactly one pinned Engine commit and records it. The Engine commit includes the locks of its dependencies (6), so the pin also fixes every bundled package.
4. The Engine is also installable as a Python package for command-line and Python use. Until the funded development it is installed from its Git repository; from then on it is published on PyPI, built and uploaded only by its release workflow after the maintainer's approval.
5. Platforms are Windows and Linux. Windows builds SHOULD be code-signed; free signing for open-source projects (SignPath Foundation) is being evaluated. Until then builds are unsigned, and the operating-system warnings on first start are documented.
6. The Engine's dependencies are installed from hashed locks in the Engine repository, valid for every supported Python version and platform, and only as published binary packages. CI, releases and validations install from these locks, never by resolving version ranges anew. A dependency changes only through a reviewed change of the lock.
7. **Beta.** *Planned* for the November milestone: Workbench and Engine are published together as a documented open-source beta for Windows and Linux.
   - The Engine is published on PyPI (4); the Workbench bundles exactly that release, and its `ENGINE_REVISION` names the commit of the release tag.
   - The name and the release notes of the beta say *beta*. It keeps the development policy until Spec 1.0 ([3.2](03-development-policy.md#32-no-backward-compatibility-only-forward-consistency)): projects of the beta may not verify with a later release, and the release notes say so.
   - Every package is published with its SHA-256 and a build attestation from the release workflow, as the Engine's PyPI files already are. Windows packages are code-signed if signing (5) is in place; otherwise the warnings on first start stay documented.
   - Every MVP capability of [1.4](01-overview.md#14-scope) is *Demonstrated*, or *Partial* with its gap stated. The beta ships with a user guide for the whole path, the integration guide of the Python interface ([4.10](#410-python-interface)) and the measured limits ([9.6](09-quality-and-evidence.md#96-limits-and-performance)).
   - FAIRmorph still checks for no updates ([2.1](02-principles.md#21-local-and-offline) (2)); new releases are announced on the website.

## 4.10 Python interface

*Planned.* Today the command line is the only supported interface of the Engine; its Python modules may change with any commit ([3.2](03-development-policy.md#32-no-backward-compatibility-only-forward-consistency) (1)).

1. The supported Python interface is one module, `fairmorph_engine.api`. It has one function per protocol method ([4.2](#42-process-model-and-protocol)), with the method name in Python form (`inspect_field` for `inspect-field`), the method's parameters as keyword arguments and the method's result as its return value – the same object, checked against the same contract. No other module is part of the interface.
2. A failure raises `fairmorph_engine.api.EngineError`, which carries the error class, the code and the data of the JSON-RPC error object ([4.2](#42-process-model-and-protocol)); *approval required* is an error of its class, not an exception of its own. Progress is passed to an optional callback with the content of a `progress` notification; cancelling is a cancellation token that stops the operation at the next safe point.
3. The interface, the command line and the session transport call the same command functions. They MUST accept the same parameters and give the same results ([4.2](#42-process-model-and-protocol), rule 2); the tests of every method run through both the protocol and the Python interface ([9.2](09-quality-and-evidence.md#92-tests)).
4. The interface has the version of the protocol, and `api.handshake()` reports it. A change of a function's parameters or result is a change of the protocol.
5. Besides the methods, the interface reads the published tables of a RUN: `api.read_table(project, run_id, table)` verifies the RUN ([5.7](05-lifecycles.md#57-export) (2)) and returns the table as a Polars data frame. It writes nothing.
6. The rules for every client apply: the Python interface writes the project only through these functions ([4.1](#41-components-and-responsibilities) (1)), and a project is written by one process at a time: a script and the Workbench MUST NOT write the same project at once.
7. It is documented in an integration guide with examples for pipelines – import, bind, RUN, read `summary.json`, export – and reached from the Engine reference ([5.8](05-lifecycles.md#58-re-application) (8)).
