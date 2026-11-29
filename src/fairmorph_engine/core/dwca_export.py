"""Darwin Core Archive with EML metadata from a verified RUN.

The archive is derived from three confirmed inputs only:

- the output tables of the RUN;
- the Darwin Core mapping in the RUN's rule file (``mappings.dwca``), which is part
  of the confirmed rule set revision;
- the approved dataset metadata (title, people, abstract, licence).

``occurrenceStatus`` is not mapped but set from a confirmed meaning (spec 5.1 (5)):
for an Occurrence table that maps ``individualCount`` and no ``occurrenceStatus``,
the adapter finds the source field of each count through the RUN's column origins
and sets ``absent`` for ``0`` and ``present`` above ``0`` where that field's
confirmed meaning of zero is ``absence``. Values from fields with another or no
such meaning get no status; the result states both counts.

The EML ``methods`` section summarises how the data were processed: the RUN, the
rule file, every confirmed field with its answer revision and counts, every step
with its purpose, the terms set from confirmed meanings, and the audit totals. The RUN step names the FAIRmorph Engine
and its version as ``software``. Confirmations are given with revision and time;
the confirming person is not named, because the archive is meant for publication.
The audit itself stays with the RUN.

``eml.xml`` is validated against the EML 2.2.0 XML Schema and ``meta.xml``
against the TDWG text metafile schema; both schemas ship with the Engine. The
archive is not checked against the Darwin Core term list or a GBIF profile.
"""

import csv
import io
import json
import os
import uuid
import zipfile
from datetime import UTC, datetime
from pathlib import Path

import polars as pl
from lxml import etree

from fairmorph_engine.core.export import sha256, validate_contract, verified_run
from fairmorph_engine.core.project import write_json
from fairmorph_engine.core.project_metadata import approved_dataset_metadata

STANDARDS = Path(__file__).resolve().parents[1] / "standards"
EML_XSD = STANDARDS / "eml" / "2.2.0" / "eml.xsd"
DWCA_XSD = STANDARDS / "dwca" / "tdwg_dwc_text.xsd"
DWC = "http://rs.tdwg.org/dwc/terms/"
DWC_TEXT = "http://rs.tdwg.org/dwc/text/"
EML_NS = "https://eml.ecoinformatics.org/eml-2.2.0"
XSI_NS = "http://www.w3.org/2001/XMLSchema-instance"
ENGINE_REPOSITORY = "https://github.com/fairmorph/fairmorph-engine"
_ZIP_TIME = (1980, 1, 1, 0, 0, 0)
_LICENSES = {
    "https://creativecommons.org/publicdomain/zero/1.0/legalcode": (
        "Creative Commons Zero v1.0 Universal",
        "CC0-1.0",
    ),
    "https://creativecommons.org/licenses/by/4.0/legalcode": (
        "Creative Commons Attribution 4.0 International",
        "CC-BY-4.0",
    ),
    "https://creativecommons.org/licenses/by-nc/4.0/legalcode": (
        "Creative Commons Attribution Non Commercial 4.0 International",
        "CC-BY-NC-4.0",
    ),
}


def _text(parent, tag: str, value: str):
    element = etree.SubElement(parent, tag)
    element.text = value
    return element


def _person(parent, tag: str, person: dict) -> None:
    party = etree.SubElement(parent, tag)
    name = etree.SubElement(party, "individualName")
    if person.get("given_name"):
        _text(name, "givenName", person["given_name"])
    _text(name, "surName", person["surname"])
    if person.get("organization"):
        _text(party, "organizationName", person["organization"])
    if person.get("email"):
        _text(party, "electronicMailAddress", person["email"])
    if person.get("orcid"):
        user = _text(party, "userId", person["orcid"])
        user.set("directory", "https://orcid.org/")


def _software(step, version: str) -> None:
    """Name the FAIRmorph Engine that produced the RUN, with its version and licence."""
    software = etree.SubElement(step, "software")
    _text(software, "title", "FAIRmorph Engine")
    creator = etree.SubElement(software, "creator")
    _text(creator, "organizationName", "FAIRmorph project")
    _text(creator, "onlineUrl", "https://fairmorph.org")
    implementation = etree.SubElement(software, "implementation")
    online = etree.SubElement(etree.SubElement(implementation, "distribution"), "online")
    _text(online, "url", ENGINE_REPOSITORY).set("function", "information")
    _text(software, "licenseURL", "https://www.apache.org/licenses/LICENSE-2.0")
    _text(software, "version", version)


