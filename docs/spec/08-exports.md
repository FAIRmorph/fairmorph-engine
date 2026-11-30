# 8. Exports

An export turns one completed RUN into a package in the format of a standard ([5.7](05-lifecycles.md#57-export)). This chapter states, per format, what the package holds, where each part comes from, what is checked and what is not. The lifecycle rules of [5.7](05-lifecycles.md#57-export) apply to every format and are not repeated here.

## 8.1 Formats

| Format | For | Status | Engine command | Checked against |
|---|---|---|---|---|
| Frictionless Data Package (Data Package 2.0) | Reuse; Frictionless tools and the Open Data Editor | *Partial* | `export-package` | – (*Planned*: Frictionless) |
| Darwin Core Archive with EML 2.2.0 | Biodiversity portals that ingest archives, such as GBIF and OBIS through the IPT | *Partial*: an `Event` core with an `Occurrence` extension | `export-dwca` | Darwin Core text guide schema (`meta.xml`), EML 2.2.0 schema (`eml.xml`), archive structure |
| Darwin Core Data Package | Darwin Core as a Data Package ([8.6](#86-darwin-core-data-package)) | *Planned* | – | – |
| Humboldt Extension in the Darwin Core outputs | Survey scope, effort and reported absences ([8.7](#87-humboldt-extension)) | *Planned* | – | – |
| GeoJSON | Locations for GIS tools ([8.8](#88-geojson)) | *Planned* | – | – |
| RO-Crate metadata of a package | Repositories and research data services that read RO-Crate ([8.10](#810-ro-crate)) | Backlog ([1.4](01-overview.md#14-scope)) | – | – (with it: an RO-Crate validator that runs offline) |

The Workbench offers the Darwin Core Archive. The Data Package is available on the command line.

## 8.2 Rules for every format

1. **One set of decisions.** Every format is derived from the same RUN, its rule file with the export mappings, the confirmed field definitions and the audit summary ([5.7](05-lifecycles.md#57-export) (3)). A format adds a mapping, never its own questions ([2.8](02-principles.md#28-standards-first) (2)).
2. **Values as the RUN holds them.** An export writes the values of the published tables. It does not convert, round, fill, reproject or correct them. A missing value stays missing – an empty cell in CSV – and `0` stays `0` ([2.4](02-principles.md#24-missing-is-not-zero)). Every change of a value is made by a RUN and is in its audit.
3. **Export profile.** The export manifest names the profile and its version (`profile_id`, `profile_version`). A profile is FAIRmorph's definition of one format: which tables, which mapping, which terms are derived and which checks run. It fixes the version of the standard it writes. Its version changes when the package it produces changes in structure or meaning. Today: `frictionless-data-package` version 1 (Data Package 2.0) and `darwin-core-archive` version 1 (Darwin Core text guide, EML 2.2.0).
4. **Same inputs, same bytes.** Two exports of the same RUN with the same profile and the same dataset description revision produce identical packages: tables are ordered, archive members carry a fixed time and no export writes the time of export into the package. *Demonstrated* for the Darwin Core Archive; not tested for the Data Package.
5. **No audit, but a reference.** A package carries no audit ([2.11](02-principles.md#211-every-change-is-traceable) (7)). Where the format provides a place for it, it names the RUN and summarises the processing ([5.7](05-lifecycles.md#57-export) (6)); the export manifest in the project names the RUN and the SHA-256 of its manifest.
6. **People.** A package names the creators and contacts of the approved dataset description and no person who confirmed a decision ([2.13](02-principles.md#213-decisions-describe-the-data) (5)).
7. **Checks and result.** Every check of a format runs before the package is published; a package that fails one is not published ([5.7](05-lifecycles.md#57-export) (7)). The result lists the checks that were made. *Planned*: the result also lists the checks of the format that were not made, as this chapter states them.
8. **Nothing leaves the computer.** An export is written into the project. Saving it elsewhere copies it. FAIRmorph uploads nothing and calls no online validator ([2.1](02-principles.md#21-local-and-offline)).

## 8.3 Terms from confirmed meanings

Some terms of a standard state a meaning, not a value: that an organism was absent, which unit a value has, what was counted. Such a term is set by the export from the confirmed definition of the source field of each value, found through the column origins of the RUN ([5.1](05-lifecycles.md#51-rule-file) (5), [5.4](05-lifecycles.md#54-run-and-audit) (7)). A step or a mapping does not restate the meaning. Values from fields with another, an unconfirmed or an unknown meaning get no such term, and the result says for how many values it was set, from which fields, and for how many it was not.

| Term | Set from | Status |
|---|---|---|
| `occurrenceStatus` | `absent` for a count of `0` and `present` for a count above `0`, where the source field of the count mapped to `individualCount` has the confirmed meaning of zero `absence`. If the mapping names a column for `occurrenceStatus`, the export writes that column and derives nothing. | *Demonstrated* |
| `individualCount` | Written only for counts whose source field has individuals as its counting unit; other counting units go to `organismQuantity` with `organismQuantityType`. Today the mapped column is written without checking the counting unit. | *Planned* |
| Unit terms, such as `sampleSizeUnit` and `measurementUnit` | The confirmed unit of the source field of the value term. Today a step writes the unit as a fixed value. | *Planned* |
| What was counted, such as `lifeStage` and `sex` | The confirmed definition of the source field, once field definitions can state what is counted ([6.6](06-domain-model.md#66-open-questions)). Today steps build these values from the source column names. | *Planned* |
| Survey scope, effort and reported absences (Humboldt Extension) | The confirmed description of the survey ([6.4](06-domain-model.md#64-answers-record-types-and-standards) (3), [8.7](#87-humboldt-extension)). | *Planned* |
| Term identifiers, such as `measurementTypeID`, `measurementUnitID`, EML semantic annotations and Table Schema `rdfType` | The confirmed vocabulary references of the source field ([5.13](05-lifecycles.md#513-vocabulary-references) (7)). | *Planned* |

## 8.4 Frictionless Data Package

*Partial.* `export-package --run-id <run>` writes:

- one CSV resource per published table of the RUN (UTF-8, comma, header row), named after the table in lower case;
- `datapackage.json`, a descriptor that declares the Data Package 2.0 profile in `$schema`, names the RUN in its title and description and gives each resource a Table Schema with the name and type of each column. The type is taken from the stored column type; nothing is inferred.

Not done today:

- The descriptor and the tables are not validated; the package is not presented as a valid Data Package ([2.8](02-principles.md#28-standards-first) (3)).
- Columns carry no description, constraints, missing values or unit, and the descriptor carries no dataset description.

*Planned:*

1. For a column whose origin is one source field, the Table Schema field is that field's confirmed definition, including the `fairmorph` extension with unit, counting unit, meaning of zero and meaning of missing values ([5.7](05-lifecycles.md#57-export) (4)). Because field definitions are Table Schema fields ([5.2](05-lifecycles.md#52-field-definitions) (1)), the package carries the complete confirmed description of its data in a standard form. A column of several or unknown origins gets name and type only.
2. The descriptor carries the approved dataset description: title, description, licence and contributors.
3. The descriptor names the RUN, the rule file, the rule set revision and the Engine version, in a `fairmorph` property of the package.
4. The descriptor and every table are validated with Frictionless against Data Package 2.0 before the package is published. That the package opens in the Open Data Editor is stated only after a recorded test ([3.4](03-development-policy.md#34-evidence)).

## 8.5 Darwin Core Archive with EML

*Partial.* `export-dwca --run-id <run>` writes `dwca.zip`. It needs a Darwin Core mapping in the RUN's rule file (`mappings.dwca`) and an approved dataset description with at least one creator and one contact.

**Mapping.** The mapping names one core and any number of extensions. Each names its row type (`Event` or `Occurrence`), the published table, the identifier column – the record identifier in the core, the identifier of the core record in an extension – and a map from Darwin Core term names to columns of the table. The mapping is part of the rule set revision and is confirmed with it ([5.3](05-lifecycles.md#53-confirmation)).

**Tables.** One CSV file per mapped table (`event.csv`, `occurrence.csv`): UTF-8, comma, values quoted where needed, a header row, the identifier column first and rows ordered by it. Only mapped columns are written, renamed to their terms, plus an `id` column where the identifier column is not mapped to a term, and the terms derived by [8.3](#83-terms-from-confirmed-meanings).

**Before writing**, the export checks that every mapped column exists in the table, that every record has an identifier, that the identifiers of the core are unique and that every extension record refers to a record of the core. A failed check stops the export and names the row type.

**`meta.xml`** declares the core, the extensions, their files and terms and refers to `eml.xml`.

**`eml.xml`** (EML 2.2.0) holds:

- from the approved dataset description: title, creators and contacts (name, and organisation, e-mail address and ORCID where given), language, abstract and licence. A licence is one of those GBIF accepts: CC0 1.0, CC BY 4.0 or CC BY-NC 4.0;
- from the RUN, in `methods` ([5.7](05-lifecycles.md#57-export) (6)): the RUN with its start time and the source files with their SHA-256; the FAIRmorph Engine with version and licence as the software of that step; the rule file and rule set revision; every confirmed field with its revision, the time of its confirmation, type, limits, missing values, conversions and counts; the fields that were defined but not confirmed; every step with its purpose, operator, the fields it uses and its counts; the terms set from confirmed meanings with their counts; and the totals of the audit.

**Checks.** `meta.xml` is validated against the Darwin Core text guide schema and `eml.xml` against the EML 2.2.0 schema; both schemas ship with the Engine ([7.3](07-contracts.md#73-standard-schemas)). The archive is checked for ZIP integrity, for members that are duplicated, missing or not declared, for unsafe paths, for field indexes beyond the width of a table and for rows of different width. The result reports the schema validations and, per table, the row type, file and rows.

**Evidence.** Besides the Engine tests, a real-data validation builds the archive of a published dataset and compares it term by term with the archive its authors published ([9.5](09-quality-and-evidence.md#95-real-data-validation)).

Not checked or not supported today:

- Term names are not checked against the Darwin Core term list; all terms are written in the Darwin Core namespace.
- The archive is not checked against the GBIF data validator, which requires an upload ([8.2](#82-rules-for-every-format) (8)), and acceptance by an IPT is not tested. FAIRmorph states that the archive is schema-valid, not that a portal accepts it.
- Identifiers of extension records, such as `occurrenceID`, are not checked for uniqueness ([6.3](06-domain-model.md#63-identity-and-relations) (1)).
- No `MeasurementOrFact` extension, no parent events and therefore no check for cycles ([6.3](06-domain-model.md#63-identity-and-relations) (2)).
- EML holds no coverage (time span, area, taxa), no keywords, no project and no description of the tables' attributes.
- The EML `packageId` names the RUN. Two exports of one RUN with different dataset description revisions therefore share it.

*Planned:* checks of term names against a bundled Darwin Core term list; uniqueness of all record identifiers; the `MeasurementOrFact` extension; parent events with the cycle check; EML coverage derived from the published tables; the metadata checks of [5.12](05-lifecycles.md#512-geographic-and-metadata-checks); the terms of [8.3](#83-terms-from-confirmed-meanings); terms of other namespaces, such as the Humboldt Extension ([8.7](#87-humboldt-extension)).

## 8.6 Darwin Core Data Package

*Planned.* The Darwin Core Data Package (DwC-DP), ratified by TDWG in 2026, is a Frictionless Data Package whose tables follow the DwC-DP table schemas.

1. It is built from the same Darwin Core mapping as the archive: a mapping names which column holds which Darwin Core term, not which file format is written. The Data Package rules of [8.4](#84-frictionless-data-package) apply.
2. It is validated with Frictionless against Data Package 2.0 and the DwC-DP table schemas, shipped with the Engine like the other standard schemas ([7.3](07-contracts.md#73-standard-schemas)).
3. The Darwin Core Archive stays the Darwin Core output for every portal that ingests archives. Which version of the DwC-DP schemas FAIRmorph writes is fixed by its export profile.

## 8.7 Humboldt Extension

*Planned.* The Humboldt Extension to Darwin Core (`eco:` terms) describes a survey event: what it targeted (taxa, area, time), the effort, and whether absences are reported.

1. These terms come from the confirmed description of the survey ([6.4](06-domain-model.md#64-answers-record-types-and-standards) (3)); the question about them is asked once and feeds the archive and the Data Package.
2. In a Darwin Core Archive they are columns of the `Event` core with their own namespace; in a Darwin Core Data Package they are part of its event tables.
3. Whether an export states `occurrenceStatus = absent` only for survey events that report absences for their target taxa is an open question of the domain model ([6.6](06-domain-model.md#66-open-questions)).

## 8.8 GeoJSON

*Planned.*

1. A GeoJSON export ([RFC 7946](https://www.rfc-editor.org/rfc/rfc7946)) is a feature collection with one feature per record of a mapped table that has a location, by default the survey events. Its geometry comes from the location terms of the Darwin Core mapping (`decimalLatitude`, `decimalLongitude`, `geodeticDatum`); GeoJSON needs no mapping of its own. The other mapped terms become the feature's properties.
2. GeoJSON coordinates are WGS 84. FAIRmorph does not reproject: a record whose datum is not WGS 84, or that has no coordinates, becomes a feature without geometry, and the result counts these records.
3. The export checks the collection against the GeoJSON schema before it is published.

## 8.9 Sensitive content

*Planned.* Before an export is written, the Engine lists content of the package that may need protection – columns with person names, precise locations, location metadata and camera serial numbers of images ([5.5](05-lifecycles.md#55-import) (9)) – and the user decides what to publish. FAIRmorph does not decide what is sensitive and removes nothing on its own; generalising or leaving out values is a confirmed step of a RUN ([2.3](02-principles.md#23-people-decide-meaning), [2.11](02-principles.md#211-every-change-is-traceable)).

## 8.10 RO-Crate

*Backlog* ([1.4](01-overview.md#14-scope)). This section states how a package would describe its own origin in RO-Crate, so that repositories and research data services can read it without knowing FAIRmorph. The rules of [8.2](#82-rules-for-every-format) apply: the crate carries no audit and names no person who confirmed a decision.

1. **Form.** The crate is an `ro-crate-metadata.json` file at the root of a package, next to the files it describes. It does not replace the descriptor of the package format: a Data Package keeps its `datapackage.json`, and both describe the same files. The export profile fixes the version of RO-Crate and the profile of the crate (Process Run Crate).
2. **Where.** For the Data Package the crate is part of the package. For the Darwin Core Archive it is not placed inside `dwca.zip`, because portals read the archive by its own rules; whether FAIRmorph writes a crate around the archive is an open question ([6.6](06-domain-model.md#66-open-questions)).
3. **The dataset.** The root of the crate takes name, description, licence, language, creators and contacts from the approved dataset description ([5.7](05-lifecycles.md#57-export) (3)), as the other formats do. Creators with an ORCID are identified by it.
4. **The RUN as an action.** The crate describes the RUN the package was exported from as one action (`CreateAction`):
   - *instrument*: the Engine as software (name, version, licence, source repository) and the rule file with its SHA-256 and rule set revision;
   - *object*: each source file the RUN read, by name, size and SHA-256. Originals are described, not included;
   - *result*: each published table in the package;
   - *time*: the completion time of the RUN as recorded in its manifest, never the time of export ([8.2](#82-rules-for-every-format) (4));
   - *agent*: none. Neither the person who started the RUN nor the people who confirmed decisions are named ([8.2](#82-rules-for-every-format) (6)).
5. **The decisions.** For each column whose origin is one source field, the crate states what it measures (`variableMeasured`) from the confirmed field definition: name, description, unit and the vocabulary references of [5.13](05-lifecycles.md#513-vocabulary-references). The meaning of zero and of missing values is stated with the standard terms of [5.13](05-lifecycles.md#513-vocabulary-references) (6) where they exist, otherwise in readable form. Columns of several or unknown origins are named with their type only.
6. **The processing.** The purpose of each step is listed in readable form, as in the EML `methods` section ([8.5](#85-darwin-core-archive-with-eml)), together with the audit totals. Source locations and individual values are not.
7. **Checks.** The crate is checked against RO-Crate and the declared profile with a validator that runs offline, before the package is published. Without that check a package is not presented as an RO-Crate ([2.8](02-principles.md#28-standards-first) (3)).
8. **Same bytes.** The crate is written in a fixed order of entities and properties and holds no time of export, so the same inputs give the same bytes ([8.2](#82-rules-for-every-format) (4)).
