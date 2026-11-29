import openpyxl

from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

<<<<<<< HEAD

def build_workbook(results, output_path, template_path=None, extracted_data=None):
=======
def build_workbook(results, output_path, template_path=None, extracted_data=None):
    if extracted_data is None:
        extracted_data = {}
        
>>>>>>> 82c2ebf6e9dd4e76385db7b362a33075a245b89e
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Transcribed Form"

<<<<<<< HEAD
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
        if "outside" in values[0].lower() or "outside" in values[1].lower():
            for column in (4, 5, 6, 7, 9):
                cell = ws.cell(row=12, column=column)
                cell.value = values[column - 1]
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
=======
    # Set exact column widths from Servidyne template
    cols = [11, 19, 9, 9, 13, 19, 9, 13, 52]
    for i, w in enumerate(cols, 1):
        ws.column_dimensions[get_column_letter(i)].width = w

    bold_font = Font(name='Calibri', size=11, bold=True)
    norm_font = Font(name='Calibri', size=11)
    
    thin = Side(border_style="thin", color="000000")
    border = Border(top=thin, left=thin, right=thin, bottom=thin)
    
    # Official Servidyne Header Green (#E2EEDA) and Outside Air Dark Gray
    green_fill = PatternFill(start_color="E2EEDA", end_color="E2EEDA", fill_type="solid")
    dark_fill = PatternFill(start_color="A6A6A6", end_color="A6A6A6", fill_type="solid") 

    # 1. Top Instructions
    ws.cell(row=1, column=1, value="Instructions: Copy handwritten IAQ notes to this spreadsheet. Feel free to add in the notes column anything you observed/saw/should know.").font = bold_font
    ws.cell(row=2, column=1, value="SUS team only: For the Arc Upload spreadsheet, do not include outside air or any floors with no people present.").font = norm_font
    
    # 2. Header values
    completed_by = extracted_data.get("completed_by", "")
    co2_meter = extracted_data.get("co2_meter_number", "")
    building_name = extracted_data.get("building_name", "")
    date = extracted_data.get("date", "")
    
    ws.cell(row=4, column=1, value=f"Site visit conducted by: {completed_by}").font = norm_font
    ws.cell(row=5, column=1, value=f"CO2 meter #: {co2_meter}").font = norm_font
    ws.cell(row=6, column=1, value=f"{building_name}").font = norm_font
    ws.cell(row=7, column=1, value=f"Testing Date: {date}").font = norm_font

    # 3. Table Headers
    ws.cell(row=9, column=1, value="Floor").font = bold_font
    ws.merge_cells("A9:A11")
    
    ws.cell(row=9, column=2, value="Suite #/Tenant/Space").font = bold_font
    ws.merge_cells("B9:B11")
    
    ws.cell(row=9, column=3, value="Reading ").font = bold_font
    ws.merge_cells("C9:H9")
    
    ws.cell(row=10, column=3, value="Light\n(fc)").font = bold_font
    ws.merge_cells("C10:C11")
    
    ws.cell(row=10, column=4, value="Temp\n(°F)").font = bold_font
    ws.merge_cells("D10:D11")
    
    ws.cell(row=10, column=5, value="RH \n(%)").font = bold_font
    ws.merge_cells("E10:E11")
    
    ws.cell(row=10, column=6, value="Time").font = bold_font
    ws.merge_cells("F10:F11")
    
    ws.cell(row=10, column=7, value="CO2 (ppm)").font = bold_font
    ws.merge_cells("G10:G11")
    
    ws.cell(row=10, column=8, value="TVOC (µg/m3) ").font = bold_font
    ws.merge_cells("H10:H11")
    
    ws.cell(row=9, column=9, value="Notes").font = bold_font
    ws.merge_cells("I9:I11")
    
    # Style Headers with Servidyne Green
    for row in ws['A9:I11']:
        for cell in row:
            cell.alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)
            cell.border = border
            cell.fill = green_fill
            
    # 4. Outside Air Row (Row 12)
    ws.cell(row=12, column=2, value="Outside Air").font = bold_font
    for c in range(1, 10):
        cell = ws.cell(row=12, column=c)
        cell.border = border
        # Block out Light (1), reading filler (3), and TVOC (8) for Outside Air
        if c in [1, 3, 8]:
            cell.fill = dark_fill
        
    current_row = 13
    table_data = extracted_data.get("table_data", [])
    
    for row_dict in table_data:
        floor = str(row_dict.get("floor", "")).strip()
        space = str(row_dict.get("space", "")).strip()
        
        is_outside = ("outside" in floor.lower() or "outside" in space.lower())
        
        # If it identifies Outside Air, inject it into row 12 instead of making a new row
        if is_outside:
            ws.cell(row=12, column=4, value=row_dict.get("temp_f", "")).font = norm_font
            ws.cell(row=12, column=5, value=row_dict.get("rh_pct", "")).font = norm_font
            ws.cell(row=12, column=6, value=row_dict.get("time", "")).font = norm_font
            ws.cell(row=12, column=7, value=row_dict.get("co2_ppm", "")).font = norm_font
            ws.cell(row=12, column=9, value=row_dict.get("comments", "")).font = norm_font
        else:
            if not any(str(v).strip() for v in row_dict.values()):
                continue 
                
            ws.cell(row=current_row, column=1, value=floor).font = norm_font
            ws.cell(row=current_row, column=2, value=space).font = norm_font
            ws.cell(row=current_row, column=3, value=row_dict.get("light_fc", "")).font = norm_font
            ws.cell(row=current_row, column=4, value=row_dict.get("temp_f", "")).font = norm_font
            ws.cell(row=current_row, column=5, value=row_dict.get("rh_pct", "")).font = norm_font
            ws.cell(row=current_row, column=6, value=row_dict.get("time", "")).font = norm_font
            ws.cell(row=current_row, column=7, value=row_dict.get("co2_ppm", "")).font = norm_font
            ws.cell(row=current_row, column=8, value=row_dict.get("voc_ug_m3", "")).font = norm_font
            ws.cell(row=current_row, column=9, value=row_dict.get("comments", "")).font = norm_font
            
            for c in range(1, 10):
                cell = ws.cell(row=current_row, column=c)
                cell.border = border
                if c in [1, 3, 4, 5, 6, 7, 8]:
                    cell.alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)
                else:
                    cell.alignment = Alignment(horizontal='left', vertical='center', wrap_text=True)
                    
            current_row += 1
            
    # 5. Add Skipped Floors and Misc Notes at bottom
    current_row += 2 
    
    skipped = extracted_data.get("skipped_floors", [])
    if skipped:
        ws.cell(row=current_row, column=1, value="Skipped Floors").font = bold_font
        ws.cell(row=current_row, column=2, value="Why?").font = bold_font
        ws.cell(row=current_row, column=1).border = border
        ws.cell(row=current_row, column=2).border = border
        ws.cell(row=current_row, column=1).fill = green_fill
        ws.cell(row=current_row, column=2).fill = green_fill
>>>>>>> 82c2ebf6e9dd4e76385db7b362a33075a245b89e
        current_row += 1
        
        for sk in skipped:
            ws.cell(row=current_row, column=1, value=sk.get("floor", "")).font = norm_font
            ws.cell(row=current_row, column=2, value=sk.get("reason", "")).font = norm_font
            ws.cell(row=current_row, column=1).border = border
            ws.cell(row=current_row, column=2).border = border
            current_row += 1
            
    current_row += 1
    misc = extracted_data.get("misc_notes", "")
    if misc:
        ws.cell(row=current_row, column=1, value="Miscellaneous Notes").font = bold_font
        current_row += 1
        ws.cell(row=current_row, column=1, value=misc).font = norm_font
        ws.merge_cells(start_row=current_row, start_column=1, end_row=current_row, end_column=9)
        ws.cell(row=current_row, column=1).alignment = Alignment(wrap_text=True, vertical='top')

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
