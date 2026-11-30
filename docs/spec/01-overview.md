# 1. Overview

## 1.1 Purpose

FAIRmorph is open-source desktop software that guides ecological researchers through preparing raw research data. Researchers answer understandable questions about the meaning of their data fields and the rules for preparing them. FAIRmorph records these answers as versioned decisions, applies them reproducibly, documents every processing step and produces standardised data packages for publication and reuse.

With every export FAIRmorph delivers three kinds of information about the data: how the source data were found (unchanged originals, their structure and quality), what they mean (the confirmed field definitions, limits and rules, [2.13](02-principles.md#213-decisions-describe-the-data)) and how they were changed (the audit, [2.11](02-principles.md#211-every-change-is-traceable)). Knowledge about a particular dataset is never built into FAIRmorph; it enters only as input that a person turns into confirmed decisions ([2.12](02-principles.md#212-dataset-knowledge-is-input-not-product)).

The specification defines what FAIRmorph does, which properties it guarantees and how its components work together. It is the reference for the Engine, the Workbench and their documentation.

## 1.2 Users

- **Researchers in ecology and biodiversity research** who prepare their own observation data without programming.
- **Environmental monitoring and citizen-science projects** that process recurring observations with the same rules.
- **Research data managers and developers** who use the Engine on its own, from the command line or from Python, and embed it in existing pipelines.

## 1.3 Components

| Component | Role |
|---|---|
| **Engine** | Headless Python program. Owns all processing, decisions, verification and machine-readable contracts. Usable on its own. |
| **Workbench** | Desktop application (Tauri, Rust, Svelte). Guides the user and shows results; delegates every operation to the Engine. |
| **Website** | Public documentation portal. Publishes this specification and the Engine reference; defines nothing itself. |
| **Validations** | Separate repository with reproducible tests on real datasets. Provides evidence, not product features. |

Details: [4. Architecture](04-architecture.md).

## 1.4 Scope

**MVP** – the scope of the funded development, defined by the Prototype Fund application:

- Import of CSV and Excel tables and of image metadata (capture time, location) with structural checks by Frictionless; original files stay unchanged; datasets in several files ([5.5](05-lifecycles.md#55-import)).
- A dialog for field meanings, units, missing values and mappings; decisions and approvals are stored as versions. Questions about survey scope, effort and reported absences follow the Humboldt Extension to Darwin Core ([5.9](05-lifecycles.md#59-guided-dialog)).
- Reproducible processing with preview ([5.10](05-lifecycles.md#510-preview)) and a field-level audit: every changed value, every value that could not be processed and every validation finding is recorded with its source location, rule and values ([2.11](02-principles.md#211-every-change-is-traceable)). Test reports for people summarise the audit and lead to the individual values.
- Manual corrections of single values, recorded with their reason ([5.11](05-lifecycles.md#511-manual-corrections)); geographic checks of coordinates and checks of the dataset description ([5.12](05-lifecycles.md#512-geographic-and-metadata-checks)).
- Exports: Frictionless Data Package, Darwin Core Archive, Darwin Core Data Package (ratified by TDWG in 2026), EML metadata, GeoJSON. Darwin Core outputs describe survey scope, effort and reported absences with the Humboldt Extension (`eco:`). Every export is derived from the same confirmed decisions ([2.8](02-principles.md#28-standards-first)).
- Re-application of approved rules to new source files, including weather, movement and other data that belong to the observations ([5.8](05-lifecycles.md#58-re-application)).
- Installable desktop software with bundled Engine for Windows and Linux, released as a documented open-source beta ([4.9](04-architecture.md#49-distribution) (7)); Engine usable via command line and a Python interface ([4.10](04-architecture.md#410-python-interface)).
- Documented limits measured on reference data, tests with researchers on a second dataset, and a case study ([9.6](09-quality-and-evidence.md#96-limits-and-performance), [9.7](09-quality-and-evidence.md#97-tests-with-researchers-and-case-study)).

**Demonstrator for Spec v0.1** – the vertical proof of concept ([3.1](03-development-policy.md#31-vertical-slices-not-a-finished-product)) that accompanies this specification. It adds no MVP feature in breadth. It harmonises the existing building blocks and connects them into one continuous path through the Workbench, using a bundled excerpt of the real CS-PHOC dataset (weekly seal census counts, CC0; [us-amlr/cs-phoc](https://github.com/us-amlr/cs-phoc)). Its message is: *my answer about a field is provably in the result, and nothing was changed silently.*

The demonstrator is designed for a reviewer who installs it alone, without prior knowledge, and completes it in about ten minutes, offline. Every step explains briefly what happens and is labelled *Demonstrated*, *Prepared* or *Planned*.

1. **Install** the Workbench with the bundled Engine from a release build for Windows or Linux ([4.9](04-architecture.md#49-distribution)). *Demonstrated.*
2. **Start with the example and create a project.** The example files ship with the Workbench. The Engine sets up the project folder ([4.3](04-architecture.md#43-project-storage)). *Demonstrated.*
3. **Import the two CSV files** (events and counts). The originals are stored unchanged and checksummed ([2.2](02-principles.md#22-original-data-are-immutable)) and bound to the resources of the example's rule file ([5.5](05-lifecycles.md#55-import)). *Demonstrated.*
4. **Answer the questions for one field.** For `pup_count` the Workbench shows sample values and how many cells hold `0` and how many are empty, and asks: what is counted, what does `0` mean, what does an empty cell mean, and which values are valid – data type and limits, here whole numbers with a minimum of 0 ([2.13](02-principles.md#213-decisions-describe-the-data)). The Workbench offers no suggested answer; the user's answer counts once the user confirms it ([2.3](02-principles.md#23-people-decide-meaning)). An unresolved answer blocks the RUN with *approval required*. *Demonstrated, for this one field.*
5. **Approve the remaining decisions.** All other field definitions, limits, rules and mappings come from a rule file prepared once for the example. The rule file is part of the example project and ships with the example data; it is not a product default ([2.12](02-principles.md#212-dataset-knowledge-is-input-not-product)). The Workbench shows them as readable answers; the user approves them as a whole. In the funded development the guided dialog asks these questions for any field and generates such files; here it appears only as a marked placeholder. *Prepared.*
6. **Run.** The Engine processes the imported files with the approved decisions, checks the values of `pup_count` against the confirmed type and limits, and records the audit, from which the test report is derived ([2.6](02-principles.md#26-reproducible-immutable-runs), [2.11](02-principles.md#211-every-change-is-traceable), [5.6](05-lifecycles.md#56-test-reports)). *Demonstrated.*
7. **Review, audit and export.** The Workbench states the result in plain language – for example how many zeros were kept as zero, how many empty cells were kept as missing, and which answer revision was used – together with the verification of the RUN. Its audit view shows, per rule and field, how many values were read, changed, passed through unchanged and rejected and how many lie outside the confirmed limits, and lists every changed, rejected or out-of-limit value with file, row, column and the value before and after. The user saves a Darwin Core Archive with EML metadata produced by the Engine from the completed RUN; the EML `methods` section summarises the processing steps and names the RUN and the answer revision. *Demonstrated; the export covers this one domain profile and is Partial.*
8. **Change the answer and run again.** If the user changes the meaning of empty cells to "no pups present", this becomes a confirmed, recorded conversion rule ([2.4](02-principles.md#24-missing-is-not-zero)). A new RUN converts exactly those cells, and the audit view lists each one with file, row and column, empty before and `0` after. The earlier RUN stays unchanged, and the list of RUNs shows both with their answer revisions. *Demonstrated.*

Each step runs through the Engine as specified in [chapter 4](04-architecture.md). The website page *Try the demonstrator* follows exactly this path, including the warnings of unsigned builds on first start. Harmonisation within the demonstrator covers one message protocol over the one-shot transport, one RUN path, contracts in one place, consistent public names in English, and a reproducible release build with a recorded Engine commit. Existing exports are labelled with their actual depth.

Not part of the demonstrator: own data beyond import, Excel import, image metadata, Frictionless validation of imports and exports, datasets in several files, the guided field-semantics dialog for arbitrary fields, conversion rules beyond the one shown, filtering and paging of large audits and comparison of two RUNs in the audit view, preview, manual corrections, geographic and metadata checks, re-application to new source files, GeoJSON export, the supported Python interface, and the session transport with the move of the protocol to JSON-RPC 2.0 ([4.2](04-architecture.md#42-process-model-and-protocol)). They remain *Planned* until the funded development.

**Backlog** – described elsewhere or later, not part of the MVP:

- GeoPackage and QGIS project export; PANGAEA and Zenodo submission packages; any upload to external services.
- Search projections, spatial index (R-tree), full-text search.
- Built-in backup and restore (see [4.6](04-architecture.md#46-integrity-recovery-and-backup)).
- Media bundles and Darwin Core multimedia extensions; resumable bulk import from memory cards.
- Multi-user operation, role concept, review by a second person.
- Provenance export as RO-Crate ([8.10](08-exports.md#810-ro-crate)) or W3C PROV; import of OpenRefine operation histories.
- macOS.

## 1.5 Positioning

FAIRmorph complements existing tools and standards; it does not replace them. OpenRefine, the Open Data Editor, Frictionless and GBIF IPT each support individual steps of cleaning, checking and publishing data. FAIRmorph connects these steps into one traceable workflow for ecological data and produces formats that these tools and platforms accept.

## 1.6 Conventions

The key words **MUST**, **MUST NOT**, **SHOULD**, **SHOULD NOT** and **MAY** are used as described in RFC 2119.

This specification describes the target design and the scope of the current demonstrator ([1.4](#14-scope)). Which parts are implemented is reported in each repository's README with one status vocabulary: **Demonstrated** (shown in the proof of concept and covered by tests, not ready for productive use), **Partial** and **Planned**.

## 1.7 Versioning

This document is *FAIRmorph Specification v0.2*. Specification versions are independent of the package versions of Engine and Workbench and of the versions of individual contracts. Rules that apply "until Spec 1.0" are defined in [3. Development policy](03-development-policy.md).
