import sys
from pathlib import Path

import pymupdf
from PySide6.QtCore import QLocale, QSettings, Qt, QTimer, QUrl
from PySide6.QtGui import QColor, QDesktopServices, QIcon, QImage, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QAbstractItemView,
    QMainWindow,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QProgressBar,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
    QSplitter,
    QFrame,
    QFileDialog,
    QMessageBox,
    QDialog,
    QLineEdit,
    QCheckBox,
    QSizePolicy,
    QStackedLayout,
)

from cloud_recognizer import configured_api_key
from worker import TranscriptionWorker, load_image, render_pdf_page

OUTPUT_HINT = "Excel and JSON files are saved beside the source form."
MEASUREMENT_LABELS = {
    "co2_meter_number": "CO₂ Meter Number",
    "co2_ppm": "CO₂ (ppm)",
    "light_fc": "Light (fc)",
    "rh_pct": "RH (%)",
    "temp_f": "Temp (°F)",
    "voc_ug_m3": "TVOC (µg/m³)",
}

STYLE = """
QMainWindow, QWidget#shell { background: #f3f6fb; }
QWidget { color: #17253b; font-family: "Segoe UI"; font-size: 13px; }
QFrame#masthead { background: #ffffff; border-bottom: 1px solid #dce4ef; }
QFrame#card { background: #ffffff; border: 1px solid #dce4ef; border-radius: 14px; }
QFrame#rule { background: #e4eaf3; }
QFrame#previewWell { background: #eef2f8; border: 1px solid #e0e7f1; border-radius: 10px; }
QLabel#brand { color: #13233e; font-size: 25px; font-weight: 700; }
QLabel#fileName, QLabel#sectionTitle, QLabel#emptyTitle { color: #17253b; font-weight: 700; }
QLabel#fileName { font-size: 15px; }
QLabel#sectionTitle { font-size: 17px; }
QLabel#muted, QLabel#outputStatus { color: #4d5e75; font-size: 12px; }
QLabel#status { color: #435671; font-size: 12px; font-weight: 600; }
QLabel#status[tone="active"] { color: #1c4ebc; }
QLabel#status[tone="success"] { color: #176247; }
QLabel#status[tone="error"] { color: #9b2b37; }
QLabel#percentage { color: #4d5e75; font-size: 12px; font-weight: 600; }

QPushButton {
    min-height: 20px; padding: 8px 14px; border: 1px solid transparent;
    border-radius: 8px; font-weight: 600;
}
QPushButton#primary { background: #2359d1; color: #ffffff; }
QPushButton#primary:hover { background: #1a4ab7; }
QPushButton#primary:pressed { background: #153a92; }
QPushButton#primary:focus { border: 2px solid #163777; padding: 7px 13px; }
QPushButton#secondary { background: #ffffff; color: #263954; border-color: #c8d4e4; }
QPushButton#secondary:hover { background: #f0f5fc; border-color: #9eb3d3; }
QPushButton#secondary:pressed { background: #e6eefb; }
QPushButton#secondary:focus, QPushButton#outputButton:focus { border-color: #2359d1; }
QPushButton#outputButton { background: #e8efff; color: #1b49ae; border-color: #cfdcf9; }
QPushButton#outputButton:hover { background: #dbe7ff; }
QPushButton#outputButton:pressed { background: #cadbff; }
QPushButton#primary:disabled, QPushButton#secondary:disabled, QPushButton#outputButton:disabled {
    background: #edf1f6; color: #63738a; border-color: #e0e7f0;
}

QProgressBar { border: none; border-radius: 3px; background: #e4ebf6; }
QProgressBar::chunk { background: #2359d1; border-radius: 3px; }
QProgressBar[complete="true"]::chunk { background: #23815d; }
QSplitter::handle:horizontal { background: #dce4ef; margin: 26px 6px; border-radius: 1px; }
QSplitter::handle:horizontal:hover { background: #9bb3d9; }
QTableWidget {
    background: #ffffff; alternate-background-color: #f5f8fd; border: 1px solid #e1e8f2;
    border-radius: 8px; selection-background-color: #dbe8ff; selection-color: #163764;
}
QTableWidget::item { padding: 5px 7px; }
QTableWidget QScrollBar:vertical { width: 12px; background: #f2f5fa; }
QTableWidget QScrollBar::handle:vertical {
    background: #bbc9dc; border-radius: 4px; margin: 0 2px; min-height: 26px;
}
QTableWidget QScrollBar::handle:vertical:hover { background: #91a8c5; }
QTableWidget QScrollBar::add-line:vertical, QTableWidget QScrollBar::sub-line:vertical { height: 0; }
QTableWidget QScrollBar::add-page:vertical, QTableWidget QScrollBar::sub-page:vertical { background: none; }
QHeaderView { background: #edf2fb; }
QHeaderView::section {
    background: #edf2fb; color: #344a68; border: none; border-bottom: 1px solid #dfe7f3;
    padding: 8px 7px; font-size: 12px; font-weight: 600;
}

QMessageBox, QDialog { background: #172033; }
QMessageBox QLabel, QDialog QLabel, QDialog QCheckBox { color: #ffffff; }
QMessageBox QPushButton, QDialog QPushButton { background: #2563eb; color: #ffffff; }
QMessageBox QPushButton:hover, QDialog QPushButton:hover { background: #1d4ed8; }
QMessageBox QPushButton:focus, QDialog QPushButton:focus { border-color: #a7c5ff; }
QDialog QLabel#dialogTitle { font-size: 20px; font-weight: 700; }
QDialog QLabel#dialogHint { color: #c4d1e7; }
QDialog QPushButton#dialogCancel { background: #24334f; border-color: #5c7197; }
QDialog QPushButton#dialogCancel:hover { background: #2d4063; }
QDialog QPushButton#dialogCancel:focus { border-color: #a7c5ff; }
QDialog QLineEdit { background: #2a3752; color: #ffffff; border: 1px solid #667fa9; border-radius: 8px; padding: 8px 10px; }
QDialog QLineEdit:focus, QDialog QCheckBox:focus { border-color: #a7c5ff; }
"""


