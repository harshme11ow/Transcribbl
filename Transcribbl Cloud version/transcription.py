"""Editable form data, source-page provenance, and workbook/JSON persistence."""

import json
import os
import shutil
from dataclasses import dataclass, field
from pathlib import Path
from tempfile import TemporaryDirectory

from cloud_recognizer import FormExtraction, SkippedFloor, TableRow
from excel_export import build_workbook


HEADER_FIELDS = ("building_name", "completed_by", "date", "building_escort", "co2_meter_number")
READING_FIELDS = tuple(TableRow.model_fields)
SKIPPED_FIELDS = tuple(SkippedFloor.model_fields)


def form_data(raw):
    """Supply defaults for older JSON sidecars, then validate the payload."""
    if not isinstance(raw, dict):
        raise ValueError("The transcription does not contain structured form data.")
    data = dict.fromkeys(HEADER_FIELDS, "")
    data.update(table_data=[], skipped_floors=[], misc_notes=raw.get("general_notes", ""))
    data.update(raw)
    for name in (*HEADER_FIELDS, "misc_notes"):
        data[name] = legacy_text(data[name])
    for section, fields in (("table_data", READING_FIELDS), ("skipped_floors", SKIPPED_FIELDS)):
        if isinstance(data[section], list):
            data[section] = [
                {name: legacy_text(row.get(name, "")) for name in fields} if isinstance(row, dict) else row
                for row in data[section]
            ]
    return FormExtraction.model_validate(data).model_dump()


def legacy_text(value):
    if value is None:
        return ""
    return str(value) if type(value) in (float, int) else value


def is_reading(row):
    return any(row[key].strip() for key in READING_FIELDS)


@dataclass
class Transcription:
    source_name: str = ""
    page_count: int = 1
    data: dict = field(default_factory=lambda: form_data({}))
    header_pages: dict = field(default_factory=dict)
    row_pages: list = field(default_factory=list)
    skipped_pages: list = field(default_factory=list)
    note_page: int = 1
    acknowledged: list = field(default_factory=list)
    header_conflicts: dict = field(default_factory=dict)

    def mapped_results(self):
        results = [
            {"page": self.header_pages.get(name, 1), "field": name, "row": None,
             "text": self.data[name], "confidence": 0.99}
            for name in HEADER_FIELDS
        ]
        for index, reading in enumerate(self.data["table_data"]):
            results.extend(
                {"page": self.row_pages[index], "field": name, "row": index,
                 "text": reading[name], "confidence": 0.99}
                for name in READING_FIELDS if reading[name].strip()
            )
        return results

    def editable_fields(self):
        """Return the displayed page and a stable reference to each editable value."""
        for name in HEADER_FIELDS:
            yield self.header_pages.get(name, 1), ("header", None, name)
        for index, page in enumerate(self.row_pages):
            for name in READING_FIELDS:
                yield page, ("table_data", index, name)
        yield self.note_page, ("header", None, "misc_notes")
        for index, page in enumerate(self.skipped_pages):
            for name in SKIPPED_FIELDS:
                yield page, ("skipped_floors", index, name)

    def field_container(self, section, index):
        return self.data if section == "header" else self.data[section][index]

    def sidecar(self):
        return {
            "schema_version": 1,
            "source": {"file_name": self.source_name, "page_count": self.page_count},
            "provenance": {
                "header_pages": self.header_pages,
                "row_pages": self.row_pages,
                "skipped_pages": self.skipped_pages,
                "note_page": self.note_page,
                "header_conflicts": self.header_conflicts,
            },
            "structured_api_data": self.data,
            "excel_mapped_results": self.mapped_results(),
            "acknowledged_validation": self.acknowledged,
        }


def combine_pages(extractions, source_name, page_count):
    document = Transcription(source_name, page_count)
    floor_notes = set()
    observations = []
    for page, extraction in enumerate(extractions, 1):
        data = form_data(extraction)
        for name in HEADER_FIELDS:
            text = data[name]
            existing = document.data[name]
            if text.strip() and not existing.strip():
                document.data[name] = text
                document.header_pages[name] = page
            elif text.strip() and text.strip().casefold() != existing.strip().casefold():
                document.header_conflicts.setdefault(name, []).append([page, text])
        for reading in data["table_data"]:
            document.data["table_data"].append(reading)
            document.row_pages.append(page)
        for skipped in data["skipped_floors"]:
            key = tuple(skipped[name].strip().casefold() for name in SKIPPED_FIELDS)
            if any(key) and key not in floor_notes:
                floor_notes.add(key)
                document.data["skipped_floors"].append(skipped)
                document.skipped_pages.append(page)
        note = data["misc_notes"]
        if note.strip() and all(note.strip() != existing.strip() for existing in observations):
            if not observations:
                document.note_page = page
            observations.append(note)
    document.data["misc_notes"] = "\n\n".join(observations)
    return document


