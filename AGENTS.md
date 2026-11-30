# AGENTS.md — Transcribbl

This file describes the current Transcribbl desktop application and the constraints to preserve when changing it. Section 8 describes the Windows packaging requirements for a release.

---

## 1. Project Overview

- **Application Name:** Transcribbl
- **Branding / Attribution:** `Transcribbl` — *By Harshaa Rajarajan & Becca Golden* (Installer publisher: `Harshaa Rajarajan and Becca Golden`)
- **Purpose:** Windows desktop application that transcribes handwritten Servidyne environmental / Indoor Air Quality (IAQ) site visit forms (PDFs and scanned/photographed images) into formatted Excel workbooks (`.xlsx`) that strictly match Servidyne's official IAQ summary template.
- **Target Users:** Non-technical workplace coworkers on Windows laptops (often without Python installed and without local IT administrator privileges). Prioritize zero-setup reliability, clear UI feedback, and minimal executable bloat.
- **Primary Source Directory:** `Transcribbl Cloud version/`
- **Desktop entry point:** `Transcribbl Cloud version/gui.py`. The cloud directory's `README.md`, `main.py`, `extract.py`, and `form_layout.py` describe or implement the earlier local OCR workflow. `Transcribble Local Version/` contains the separate legacy implementation.

---

## 2. File Map

The active desktop application lives in `Transcribbl Cloud version/`.

| File | Responsibility |
| :--- | :--- |
| `gui.py` | PySide6 desktop entry point. Contains the main window (`Window`), `SettingsDialog`, progress and results controls, the resizable form preview, and Windows taskbar icon setup. |
| `worker.py` | `TranscriptionWorker(QThread)` renders each PDF page or EXIF-corrected image and calls `CloudFormRecognizer`. It saves the paired outputs after the complete form succeeds. |
| `cloud_recognizer.py` | `CloudFormRecognizer` + Pydantic extraction schemas (`FormExtraction`, `TableRow`, `SkippedFloor`) using the official `google-genai` SDK. |
| `transcription.py` | Combines page extractions, tracks source pages, holds editable fields, reopens versioned and legacy JSON sidecars, and saves the workbook and sidecar together. |
| `excel_export.py` | `build_workbook()` using `openpyxl` to programmatically construct the exact Servidyne IAQ Excel workbook (colors, merges, instructions, Outside Air row, Skipped Floors, Misc Notes). |
| `reading_tools.py` | Deterministic validation notices and an optional occupied-floor readings workbook for preparing Arc submissions. |
| `requirements.txt` | Python dependencies for the cloud desktop application. |
| `app_icon.ico` | Multi-resolution icon for the window, Windows executable, and installer. |
| `make_installer_images.py` | Generates the setup wizard artwork from `app_icon.ico` during the installer build. |
| `build.ps1`, `transcribbl.spec`, `installer.iss` | Build the Windows app bundle and compile the per-user installer. |

---

## 3. Tech Stack & Strict Dependency Rules

### Run from source

Activate the Python or Conda environment you intend to use in VS Code. From the repository root, run the following commands in PowerShell.

```powershell
Set-Location -LiteralPath '.\Transcribbl Cloud version'
python -m pip install -r requirements.txt
python gui.py
```

### Runtime packages
- **GUI:** `PySide6`
- **Cloud Vision AI:** `google-genai` (v1+ SDK via `from google import genai` and `from google.genai import types`)
- **Schemas:** `pydantic` v2+
- **PDF & Image Handling:** `PyMuPDF` (`pymupdf`) and `Pillow` (`PIL`)
- **Excel Export:** `openpyxl`
- **Optional developer dependency:** `python-dotenv` enables loading a local `.env` file when accessing a key at runtime.

