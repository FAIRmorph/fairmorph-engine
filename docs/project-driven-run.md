# Project-driven RUNs

This guide explains how a project selects, confirms and runs a rule file; the [user guide](USER-GUIDE.md) shows a complete example. Data processing executes locally inside a project with imported, SHA-256-pinned original inputs.

## 1. How a project-driven run works

```text
Original source file(s)
       |
       v
import-resource -> immutable source objects and resource IDs
       |
       v
rule file -> register-rules -> content-addressed rule file SHA-256
       |
       +-- confirm-rules: rule set revision and field revisions
       |
       v
select-rules -> run -> immutable RUN/2
                                      |
                                      v
                                verify-project
```

The active selected rule file belongs to the **project**, not an arbitrary runtime `--config` value. Only explicitly declared, allowlisted operators execute; the Engine runs no user code.

## 2. Rule file, confirmations and RUN evidence

A rule file holds every decision a RUN depends on: resource bindings, field definitions (type, limits, missing values, meaning) and declarative steps. Field definitions exist only in rule files. A changed answer about a field is a new rule file revision that names its predecessor (`parent_sha256`); the field gets a new revision and needs a new confirmation, while unchanged fields and the rule set keep theirs.

`run` stops with `code: approval_required` while the rule set or a field used by a step is unconfirmed, and names what is missing. Only confirmed field definitions are applied to the data.

For each completed RUN/2 the Engine records:

- `runs/<run-id>/manifest.json`: immutable output declarations, SHA-256 digests and integrity evidence.
- `runs/<run-id>/inputs.snapshot.json`: pinned source objects, the confirmations the RUN relied on and, if approved, the dataset metadata revision; `configuration.snapshot.json`: the rule file.
- `runs/<run-id>/outputs/*.parquet`: named output tables.
- `runs/<run-id>/audit/values.parquet`: every changed value, rejected value and finding with source object, source row and source column.
- `runs/<run-id>/audit/summary.json`: counts per field and per step, the published outputs and the source column of each output column.

A new RUN never changes an earlier one: after a changed answer, the earlier RUN and its audit stay as they were. `list-runs` shows every RUN with the rule file and the field revisions it used.

## 3. Answer the questions about a field

A prepared rule file can name a field whose definition is still open (`fairmorph.status = unresolved`). A step that uses it cannot run: the field cannot be confirmed in that state, so `run` stops with `approval_required`.

1. `inspect-field --rules-sha256 RULES --field counts/pup_count` reports what the source column holds: number of cells, empty cells, cells holding zero and sample values. It offers no suggested answer.
2. Write the answer as a field definition – type, limits, missing-value tokens and their meaning, what is counted and what zero means – to a JSON file and call `revise-field --rules-sha256 RULES --definition FILE`. The Engine writes a new rule file with `parent_sha256 = RULES` and returns its SHA-256. The earlier rule file is unchanged.
3. Confirm the changed field with `confirm-rules --rules-sha256 NEW --confirmed-by NAME --field counts/pup_count`, select the new rule file with `select-rules` and run.

An empty cell is missing by default (`missingValues: [""]`). If the answer is that an empty cell stands for a value – for example "no pups present", read as `0` – the definition leaves `""` out of `missingValues` and names it in `fairmorph.conversions`: `{"": {"value": 0, "meaning": "No pups present"}}`. The next RUN converts exactly those cells and records each one in the audit with file, row and column, empty before and `0` after.

Changing the answer again repeats steps 2 and 3. Each answer is a separate field revision; every RUN records the rule file and the confirmations it used.

## 4. Dataset metadata

The dataset metadata used for EML – title, creators, contacts, abstract, language and licence – is revisioned separately with `stage-dataset-metadata`, `approve-dataset-metadata` and `show-dataset-metadata`. Staging and approval are intentionally separate; the Workbench cannot infer an approval from an edited field. A RUN pins the approved revision current at its start; an export uses the revision approved at export time and records it in its export manifest.

## 5. Interpret and troubleshoot a RUN

A `verified` status establishes the configured integrity checks: source identity, expected artifact hashes, confirmations and recorded configuration. It does **not** establish that the scientific interpretation is correct or authorized for publication.

If a project was interrupted, use [RUN recovery](RUN-RECOVERY.md); do not delete immutable source objects or completed RUNs. For an independently checked real-data example—including an explicit explanation of which work was generic Engine code versus dataset-specific test export code—see [CS-PHOC independent validation](https://github.com/FAIRmorph/fairmorph-validations/blob/main/docs/CS-PHOC-REPRODUCTION-AND-RESULTS.md).

The FAIRmorph Workbench is a separate application and is **not** a prerequisite for these CLI operations.
