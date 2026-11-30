# 2. Principles and invariants

The invariants in this chapter hold for every version of FAIRmorph, including proofs of concept. A feature that cannot meet them is not shipped. A rule that the current version does not yet meet is marked *Planned*, and the gap is named.

## 2.1 Local and offline

1. All processing MUST run on the user's computer. Processing MUST NOT require an account, a server or a network connection.
2. FAIRmorph MUST NOT send telemetry and MUST NOT check for updates on its own.
3. Network access MAY happen only on explicit user action and only through the Engine. Retrieved data are treated like an import: stored unchanged, checksummed, with source and retrieval time recorded.
4. The Workbench web view MUST NOT load remote content; a Content Security Policy enforces this.

## 2.2 Original data are immutable

1. Imported files MUST be stored byte for byte. Their identity is the SHA-256 hash of the unchanged bytes.
2. FAIRmorph MUST NOT modify, re-encode or tag original files. Identical content is stored once; each import of it is recorded as a separate import occurrence (*Planned*, [5.5](05-lifecycles.md#55-import) (1)).
3. Everything FAIRmorph derives – tables, metadata, reports, exports – is stored separately from the originals.

## 2.3 People decide meaning

1. The scientific meaning of a field (what is counted or measured, unit, missing values, meaning of zero, mapping to a target concept) MUST be confirmed by a person before any step that depends on it.
2. Suggestions – from documentation, codebooks, schema detection or AI assistance – MUST be recorded with their origin and MUST NOT count as confirmation.
3. An unresolved meaning MAY be stored as unresolved. It blocks only the steps that depend on it; technical import and unrelated steps continue.
4. If an approved configuration is applied to new source files that contain fields or values not covered by the confirmed definitions, the Engine MUST stop and ask for approval of only what is new. It MUST NOT extend or reinterpret earlier decisions silently.

## 2.4 Missing is not zero

1. Missing, empty, not applicable, unknown and an explicit numerical `0` are distinct and MUST NOT be converted into each other implicitly.
2. Any conversion between them MUST be a confirmed, recorded rule.

## 2.5 Declarative, versioned rules

1. Processing rules MUST be declarative and limited to an allowlisted set of operations. FAIRmorph MUST NOT execute user-supplied code.
2. Every rule, field definition, mapping and approval is stored as an immutable revision. Changes create new revisions; history is never overwritten.

## 2.6 Reproducible, immutable runs

1. A RUN MUST record exactly which source objects, field-definition revisions, rules, mappings and Engine version it used.
2. A completed RUN MUST NOT change. New source data or new decisions produce a new RUN.
3. Verification MUST be able to show that a RUN still matches its recorded inputs and outputs.
4. FAIRmorph does not promise byte-identical results across platforms unless this is tested and stated.

## 2.7 Separate lifecycles

Import, RUN and export are separate steps. An import never runs processing. A RUN never changes originals. An export reads one completed RUN and never changes it; one RUN can feed several exports.

## 2.8 Standards first

1. FAIRmorph builds on existing standards – Frictionless Data Package and Table Schema, Darwin Core Archive and Darwin Core Data Package with the Humboldt Extension, EML, GeoJSON, JSON-RPC – and does not invent competing formats.
2. The internal model is independent of any single standard. Standards are reached through explicit, approved export mappings. A question is answered once; every export is derived from the same confirmed decisions. Supporting a new standard adds an export mapping, not new questions.
3. An export MUST be presented as valid for a standard only if it has been validated against that standard. Validity in one standard says nothing about another.
4. Field definitions reuse existing vocabularies – types and missing values as in Table Schema, attribute descriptions as in EML, units from a standard unit vocabulary, variable descriptions following the I-ADOPT framework, survey scope and effort following the Humboldt Extension. FAIRmorph adds only what these do not cover, such as the meaning of zero, the counting unit and the handling of repeat counts. References to vocabulary terms are confirmed like every other property of a field definition, and FAIRmorph publishes no vocabulary of its own ([5.13](05-lifecycles.md#513-vocabulary-references)).

## 2.9 Problems are kept, not hidden

1. Values that cannot be processed under the approved rules MUST be kept unchanged and reported with their source location.
2. FAIRmorph MUST NOT correct data automatically based on validation findings. A person MAY correct a single located value; such a correction is a confirmed, recorded decision and every corrected value is a recorded change ([5.11](05-lifecycles.md#511-manual-corrections)).
3. Data problems and system failures (storage, protocol, crash) are reported as different error classes ([4.2](04-architecture.md#42-process-model-and-protocol)). *Planned* with the JSON-RPC 2.0 protocol: today the Engine reports a missing confirmation with its own code (`approval_required`); every other failure carries only a message.

## 2.10 Evidence means what it says

Checksums and verification prove integrity: the data are unchanged and the recorded steps were applied. They do not prove that an interpretation is scientifically correct. FAIRmorph MUST NOT present integrity evidence as scientific approval.

## 2.11 Every change is traceable

1. Every RUN MUST produce an audit. It records, per rule and field, how many values were read, changed, passed through unchanged and rejected, and how many records a rule left out.
2. Every value a RUN changes MUST be recorded individually with its source location (source object, row, column), the rule and its revision, and the value before and after. A value is changed when the result differs from the source value, including any conversion between missing and a value ([2.4](#24-missing-is-not-zero)): an empty source cell that appears as `0` in a result always has an audit entry naming the rule that produced it.
3. Every value a rule cannot process, and every validation finding, MUST be recorded individually with its source location, the rule or check, and the unchanged original value ([2.9](#29-problems-are-kept-not-hidden)).
4. Values passed through unchanged get no individual entry, also when an operator only moves, reshapes or renames them. They are reproducible from the pinned originals and the declarative rules ([2.6](#26-reproducible-immutable-runs)).
5. The audit is part of the RUN: machine-readable, immutable and covered by its verification. A text log is not an audit.
6. Test reports for people are derived from the audit. They separate the quality of the source data, the rules applied, the values that could not be processed and open findings, and state how they count (for example events versus distinct records).
7. The audit stays with its RUN. An export references the RUN it was produced from and, where the target format provides for it, summarises the processing steps in human-readable form, such as the EML `methods` section. Standard export formats carry no audit.

## 2.12 Dataset knowledge is input, not product

1. Engine and Workbench MUST NOT contain rules, defaults, contracts, checks or texts specific to a dataset.
2. Documentation, statements, processing scripts and known problems of a dataset are input. A person reads them and turns them into confirmed decisions ([2.3](#23-people-decide-meaning)); they never act as rules on their own.
3. Example projects ship their data, documentation and prepared configuration as example content, separate from the product.
4. Validations use statements from a dataset's documentation as assumptions against which FAIRmorph's results are checked. Such assumptions live in the validation repository, not in the product.

## 2.13 Decisions describe the data

1. A confirmed field definition records what the field holds: meaning (what is measured or counted), data type, unit or counting unit, missing values and their meaning, the meaning of zero, and the limits the user accepts as valid (minimum, maximum, allowed categories, pattern, required, unique). It also records who confirmed it, when, and on what basis, including the origin of any suggestion ([2.3](#23-people-decide-meaning)).
2. A limit describes what is valid; it does not change data. A value outside a confirmed limit is kept unchanged and recorded as a finding ([2.9](#29-problems-are-kept-not-hidden), [2.11](#211-every-change-is-traceable)).
3. Every transformation rule states in readable form what it does and why, and references the field-definition revisions it depends on.
4. Field definitions, limits, rules and mappings form the configuration that a RUN pins ([2.6](#26-reproducible-immutable-runs)). They are stored in an open, documented format that people can read without FAIRmorph.
5. Exports take their descriptive metadata from these confirmed decisions, the recorded state of the source data and the audit – for example field descriptions, types, constraints and missing values in Table Schema; definitions, units, missing-value codes with explanations, bounds and enumerated domains in the EML attribute list; and the applied rules in EML `methods`. An export MUST NOT state a meaning that no confirmed decision supports. It names the FAIRmorph version that produced the RUN and states each confirmation with its revision and time; who confirmed a decision is recorded in the project, not in an export.