def _method_step(methods, title: str, paragraphs: list[str], engine_version=None) -> None:
    step = etree.SubElement(methods, "methodStep")
    description = etree.SubElement(step, "description")
    section = etree.SubElement(description, "section")
    _text(section, "title", title)
    for paragraph in paragraphs:
        _text(section, "para", paragraph)
    if engine_version is not None:
        _software(step, engine_version)


def _limits(field: dict) -> str:
    constraints = field.get("constraints", {})
    parts = []
    if "minimum" in constraints:
        parts.append(f"minimum {constraints['minimum']}")
    if "maximum" in constraints:
        parts.append(f"maximum {constraints['maximum']}")
    if "enum" in constraints:
        parts.append("allowed values " + ", ".join(str(v) for v in constraints["enum"]))
    if "pattern" in constraints:
        parts.append(f"pattern {constraints['pattern']}")
    if constraints.get("required"):
        parts.append("required")
    if constraints.get("unique"):
        parts.append("unique")
    return "; limits: " + ", ".join(parts) if parts else "; no limits"


def methods_paragraphs(
    manifest: dict, config: dict, approval: dict, summary: dict, derived=()
) -> list:
    """Return the EML method steps as (title, paragraphs) in processing order."""
    sources = ", ".join(f"{pin['name']} (SHA-256 {pin['sha256']})" for pin in summary["sources"])
    steps = [
        (
            "Processing run",
            [
                f"Processed with the FAIRmorph Engine {manifest['engine_version']} in RUN "
                f"{manifest['run_id']}, started {manifest['started_at']}. The RUN applied rule "
                f"file {manifest['configuration_sha256']} (rule set revision "
                f"{approval['rule_set']['revision']}) to the unchanged source files {sources}."
            ],
        )
    ]
    definitions = {f"{field['resource']}/{field['name']}": field for field in config["fields"]}
    counts = {field["key"]: field for field in summary["fields"]}
    confirmed, unconfirmed = [], []
    for field in approval["fields"]:
        if field["confirmation"] is None:
            unconfirmed.append(field["key"])
            continue
        definition = definitions[field["key"]]
        count = counts[field["key"]]
        tokens = definition.get("missingValues", [""])
        missing = ", ".join('"' + token + '"' for token in tokens)
        zeros = f" ({count['zeros']} of them zero, kept as zero)" if "zeros" in count else ""
        conversions = definition["fairmorph"].get("conversions", {})
        converted = "".join(
            f" Conversion: a cell holding {json.dumps(token)} is read as {item['value']} "
            f"({item['meaning']})."
            for token, item in conversions.items()
        )
        changed = f"{count['changed']} were changed by the conversion, " if conversions else ""
        confirmed.append(
            f"{field['key']}: answer revision {field['revision']}, confirmed "
            f"{field['confirmation']['confirmed_at']}. Type {definition['type']}"
            f"{_limits(definition)}; missing values {missing}.{converted} Of {count['read']} "
            f"cells, {count['valid']} were read as values{zeros}, {changed}{count['missing']} "
            f"held a missing value and were kept as missing, {count['rejected']} could not be "
            f"read as {definition['type']} and {count['findings']} were outside the limits."
        )
    if unconfirmed:
        confirmed.append(
            "Defined but not confirmed, therefore not applied: " + ", ".join(unconfirmed) + "."
        )
    if confirmed:
        steps.append(("Confirmed field definitions", confirmed))
    for step in summary["steps"]:
        uses = ", ".join(step["uses"]) if step["uses"] else "no defined field"
        steps.append(
            (
                f"Step {step['step_id']}",
                [
                    f"{step['purpose']} Operator {step['operator']}, uses {uses}. "
                    f"{sum(step['input_rows'])} records in, {step['output_rows']} out; "
                    f"{step['records_left_out']} records left out, "
                    f"{step['values_changed']} values changed."
                ],
            )
        )
    for item in derived:
        if item["absent"] + item["present"] == 0:
            continue
        others = (
            f" Values from {', '.join(item['other_fields'])} have no occurrenceStatus, "
            "because no confirmed meaning of zero supports one."
            if item["other_fields"]
            else ""
        )
        steps.append(
            (
                "Darwin Core terms from confirmed meanings",
                [
                    f"In the {item['row_type']} table, occurrenceStatus is set from "
                    f"individualCount for values from {', '.join(item['fields'])}, whose "
                    "confirmed meaning of zero is absence: a count was made and none were "
                    f"found. {item['absent']} records are absent (count 0) and "
                    f"{item['present']} present (count above 0); {item['not_set']} records "
                    f"have no occurrenceStatus.{others}"
                ],
            )
        )
    totals = summary["counts"]
    steps.append(
        (
            "Audit",
            [
                f"The RUN audit records {totals['changed']} changed values, "
                f"{totals['rejected']} rejected values and {totals['finding']} findings, each "
                "with its source file, row and column and the value before and after. The "
                "audit stays with the RUN in the FAIRmorph project and is not part of this "
                "archive."
            ],
        )
    )
    return steps


