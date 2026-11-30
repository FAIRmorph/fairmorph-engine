# Documentation

**Start with [the user guide](./USER-GUIDE.md)** if you want a complete, reproducible example; the [FAIRmorph Specification v0.2](https://github.com/FAIRmorph/fairmorph-specification/blob/main/spec/README.md) defines what the Engine does and guarantees.

This is documentation for the **Python Engine vertical proof of concept** (Python package version `0.1.0`). It is **not** the separate Workbench UI documentation and does not claim a production-ready biodiversity publication product.

These links target the canonical files in this repository. On [fairmorph.org](https://www.fairmorph.org/engine/docs/), the same documents are mirrored to website routes; the portal converts file links into documentation-page links automatically.

## Choose the right document

| Question | Document |
| --- | --- |
| How do I install the Engine? | [Installation](../INSTALL.md) |
| How do I import a CSV, write and confirm a rule file, execute, verify and export a Data Package? | [User guide: fully worked example](./USER-GUIDE.md) |
| How do I answer a question about a field and change the answer? | [User guide, section 5](./USER-GUIDE.md#5-change-the-answer-about-a-field) |
| How do confirmations, rule file revisions and RUNs relate? | [Specification, chapter 5](https://github.com/FAIRmorph/fairmorph-specification/blob/main/spec/05-lifecycles.md) |
| Which CLI commands and Python functions actually exist? | [CLI and Python API](./API-REFERENCE.md) |
| What files are created and what does a verified RUN mean? | [Specification, chapter 4](https://github.com/FAIRmorph/fairmorph-specification/blob/main/spec/04-architecture.md) |
| What are the JSON contracts and export limits? | [Specification, chapters 7 and 8](https://github.com/FAIRmorph/fairmorph-specification/blob/main/spec/07-contracts.md) |
| Where is a part of the specification in the code? | [Where things are in the code](./ARCHITECTURE.md) |
| How do I test, recover and operate the PoC safely? | [Operations](./OPERATIONS.md) and [RUN recovery](./RUN-RECOVERY.md) |
| Which capabilities are implemented versus deferred? | [Specification, 1.4 Scope](https://github.com/FAIRmorph/fairmorph-specification/blob/main/spec/01-overview.md#14-scope) and the *Planned* marks in every chapter |
| Why is it built this way? | [Specification, chapter 10: architecture decisions](https://github.com/FAIRmorph/fairmorph-specification/blob/main/spec/10-architecture-decisions.md) |
| What has actually passed on real research data? | [Independent CS-PHOC validation results](https://github.com/FAIRmorph/fairmorph-validations/blob/main/docs/CS-PHOC-REPRODUCTION-AND-RESULTS.md) |

## Terminology reviewers should distinguish

**Original input** means external, unchanged research bytes. **Rule file** means one revision of all decisions a RUN depends on: field definitions with type, limits and missing values, declarative steps and export mappings. **Confirmation** means a named person accepted a field revision or a rule set revision. **RUN** means a deterministic, version-pinned technical execution record. **Verification** means integrity checks passed, not ecological or publication approval.

The Engine has **one execution path**: a registered and confirmed rule file produces an immutable RUN with its value audit.

In the [fairmorph-validations repository](https://github.com/FAIRmorph/fairmorph-validations), the Engine's own commands produce the RUN and the Darwin Core Archive; the validation code only drives the CLI, recounts the original files and compares the archive with the one the authors published. Its real-data checks do not test the Workbench.

## Evidence and maturity

Use the repository's current GitHub Actions and tests for current synthetic technical evidence; use the independent validations project's pinned tests for actual CS-PHOC data evidence. Neither is a replacement for confirming field definitions or for publication decisions.

The framework is pre-1.0; experimental schemas, CLIs, contracts and storage format may change consistently across code, tests and documentation. Original source objects and completed immutable RUN evidence must not be modified silently.

For the package-level overview, return to [repository README](../README.md).