### Dependencies to exclude from the cloud desktop application
1. **NO `google-generativeai`:** Deprecated and unsupported. Always use `google-genai`.
2. **NO `opencv-python` (`cv2`) or `numpy`:** Intentionally removed to reduce installer size by ~80–100 MB and eliminate Windows DLL errors on coworker PCs. Use `pymupdf` + `PIL` (`Image`, `ImageOps`) exclusively.
3. **NO `PyQt6`:** Use `PySide6` everywhere. Do not mix Qt bindings.

---

## 4. Architecture & Data Flow

1. **Startup (`gui.py`):**
   - Starts the PySide6 event loop in `gui.py` using the Fusion style.
   - Reads the saved appearance from `QSettings("Transcribbl", "Transcribbl")`. If `"api_key"` is empty, schedules `SettingsDialog` after 400 ms so the main window renders first. The developer key fallback is checked when transcription starts.
2. **File Selection (`Window.select()`):**
   - Accepts `*.pdf`, `*.png`, `*.jpg`, `*.jpeg`, `*.tif`, `*.tiff`.
   - Accepts a single form or a batch. Replacing the workspace asks about unsaved corrections. Files already written remain on disk.
   - Immediately renders the first PDF page or EXIF-corrected image. The scrollable preview offers page navigation, Fit page, Fit width, and fixed zoom levels. Selecting a result takes the preview to its source page.
3. **Background Transcription (`TranscriptionWorker.run()`):**
   - Checks the key and starts the worker from `Window.start()`. One worker runs at a time. The batch tracks individual file states, continues after a failure, and lets the user select and retry a failed file.
   - Emits `progress(int, str)`, `status(str)`, `preview_ready(PIL.Image)`, `completed(document, output_path)`, and `failed(str)`.
   - Instantiates `CloudFormRecognizer()` inside `run()` and sends each PDF page image to Gemini in order. The merged form uses the first nonblank value for each header, preserves conflicting alternatives for validation, keeps readings in source order, and deduplicates repeated skipped-floor and margin notes.
   - Writes two output files next to the input file:
     - `<input_stem>_transcribed.xlsx`
     - `<input_stem>_transcribed.json` (contains `structured_api_data` and `excel_mapped_results`)
   - Adds source-page provenance and validation acknowledgements to the JSON while retaining `structured_api_data` and `excel_mapped_results`. Stage both files and roll back the workbook if the JSON replacement fails. A failed page leaves existing outputs intact.
4. **Results and errors:**
   - A successful run displays editable recognized text and enables **Open Excel Output**. **Save Corrections** rebuilds both files from the edited document without contacting Gemini. Unsaved corrections disable the workbook link.
   - **Open Saved** accepts a new or pre-versioned Transcribbl JSON sidecar, even if the workbook or original form has moved. Link the original form when it cannot be located beside the sidecar.
   - Validation highlights unreadable or impossible measurements, conflicting page headers, and missing identifying fields. The user can retain intentional values and save that acknowledgement.
   - **Prepare Arc Readings** exports a separate workbook after the user selects occupied floors. It provides CO₂ and TVOC rows for copying into Arc's official Data Template. Complete missing audit numbers and TVOC end times in the official template.
   - A failed run re-enables file selection and transcription and clears the progress indicator.
   - `PermissionError` produces a user-friendly alert telling the user to close the `.xlsx` file in Microsoft Excel and retry.
   - Other exceptions emit the formatted traceback to `QMessageBox.critical`.
   - **No file logging:** Do not add automatic `.txt` crash log files unless explicitly requested by the user.

---

## 5. Critical Invariants (Do-Not-Break Rules)

### 5.1 Lazy API Key Validation
- Keep key lookup and validation lazy so `gui.py` can import and open Settings on a fresh installation.
- `Window.start()` and `CloudFormRecognizer` share `configured_api_key()`. The recognizer resolves the key in this order.
  1. Explicit `api_key` argument (if passed)
  2. `QSettings("Transcribbl", "Transcribbl").value("api_key", "")`
  3. `GEMINI_API_KEY` from the environment. If it is unset and `python-dotenv` is available, load the local `.env` and check again. This is a developer fallback.
  4. Raise `ValueError("API Key not configured. Please enter it in the Settings menu.")`