def compile_eml(
    metadata: dict, manifest: dict, config: dict, approval: dict, summary: dict, derived=()
) -> bytes:
    """Compile EML 2.2.0 from approved dataset metadata and the RUN's processing summary."""
    if not metadata.get("creators") or not metadata.get("contacts"):
        raise ValueError(
            "EML needs at least one creator and one contact in the approved dataset metadata"
        )
    root = etree.Element(
        f"{{{EML_NS}}}eml",
        nsmap={"eml": EML_NS, "xsi": XSI_NS},
        attrib={
            "packageId": f"fairmorph-run-{manifest['run_id']}",
            "system": "fairmorph",
            "scope": "system",
            f"{{{XSI_NS}}}schemaLocation": f"{EML_NS} https://eml.ecoinformatics.org/eml-2.2.0/eml.xsd",
        },
    )
    dataset = etree.SubElement(root, "dataset")
    _text(dataset, "title", metadata["title"])
    for person in metadata["creators"]:
        _person(dataset, "creator", person)
    if metadata.get("language"):
        _text(dataset, "language", metadata["language"])
    if metadata.get("abstract"):
        _text(etree.SubElement(dataset, "abstract"), "para", metadata["abstract"])
    if metadata.get("license"):
        name, identifier = _LICENSES[metadata["license"]]
        rights = etree.SubElement(dataset, "intellectualRights")
        _text(rights, "para", f"This work is licensed under {name} ({metadata['license']}).")
        licensed = etree.SubElement(dataset, "licensed")
        _text(licensed, "licenseName", name)
        _text(licensed, "url", metadata["license"])
        _text(licensed, "identifier", identifier)
    for person in metadata["contacts"]:
        _person(dataset, "contact", person)
    methods = etree.SubElement(dataset, "methods")
    for index, (title, paragraphs) in enumerate(
        methods_paragraphs(manifest, config, approval, summary, derived)
    ):
        # The first step is the RUN; it names the Engine version that produced it.
        _method_step(methods, title, paragraphs, manifest["engine_version"] if index == 0 else None)
    xml = etree.tostring(root, pretty_print=True, xml_declaration=True, encoding="UTF-8")
    etree.XMLSchema(etree.parse(str(EML_XSD))).assertValid(etree.fromstring(xml))
    return xml


def _csv(frame: pl.DataFrame) -> bytes:
    buffer = io.StringIO()
    frame.write_csv(buffer, include_header=True, line_terminator="\n")
    return buffer.getvalue().encode("utf-8")


def _absence_fields(config: dict, approval: dict) -> set[str]:
    """Keys of confirmed fields whose meaning of zero is absence."""
    confirmed = {f["key"] for f in approval["fields"] if f["confirmation"] is not None}
    return {
        f"{field['resource']}/{field['name']}"
        for field in config["fields"]
        if f"{field['resource']}/{field['name']}" in confirmed
        and field["fairmorph"].get("zero_meaning") == "absence"
    }


def _occurrence_status(frame: pl.DataFrame, column: str, origin, absence: set[str]):
    """Return (status per row or None, report) from the source field of each count."""
    if origin is None:
        sources = [None] * frame.height
    elif "source" in origin:
        sources = [origin["source"]] * frame.height
    else:
        labels = frame.get_column(origin["source_by"]).cast(pl.String).to_list()
        sources = [origin["sources"].get(label) for label in labels]
    status, others = [], set()
    for source, count in zip(sources, frame.get_column(column).to_list(), strict=True):
        if source not in absence:
            others.add(source or "a column of unknown origin")
            status.append(None)
        elif not isinstance(count, int | float) or isinstance(count, bool) or count < 0:
            status.append(None)
        else:
            status.append("absent" if count == 0 else "present")
    report = {
        "term": "occurrenceStatus",
        "from_term": "individualCount",
        "fields": sorted({source for source in sources if source in absence}),
        "other_fields": sorted(others),
        "absent": status.count("absent"),
        "present": status.count("present"),
        "not_set": status.count(None),
    }
    return (status if report["absent"] + report["present"] else None), report


