# 6. Domain model

The domain model names the kinds of ecological records that confirmed decisions describe – survey events, occurrences, measurements – so that every export is derived from the same decisions ([2.8](02-principles.md#28-standards-first) (2)). It is built in the funded development; what the demonstrator shows of it today is stated in [6.5](#65-demonstrated-today). Questions it leaves open are listed in [6.6](#66-open-questions) with the milestone in which they are decided.

## 6.1 Approach

1. The domain model is a description of the published tables of a RUN, not a separate store. It adds to the rule file what each published table holds and how its records relate. There is no entity store and no second set of field definitions ([5.1](05-lifecycles.md#51-rule-file) (5)).
2. The record types are FAIRmorph concepts. Each names the Darwin Core class it corresponds to, but the model does not depend on one standard; every standard is reached through a mapping ([8. Exports](08-exports.md)).
3. The model is not bound to one survey type. A survey event without a taxon, a record without coordinates and a survey without occurrences are valid. No field – time, place, taxon, count, unit – is required by the model itself; what a survey needs is asked for that survey ([6.4](#64-answers-record-types-and-standards) (4)).

## 6.2 Record types

| Record type | Holds | Darwin Core class |
|---|---|---|
| **Survey event** | One survey or sampling at a place and a time, with its protocol, its scope and its effort. It may belong to a parent event; the hierarchy has no cycles. | `Event` |
| **Occurrence** | An organism or a group of organisms recorded at a survey event: present, or absent where the confirmed decisions support it ([6.4](#64-answers-record-types-and-standards) (2)). | `Occurrence` |
| **Measurement or fact** | A value of a property of a survey event or an occurrence, with its unit and method. | `MeasurementOrFact` |

Media – images with their capture time and location – become a record type with the import of image metadata ([5.5](05-lifecycles.md#55-import) (9)). Samples and material entities are backlog ([1.4](01-overview.md#14-scope)).

## 6.3 Identity and relations

1. Record identifiers are columns of published tables. A step builds them from source columns or literals ([5.1](05-lifecycles.md#51-rule-file) (5)); FAIRmorph never invents one. An identifier is unique within its record type, and the export checks this. Record identifiers are attributes of the data and distinct from FAIRmorph's technical identifiers ([4.5](04-architecture.md#45-identity)).
2. A relation is a column that holds the identifier of a record of another type: an occurrence refers to its survey event, a measurement to its survey event or occurrence, a survey event to its parent event. Declared steps build these columns; they are confirmed with the rule set revision ([5.3](05-lifecycles.md#53-confirmation)). The export checks that every reference names an existing record and that event hierarchies have no cycles.
3. There is no separate record of relation statements. Relations that no column holds, such as an image assigned to a survey event by hand, are an open question ([6.6](#66-open-questions)).

## 6.4 Answers, record types and standards

1. Which record type a published table holds, and how its columns map to the terms of a standard, follows from the confirmed field definitions and the description of the survey. FAIRmorph shows the result as readable statements, and the user confirms it with the rule set. A question is answered once; a new standard adds a mapping, not new questions ([2.8](02-principles.md#28-standards-first) (2)).
2. A term that expresses a meaning is set only where a confirmed decision supports it. A count gives `individualCount` only if its counting unit is individuals; a zero gives `occurrenceStatus = absent` only if its confirmed meaning is `absence` ([5.1](05-lifecycles.md#51-rule-file) (5), [5.2](05-lifecycles.md#52-field-definitions) (3)). A column named "count" yields no such term on its own.
3. Survey scope (target taxa, area, time), effort and reported absences are described on the survey event, following the Humboldt Extension to Darwin Core ([2.8](02-principles.md#28-standards-first) (4)).
4. A small set of generic survey types – for example count census, presence/absence survey, transect and camera trap – determines which questions are asked and which record types are proposed. Survey types are product content because they are not specific to a dataset ([2.12](02-principles.md#212-dataset-knowledge-is-input-not-product) (1)).

## 6.5 Demonstrated today

*Partial.* In the demonstrator, the record types are given by the export mapping of the prepared example rule file, not derived from answers: survey events at each census location are the Darwin Core `Event` core, the counts are the `Occurrence` extension. Steps build the identifiers and the reference from each occurrence to its event; the export checks that event identifiers are unique and that every occurrence refers to an event, and it sets `occurrenceStatus` from the confirmed meaning of zero. Life stage and sex are built by steps from the source column names, and the counting unit is not yet checked before a count is written as `individualCount` ([8.3](08-exports.md#83-terms-from-confirmed-meanings)). Measurements, parent events, uniqueness checks of occurrence identifiers, survey scope and effort, survey types and derived mappings are *Planned*.

## 6.6 Open questions

These are decided in the funded development, with the people who use FAIRmorph and on at least two datasets of different survey types. Scientific meaning is decided by people ([2.3](02-principles.md#23-people-decide-meaning)).

| Question | Decided with |
|---|---|
| Media: are images related to survey events through their metadata (time, location), by hand, or both – and how is a relation confirmed? | June – import of image metadata |
| Which properties a field definition holds beyond [5.2](05-lifecycles.md#52-field-definitions): variable description (I-ADOPT), unit vocabulary, counting method, repeat counts, aggregation level | July – field-semantics dialog |
| When is a count an occurrence with `individualCount`, and when a measurement of an event? | July – field-semantics dialog; September – exports |
| Absence: is the confirmed meaning of zero enough, or must the survey event also state its scope (target taxa, reported absences) before an export states `absent`? | July – field-semantics dialog; September – exports |
| Which survey types the MVP offers, and the survey type of the second dataset | October – tests with researchers and the second dataset |
| Excel: can formatting carry meaning that a question must capture – a colour that marks uncertain values, a comment on a cell – and how is it expressed without changing the original ([5.5](05-lifecycles.md#55-import) (8))? | June – Excel import |
| Time: how is the time zone of a date-time stated, and the offset of a camera clock – as part of the field definition, or as a conversion or step with its own audit ([5.5](05-lifecycles.md#55-import) (8), (9))? | June – import of image metadata |
| Image metadata: which tags beyond capture time and position matter (trigger, sequence and temperature of camera traps), and what a position of 0°/0° or without a fix means by default in the dialog ([5.5](05-lifecycles.md#55-import) (9)) | June – import of image metadata; October – second dataset |
| Several files: when two rows in different parts are the same record, a repeat count or two records – and which question decides it ([5.5](05-lifecycles.md#55-import) (11)) | June – datasets in several files |
| Which questions the guided dialog asks per survey type and data type, and in which order ([5.9](05-lifecycles.md#59-guided-dialog) (3)) | July – field-semantics dialog; August and October – usability tests |
| Coordinates: is a coordinate uncertainty (`coordinateUncertaintyInMeters`) asked per dataset, and what does a person state when the reference system is not known ([5.12](05-lifecycles.md#512-geographic-and-metadata-checks))? | July – field-semantics dialog; September – exports |
| Corrections: does an export mark corrected values for reuse – for example in a remarks term – or only count them in the processing summary ([5.11](05-lifecycles.md#511-manual-corrections) (8))? | September – exports |
| Other kinds of data: which time window relates weather or movement records to an observation, and when a record without a partner within the window is a gap rather than a finding ([5.8](05-lifecycles.md#58-re-application) (7)) | October – second dataset |
| Vocabularies: which vocabularies the dialog offers per data type, and whether a reference to a variable is asked for every measured field or only offered ([5.13](05-lifecycles.md#513-vocabulary-references) (1), (3)) | July – field-semantics dialog |
| Units: whether a dataset exported to a portal must have unit references for every measured field, or only where the portal needs them ([5.13](05-lifecycles.md#513-vocabulary-references) (7)) | September – exports; October – tests with researchers |
| Standard terms for FAIRmorph's properties: do the OGC nil reasons express every meaning of a missing value that people state, and which terms express the counting unit and the meanings of zero other than `absence` ([5.13](05-lifecycles.md#513-vocabulary-references) (6))? | July – field-semantics dialog |
| Darwin Core Archive and RO-Crate: does FAIRmorph write a crate around the archive, and do the portals and repositories that receive it keep it ([8.10](08-exports.md#810-ro-crate) (2))? | Second Stage – repositories and community |
