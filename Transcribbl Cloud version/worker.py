from pathlib import Path
import json
import traceback
import pymupdf
from PIL import Image, ImageOps

from PySide6.QtCore import QThread, Signal

from cloud_recognizer import CloudFormRecognizer
from excel_export import build_workbook


def render_pdf_page(page):
    pixmap = page.get_pixmap(
        matrix=pymupdf.Matrix(2, 2), colorspace=pymupdf.csRGB, alpha=False
    )
    return Image.frombytes("RGB", (pixmap.width, pixmap.height), pixmap.samples)


def load_image(path):
    with Image.open(path) as image:
        return ImageOps.exif_transpose(image).convert("RGB")


class TranscriptionWorker(QThread):
    progress = Signal(int, str)
    status = Signal(str)
    preview_ready = Signal(object)
    pages_ready = Signal(object)
    completed = Signal(object, object, str)
    failed = Signal(str)

    def __init__(self, input_path, output_path, template_path=None):
        super().__init__()
        self.input_path = Path(input_path)
        self.output_path = Path(output_path)
        self.template_path = template_path

    def load_pages(self):
        suffix = self.input_path.suffix.lower()
        if suffix == ".pdf":
            with pymupdf.open(self.input_path) as document:
                return [render_pdf_page(page) for page in document]
        return [load_image(self.input_path)]

    def run(self):
        try:
            self.progress.emit(5, "Loading form")
            pages = self.load_pages()

            if not pages:
                raise ValueError("No pages found in document.")

            first_page = pages[0]
            self.preview_ready.emit(first_page)
            self.pages_ready.emit(pages)

            self.progress.emit(15, "Connecting to Vision API")
            self.status.emit("Analyzing document layout and handwriting via API...")

            recognizer = CloudFormRecognizer()

            self.progress.emit(40, "Extracting data (this may take a few seconds)...")
            extracted_data = recognizer.process_document(first_page)

            self.progress.emit(85, "Mapping results to Excel format")

            all_results = []
            all_review_items = []

            header_keys = [
                "building_name",
                "completed_by",
                "date",
                "building_escort",
                "co2_meter_number",
            ]

            for key in header_keys:
                all_results.append({
                    "page": 1,
                    "field": key,
                    "row": None,
                    "text": extracted_data.get(key, ""),
                    "confidence": 0.99,
                })

            for row_idx, row_dict in enumerate(extracted_data.get("table_data", [])):
                for field, text in row_dict.items():
                    if text and str(text).strip():
                        all_results.append({
                            "page": 1,
                            "field": field,
                            "row": row_idx,
                            "text": str(text),
                            "confidence": 0.99,
                        })

            self.progress.emit(92, "Creating Excel workbook")
            build_workbook(
                all_results,
                self.output_path,
                template_path=self.template_path,
<<<<<<< HEAD
                extracted_data=extracted_data,
=======
                extracted_data=extracted_data  # <--- Add this line
>>>>>>> 82c2ebf6e9dd4e76385db7b362a33075a245b89e
            )
            self.progress.emit(96, "Saving transcription data")
            json_path = self.output_path.with_suffix(".json")
            json_output = {
                "structured_api_data": extracted_data,
                "excel_mapped_results": all_results,
            }

            json_path.write_text(json.dumps(json_output, indent=2), encoding="utf-8")

            self.progress.emit(100, "Complete")
            self.status.emit("Transcription complete")
            self.completed.emit(all_results, all_review_items, str(self.output_path))

        except PermissionError:
            self.failed.emit(
                f"Cannot save the Excel file because it is currently open.\n\n"
                f"Please close '{self.output_path.name}' in Microsoft Excel and try again."
            )
        except Exception as error:
            full_error = traceback.format_exc()
            print("\n" + "=" * 70)
            print("TRANSCRIPTION ERROR")
            print("=" * 70)
            print(full_error)
            print("=" * 70 + "\n")

            if not str(error).strip():
                error_message = f"{type(error).__name__}: {repr(error)}"
            else:
                error_message = str(error)

            self.failed.emit(f"{error_message}\n\nFull traceback:\n{full_error}")
