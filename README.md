# FAIRmorph Engine

**The data processing behind FAIRmorph, as a Python tool.**

## What this repository provides

- **What it does:** It turns tables of field data (CSV) into a checked, documented dataset that can be published — for example as a Darwin Core Archive, the format biodiversity portals such as GBIF use.
- **How it decides:** It never guesses what a column means. It applies only what a person has written down and confirmed: what a column holds, its unit and limits, what `0` and an empty cell mean.
- **What it records:** The original files are never changed. Every value it changes, rejects or flags is recorded with file, row and column, and every result can be checked again later.
- **How to use it:** From the command line or Python, or through the Workbench desktop app, which bundles it. The [FAIRmorph Specification](https://github.com/FAIRmorph/fairmorph-specification/blob/main/spec/README.md) defines what FAIRmorph does and guarantees.

## Part of FAIRmorph

[FAIRmorph](https://www.fairmorph.org/) is open-source software that guides ecological researchers from raw field data to documented, checked and reusable data packages. It has three repositories: the **Engine** processes and checks the data, the [Workbench](https://github.com/FAIRmorph/fairmorph-workbench) is the desktop app researchers work with, and [Validations](https://github.com/FAIRmorph/fairmorph-validations) tests the result on real, published data.

> **Proof of concept** for an application to Germany's Prototype Fund ([application and six-month plan, German](https://www.fairmorph.org/guide/prototype-fund/)). Package version `0.1.0`; not production-ready software.

## Status

**Demonstrated** means shown in the proof of concept and covered by tests — not ready for productive use. **Partial**: parts are demonstrated. **Planned**: goal of the funded development.

| Capability | Status | Details |
| --- | --- | --- |
| Import | Demonstrated | Originals stored byte for byte in a SHA-256-addressed project store |
| Rule files and confirmation | Demonstrated | Field definitions (type, limits, missing values) and steps; dataset metadata approved separately |
| Transform | Demonstrated | Declarative steps (Polars) produce RUNs with Parquet results |
| Audit and integrity | Demonstrated | Every affected value with file, row and column; integrity checks detect later changes |
| Export | Partial | Data Package; Darwin Core Archive with EML, validated against the official schemas, not against a GBIF profile |
| Frictionless validation, Excel and image metadata import | Planned | Part of the funded development phase |

The [Validations](https://github.com/FAIRmorph/fairmorph-validations) repository runs a pinned Engine commit on a published Antarctic seal census and checks the result against the authors' own publication; the test passes.

## Get started

Requires **Python 3.11 or later**:

```bash
python -m pip install "git+https://github.com/FAIRmorph/fairmorph-engine.git"
fairmorph-engine --help
fairmorph-engine handshake
```

Then follow the **[user guide](docs/USER-GUIDE.md)**: import a small CSV, write and confirm a rule file, run and verify a RUN and export a Data Package. Virtual environments, the locked dependencies and a development install: **[installation](INSTALL.md)**.

## In this repository

- `src/fairmorph_engine/` — the command line (`cli.py`), the processing core (`core/`), the contracts as JSON Schema (`contracts/`) and the bundled EML and Darwin Core schemas (`standards/`)
- `docs/` — the guides below
- `tests/` — the test suite, run on Linux, Windows and macOS for every pull request
- `requirements/`, `scripts/lock.py` — hashed dependency locks for reproducible installs

## Documentation

- **[Installation](INSTALL.md)** — setup, verification and platform notes
- **[User guide](docs/USER-GUIDE.md)** — first complete workflow from CSV to verified RUN
- **[CLI and Python API](docs/API-REFERENCE.md)** — commands and interfaces
- **[FAIRmorph Specification v0.2](https://github.com/FAIRmorph/fairmorph-specification/blob/main/spec/README.md)** — principles, architecture, lifecycles, contracts, exports and the architecture decisions
- **[Where things are in the code](docs/ARCHITECTURE.md)** — the specification mapped to the Engine's modules
- **[Operations and tests](docs/OPERATIONS.md)** — CI, verification and recovery
- **[Documentation index](docs/README.md)** and **[changelog](CHANGELOG.md)**

## Privacy and scientific boundaries

The Engine runs entirely on your computer: no network code, no telemetry, no account. Data leave your machine only when you export them yourself. The Engine does not guess scientific meaning from field names and does not use AI to interpret data; a numeric zero is never treated as a blank. Technical verification is not scientific approval — that decision stays with researchers.

## How FAIRmorph is developed

FAIRmorph is maintained by Titus Keuler. Code and documentation are written with AI assistance (Claude); every change is reviewed and released by the maintainer. The [AI policy](https://github.com/FAIRmorph/.github/blob/main/AI_POLICY.md) says what the assistant does and does not do. Until version 1.0, experimental APIs and project formats can change, but finished source objects and completed RUN evidence are never silently rewritten ([development policy](https://github.com/FAIRmorph/fairmorph-specification/blob/main/spec/03-development-policy.md)).

Contributions and questions are welcome — see the [contribution guide](https://github.com/FAIRmorph/.github/blob/main/CONTRIBUTING.md). Licensed under the [Apache License 2.0](LICENSE).
