# FAIRmorph Engine

**A local-first Python engine for importing, transforming, reviewing and verifying ecological research data.**

The Engine is the processing core of [FAIRmorph](https://www.fairmorph.org/): open-source software that guides researchers from raw field data to documented, checked and reusable data packages. It works on its own — from the command line or Python — and inside the [FAIRmorph Workbench](https://github.com/FAIRmorph/fairmorph-workbench) desktop app.

> **Proof of concept** for an application to Germany's Prototype Fund ([application and six-month plan, German](https://www.fairmorph.org/guide/prototype-fund/)). Package version `0.1.0`; not production-ready software.

The Engine implements the [FAIRmorph Specification v0.2](docs/spec/README.md) as a proof of concept. The specification defines what FAIRmorph does and guarantees and marks what is *Planned*.

## What the demonstrator shows

**Demonstrated** means shown in the proof of concept and covered by tests — not ready for productive use. **Partial**: parts are demonstrated. **Planned**: goal of the funded development.

| Capability | Status | Details |
| --- | --- | --- |
| Import | Demonstrated | Original files are stored byte for byte in a SHA-256-addressed project store. |
| Transform | Demonstrated | Declarative steps (Polars) produce verified RUNs with Parquet results. |
| Review | Demonstrated | Rule files with field definitions (type, limits, missing values) and steps; nothing runs before a person confirms them. Dataset metadata is approved separately. |
| Audit | Demonstrated | Each RUN records every changed, rejected and out-of-limit value with file, row and column, plus its inputs, confirmations and checksums; integrity checks detect changes. |
| Export | Partial | From a verified RUN: a Data Package, and a Darwin Core Archive with EML metadata from the rule file's Darwin Core mapping. EML and `meta.xml` are validated against their official schemas; the archive is not checked against a GBIF profile. |
| Frictionless validation, Excel and image metadata import | Planned | Part of the funded development phase. |

## Privacy and network

The Engine runs entirely on your computer. It contains no network code, sends no telemetry and needs no account. Data leave your machine only when you export them yourself.

## Get started

Requires **Python 3.11 or later**:

```bash
python -m pip install "git+https://github.com/FAIRmorph/fairmorph-engine.git"
fairmorph-engine --help
fairmorph-engine handshake
```

Then follow the **[user guide](docs/USER-GUIDE.md)**: import a small CSV, write and confirm a rule file, run and verify a RUN and export a Data Package. Virtual environments, the locked, tested set of dependencies (`requirements/`), development install and platform notes: **[installation](INSTALL.md)**.

## Documentation

- **[Installation](INSTALL.md)** — setup, verification and platform notes
- **[User guide](docs/USER-GUIDE.md)** — first complete workflow from CSV to verified RUN
- **[Documentation index](docs/README.md)** — choose the right guide
- **[FAIRmorph Specification v0.2](docs/spec/README.md)** — principles, architecture, lifecycles, contracts, exports and the architecture decisions
- **[CLI and Python API](docs/API-REFERENCE.md)** — commands and interfaces
- **[Where things are in the code](docs/ARCHITECTURE.md)** — the specification mapped to the Engine's modules
- **[Operations and tests](docs/OPERATIONS.md)** — CI, verification and recovery
- **[Changelog](CHANGELOG.md)**

## Tested on real research data

The separate [fairmorph-validations](https://github.com/FAIRmorph/fairmorph-validations) repository runs a pinned Engine version on a public Antarctic seal census (CS-PHOC) and checks the result independently. The test passes, every RUN verifies, and the test is fully reproducible.

## Where it fits

FAIRmorph builds on open standards — Frictionless Data Package, Darwin Core Archive, EML, GeoJSON — and complements tools such as OpenRefine, the Open Data Editor and GBIF IPT. See [where FAIRmorph fits](https://www.fairmorph.org/#where-fairmorph-fits).

## Scientific boundaries

The Engine does not guess scientific meaning from field names and does not use AI to interpret data. A numeric zero is never treated as a blank. Technical verification is not scientific approval; that decision stays with researchers.

## Development

FAIRmorph is maintained by Titus Keuler. Code and documentation are written with AI assistance (Claude); every change is reviewed and released by the maintainer. The [AI policy](https://github.com/FAIRmorph/.github/blob/main/AI_POLICY.md) says what the assistant does and does not do. Until version 1.0, experimental APIs and project formats can change, but finished source objects and completed RUN evidence are never silently rewritten ([development policy](docs/spec/03-development-policy.md)).

Contributions and questions are welcome — see the [contribution guide](https://github.com/FAIRmorph/.github/blob/main/CONTRIBUTING.md). Licensed under the [Apache License 2.0](LICENSE).