- **NEVER** revert `QSettings` org/app names to `"MySoftwareCo"`. Both `gui.py` and `cloud_recognizer.py` must strictly use `QSettings("Transcribbl", "Transcribbl")`.
- **NEVER** hardcode or commit API keys. Coworkers receive and paste the key manually once via the Settings dialog (which includes a "Show API key" checkbox).

### 5.2 GUI Styling & Windows Dark Mode Contrast
- The **Settings** dropdown contains **API Key** and a checkable **Dark Mode** action. Save appearance as the boolean `dark_mode` in per-user `QSettings`. Light mode is the default.
- The light workspace sets a default dark text color. Windows dark mode can supply a dark system background for dialogs, so preserve explicit dark backgrounds and light text in `STYLE` for `QDialog` and `QMessageBox`. Check labels, checkboxes, text fields, and buttons.
- Keep visible keyboard focus, menu text, and validation highlights readable in both themes at normal and high DPI.

### 5.3 No Legacy Local-OCR UI Elements
- This app was migrated from local OCR to Cloud VLM structured extraction.
- **Do NOT reintroduce:** confidence metric cards (`OVERALL CONFIDENCE`, `HIGH CONFIDENCE`, `CHECK RECOMMENDED`, `MANUAL REVIEW`), `REVIEW`/`CHECK` thresholds, "Show only fields requiring manual review" checkbox, confidence/status table columns, or "local transcription" wording.
- The GUI data table strictly has **4 columns**: `["Page", "Field", "Row", "Recognized Text"]`.
- The fixed `confidence` value in the worker's mapped results is a legacy compatibility placeholder. Keep it out of the GUI.

### 5.4 Pillow -> Qt Memory Safety & File Locks
- Always use `with pymupdf.open(...)` and `with Image.open(...)` context managers so Windows does not keep file handles locked.
- Always call `ImageOps.exif_transpose(img).convert("RGB")` when opening image files to handle rotated smartphone photos.
- In `Window.show_preview(pil_img)`, always call `.copy()` on `QImage(...)` created from `rgb.tobytes("raw", "RGB")` so Python garbage collection cannot free the underlying buffer while Qt renders the pixmap.
- Keep the original pixmap in `FormPreview`. Size its scrollable canvas according to the selected zoom and the available viewport.

### 5.5 PyInstaller Path Resolution
- Resolve bundled static assets such as `app_icon.ico` through `resource_path(filename)`. It checks `sys._MEIPASS` and falls back to `Path(__file__).resolve().parent`.

---

## 6. AI Extraction Contract (`cloud_recognizer.py`)

- **Model:** Currently configured as `self.model_name = "gemini-3.6-flash"` with `temperature=0.1`, `response_mime_type="application/json"`, and `response_schema=FormExtraction`. *(If Google updates model IDs or a 404 model error occurs, verify the current Gemini Flash Vision model identifier in AI Studio.)*
- **Pydantic Schema (`FormExtraction`):**
  - Header strings: `building_name`, `completed_by`, `date`, `building_escort`, `co2_meter_number`
  - `skipped_floors: list[SkippedFloor]` where each `SkippedFloor` has `floor` and `reason`
  - `misc_notes: str`
  - `table_data: list[TableRow]` where each `TableRow` has: `floor`, `space`, `light_fc`, `temp_f`, `rh_pct`, `time`, `co2_ppm`, `voc_ug_m3`, `comments`
- **Margin Note Classification Requirement:**
  - Handwritten notes at the top/margins of the form typically fall into two categories:
    1. **Skipped floors & reasons** (e.g., `"10, 24 - unoccupied"`, `"3, 4, 7, 18, 16 - vacant"`) -> MUST extract into `skipped_floors`.
    2. **General/miscellaneous observations** (e.g., `"Confirmed TVOC meter went to zero outside"`, `"10, 11, 12 - NRC to keep; give up other floors"`) -> MUST extract into `misc_notes`.