def page_number(value):
    return value if type(value) is int and value > 0 else 1


def load_transcription(path):
    stored = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    if not isinstance(stored, dict) or "structured_api_data" not in stored:
        raise ValueError("Choose an Excel sidecar JSON created by Transcribbl.")
    if stored.get("schema_version", 1) != 1:
        raise ValueError("This transcription requires a newer version of Transcribbl.")
    data = form_data(stored["structured_api_data"])
    source = stored.get("source", {})
    provenance = stored.get("provenance", {})
    if not isinstance(source, dict) or not isinstance(provenance, dict):
        raise ValueError("The saved transcription has invalid source information.")

    # Old sidecars can still recover page information from mapped results.
    headers = {}
    rows = {}
    mapped = stored.get("excel_mapped_results", [])
    if not isinstance(mapped, list):
        raise ValueError("The saved transcription has invalid mapped results.")
    for result in mapped:
        if not isinstance(result, dict):
            continue
        page = page_number(result.get("page"))
        index = result.get("row")
        if index is None and result.get("field") in HEADER_FIELDS:
            headers[result["field"]] = page
        elif type(index) is int:
            rows.setdefault(index, page)

    header_pages = provenance.get("header_pages", headers)
    if not isinstance(header_pages, dict):
        raise ValueError("The saved transcription has invalid header page numbers.")
    headers = {key: page_number(value) for key, value in header_pages.items() if key in HEADER_FIELDS}
    row_pages = provenance.get("row_pages", [rows.get(i, 1) for i in range(len(data["table_data"]))])
    skipped_pages = provenance.get("skipped_pages", [1] * len(data["skipped_floors"]))
    for pages, section in ((row_pages, "table_data"), (skipped_pages, "skipped_floors")):
        if not isinstance(pages, list) or len(pages) != len(data[section]):
            raise ValueError("The saved transcription has invalid row page numbers.")
    row_pages = [page_number(page) for page in row_pages]
    skipped_pages = [page_number(page) for page in skipped_pages]
    note_page = page_number(provenance.get("note_page"))
    page_count = max([page_number(source.get("page_count")), note_page, *headers.values(),
                      *row_pages, *skipped_pages])
    name = source.get("file_name", "")
    if not isinstance(name, str) or any(char in name for char in "\\/:"):
        name = ""
    acknowledged = stored.get("acknowledged_validation", [])
    if not isinstance(acknowledged, list) or any(not isinstance(message, str) for message in acknowledged):
        raise ValueError("The saved transcription has invalid validation notices.")
    conflicts = provenance.get("header_conflicts", {})
    if not isinstance(conflicts, dict):
        raise ValueError("The saved transcription has invalid header alternatives.")
    for field, alternatives in conflicts.items():
        if field not in HEADER_FIELDS or not isinstance(alternatives, list):
            raise ValueError("The saved transcription has invalid header alternatives.")
        for item in alternatives:
            if not isinstance(item, list) or len(item) != 2 or not isinstance(item[1], str):
                raise ValueError("The saved transcription has invalid header alternatives.")
            item[0] = page_number(item[0])
    return Transcription(
        name, page_count, data, headers, row_pages, skipped_pages, note_page, acknowledged, conflicts,
    )


def save_transcription(document, output, template_path=None):
    """Stage both outputs and roll back the workbook if the sidecar cannot be replaced."""
    output = Path(output)
    sidecar = output.with_suffix(".json")
    with TemporaryDirectory(prefix=".transcribbl-", dir=output.parent) as temporary:
        staging = Path(temporary)
        workbook = staging / "output.xlsx"
        json_file = staging / "output.json"
        previous_workbook = staging / "previous.xlsx"
        mapped = document.mapped_results()
        build_workbook(mapped, workbook, template_path=template_path, extracted_data=document.data)
        json_file.write_text(json.dumps(document.sidecar(), indent=2), encoding="utf-8")
        already_exists = output.exists()
        if already_exists:
            shutil.copy2(output, previous_workbook)
        os.replace(workbook, output)
        try:
            os.replace(json_file, sidecar)
        except OSError:
            if already_exists:
                os.replace(previous_workbook, output)
            else:
                output.unlink()
            raise
