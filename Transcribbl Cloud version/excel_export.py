import openpyxl

from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter


OUTSIDE_FIELDS = ("temp_f", "rh_pct", "time", "co2_ppm", "comments")


def is_outside(reading):
    return any("outside" in str(reading.get(field, "")).casefold() for field in ("floor", "space"))


def build_workbook(results, output_path, template_path=None, extracted_data=None):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Transcribed Form"

    for column, width in enumerate([11, 19, 9, 9, 13, 19, 9, 13, 52], 1):
        ws.column_dimensions[get_column_letter(column)].width = width

    bold_font = Font(name="Calibri", size=11, bold=True)
    normal_font = Font(name="Calibri", size=11)
    thin = Side(style="thin", color="FF000000")
    border = Border(top=thin, left=thin, right=thin, bottom=thin)
    green_fill = PatternFill(fill_type="solid", fgColor="FFE2EEDA")
    gray_fill = PatternFill(fill_type="solid", fgColor="FFA6A6A6")
    centered = Alignment(horizontal="center", vertical="center", wrap_text=True)
    left_aligned = Alignment(horizontal="left", vertical="center", wrap_text=True)

    header_values = {}
    table_rows = {}
    for result in results:
        row = result["row"]
        fields = header_values if row is None else table_rows.setdefault(row, {})
        fields[result["field"]] = result.get("text", "")

    extracted_data = extracted_data or {}
    header_values.update(extracted_data)
    table_data = extracted_data.get("table_data")
    if table_data is None:
        table_data = [table_rows[row] for row in sorted(table_rows)]

    ws["A1"] = (
        "Instructions: Copy handwritten IAQ notes to this spreadsheet. "
        "Feel free to add in the notes column anything you observed/saw/should know."
    )
    ws["A1"].font = bold_font
    ws["A2"] = (
        "SUS team only: For the Arc Upload spreadsheet, do not include outside air "
        "or any floors with no people present."
    )
    ws["A4"] = f"Site visit conducted by: {header_values.get('completed_by', '')}"
    ws["A5"] = f"CO2 meter #: {header_values.get('co2_meter_number', '')}"
    ws["A6"] = header_values.get("building_name", "")
    ws["A7"] = f"Testing Date: {header_values.get('date', '')}"
    for address in ("A2", "A4", "A5", "A6", "A7"):
        ws[address].font = normal_font
    ws["A6"].data_type = "s"

    for cell_range, label in (
        ("A9:A11", "Floor"),
        ("B9:B11", "Suite #/Tenant/Space"),
        ("C9:H9", "Reading "),
        ("C10:C11", "Light\n(fc)"),
        ("D10:D11", "Temp\n(°F)"),
        ("E10:E11", "RH \n(%)"),
        ("F10:F11", "Time"),
        ("G10:G11", "CO2 (ppm)"),
        ("H10:H11", "TVOC (µg/m3) "),
        ("I9:I11", "Notes"),
    ):
        ws.merge_cells(cell_range)
        cell = ws[cell_range.split(":")[0]]
        cell.value = label
        cell.font = bold_font

    for row in ws["A9:I11"]:
        for cell in row:
            cell.alignment = centered
            cell.border = border
            cell.fill = green_fill

    fields = (
        "floor", "space", "light_fc", "temp_f", "rh_pct", "time", "co2_ppm",
        "voc_ug_m3", "comments",
    )
    for column in range(1, 10):
        cell = ws.cell(row=12, column=column)
        cell.font = normal_font
        cell.border = border
        cell.alignment = left_aligned if column in (2, 9) else centered
        if column in (1, 3, 8):
            cell.fill = gray_fill
    ws["B12"] = "Outside Air"
    ws["B12"].font = bold_font

    current_row = 13
    for row_data in table_data:
        values = [str(row_data.get(field, "")) for field in fields]
        values[0] = values[0].strip()
        values[1] = values[1].strip()
        if is_outside(row_data):
            if any(str(row_data.get(field, "")).strip() for field in OUTSIDE_FIELDS):
                for column, field in zip((4, 5, 6, 7, 9), OUTSIDE_FIELDS):
                    cell = ws.cell(row=12, column=column)
                    cell.value = str(row_data.get(field, ""))
                    cell.data_type = "s"
            continue
        if not any(value.strip() for value in values):
            continue

        for column, value in enumerate(values, 1):
            cell = ws.cell(row=current_row, column=column, value=value)
            cell.data_type = "s"
            cell.font = normal_font
            cell.border = border
            cell.alignment = left_aligned if column in (2, 9) else centered
        current_row += 1

    current_row += 2
    skipped_floors = extracted_data.get("skipped_floors", [])
    if skipped_floors:
        for column, label in enumerate(("Skipped Floors", "Why?"), 1):
            cell = ws.cell(row=current_row, column=column, value=label)
            cell.font = bold_font
            cell.border = border
            cell.fill = green_fill
        current_row += 1

        for skipped in skipped_floors:
            for column, field in enumerate(("floor", "reason"), 1):
                cell = ws.cell(row=current_row, column=column, value=skipped.get(field, ""))
                cell.data_type = "s"
                cell.font = normal_font
                cell.border = border
            current_row += 1
        current_row += 1

    misc_notes = extracted_data.get("misc_notes", "")
    if misc_notes.strip():
        ws.cell(row=current_row, column=1, value="Miscellaneous Notes").font = bold_font
        current_row += 1
        ws.merge_cells(start_row=current_row, start_column=1, end_row=current_row, end_column=9)
        cell = ws.cell(row=current_row, column=1, value=misc_notes)
        cell.data_type = "s"
        cell.font = normal_font
        cell.alignment = Alignment(wrap_text=True, vertical="top")

    wb.save(output_path)