def _tables(run_dir: Path, dwca: dict, origins: dict, absence: set[str]):
    """Select, rename and check the mapped output columns of the RUN."""
    tables, derived = [], []
    core_ids = None
    for index, mapping in enumerate([dwca["core"], *dwca.get("extensions", [])]):
        row_type, id_column = mapping["row_type"], mapping["id"]
        frame = pl.read_parquet(run_dir / "outputs" / f"{mapping['table']}.parquet")
        wanted = [id_column, *mapping["terms"].values()]
        missing = sorted(set(wanted) - set(frame.columns))
        if missing:
            raise ValueError(f"Darwin Core mapping: {row_type} columns not in output: {missing}")
        ids = frame.get_column(id_column)
        if ids.null_count() or ids.cast(pl.String).str.strip_chars().eq("").any():
            raise ValueError(f"Darwin Core mapping: {row_type} has records without {id_column}")
        if index == 0:
            if ids.n_unique() != len(ids):
                raise ValueError(f"Darwin Core mapping: {row_type} identifiers are not unique")
            core_ids = set(ids.cast(pl.String).to_list())
        elif not set(ids.cast(pl.String).to_list()) <= core_ids:
            raise ValueError(f"Darwin Core mapping: {row_type} refers to unknown core records")
        terms = sorted(mapping["terms"].items(), key=lambda item: item[1] != id_column)
        columns = [pl.col(column).alias(term) for term, column in terms]
        fields = [term for term, _ in terms]
        if terms[0][1] != id_column:
            columns.insert(0, pl.col(id_column).alias("id"))
            fields.insert(0, None)
        frame = frame.sort(id_column, maintain_order=True)
        if (
            row_type == "Occurrence"
            and "individualCount" in mapping["terms"]
            and "occurrenceStatus" not in mapping["terms"]
        ):
            count_column = mapping["terms"]["individualCount"]
            origin = origins.get(mapping["table"], {}).get(count_column)
            status, report = _occurrence_status(frame, count_column, origin, absence)
            derived.append({"row_type": row_type, "column": count_column, **report})
            if status is not None:
                columns.append(pl.Series("occurrenceStatus", status, dtype=pl.String))
                fields.append("occurrenceStatus")
        output = frame.select(columns)
        tables.append(
            {
                "row_type": row_type,
                "location": f"{row_type.lower()}.csv",
                "fields": fields,
                "rows": output.height,
                "bytes": _csv(output),
            }
        )
    return tables, derived


def _meta_xml(tables: list[dict]) -> bytes:
    root = etree.Element(f"{{{DWC_TEXT}}}archive", nsmap={None: DWC_TEXT}, metadata="eml.xml")
    for index, table in enumerate(tables):
        element = etree.SubElement(
            root,
            f"{{{DWC_TEXT}}}{'core' if index == 0 else 'extension'}",
            encoding="UTF-8",
            fieldsTerminatedBy=",",
            linesTerminatedBy="\\n",
            fieldsEnclosedBy='"',
            ignoreHeaderLines="1",
            rowType=DWC + table["row_type"],
        )
        files = etree.SubElement(element, f"{{{DWC_TEXT}}}files")
        etree.SubElement(files, f"{{{DWC_TEXT}}}location").text = table["location"]
        etree.SubElement(element, f"{{{DWC_TEXT}}}{'id' if index == 0 else 'coreid'}", index="0")
        for position, term in enumerate(table["fields"]):
            if term is not None:
                etree.SubElement(
                    element, f"{{{DWC_TEXT}}}field", index=str(position), term=DWC + term
                )
    return etree.tostring(root, xml_declaration=True, encoding="UTF-8", pretty_print=True)