---

## 7. Servidyne Excel Template Specification (`excel_export.py`)

Generate the Servidyne IAQ summary layout directly with openpyxl. The reference workbook (`Copy readings into IAQ Measurement Summary - example.xlsx`) is absent from this checkout. Preserve the layout contract below and write transcribed values as literal text so Excel treats leading `=` characters as data.

### Sheet & Columns
- Sheet title: `"Transcribed Form"`
- Column widths (Cols A–I): `[11, 19, 9, 9, 13, 19, 9, 13, 52]`
- Font: `Calibri`, size `11` (bold for headers, Row 1 instructions, Outside Air label, bottom section headers).

### Exact Colors
- **Header Green:** `#E2EEDA` (derived from Excel Theme 9 `#70AD47` at 80% tint) — applied to `A9:I11` and the `Skipped Floors` / `Why?` header cells.
- **Outside Air Blocked Cells Dark Gray:** `#A6A6A6` — applied to Row 12 columns `1` (Floor), `3` (Light), and `8` (TVOC).

### Exact Row Layout
- **Row 1 (A1, bold):** `Instructions: Copy handwritten IAQ notes to this spreadsheet. Feel free to add in the notes column anything you observed/saw/should know.`
- **Row 2 (A2, normal):** `SUS team only: For the Arc Upload spreadsheet, do not include outside air or any floors with no people present.`
- **Row 4 (A4):** `Site visit conducted by: {completed_by}`
- **Row 5 (A5):** `CO2 meter #: {co2_meter_number}`
- **Row 6 (A6):** `{building_name}`
- **Row 7 (A7):** `Testing Date: {date}`
- **Rows 9–11 (Merged Green Headers, thin black borders, centered, wrap text):**
  - `A9:A11`: `Floor`
  - `B9:B11`: `Suite #/Tenant/Space`
  - `C9:H9`: `Reading `
  - `C10:C11`: `Light\n(fc)`
  - `D10:D11`: `Temp\n(°F)`
  - `E10:E11`: `RH \n(%)`
  - `F10:F11`: `Time`
  - `G10:G11`: `CO2 (ppm)`
  - `H10:H11`: `TVOC (µg/m3) `
  - `I9:I11`: `Notes`
- **Row 12 (Outside Air Row):**
  - `B12`: `"Outside Air"` (bold)
  - All cells `A12:I12` have thin borders; cols `1, 3, 8` have `#A6A6A6` fill.
  - **Outside Air Injection Logic:** When iterating `table_data`, if `"outside"` appears (case-insensitive) in either `floor` or `space`, put `temp_f` (col 4), `rh_pct` (col 5), `time` (col 6), `co2_ppm` (col 7), and `comments` (col 9) in Row 12. A blank Outside Air placeholder leaves prior values intact. If multiple Outside Air readings contain data, the template shows the last one and validation explains that the JSON retains them all.
- **Rows 13+ (Measurement Data):**
  - Skip rows where all values are blank/whitespace.
  - Center-align cols `1, 3, 4, 5, 6, 7, 8`; left-align cols `2` (`Space`) and `9` (`Notes`); enable `wrap_text=True` and thin borders on all cells.
- **Bottom Sections (leave 2 blank rows after last measurement row):**
  - **Skipped Floors Table** (if `skipped_floors` non-empty):
    - Header row: Col 1 = `"Skipped Floors"`, Col 2 = `"Why?"` (bold, `#E2EEDA` fill, thin border).
    - Data rows: Col 1 = `floor`, Col 2 = `reason` (thin border).
  - **Miscellaneous Notes** (if `misc_notes` contains text, with one blank row after the Skipped Floors table when present):
    - Header row: Col 1 = `"Miscellaneous Notes"` (bold).
    - Content row: Value in Col 1 merged across Cols `1..9`, `wrap_text=True`, `vertical='top'`.