def document_mark(size, foreground, background):
    pixmap = QPixmap(2 * size, 2 * size)
    pixmap.setDevicePixelRatio(2)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.scale(size / 40, size / 40)
    painter.setPen(Qt.NoPen)
    painter.setBrush(QColor(background))
    painter.drawRoundedRect(0, 0, 40, 40, 11, 11)
    painter.setBrush(Qt.NoBrush)
    painter.setPen(QPen(QColor(foreground), 1.7, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    painter.drawRoundedRect(12, 9, 16, 22, 3, 3)
    painter.drawLine(16, 15, 21, 15)
    painter.drawLine(16, 20, 24, 20)
    painter.drawLine(16, 25, 24, 25)
    painter.end()
    return pixmap


class FileNameLabel(QLabel):
    def __init__(self):
        super().__init__()
        self.setObjectName("fileName")
        self.setTextFormat(Qt.PlainText)
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.set_name("No form selected")

    def set_name(self, name):
        self.name = name
        self.setToolTip(name)
        self.setText(self.fontMetrics().elidedText(name, Qt.ElideMiddle, self.width()))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.setText(self.fontMetrics().elidedText(self.name, Qt.ElideMiddle, event.size().width()))


class FormPreview(QLabel):
    def __init__(self):
        super().__init__()
        self.source = QPixmap()
        self.setAlignment(Qt.AlignCenter)
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Ignored)
        self.setAccessibleName("Form preview")

    def set_source(self, pixmap):
        self.source = pixmap
        self.update_pixmap()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.update_pixmap()

    def update_pixmap(self):
        if self.source.isNull():
            self.clear()
            return
        scale = self.devicePixelRatioF()
        pixmap = self.source.scaled(self.size() * scale, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        pixmap.setDevicePixelRatio(scale)
        self.setPixmap(pixmap)


class SettingsDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Transcribbl Settings")
        self.setMinimumWidth(432)

        self.settings = QSettings("Transcribbl", "Transcribbl")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 22)
        layout.setSpacing(12)

        heading = QLabel("Gemini API key")
        heading.setObjectName("dialogTitle")
        layout.addWidget(heading)

        hint = QLabel("Enter the key used for cloud transcription.")
        hint.setObjectName("dialogHint")
        layout.addWidget(hint)

        self.key_input = QLineEdit()
        self.key_input.setEchoMode(QLineEdit.Password)
        self.key_input.setPlaceholderText("Paste your API key")
        self.key_input.setAccessibleName("Gemini API key")

        saved_key = self.settings.value("api_key", "")
        if saved_key:
            self.key_input.setText(saved_key)

        layout.addWidget(self.key_input)

        show_key = QCheckBox("Show API key")
        show_key.toggled.connect(
            lambda checked: self.key_input.setEchoMode(
                QLineEdit.Normal if checked else QLineEdit.Password
            )
        )
        layout.addWidget(show_key)
        layout.addSpacing(8)

        button_layout = QHBoxLayout()
        button_layout.addStretch()
        self.cancel_btn = QPushButton("Cancel")
        self.cancel_btn.setObjectName("dialogCancel")
        self.cancel_btn.clicked.connect(self.reject)
        self.save_btn = QPushButton("Save")
        self.save_btn.setDefault(True)
        self.save_btn.clicked.connect(self.save_key)
        button_layout.addWidget(self.cancel_btn)
        button_layout.addWidget(self.save_btn)
        layout.addLayout(button_layout)
        self.key_input.setFocus()

    def save_key(self):
        key = self.key_input.text().strip()
        if not key:
            QMessageBox.warning(self, "Error", "API Key cannot be empty.")
            return

        self.settings.setValue("api_key", key)
        self.accept()


class Window(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Transcribbl")
        self.resize(1240, 800)
        self.setMinimumSize(760, 510)
        self.setStyleSheet(STYLE)

        self.path = None
        self.results = []
        self.output = None
        self.worker = None

        shell = QWidget()
        shell.setObjectName("shell")
        self.setCentralWidget(shell)
        root = QVBoxLayout(shell)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(self.build_header())

        body = QVBoxLayout()
        body.setContentsMargins(26, 20, 26, 17)
        body.setSpacing(16)
        body.addWidget(self.build_controls())
        body.addWidget(self.build_workspace(), 1)
        body.addLayout(self.build_footer())
        root.addLayout(body, 1)
        self.pick.setFocus()

        settings = QSettings("Transcribbl", "Transcribbl")
        if not settings.value("api_key", ""):
            QTimer.singleShot(400, self.open_settings)

    def build_header(self):
        header = QFrame()
        header.setObjectName("masthead")
        layout = QHBoxLayout(header)
        layout.setContentsMargins(26, 16, 26, 16)
        layout.setSpacing(12)

        mark = document_mark(44, "#ffffff", "#2359d1")
        icon = QLabel()
        icon.setPixmap(mark)
        self.setWindowIcon(QIcon(mark))
        layout.addWidget(icon)

        brand = QVBoxLayout()
        brand.setSpacing(1)
        title = QLabel("Transcribbl")
        title.setObjectName("brand")
        subtitle = QLabel("Servidyne IAQ form transcriber")
        subtitle.setObjectName("muted")
        brand.addWidget(title)
        brand.addWidget(subtitle)
        layout.addLayout(brand)
        layout.addStretch()

        self.settings_btn = QPushButton("Settings")
        self.settings_btn.setObjectName("secondary")
        self.settings_btn.clicked.connect(self.open_settings)
        layout.addWidget(self.settings_btn)
        return header

    def build_controls(self):
        card = QFrame()
        card.setObjectName("card")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(16, 14, 16, 12)
        layout.setSpacing(11)

        file_row = QHBoxLayout()
        file_row.setSpacing(10)
        icon = QLabel()
        icon.setPixmap(document_mark(40, "#2359d1", "#ecf2ff"))
        file_row.addWidget(icon)

        file_info = QVBoxLayout()
        file_info.setSpacing(2)
        self.fn = FileNameLabel()
        self.fd = QLabel("PDF, PNG, JPEG or TIFF")
        self.fd.setObjectName("muted")
        file_info.addWidget(self.fn)
        file_info.addWidget(self.fd)
        file_row.addLayout(file_info, 1)

        self.pick = QPushButton("Choose File")
        self.pick.setObjectName("primary")
        self.pick.clicked.connect(self.select)
        self.run = QPushButton("Transcribe Form")
        self.run.setObjectName("primary")
        self.run.setEnabled(False)
        self.run.clicked.connect(self.start)
        file_row.addWidget(self.pick)
        file_row.addWidget(self.run)
        layout.addLayout(file_row)

        rule = QFrame()
        rule.setObjectName("rule")
        rule.setFixedHeight(1)
        layout.addWidget(rule)

        progress_row = QHBoxLayout()
        progress_row.setSpacing(10)
        self.status = QLabel("Waiting for a form")
        self.status.setObjectName("status")
        self.status.setTextFormat(Qt.PlainText)
        progress_row.addWidget(self.status)
        progress_row.addStretch()
        self.bar = QProgressBar()
        self.bar.setFixedHeight(6)
        self.bar.setFixedWidth(136)
        self.bar.setTextVisible(False)
        self.bar.setValue(0)
        self.bar.setAccessibleName("Transcription progress")
        progress_row.addWidget(self.bar)
        self.pct = QLabel("0%")
        self.pct.setObjectName("percentage")
        self.pct.setMinimumWidth(34)
        self.pct.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        progress_row.addWidget(self.pct)
        layout.addLayout(progress_row)
        return card

    def build_workspace(self):
        splitter = QSplitter(Qt.Horizontal)
        splitter.setChildrenCollapsible(False)
        splitter.setHandleWidth(15)

        results_panel = QFrame()
        results_panel.setObjectName("card")
        results_layout = QVBoxLayout(results_panel)
        results_layout.setContentsMargins(16, 14, 16, 16)
        results_layout.setSpacing(12)

        results_heading = QHBoxLayout()
        title = QLabel("Extracted Form Data")
        title.setObjectName("sectionTitle")
        results_heading.addWidget(title)
        results_heading.addStretch()
        self.field_count = QLabel()
        self.field_count.setObjectName("muted")
        results_heading.addWidget(self.field_count)
        results_layout.addLayout(results_heading)

        self.table = QTableWidget(0, 4)
        self.table.setAccessibleName("Extracted form data")
        self.table.setHorizontalHeaderLabels(["Page", "Field", "Row", "Recognized Text"])
        self.table.setAlternatingRowColors(True)
        self.table.setShowGrid(False)
        self.table.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.table.verticalHeader().hide()
        self.table.verticalHeader().setDefaultSectionSize(35)
        header = self.table.horizontalHeader()
        header.setDefaultAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        header.resizeSection(0, 54)
        header.resizeSection(1, 135)
        header.resizeSection(2, 50)
        header.setSectionResizeMode(3, QHeaderView.Stretch)
        for column in (0, 2):
            self.table.horizontalHeaderItem(column).setTextAlignment(Qt.AlignCenter)

        table_area = QWidget()
        table_stack = QStackedLayout(table_area)
        table_stack.setStackingMode(QStackedLayout.StackAll)
        table_stack.addWidget(self.table)
        self.results_empty = QLabel("No results yet")
        self.results_empty.setObjectName("emptyTitle")
        self.results_empty.setAlignment(Qt.AlignCenter)
        self.results_empty.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.results_empty.setContentsMargins(0, 32, 0, 0)
        table_stack.addWidget(self.results_empty)
        table_stack.setCurrentWidget(self.results_empty)
        results_layout.addWidget(table_area, 1)

        preview_panel = QFrame()
        preview_panel.setObjectName("card")
        preview_layout = QVBoxLayout(preview_panel)
        preview_layout.setContentsMargins(16, 14, 16, 16)
        preview_layout.setSpacing(12)
        preview_heading = QHBoxLayout()
        preview_title = QLabel("Form Preview")
        preview_title.setObjectName("sectionTitle")
        preview_heading.addWidget(preview_title)
        preview_heading.addStretch()
        self.page_label = QLabel()
        self.page_label.setObjectName("muted")
        preview_heading.addWidget(self.page_label)
        preview_layout.addLayout(preview_heading)

        preview_well = QFrame()
        preview_well.setObjectName("previewWell")
        well_layout = QVBoxLayout(preview_well)
        well_layout.setContentsMargins(14, 14, 14, 14)
        self.preview_stack = QStackedLayout()
        well_layout.addLayout(self.preview_stack)
        self.preview = FormPreview()
        self.preview_stack.addWidget(self.preview)

        self.preview_placeholder = QWidget()
        placeholder_layout = QVBoxLayout(self.preview_placeholder)
        placeholder_layout.setContentsMargins(0, 0, 0, 0)
        placeholder_layout.setSpacing(10)
        placeholder_layout.addStretch()
        icon = QLabel()
        icon.setPixmap(document_mark(52, "#4c6b99", "#dfe8f6"))
        placeholder_layout.addWidget(icon, 0, Qt.AlignHCenter)
        self.preview_empty = QLabel("Choose a file to preview the form")
        self.preview_empty.setObjectName("muted")
        self.preview_empty.setAlignment(Qt.AlignCenter)
        self.preview_empty.setWordWrap(True)
        placeholder_layout.addWidget(self.preview_empty)
        placeholder_layout.addStretch()
        self.preview_stack.addWidget(self.preview_placeholder)
        self.preview_stack.setCurrentWidget(self.preview_placeholder)
        preview_layout.addWidget(preview_well, 1)

        splitter.addWidget(results_panel)
        splitter.addWidget(preview_panel)
        splitter.setSizes([650, 500])
        return splitter

    def build_footer(self):
        footer = QHBoxLayout()
        self.msg = QLabel(OUTPUT_HINT)
        self.msg.setObjectName("outputStatus")
        footer.addWidget(self.msg)
        footer.addStretch()
        credit = QLabel("By Harshaa Rajarajan & Becca Golden")
        credit.setObjectName("muted")
        footer.addWidget(credit)
        self.open = QPushButton("Open Excel Output")
        self.open.setObjectName("outputButton")
        self.open.setEnabled(False)
        self.open.clicked.connect(self.open_excel)
        footer.addWidget(self.open)
        return footer

    def open_settings(self):
        dialog = SettingsDialog(self)
        dialog.exec()

    def select(self):
        selected_path, _ = QFileDialog.getOpenFileName(
            self,
            "Select Handwritten Form",
            "",
            "Form Files (*.pdf *.png *.jpg *.jpeg *.tif *.tiff)",
        )
        if not selected_path:
            return

        self.path = Path(selected_path)
        self.fn.set_name(self.path.name)
        file_type = self.path.suffix.lstrip(".").upper()
        try:
            size = QLocale().formattedDataSize(self.path.stat().st_size, 1, QLocale.DataSizeTraditionalFormat)
            self.fd.setText(f"{file_type}  ·  {size}")
        except OSError:
            self.fd.setText(file_type)
        self.pick.setObjectName("secondary")
        self.pick.style().unpolish(self.pick)
        self.pick.style().polish(self.pick)
        self.run.setEnabled(True)
        self.clear_results("No results yet")
        self.set_status_tone("neutral")
        self.progress(0, "Ready to transcribe")

        self.preview.set_source(QPixmap())
        self.preview_stack.setCurrentWidget(self.preview_placeholder)
        self.page_label.clear()
        try:
            if self.path.suffix.lower() == ".pdf":
                with pymupdf.open(self.path) as document:
                    image = render_pdf_page(document[0])
                    self.page_label.setText(f"Page 1 of {document.page_count}")
            else:
                image = load_image(self.path)
            self.show_preview(image)
        except Exception:
            self.preview_empty.setText("Preview unavailable for this file")

    def start(self):
        if not configured_api_key():
            QMessageBox.warning(
                self,
                "API Key Missing",
                "Please configure your Google Gemini API Key in Settings before transcribing.",
            )
            self.open_settings()
            return

        output = self.path.with_name(f"{self.path.stem}_transcribed.xlsx")
        self.clear_results("Transcribing form…")
        self.set_status_tone("active")
        self.progress(0, "Starting transcription")
        self.run.setEnabled(False)
        self.pick.setEnabled(False)
        self.worker = TranscriptionWorker(self.path, output)
        self.worker.progress.connect(self.progress)
        self.worker.status.connect(self.status.setText)
        self.worker.preview_ready.connect(self.show_preview)
        self.worker.completed.connect(self.done)
        self.worker.failed.connect(self.fail)
        self.worker.start()

    def set_status_tone(self, tone):
        self.status.setProperty("tone", tone)
        self.bar.setProperty("complete", tone == "success")
        for widget in (self.status, self.bar):
            widget.style().unpolish(widget)
            widget.style().polish(widget)
            widget.update()

    def progress(self, value, message):
        self.bar.setValue(value)
        self.pct.setText(f"{value}%")
        self.status.setText(message)

    def show_preview(self, pil_img):
        rgb = pil_img.convert("RGB")
        width, height = rgb.size
        image = QImage(
            rgb.tobytes("raw", "RGB"), width, height, 3 * width, QImage.Format_RGB888
        ).copy()
        self.preview_stack.setCurrentWidget(self.preview)
        self.preview.set_source(QPixmap.fromImage(image))

    def clear_results(self, empty_message):
        self.results = []
        self.output = None
        self.table.setRowCount(0)
        self.field_count.clear()
        self.results_empty.setText(empty_message)
        self.results_empty.show()
        self.msg.setText(OUTPUT_HINT)
        self.open.setEnabled(False)

    def done(self, results, review, output):
        self.results = results
        self.output = output
        self.refresh()
        self.run.setEnabled(True)
        self.pick.setEnabled(True)
        self.open.setEnabled(True)

        self.msg.setText("Excel workbook and JSON saved beside the source form.")
        self.set_status_tone("success")
        self.progress(100, "Transcription complete")

    def fail(self, error):
        self.run.setEnabled(True)
        self.pick.setEnabled(True)
        self.results_empty.setText("No results yet")
        self.set_status_tone("error")
        self.progress(0, "Transcription failed")
        QMessageBox.critical(self, "Transcription Error", error)

    def refresh(self):
        rows = self.results
        self.table.setRowCount(len(rows))
        self.field_count.setText(f"{len(rows)} {'field' if len(rows) == 1 else 'fields'}")
        self.results_empty.setText("No fields found")
        self.results_empty.setVisible(not rows)

        for row, result in enumerate(rows):
            field = result["field"]
            values = [
                str(result.get("page", "")),
                MEASUREMENT_LABELS.get(field, field.replace("_", " ").title()),
                "—" if result.get("row") is None else str(result["row"] + 1),
                result.get("text") or "—",
            ]
            for column, value in enumerate(values):
                item = QTableWidgetItem(value)
                if column in (0, 2):
                    item.setTextAlignment(Qt.AlignCenter)
                if column in (1, 3):
                    item.setToolTip(value)
                self.table.setItem(row, column, item)

    def open_excel(self):
        if self.output:
            QDesktopServices.openUrl(QUrl.fromLocalFile(self.output))


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    x = Window()
    x.show()
    sys.exit(app.exec())