def validate_dwca_archive(archive: Path) -> None:
    """Validate meta.xml against the TDWG schema and every reference inside the ZIP."""
    schema = etree.XMLSchema(etree.parse(str(DWCA_XSD)))
    with zipfile.ZipFile(archive) as package:
        if package.testzip() is not None:
            raise ValueError("DwC-A ZIP integrity check failed")
        members = package.namelist()
        if len(members) != len(set(members)) or "meta.xml" not in members:
            raise ValueError("DwC-A has duplicate members or no meta.xml")
        root = etree.fromstring(package.read("meta.xml"))
        schema.assertValid(root)
        ns = {"d": DWC_TEXT}
        references = []
        for table in root.xpath("./d:core | ./d:extension", namespaces=ns):
            for location in table.xpath("./d:files/d:location/text()", namespaces=ns):
                if location.startswith("/") or ".." in Path(location).parts:
                    raise ValueError("DwC-A contains an unsafe file reference")
                if location not in members:
                    raise ValueError(f"DwC-A referenced file is missing: {location}")
                references.append(location)
                rows = list(csv.reader(io.StringIO(package.read(location).decode("utf-8"))))
                width = len(rows[0]) if rows else 0
                indices = table.xpath(
                    "./d:field/@index | ./d:id/@index | ./d:coreid/@index", namespaces=ns
                )
                if not rows or any(not 0 <= int(i) < width for i in indices):
                    raise ValueError(f"DwC-A field index exceeds table width: {location}")
                if any(len(row) != width for row in rows):
                    raise ValueError(f"DwC-A table has rows of different width: {location}")
        metadata = root.get("metadata")
        if metadata:
            if metadata not in members:
                raise ValueError(f"DwC-A referenced metadata is missing: {metadata}")
            references.append(metadata)
        if set(members) != {"meta.xml", *references}:
            raise ValueError("DwC-A ZIP contains undeclared files")


def _write_zip(target: Path, members: list[tuple[str, bytes]]) -> None:
    with zipfile.ZipFile(target, "x") as package:
        for name, data in members:
            info = zipfile.ZipInfo(name, date_time=_ZIP_TIME)
            info.compress_type = zipfile.ZIP_DEFLATED
            package.writestr(info, data)


def export_dwca(project: Path, run_id: str, emit) -> dict:
    """Write ``exports/<export-id>/package/dwca.zip`` with ``eml.xml`` from a verified RUN."""
    run_dir, manifest = verified_run(project, run_id)
    emit("progress", stage="EXPORTING", percentage=10, message="Verified immutable RUN")
    config = json.loads((run_dir / "configuration.snapshot.json").read_text(encoding="utf-8"))
    dwca = config.get("mappings", {}).get("dwca")
    if dwca is None:
        raise ValueError("The rule file of this RUN has no Darwin Core mapping (mappings.dwca)")
    approval = json.loads((run_dir / "inputs.snapshot.json").read_text(encoding="utf-8"))[
        "approval"
    ]
    summary = json.loads((run_dir / "audit" / "summary.json").read_text(encoding="utf-8"))
    metadata = approved_dataset_metadata(project)
    tables, derived = _tables(
        run_dir, dwca, summary.get("column_origins", {}), _absence_fields(config, approval)
    )
    eml = compile_eml(metadata["document"], manifest, config, approval, summary, derived)
    meta = _meta_xml(tables)
    emit("progress", stage="EXPORTING", percentage=60, message="Writing Darwin Core Archive")
    export_id = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid.uuid4().hex[:12]
    staging = project / "exports" / f".pending-{export_id}"
    package = staging / "package"
    package.mkdir(parents=True, exist_ok=False)
    try:
        archive = package / "dwca.zip"
        members = [(table["location"], table["bytes"]) for table in tables]
        _write_zip(archive, [*members, ("meta.xml", meta), ("eml.xml", eml)])
        validate_dwca_archive(archive)
        artifacts = [
            {"path": "package/dwca.zip", "bytes": archive.stat().st_size, "sha256": sha256(archive)}
        ]
        record = {
            "schema_version": "fairmorph.poc.export/1",
            "export_id": export_id,
            "source_run_id": run_id,
            "profile_id": "darwin-core-archive",
            "profile_version": "poc/1",
            "created_at": datetime.now(UTC).isoformat(),
            "source_run_manifest_sha256": sha256(run_dir / "manifest.json"),
            "dataset_metadata_revision_sha256": metadata["revision_sha256"],
            "artifacts": artifacts,
        }
        validate_contract("export", record)
        write_json(staging / "export-manifest.json", record)
        final = project / "exports" / export_id
        os.replace(staging, final)
    except Exception:
        (staging / "FAILED").write_text("Export incomplete\n", encoding="utf-8")
        raise
    result = {
        "export_id": export_id,
        "source_run_id": run_id,
        "format": "dwca",
        "archive_path": str((final / "package" / "dwca.zip").resolve()),
        "archive_sha256": artifacts[0]["sha256"],
        "dataset_metadata_revision_sha256": metadata["revision_sha256"],
        "tables": [
            {"row_type": t["row_type"], "file": t["location"], "rows": t["rows"]} for t in tables
        ],
        "derived_terms": derived,
        "eml_schema_validated": True,
        "meta_xml_schema_validated": True,
    }
    emit("result", status="success", data=result)
    return result
