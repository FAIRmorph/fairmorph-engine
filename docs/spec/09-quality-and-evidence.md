# 9. Quality and evidence

This chapter states how FAIRmorph shows that it does what the specification says: which tests exist, where they run, how builds and validations are pinned, and what is not covered. It applies the rules of [3.3](03-development-policy.md#33-definition-of-done) and [3.4](03-development-policy.md#34-evidence).

## 9.1 What counts as evidence

1. A capability is *Demonstrated* only if a test or a reproducible validation covers it ([1.6](01-overview.md#16-conventions), [3.4](03-development-policy.md#34-evidence) (1)).
2. A test result belongs to one commit of one repository. Test counts are not quoted outside the CI run that produced them ([3.4](03-development-policy.md#34-evidence) (2)).
3. Tests and validations show that FAIRmorph applies confirmed decisions as specified and changes nothing silently. They do not show that a decision is scientifically right ([2.10](02-principles.md#210-evidence-means-what-it-says)).
4. Every test that touches values covers the distinction between missing values and zero where it matters ([2.4](02-principles.md#24-missing-is-not-zero), [3.3](03-development-policy.md#33-definition-of-done) (3)).

## 9.2 Tests

**Engine.** Unit and command-line tests with synthetic data, covering:

- the invariants of [chapter 2](02-principles.md): unchanged originals, missing versus zero, only confirmed definitions applied, *approval required* for unconfirmed revisions, rejected values and findings with their source location, no audit entry for values passed through unchanged;
- the lifecycles of [chapter 5](05-lifecycles.md): rule file revisions and confirmations, conversions and their audit, RUN publication and verification, exports with their checks against the bundled standard schemas;
- failure handling: changed source objects and configurations are detected, interrupted RUN publication leaves no completed RUN, recovery fails closed on a damaged RUN, and a copied project folder verifies on its own while a missing or changed object, artefact, rule file, import record or catalogue reference in the copy fails verification ([4.6](04-architecture.md#46-integrity-recovery-and-backup));
- the dependency locks: they match `pyproject.toml` ([4.9](04-architecture.md#49-distribution) (6)).
- *Planned*: every protocol method through the command line, the session transport and the Python interface with the same results ([4.10](04-architecture.md#410-python-interface) (3)); a preview and a RUN of the same files and revisions with the same counts ([5.10](05-lifecycles.md#510-preview) (3)); Excel workbooks, image metadata and datasets in several files with synthetic files that hold the cases of [5.5](05-lifecycles.md#55-import) (8)–(11), such as formula cells, merged ranges, images without position and parts with different headers.

**Workbench.**

- Front-end tests for the pure logic of the demonstrator steps, the reading of rule files, project setup, the plain-language RUN report and the protocol boundary (every Engine result is checked against its expected shape).
- Rust tests, including one that starts the Engine as a subprocess.
- Integration scripts that drive the pinned Engine command line as the Workbench does: project setup with synthetic files; RUN, audit view and Darwin Core Archive export with synthetic files; and the bundled example with both answers for `pup_count`, including that the first RUN stays unchanged.

**Validations.** A real-data validation per dataset ([9.5](#95-real-data-validation)).

**Website.** Checks of structure, routes, internal links, the proof-of-concept notice and the entry points of the demonstrator page; no checks of pinned wording.

## 9.3 Continuous integration

| Repository | Runs on | Platforms | Checks |
|---|---|---|---|
| Engine | every pull request; on demand | Linux, Windows, macOS (Apple Silicon); Python 3.11, the lowest supported version | Tests with line and branch coverage and a lower bound; lint and format; dependency locks |
| Engine publishing | on demand, started by the maintainer; today only to TestPyPI ([4.9](04-architecture.md#49-distribution) (4)) | Linux, Windows, macOS | Wheel and sdist built once; the wheel installed from the hashed locks and started (`handshake`) on every platform; upload after the maintainer's approval through Trusted Publishing; the uploaded wheel compared with the build and installed from the index |
| Workbench | every pull request | Linux, Windows | Front-end checks and tests with coverage and lower bounds; Rust tests with the Engine subprocess; tools lock; integration scripts against the pinned Engine and the check of the bundled example against its source in Validations (when Engine pin, example or Engine boundary change); the bundled Engine built and run through the example with both answers (when Engine pin, packaging or example change) |
| Workbench release | every published release; on demand without publishing | Linux, Windows | Tag equals the package version; Engine tests (Linux); example checksums; Engine bundle, a start of the bundled Engine (`handshake`) and a run of it through the example with both answers, on Windows also from the portable ZIP; the recorded Engine commit inside the package |
| Validations | every push and pull request | Linux | Real-data validation; documentation links, result figures and the Engine pin named in the documentation |
| Website | every pull request | Linux | Build and the checks of [9.2](#92-tests) |

Each run shows its result in its job summary on GitHub: the Engine's line and branch coverage, the Workbench's front-end coverage and the checks of a real-data validation, each with the commit it belongs to ([9.1](#91-what-counts-as-evidence) (2)). Coverage counts every module, also those without tests, so the figure shows what is not covered. A lower bound in the repository – `fail_under` in the Engine's `pyproject.toml`, `thresholds` in the Workbench's `vitest.config.ts` – fails CI when coverage falls below it; the bound is raised as tests are added and is not lowered to let a change pass. Coverage shows which code a test ran, not that the test checks the right thing; it does not replace the evidence of [9.1](#91-what-counts-as-evidence) (1).

The maintainer merges pull requests when their checks pass and publishes releases.

## 9.4 Pins and reproducible builds

1. Workbench and Validations each name the one Engine commit they test in `ENGINE_REVISION`. Every workflow of the repository reads this file; no workflow uses another Engine revision.
2. The Engine commit contains the hashed locks of its dependencies, so the pin also fixes every installed Python package. Workbench and Validations install the Engine's dependencies only from these locks, and only as published binary packages; the Workbench's own build and test tools are locked the same way, resolved against the Engine's lock ([4.9](04-architecture.md#49-distribution) (6)).
3. A Workbench release bundles the pinned Engine, copies `ENGINE_REVISION` into the package and names the commit in its release notes ([4.9](04-architecture.md#49-distribution) (3)). The release tag equals the package version.
4. The example the Workbench bundles is a copy of the example kit in Validations. `example.json` names the source commit and the SHA-256 of every file; CI checks the copy against both.
5. A validation pins the dataset's upstream repository at one commit and records the SHA-256 of every upstream file and published reference it uses. The example data are byte-identical to the upstream files, and the validation checks this against the upstream Git objects.
6. Results are not promised byte-identical across platforms unless a test states it ([2.6](02-principles.md#26-reproducible-immutable-runs) (4)).

## 9.5 Real-data validation

1. A real-data validation runs a published dataset through the Engine command line, in the order the Workbench uses, and compares the result with what the dataset's authors published.
2. It uses only the authors' published files and documentation. Their statements – what a count means, what an empty cell means, how records were built – are recorded as **assumptions** with their source and tied to the checks that test them ([2.12](02-principles.md#212-dataset-knowledge-is-input-not-product) (4)). They live in the validation repository, not in the product.
3. Decisions are confirmed under an automated identity. A passed validation is evidence that FAIRmorph reproduces the published result from documented answers and changes nothing on the way; it is not a scientific approval of the dataset or of the answers.
4. A validation also runs at least one other answer and checks that exactly the affected values change, each with its source location, and that the earlier RUN stays unchanged.
5. Detailed figures and the list of checks are published with the validation, not in this specification. The first validation uses the CS-PHOC seal census ([1.4](01-overview.md#14-scope)); a second dataset of another survey type is part of the funded development ([9.7](#97-tests-with-researchers-and-case-study)).

## 9.6 Limits and performance

*Planned for the October milestone.* FAIRmorph states measured limits, not promised budgets.

1. Measurements run on **reference data** that a script generates from a fixed seed: tables of 10⁵, 10⁶ and 10⁷ rows with a stated share of empty cells, zeros, rejected values and findings; workbooks of stated size; folders of 1,000 and 10,000 images with and without positions. The script and its parameters are in the Engine repository, so that every measurement can be repeated.
2. Measured per size: import, structural check, inspection of a field, RUN, verification of a RUN, export and the copy and verification of a project folder ([4.6](04-architecture.md#46-integrity-recovery-and-backup) (4)) – each with time, peak memory and the size of the project folder and of the audit.
3. Every measurement names the Engine commit, the operating system and the reference machine (processor, memory, disk). Results are published with the documentation of the release they belong to ([3.4](03-development-policy.md#34-evidence) (2)).
4. Measurements run on demand and for every release, not on every pull request; a slower result does not fail CI. The release notes state limits that changed.
5. Known by design: a RUN holds the tables of its steps in memory, so the size of a dataset is bounded by the memory of the computer; the audit grows with the number of changed, rejected and out-of-limit values, not with the size of the data ([2.11](02-principles.md#211-every-change-is-traceable) (4)). The audit view pages large audits ([5.6](05-lifecycles.md#56-test-reports) (5)).

## 9.7 Tests with researchers and case study

*Planned for the funded development.* These tests are evidence that the workflow is understandable and transferable for the people who took part, not that FAIRmorph is correct ([9.1](#91-what-counts-as-evidence)) and not that a decision is scientifically right ([2.10](02-principles.md#210-evidence-means-what-it-says)).

1. **Usability tests** (August and October milestones). Researchers work through set tasks with the Workbench, from import to export, on example data and on their own data where they agree. Recorded per task: whether it was completed, the time, where help was needed and which question was misunderstood. Before a test, participants agree to the recording in writing; their names and their data are not published. The results are published as an anonymised summary that names the Workbench and Engine commits; what changes because of them is an ordinary change of the specification or the code.
2. **Second dataset** (October milestone). A dataset of another survey type than the first, ideally with images, is run through FAIRmorph. If it is published, it gets a real-data validation of its own ([9.5](#95-real-data-validation)); if it is not, the results stay with its owners, and only what they agree to publish is published.
3. **Case study** (second funding stage). One complete preparation, from import to the exchange package, is documented. Its criteria are fixed and published before it starts: effort per phase, the data problems found by kind, the decisions taken by kind and who took them, the questions that needed help, and whether the confirmed rules carry over to new observations ([5.8](05-lifecycles.md#58-re-application)). The result is a **reference workflow**: publishable example data, the rule file, the test reports and the exports, with the commits that produced them.
4. A case study or a usability test does not replace the tests of [9.2](#92-tests): a capability is *Demonstrated* only through tests or a reproducible validation ([9.1](#91-what-counts-as-evidence) (1)).

## 9.8 Not covered

Stated as open, as required by [3.1](03-development-policy.md#31-vertical-slices-not-a-finished-product) (3):

- Frictionless validation of imports and exports; checks of Darwin Core term names against the term list; the GBIF data validator and acceptance by an IPT ([8.5](08-exports.md#85-darwin-core-archive-with-eml)).
- Graphical end-to-end tests of the Workbench; the maintainer tests the demonstrator path in the running app of a release. The Workbench's state and its Svelte components are not reached by the front-end tests, and coverage of its Rust code is not measured; what they do towards the Engine is covered by the integration scripts of [9.2](#92-tests).
- Tests with researchers (usability) – part of the funded development ([9.7](#97-tests-with-researchers-and-case-study)).
- Measured limits and performance ([9.6](#96-limits-and-performance)).
- macOS packages of the Workbench ([4.9](04-architecture.md#49-distribution) (5)).
