# 5. Lifecycles

In the order of use: files are imported ([5.5](#55-import)); a rule file holds the decisions about them ([5.1](#51-rule-file), [5.2](#52-field-definitions)); people confirm them ([5.3](#53-confirmation)); a RUN applies them and records the audit ([5.4](#54-run-and-audit)); test reports show the result to people ([5.6](#56-test-reports)); exports derive standard formats from one RUN ([5.7](#57-export)); re-application runs the same confirmed decisions on other files ([5.8](#58-re-application)).

## 5.1 Rule file

1. All decisions a RUN depends on – field definitions, limits, transformation rules and mappings – are stored in one **rule file** per configuration revision ([2.13](02-principles.md#213-decisions-describe-the-data) (4)). It is a JSON document (`schema_version: fairmorph.rules/1`), validated by the Engine contract `rules.schema.json`.
2. The rule file is the authoritative record. The Engine stores it content-addressed under `configurations/rules/<sha256>.json`, where the SHA-256 is computed over its canonical JSON. A stored rule file MUST NOT change. Every change produces a new rule file that names its predecessor (`parent_sha256`).
3. The catalogue holds an index of rule files, the confirmations ([5.3](#53-confirmation)) and the bindings ([5.5](#55-import) (4)); `project.json` names the selected rule file. Neither holds a second copy of field definitions or rules.
4. Only the Engine writes rule files. The Workbench and other clients send the intended change; the Engine validates it, writes the new revision and returns its SHA-256.
5. A rule file contains:
   - `resources`: the named inputs and the format of each. Which imported file an input reads is not part of the rule file; it is a binding in the project ([5.5](#55-import) (4); *Planned*, see there);
   - `fields`: field definitions ([5.2](#52-field-definitions));
   - `steps`: transformation rules using only the allowlisted operators ([2.5](02-principles.md#25-declarative-versioned-rules)). Every step has a readable `purpose` and lists the fields it depends on in `uses` ([2.13](02-principles.md#213-decisions-describe-the-data) (3));
   - `outputs`: the tables a RUN publishes;
   - `mappings`: export mappings from published tables to the terms of a standard, such as Darwin Core ([2.8](02-principles.md#28-standards-first) (2)). A mapping only names which column holds which term. A value computed from the data, such as an identifier or a reshaped table, is produced by a step. A term that expresses a confirmed meaning in the vocabulary of the standard – for example Darwin Core `occurrenceStatus = absent` for a zero count whose meaning of zero is `absence` – is set by the export from the confirmed definition of the field the value comes from; neither a step nor the mapping restates that meaning. If the values of a column come from fields with different or unknown meanings, the export sets no such term for them and says so in its result.

   Field definitions exist only in rule files; there is no second field-definition mechanism.
6. Example projects ship a prepared rule file as example content ([2.12](02-principles.md#212-dataset-knowledge-is-input-not-product)). It is imported like any other rule file and needs confirmation before use.

## 5.2 Field definitions

1. A field definition is a Table Schema field descriptor with an extension object `fairmorph` ([2.8](02-principles.md#28-standards-first) (4)). It is identified by its resource and its column name (`<resource>/<name>`).
2. From Table Schema: `name`, `type`, `description` (what the field holds), `constraints` (`required`, `unique`, `minimum`, `maximum`, `enum`, `pattern`) and `missingValues`.
3. In `fairmorph`: counting unit or unit, meaning of zero, the meaning of each missing-value token, the basis of the definition and, if the definition started from a suggestion, the suggestion's origin ([2.3](02-principles.md#23-people-decide-meaning) (2)). The meaning of zero (`zero_meaning`) is one of:
   - `measured_value` – zero is a measured or computed value like any other and says nothing about occurrence, like 0 mm of rain, 0 °C or 0 days;
   - `absence` – the field counts what occurs (organisms, objects), and zero means that a count was made and none were found in what was surveyed. It does not claim that none were there: what occurs may be missed;
   - `not_applicable` – the field cannot hold a meaningful zero, such as an identifier, a date or a category;
   - `unknown` – the meaning of zero is not known;
   - `other` – a meaning explained in the basis.

   The value `0` is never changed by its meaning. Only `absence` lets an export state that something was absent ([2.13](02-principles.md#213-decisions-describe-the-data) (5)).

   A field definition MAY also hold **conversions** (`conversions`): a source token, such as the empty cell, with the value it stands for and the meaning that justifies it – for example an empty cell that means "no pups present" and is read as `0` ([2.4](02-principles.md#24-missing-is-not-zero) (2)). A token is either a missing-value token or a converted token, never both. The converted value is of the field's type and is checked against its limits like any other value. A conversion is part of the field revision; it is confirmed with the field and applied only in that revision. Today conversions are supported for number fields (`integer`, `number`).
4. The **field revision** is the SHA-256 of the canonical field definition. A field that is unchanged in a new rule file keeps its revision.
5. A field definition MAY be incomplete and marked `unresolved`. It cannot be confirmed in that state.
6. To prepare the questions about a field, the Engine reports facts about its source column – the number of cells, empty cells, cells holding zero and sample values. It offers no suggested answer ([2.3](02-principles.md#23-people-decide-meaning)).
7. An answer is recorded as a new rule file revision in which one field definition is added or replaced ([5.1](#51-rule-file) (2), (4)). The rule set revision and the other field revisions are unchanged and keep their confirmations ([5.3](#53-confirmation) (2)).

## 5.3 Confirmation

1. A confirmation records that a named person accepts one **field revision** or one **rule set revision**, with the time of the decision. The rule set revision is the SHA-256 of the rule file without its fields, title and parent reference: the resource declarations, steps, outputs and mappings. Bindings to imported files are not part of it, so binding other files does not change it ([5.8](#58-re-application); *Planned*, see [5.5](#55-import) (4)). Confirmations are append-only catalogue records: the Engine only adds them. *Planned*: the catalogue refuses to change or delete a confirmation, as it already does for dataset description revisions and their approvals.
2. A confirmation applies to the revision, not to the rule file. It therefore remains valid in later rule files that contain the same revision: changing the answer for one field requires confirming only that field again; adding or changing a step requires confirming the rule set again.
3. Confirming the rule file as a whole confirms its rule set revision and every field revision it contains that is not `unresolved`.
4. Before a RUN, the Engine checks that the rule set and every field used by a step are confirmed in their current revisions. Otherwise it stops with *approval required* and names what is unconfirmed. Fields no step uses do not block the RUN; the audit reports them as unconfirmed.
5. Only confirmed field definitions are applied to the data ([5.4](#54-run-and-audit)). A RUN records the confirmations it relied on.

## 5.4 RUN and audit

1. A RUN reads the source objects bound to the rule file's resources ([5.5](#55-import) (4)) and applies the confirmed field definitions to the original cells before the steps:
   - values equal to a field's missing-value token are read as missing; this is not a change;
   - values equal to a converted token are read as the value of the conversion ([5.2](#52-field-definitions) (3)); this is a change, and the audit records each such cell with the field and its revision as the rule, the original cell and the converted value;
   - other values are converted to the field's type. A value that cannot be converted is **rejected**: the result holds it as missing, and the audit records it with its original value;
   - converted values outside a constraint are kept unchanged and recorded as **findings** ([2.13](02-principles.md#213-decisions-describe-the-data) (2)).
2. Columns without a field definition are read as text, unchanged: no type is inferred and nothing is checked. An empty cell is missing, as by the Table Schema default. From the MVP on, every column has a field definition ([5.5](#55-import) (5)).
3. The audit consists of two artefacts in `runs/<run-id>/audit/`, both covered by the RUN manifest and its verification ([2.11](02-principles.md#211-every-change-is-traceable)). Both are Engine contracts ([7. Contracts](07-contracts.md)):
   - `values.parquet` – one row per changed value, rejected value and finding: kind, rule or check and its revision, source object, source row, source column, value before and value after. Before and after are encoded so that missing stays distinct from every value, including `0`. Its columns are described by a Table Schema (`fairmorph.run-values/1`);
   - `summary.json` (`fairmorph.run-summary/1`, JSON Schema) – the RUN's rule file and rule set revision, the bound source objects, per field the values read, missing, changed, valid (for numbers also the zeros), rejected and findings and whether the field was confirmed, per step the rows in and out, the records left out and the values changed, the published tables with their rows and columns, and per published table and column the source field its values come from, or – after wide-to-long reshaping – the column that names the source field of each value.

   `summary.json` is the machine-readable result of a RUN. A pipeline that uses the Engine without the Workbench reads it instead of parsing a report. The RUN writes no second summary.
4. The source location is the source object (SHA-256), the row number in the source file (the header is row 1) and the column name in the source file. It is carried through every operator, including joins and wide-to-long reshaping, so that a value changed by a later step is still located in the original file.

   A value that a step computes from one source column, such as an identifier formed from a column and a fixed suffix, is compared with that column's value and recorded as changed where it differs. A value that a step builds from two or more columns or from fixed values only, such as a composite identifier or a fixed term, has no single source value and is not a change: `summary.json` counts it for its step, and the step's `purpose` says what it holds. *Planned*: an audit entry kind for built values with the source locations of every column they come from.
5. Output tables contain the result values only; location data are not part of them.
6. A RUN never changes after it is completed. A new answer or confirmation leads to a new RUN; earlier RUNs and their audits stay as they are. The project lists its RUNs with the rule file, the rule set revision, the field revisions and the source objects each one relied on, so that RUNs made with different answers or different files can be told apart. Today the list (`list-runs`) names the rule file and the revisions; the source objects of a RUN are shown with the RUN (`show-run`), in the list they are *Planned*.
7. An export that sets a term from a confirmed meaning ([5.1](#51-rule-file) (5)) finds the source field of each value through the column origins in `summary.json`. It sets the term only for values from fields whose confirmed definition supports it, and states in its result for how many values it set the term, from which fields, and for how many it did not.

## 5.5 Import

1. An import stores one file byte for byte in the object store ([2.2](02-principles.md#22-original-data-are-immutable)) and writes one **import record** (`fairmorph.import/1`) to `imports/<import-id>/manifest.json`: a technical import identifier, the original file name, the SHA-256 and size of the bytes, the object path and the time of the import. Every import is its own record, also when the same content is imported again; the object is stored once. The folder the file came from is not recorded: such paths often contain personal names, and a project folder is meant to be passed on. *Planned* with the import of the MVP: today the import identifier is the import's role (the resource name) with the SHA-256 (`<role>-<sha256>`), the record holds the role and no size or time, and importing the same content under the same role again creates no new record.
2. An import interprets nothing. It reads no types, assigns no meaning, binds the file to no resource and runs no processing ([2.7](02-principles.md#27-separate-lifecycles)). It accepts only regular files, not symbolic links, and checks that the stored copy has the SHA-256 of the source.
3. The format of a file is declared by the resource it is bound to ([5.1](#51-rule-file) (5)); the Engine does not detect it.
   - **CSV**: UTF-8 (a byte order mark is allowed), comma as separator, quoting as in RFC 4180, a header row (row 1) with unique column names, and the same number of cells in every row. Other dialects are declared with the CSV dialect of the Data Package standard; they are *Planned*.
   - **Parquet**: columns and types as stored. Field definitions are supported for CSV resources.
   - **Excel** and **image metadata** (capture time, location) are MVP formats and *Planned*. The table FAIRmorph reads from them is derived from the stored original, which stays as imported.

   The structure of a file is checked when a rule file first reads it – when a field is inspected ([5.2](#52-field-definitions) (6)) or in a RUN. A file that does not meet it is a **data** error naming the row; the stored original and the project stay unchanged.
4. A **binding** assigns an import to a resource of a rule file. It is an explicit action of the user and a project record, not part of the rule file. A new binding replaces the previous one for that resource; earlier bindings stay recorded. A binding is not a decision about meaning and needs no confirmation: it does not change the rule file, the rule set revision or any field revision ([5.3](#53-confirmation) (1)). A RUN pins the bound source objects in its input snapshot ([5.4](#54-run-and-audit)). *Planned* with the import of the MVP: today each resource of the rule file names its import (`resource_id`), which a client writes before registering the rule file. The rule set revision therefore depends on the bound imports, and binding other files needs a new confirmation of the rule set.
5. Until the MVP, columns without a field definition are read as text and passed through unchanged ([5.4](#54-run-and-audit) (2)). From the MVP on, every column of a bound source MUST have a field definition with a description; a definition MAY still be `unresolved` ([5.2](#52-field-definitions) (5)). A RUN that finds a column without a field definition stops with *approval required* and names the column ([5.8](#58-re-application) (3)).
6. Data retrieved over the network on explicit user action ([2.1](02-principles.md#21-local-and-offline) (3)) are imported like a file; the import record additionally names the source and the time of retrieval. *Planned.*
7. Project verification checks every import record against its stored object ([4.6](04-architecture.md#46-integrity-recovery-and-backup) (4)). *Planned* with the import record of (1): it also detects an import in the catalogue whose import record is missing; today verification does not notice a removed import record.

## 5.6 Test reports

1. A test report presents one RUN to people. It is derived only from the RUN's audit (`summary.json`, `values.parquet`), its snapshots and the import records, and states nothing these do not contain. It is not a separate artefact of the RUN: the same RUN always gives the same report. Programs read `summary.json` ([5.4](#54-run-and-audit) (3)).
2. A test report has these parts ([2.11](02-principles.md#211-every-change-is-traceable) (6)):
   - **RUN** – the RUN identifier, the Engine version, the rule file and rule set revision, every field revision with the time of its confirmation, and the result of the RUN's verification;
   - **source data** – per bound source the file name, SHA-256 and number of rows; per field the cells read, missing, valid and, for numbers, zero, and whether the field was confirmed in the revision used; columns without a field definition;
   - **rules applied** – per step its purpose as written in the rule file, the rows in and out, the records left out and the values changed; per field the conversions applied and how many cells each converted;
   - **values not processed** – the rejected values per field;
   - **findings** – the values outside a confirmed limit, per field and limit.
3. Every count states what it counts – cells, rows of a table, records, events. A step's row counts are rows of its output table, not records of the source. Every count of changed values, rejected values and findings leads to the individual entries with file, row, column and the values before and after.
4. A test report states the result in plain words, for example how many zeros were kept as zero and how many empty cells were kept as missing. It does not judge findings and proposes no correction ([2.9](02-principles.md#29-problems-are-kept-not-hidden)). It presents verification as evidence of integrity, not of scientific correctness ([2.10](02-principles.md#210-evidence-means-what-it-says)). Because it stays in the project, it MAY name the person who confirmed a decision; an export does not ([5.7](#57-export) (6)).
5. *Planned*: saving a test report as a document to pass on, filtering and paging large audits, and comparing two RUNs.
6. *Partial* in the demonstrator: the Workbench shows the parts above in its result and audit view ([1.4](01-overview.md#14-scope), step 7), and every count leads to the list of all entries, not yet to the entries of that one count. Not shown yet: the RUN identifier and the Engine version that made the RUN; per source the SHA-256 and the number of rows; the columns without a field definition, which `summary.json` does not list yet; findings per limit rather than per field.

## 5.7 Export

1. An export reads one completed RUN and writes one package in a target format to `exports/<export-id>/package/`, together with an **export manifest** (`fairmorph.export/1`): the export identifier, the format profile and its version, the source RUN, the SHA-256 of the RUN manifest, the revision of the dataset description if one is used, the time, and every artefact with its size and SHA-256. Exports are written to a staging location and published atomically like RUNs ([4.6](04-architecture.md#46-integrity-recovery-and-backup) (2)). An export never changes its RUN, and a published export never changes; one RUN can feed several exports ([2.7](02-principles.md#27-separate-lifecycles)).
2. Before exporting, the Engine verifies the RUN ([2.6](02-principles.md#26-reproducible-immutable-runs) (3)). A RUN that cannot be verified is not exported.
3. An export uses only these inputs:
   - the RUN's published tables;
   - the RUN's rule file as pinned in the RUN, including its export mappings ([5.1](#51-rule-file) (5));
   - the field definitions in the revisions the RUN relied on, and their confirmations;
   - the RUN's audit summary, including the column origins ([5.4](#54-run-and-audit) (3));
   - for formats with dataset-level metadata, one approved revision of the **dataset description** (title, creators, abstract, licence, language).

   It uses nothing else – no later rule file, no source file outside the RUN. The dataset description is an input of the export, not of the RUN: it can be written and approved after the RUN, and a changed description leads to a new export, not to a new RUN. Its revisions are append-only and approved by a named person, like a confirmation ([5.3](#53-confirmation)).
4. *Planned* ([8.4](08-exports.md#84-frictionless-data-package)): for a published column whose column origin names exactly one source field, the export takes the description, type, unit, missing values with their meaning and the limits from that field's confirmed definition, as far as the target format holds them – for example a Table Schema field or an EML attribute ([2.13](02-principles.md#213-decisions-describe-the-data) (5)). For a column whose values come from several fields or from an unknown origin, it states only name and type; it never merges definitions or guesses one.
5. Terms that express a confirmed meaning in the vocabulary of a standard are set as described in [5.1](#51-rule-file) (5) and [5.4](#54-run-and-audit) (7).
6. Where the target format provides for it, such as the EML `methods` section, the export summarises the processing in readable form: the RUN, the FAIRmorph Engine with version and licence, the rule file and rule set revision, every confirmed field with its revision, the time of its confirmation and its counts, every conversion, every step with its purpose, the terms set from confirmed meanings with their counts, and the audit totals. It names no confirming person and carries no audit ([2.11](02-principles.md#211-every-change-is-traceable) (7), [2.13](02-principles.md#213-decisions-describe-the-data) (5)).
7. The result of an export states which checks were made against which schemas or tools, and which were not (*Planned*: today it lists only the checks made, [8.2](08-exports.md#82-rules-for-every-format) (7)). An export is presented as valid for a standard only after it has been validated against it ([2.8](02-principles.md#28-standards-first) (3)). An export that fails a check is not published.
8. The result names the export, its artefacts with their SHA-256, the tables with their rows and the terms set from confirmed meanings. For the Data Package the tables with their rows are *Planned*; its result names the artefacts. Saving an export elsewhere copies the artefact; the export in the project stays the reference.
9. Formats: Frictionless Data Package, Darwin Core Archive with EML, Darwin Core Data Package with the Humboldt Extension and GeoJSON ([1.4](01-overview.md#14-scope)). Their contents, derived terms and checks are defined in [8. Exports](08-exports.md), with the depth implemented today.

## 5.8 Re-application

*Planned for the funded development; not part of the demonstrator ([1.4](01-overview.md#14-scope)).*

1. Re-application runs a confirmed rule file on other source files of the same kind – for example the next survey season of the same monitoring. It is no separate mechanism: the user imports the new files, binds them to the rule file's resources ([5.5](#55-import) (4)) and starts a new RUN.
2. Because bindings are not part of the rule set revision, the rule set and the field revisions stay the same and keep their confirmations ([5.3](#53-confirmation) (2)). Nothing that is already confirmed is asked again.
3. New fields stop the RUN ([2.3](02-principles.md#23-people-decide-meaning) (4)):
   - a column without a field definition stops the RUN with *approval required* and is named. The user adds its definition as a new rule file revision ([5.2](#52-field-definitions) (7)) and confirms only that field;
   - a defined column that the new source lacks is a **data** error naming the column.
4. New values do not stop the RUN. A value that the confirmed definition does not cover is handled as in every RUN ([5.4](#54-run-and-audit) (1)): a value that cannot be read as the field's type and is neither a missing-value token nor a converted token is rejected; a value outside a confirmed limit is a finding. Both are kept in the audit with their source location and shown in the test report ([5.6](#56-test-reports)). The Engine never gives them a meaning the user has not confirmed: it adds no missing-value token, conversion, category or limit on its own. To give such values a meaning, the user revises the field and runs again.
5. Earlier RUNs stay unchanged. The RUN list shows the source objects each RUN used ([5.4](#54-run-and-audit) (6)).
6. Binding several imports to one resource, for example to append a season to earlier ones, is not specified in v0.1.