---

## 8. Windows Release Packaging

### Build the installer

Install Inno Setup 6 on the build machine. Activate a 64-bit Windows Python environment and run these commands from `Transcribbl Cloud version/`.

```powershell
python -m pip install -r requirements.txt pyinstaller certifi
powershell -ExecutionPolicy Bypass -File .\build.ps1
```

Use `-InnoCompiler` to supply the full path to `ISCC.exe` if it is installed outside the default locations. Distribute `installer_output\Transcribbl_Setup_v1.0.exe`. Keep the API key separate from the installer and configure it in the app's Settings on each computer.

### Release requirements

- Build from `gui.py` with PyInstaller in `--onedir` mode and `console=False`. Use `collect_all` for `google.genai`, `pymupdf`, and `certifi` so the frozen app can reach Gemini over HTTPS. Exclude `cv2`, `numpy`, `tkinter`, `matplotlib`, `scipy`, `torch`, and `transformers`.
- Bundle a multi-resolution `app_icon.ico` with the executable and app resources. Use `Transcribbl.App.1.0` as the Windows AppUserModelID and verify the taskbar icon in the packaged app.
- Build the per-user installer with Inno Setup 6. Use `PrivilegesRequired=lowest` and `DefaultDirName={localappdata}\Programs\Transcribbl`, and keep the publisher from Section 1. The expected output is `installer_output\Transcribbl_Setup_v1.0.exe`.
- A portable release needs the entire `dist\Transcribbl\` directory, including the files alongside `Transcribbl.exe`.

---

## 9. Known Limitations & Troubleshooting Context

1. **Pages and image frames.** PDF pages are transcribed sequentially as one site visit. A multi-frame TIFF is read as a single image using its first frame.
2. **Gemini API errors.** For `503 UNAVAILABLE`, retry later. For `429 RESOURCE_EXHAUSTED`, check the project's quota, rate limits, and billing configuration.
3. **Windows Qt import errors.** Use the same interpreter in VS Code that you used to install `requirements.txt`. If `QtCore` reports a DLL load failure, test `python -c "from PySide6.QtCore import qVersion; print(qVersion())"` in the chosen environment. A working installation of `PySide6` in another isolated environment can distinguish an environment problem from an application startup problem.

---

## 10. Agent Verification Checklist

Run the regression suite from `Transcribbl Cloud version/` using the project's Python environment.

```powershell
$env:QT_QPA_PLATFORM = 'offscreen'
python -m unittest discover -s tests -v
```

Before finishing any code edit in this repository, verify:
- [ ] The cloud desktop application's imports and direct dependencies exclude `cv2`, `numpy`, `PyQt6`, and `google.generativeai`.
- [ ] No API key checks exist at module top-level (import time).
- [ ] `QSettings` uses `("Transcribbl", "Transcribbl")` everywhere.
- [ ] `gui.py` launches cleanly even when no API key is saved in the registry.
- [ ] `QDialog` and `QMessageBox` retain explicit high-contrast text/background styles.
- [ ] For GUI changes, select a PDF and a rotated JPEG and check the previews before transcription. Verify resizing, all four results columns, and that **Open Excel Output** targets the current workbook after success.
- [ ] For workflow changes, verify multi-page provenance, batch failure and retry, editing and reopening a saved sidecar, and the occupied-floor Arc preparation workbook.
- [ ] For changes to the worker or export path, run a synthetic form and check the `.xlsx` and `.json` sidecar beside the input. Use a simulated Gemini response for local regression checks and report separately whether a live API call was tested.
- [ ] `excel_export.py` preserves `#E2EEDA` headers, `#A6A6A6` Outside Air blocks, Row 12 Outside Air injection, and bottom `Skipped Floors` / `Miscellaneous Notes` sections.
- [ ] For packaging changes, verify that the build collects `google.genai`, `pymupdf`, and `certifi`, bundles `app_icon.ico`, and launches on Windows.
