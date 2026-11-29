from pathlib import Path
import traceback

import pymupdf
from PIL import Image, ImageOps
from PySide6.QtCore import QThread, Signal

from cloud_recognizer import CloudFormRecognizer
from transcription import combine_pages, save_transcription


def render_pdf_page(page):
    pixmap = page.get_pixmap(
        matrix=pymupdf.Matrix(2, 2), colorspace=pymupdf.csRGB, alpha=False
    )
    return Image.frombytes("RGB", (pixmap.width, pixmap.height), pixmap.samples)


def load_image(path):
    with Image.open(path) as image:
        return ImageOps.exif_transpose(image).convert("RGB")


def load_source_page(path, index=0):
    path = Path(path)
    if path.suffix.lower() == ".pdf":
        with pymupdf.open(path) as document:
            if document.page_count == 0:
                raise ValueError("The PDF contains no pages.")
            return render_pdf_page(document[index]), document.page_count
    return load_image(path), 1


class TranscriptionWorker(QThread):
    progress = Signal(int, str)
    status = Signal(str)
    preview_ready = Signal(object)
    completed = Signal(object, str)
    failed = Signal(str)

    def __init__(self, input_path, output_path, template_path=None):
        super().__init__()
        self.input_path = Path(input_path)
        self.output_path = Path(output_path)
        self.template_path = template_path

    def run(self):
        try:
            self.progress.emit(5, "Loading form")
            first_page, page_count = load_source_page(self.input_path)
            self.preview_ready.emit(first_page)
            self.status.emit("Connecting to the Vision API")
            recognizer = CloudFormRecognizer()

            def extractions():
                for index in range(page_count):
                    self.progress.emit(15 + 70 * index // page_count,
                                       f"Transcribing page {index + 1} of {page_count}...")
                    try:
                        image = first_page
                        if index:
                            image, actual_count = load_source_page(self.input_path, index)
                            if actual_count != page_count:
                                raise ValueError("The PDF changed during transcription. Select it again and retry.")
                        yield recognizer.process_document(image)
                    except Exception as error:
                        raise RuntimeError(f"Page {index + 1} of {page_count}: {error}") from error

            transcription = combine_pages(extractions(), self.input_path.name, page_count)
            self.progress.emit(90, "Saving Excel and JSON")
            try:
                save_transcription(transcription, self.output_path, self.template_path)
            except PermissionError:
                self.failed.emit(
                    f"Cannot save '{self.output_path.name}' or its JSON file.\n\n"
                    "Close the output in Microsoft Excel and any other app, check the folder "
                    "allows writing, and retry."
                )
                return

            self.progress.emit(100, "Complete")
            self.status.emit("Transcription complete")
            self.completed.emit(transcription, str(self.output_path))
        except Exception as error:
            message = str(error).strip() or type(error).__name__
            self.failed.emit(f"{message}\n\nFull traceback:\n{traceback.format_exc()}")
