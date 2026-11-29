"""Checks for readings and a separate workbook for preparing Arc submissions."""

import os
import re
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from excel_export import OUTSIDE_FIELDS, is_outside
from transcription import is_reading


MEASUREMENTS = {
    "light_fc": "Light",
    "temp_f": "Temperature",
    "rh_pct": "Relative humidity",
    "co2_ppm": "CO₂",
    "voc_ug_m3": "TVOC",
}
NUMBER = re.compile(r"[+-]?(?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)(?:\.[0-9]+)?|[+-]?\.[0-9]+")
REPORTED_BLANKS = {"n/a", "na", "nd", "n/d", "not detected", "—", "-"}


def number(value):
    text = value.strip()
    if not NUMBER.fullmatch(text):
        return None
    result = Decimal(text.replace(",", ""))
    return result if not result or abs(result.adjusted()) <= 100 else None


def validation_issues(document):
    """Return (editable field reference, message) pairs."""
    issues = []
    if not document.data["co2_meter_number"].strip():
        issues.append((("header", None, "co2_meter_number"), "Enter the CO₂ meter number if it was recorded."))
    for field, alternatives in document.header_conflicts.items():
        label = field.replace("_", " ").title()
        differences = " · ".join(f"page {page} reads “{text}”" for page, text in alternatives)
        issues.append((("header", None, field), f"{label} varied across pages. {differences}. Confirm the saved value."))
    outside_rows = []
    for index, row in enumerate(document.data["table_data"]):
        if not is_reading(row):
            continue
        prefix = f"Page {document.row_pages[index]}, reading {index + 1}"
        if is_outside(row):
            if any(row[field].strip() for field in OUTSIDE_FIELDS):
                outside_rows.append(index)
        elif not row["floor"].strip() and any(row[field].strip() for field in MEASUREMENTS):
            issues.append((("table_data", index, "floor"), f"{prefix} has a reading without a floor."))
        for field, label in MEASUREMENTS.items():
            text = row[field].strip()
            if field == "rh_pct":
                text = text.removesuffix("%").strip()
            if not text or text.casefold() in REPORTED_BLANKS or text.startswith(("<", ">", "≤", "≥")):
                continue
            value = number(text)
            message = ""
            if value is None:
                message = f"{label} could not be read as a number."
            elif field == "rh_pct" and not 0 <= value <= 100:
                message = "Relative humidity must be between 0% and 100%."
            elif field not in ("temp_f", "rh_pct") and value < 0:
                message = f"{label} cannot be negative."
            if message:
                issues.append((("table_data", index, field), f"{prefix}: {message}"))
    if len(outside_rows) > 1:
        issues.append((None, f"{len(outside_rows)} Outside Air readings were found. The Servidyne workbook "
                       "has one Outside Air row and uses the last reading. All readings remain in the JSON."))
    return issues


def arc_floor_options(document):
    floors = {}
    for row in document.data["table_data"]:
        floor = row["floor"].strip()
        if floor and not is_outside(row) and any(row[field].strip() for field in ("co2_ppm", "voc_ug_m3")):
            key = floor.casefold()
            label, count = floors.get(key, (floor, 0))
            floors[key] = (label, count + 1)
    return floors


def arc_date(value):
    for pattern in ("%Y-%m-%d", "%m/%d/%Y", "%m/%d/%y", "%m-%d-%Y",
                    "%b %d, %Y", "%B %d, %Y", "%m-%d-%y"):
        try:
            return datetime.strptime(value.strip(), pattern).date()
        except ValueError:
            continue
    return value.strip() or None


def arc_time(value):
    text = re.sub(r"\s*([AP]M)$", r" \1", value.strip(), flags=re.IGNORECASE)
    for pattern in ("%I:%M %p", "%H:%M", "%H:%M:%S"):
        try:
            return datetime.strptime(text, pattern).time()
        except ValueError:
            continue
    return value.strip() or None


def export_arc_readings(document, occupied_floors, audit_number, output):
    """Write paste-ready rows for the CO2 and TVOC tabs of the official Arc template."""
    confirmed = arc_floor_options(document).keys() & set(occupied_floors)
    if not confirmed:
        raise ValueError("Select at least one occupied floor with CO₂ or TVOC readings.")
    readings = [
        row for row in document.data["table_data"]
        if row["floor"].strip().casefold() in confirmed and not is_outside(row)
    ]
    book = Workbook()
    instructions = book.active
    instructions.title = "Instructions"
    for text in (
        "Arc readings preparation",
        "Copy the data rows into the matching CO2 Readings and TVOC Readings tabs in your Arc Data Template.",
        "Confirm each date and time, complete missing audit numbers and TVOC end times, and review the readings before uploading the Arc template.",
        "This workbook contains indoor readings from the floors selected as occupied.",
    ):
        instructions.append([text])
    instructions["A1"].font = Font(bold=True, size=14)
    instructions.column_dimensions["A"].width = 115
    instructions["A3"].alignment = Alignment(wrap_text=True)
    instructions.row_dimensions[3].height = 30

    date = arc_date(document.data["date"])
    for title, field, headings in (
        ("CO2 Readings", "co2_ppm", ("Time", "CO2 Reading (ppm)")),
        ("TVOC Readings", "voc_ug_m3", ("Start Time", "End Time", "TVOC Reading (µg/m³)")),
    ):
        sheet = book.create_sheet(title)
        sheet.append(["Location", "Audit Number", "Date (MM-DD-YYYY)", *headings])
        for cell in sheet[1]:
            cell.font = Font(bold=True)
            cell.fill = PatternFill(fill_type="solid", fgColor="FFE2EEDA")
        for column, width in enumerate([36, 18, 20, 16, 19, 22], 1):
            sheet.column_dimensions[get_column_letter(column)].width = width
        sheet.freeze_panes = "A2"
        for row in readings:
            value = row[field].strip()
            if not value:
                continue
            location = f"Floor {row['floor'].strip()}"
            if row["space"].strip():
                location += f" – {row['space'].strip()}"
            values = [location, audit_number, date, arc_time(row["time"])]
            if field == "voc_ug_m3":
                values.append(None)
            numeric = number(value)
            values.append(numeric if numeric is not None else value)
            sheet.append(values)
            for cell in sheet[sheet.max_row]:
                if isinstance(cell.value, str):
                    cell.data_type = "s"
            sheet.cell(sheet.max_row, 3).number_format = "mm-dd-yyyy"
            sheet.cell(sheet.max_row, 4).number_format = "h:mm"

    output = Path(output)
    with TemporaryDirectory(prefix=".transcribbl-", dir=output.parent) as directory:
        staging = Path(directory) / "arc.xlsx"
        book.save(staging)
        os.replace(staging, output)
