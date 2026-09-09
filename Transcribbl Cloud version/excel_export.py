import openpyxl
from openpyxl.styles import Font, Alignment, Border, Side, PatternFill
from openpyxl.utils import get_column_letter

def build_workbook(results, output_path, template_path=None):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Transcribed Form"

    # Set column widths to match the PDF layout
    cols = [6, 40, 12, 12, 12, 12, 12, 12, 45]
    for i, w in enumerate(cols, 1):
        ws.column_dimensions[get_column_letter(i)].width = w

    bold_font = Font(name='Calibri', size=11, bold=True)
    norm_font = Font(name='Calibri', size=11)
    
    thin_border = Border(
        top=Side(style='thin'), left=Side(style='thin'), 
        right=Side(style='thin'), bottom=Side(style='thin')
    )
    underline = Border(bottom=Side(style='thin'))

    checks = [
        "☐ Inspect major ventilation systems and take screenshots of BAS. If there are AHUs per floor, inspect a sample of them.",
        "☐ Find all the energy and water meters. Take a picture and confirm what area they serve.",
        "☐ Take at least one reading per floor in an occupied tenant space. If vacant, unoccupied, or under construction, note below.",
        "☐ Take a picture of the devices after each reading and mark the location of each reading on the floor plans.",
        "☐ Message LEED Project Manager to end TVOC rental with Pine."
    ]
    
    headers = ["Building Name:", "Completed By:", "Date:", "Building Escort:", "CO2 Meter #:"]
    
    header_vals = {h: "" for h in ["building_name", "completed_by", "date", "building_escort", "co2_meter_number"]}
    for r in results:
        if r["row"] is None and r["field"] in header_vals:
            header_vals[r["field"]] = r.get("text", "")

    # Top Section: Swapped positions (Headers on Left, Checks on Right)
    for i in range(5):
        row = i + 1
        
        # Header Label (Cols 1-2)
        cell_label = ws.cell(row=row, column=1, value=headers[i])
        cell_label.font = bold_font
        cell_label.alignment = Alignment(horizontal='right')
        ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=2)
        
        # Header Value (Cols 3-5)
        keys = ["building_name", "completed_by", "date", "building_escort", "co2_meter_number"]
        val = header_vals[keys[i]]
        
        # Apply underline to all cells in the merge range so the line spans correctly across C, D, and E
        for col_idx in range(3, 6):
            ws.cell(row=row, column=col_idx).border = underline
            
        cell_val = ws.cell(row=row, column=3, value=val)
        cell_val.font = norm_font
        cell_val.alignment = Alignment(horizontal='left')
        ws.merge_cells(start_row=row, start_column=3, end_row=row, end_column=5)
        
        # Checkboxes (Cols 6-9)
        cell_check = ws.cell(row=row, column=6, value=checks[i])
        cell_check.font = norm_font
        cell_check.alignment = Alignment(horizontal='left')
        ws.merge_cells(start_row=row, start_column=6, end_row=row, end_column=9)
        
    # Table Headers
    ws.cell(row=7, column=1, value="Floor").font = bold_font
    ws.merge_cells("A7:A8")
    
    ws.cell(row=7, column=2, value="Space\n(tenant, suite number + open office,\nprivate office, or reception)").font = bold_font
    ws.merge_cells("B7:B8")
    
    ws.cell(row=7, column=3, value="IAQ").font = bold_font
    ws.merge_cells("C7:F7")
    
    ws.cell(row=7, column=7, value="Data Point 1").font = bold_font
    ws.merge_cells("G7:H7")
    
    ws.cell(row=7, column=9, value="COMMENTS\n(approx. # of people, any smells, damper closed/open, notes about tenant)").font = bold_font
    ws.merge_cells("I7:I8")
    
    subheaders = ["Light (fc)", "Temp (°F)", "RH (%)", "Time", "CO2 (ppm)", "VOC (µg/m3)"]
    for i, sh in enumerate(subheaders, 3):
        ws.cell(row=8, column=i, value=sh).font = bold_font
        
    # Apply styling to all header cells
    for row in ws['A7:I8']:
        for cell in row:
            cell.border = thin_border
            cell.alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)

    # Table Data
    table_rows = {}
    for r in results:
        if r["row"] is not None:
            if r["row"] not in table_rows:
                table_rows[r["row"]] = {}
            table_rows[r["row"]][r["field"]] = r.get("text", "")
            
    col_map = {
        "floor": 1,
        "space": 2,
        "light_fc": 3,
        "temp_f": 4,
        "rh_pct": 5,
        "time": 6,
        "co2_ppm": 7,
        "voc_ug_m3": 8,
        "comments": 9
    }

    current_row = 9
    sorted_row_indices = sorted(table_rows.keys())
    
    for row_idx in sorted_row_indices:
        row_data = table_rows[row_idx]
        
        # Skip truly empty rows
        if not any(str(v).strip() for v in row_data.values()):
            continue
            
        for field, col_idx in col_map.items():
            cell = ws.cell(row=current_row, column=col_idx, value=row_data.get(field, ""))
            cell.font = norm_font
            cell.border = thin_border
            
            # Space and Comments are left aligned for readability; metrics are centered
            if col_idx in [2, 9]:
                cell.alignment = Alignment(vertical='center', wrap_text=True, horizontal='left')
            else:
                cell.alignment = Alignment(vertical='center', wrap_text=True, horizontal='center')
            
        current_row += 1

    wb.save(output_path)