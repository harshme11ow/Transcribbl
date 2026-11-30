import ctypes
import sys
from collections import deque
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QLocale, QSettings, QSignalBlocker, Qt, QTimer, QUrl
from PySide6.QtGui import QBrush, QColor, QDesktopServices, QIcon, QImage, QPainter, QPalette, QPen, QPixmap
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
    QComboBox,
    QDialogButtonBox,
    QInputDialog,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QScrollArea,
    QSizePolicy,
    QStackedLayout,
)

from cloud_recognizer import configured_api_key
from reading_tools import arc_floor_options, export_arc_readings, validation_issues
from transcription import Transcription, load_transcription, save_transcription
from worker import TranscriptionWorker, load_source_page

APP_USER_MODEL_ID = "Transcribbl.App.1.0"
OUTPUT_HINT = "Excel and JSON files are saved beside the source form."
FORM_FILTER = "Form Files (*.pdf *.png *.jpg *.jpeg *.tif *.tiff)"
FORM_SUFFIXES = {".pdf", ".png", ".jpg", ".jpeg", ".tif", ".tiff"}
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
QDialog QLineEdit, QDialog QPlainTextEdit, QDialog QListWidget, QMessageBox QTextEdit {
    background: #2a3752; color: #ffffff; border: 1px solid #667fa9; border-radius: 8px; padding: 8px 10px;
}
QDialog QLineEdit:focus, QDialog QCheckBox:focus { border-color: #a7c5ff; }
QComboBox {
    background: #ffffff; border: 1px solid #c8d4e4; border-radius: 7px;
    min-height: 22px; padding: 3px 22px 3px 7px;
}
QComboBox:focus { border-color: #2359d1; }
QComboBox:disabled { background: #edf1f6; }
QComboBox::drop-down { subcontrol-origin: padding; subcontrol-position: top right; width: 18px; border: none; }
QPushButton[compact="true"] { min-height: 18px; padding: 3px 8px; }
QScrollArea#previewScroll { background: #eef2f8; border: none; }
QMenu { background: #ffffff; border: 1px solid #c8d4e4; border-radius: 8px; padding: 4px; }
QMenu::item { padding: 6px 22px 6px 26px; border-radius: 4px; }
QMenu::item:selected { background: #e8efff; color: #163764; }
QMenu::item:disabled { color: #63738a; }
QMenu::separator { height: 1px; background: #dce4ef; margin: 4px 6px; }
"""

# Keep the light stylesheet's spacing and sizing when switching the workspace colors.
DARK_STYLE = """
QMainWindow, QWidget#shell { background: #101722; }
QWidget { color: #e6edf7; }
QFrame#masthead, QFrame#card { background: #192436; border-color: #314158; }
QFrame#rule { background: #314158; }
QFrame#previewWell { background: #111b2a; border-color: #314158; }
QScrollArea#previewScroll, QScrollArea#previewScroll > QWidget { background: #111b2a; }
QLabel#brand, QLabel#fileName, QLabel#sectionTitle, QLabel#emptyTitle { color: #f0f5ff; }
QLabel#muted, QLabel#outputStatus, QLabel#percentage, QLabel#status { color: #b1bed2; }
QLabel#status[tone="active"] { color: #a0c1ff; }
QLabel#status[tone="success"] { color: #83dbb0; }
QLabel#status[tone="error"] { color: #ffadb6; }

QPushButton#primary { background: #2b62d8; }
QPushButton#primary:hover { background: #2d5cc5; }
QPushButton#primary:pressed { background: #2048a5; }
QPushButton#primary:focus, QPushButton#secondary:focus, QPushButton#outputButton:focus,
QComboBox:focus, QTableWidget QLineEdit:focus { border-color: #a0c1ff; }
QPushButton#secondary, QComboBox { background: #223149; color: #e6edf7; border-color: #455a77; }
QPushButton#secondary:hover { background: #2b3e5a; border-color: #7189ad; }
QPushButton#secondary:pressed { background: #334b6e; }
QPushButton#outputButton { background: #263c63; color: #c5d9ff; border-color: #4b6797; }
QPushButton#outputButton:hover { background: #314e80; }
QPushButton#outputButton:pressed { background: #3a5b93; }
QPushButton#primary:disabled, QPushButton#secondary:disabled, QPushButton#outputButton:disabled,
QComboBox:disabled { background: #1a2434; color: #899ab2; border-color: #36455c; }

QProgressBar, QSplitter::handle:horizontal { background: #314158; }
QProgressBar::chunk { background: #78a6ff; }
QProgressBar[complete="true"]::chunk { background: #5fba92; }
QSplitter::handle:horizontal:hover { background: #7189ad; }
QTableWidget {
    background: #152032; alternate-background-color: #1c2a3e; border-color: #314158;
    selection-background-color: #365481; selection-color: #f0f5ff;
}
QTableWidget QLineEdit { background: #223149; color: #e6edf7; border: 1px solid #7189ad; }
QTableWidget QScrollBar:vertical { background: #152032; }
QTableWidget QScrollBar::handle:vertical { background: #566e8d; }
QTableWidget QScrollBar::handle:vertical:hover { background: #7189ad; }
QHeaderView, QHeaderView::section { background: #223149; color: #c5d1e4; border-bottom-color: #314158; }
QMenu, QComboBox QAbstractItemView { background: #223149; color: #e6edf7; border-color: #455a77; }
QMenu::item:selected, QComboBox QAbstractItemView::item:selected { background: #365481; color: #f0f5ff; }
QMenu::item:disabled { color: #899ab2; }
QMenu::separator { background: #455a77; }
"""


@dataclass
class FormJob:
    name: str
    source: Path | None
    output: Path
    document: Transcription | None = None
    state: str = "Ready"
    dirty: bool = False
    error: str = ""


def resource_path(filename):
    return Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent)) / filename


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


class FormPreview(QScrollArea):
    def __init__(self):
        super().__init__()
        self.setObjectName("previewScroll")
        self.source = QPixmap()
        self.zoom = 0.0
        self.canvas = QLabel()
        self.canvas.setScaledContents(True)
        self.setWidget(self.canvas)
        self.setAlignment(Qt.AlignCenter)
        self.setAccessibleName("Form preview")
        self.set_zoom(0.0)

    def set_source(self, pixmap):
        self.source = pixmap
        self.canvas.setPixmap(pixmap)
        self.update_canvas()
        self.horizontalScrollBar().setValue(0)
        self.verticalScrollBar().setValue(0)

    def set_zoom(self, zoom):
        self.zoom = zoom
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded if zoom > 0 else Qt.ScrollBarAlwaysOff)
        vertical = Qt.ScrollBarAsNeeded if zoom > 0 else Qt.ScrollBarAlwaysOff
        if zoom < 0:
            vertical = Qt.ScrollBarAlwaysOn
        self.setVerticalScrollBarPolicy(vertical)
        self.update_canvas()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.update_canvas()

    def update_canvas(self):
        if self.source.isNull():
            self.canvas.setFixedSize(0, 0)
            return
        size = self.source.deviceIndependentSize()
        viewport = self.viewport().size()
        width_scale = max(1, viewport.width() - 1) / size.width()
        scale = self.zoom
        if scale < 0:
            scale = width_scale
        elif scale == 0:
            scale = min(width_scale, max(1, viewport.height() - 1) / size.height())
        self.canvas.setFixedSize((size * scale).toSize())


class ArcExportDialog(QDialog):
    def __init__(self, document, parent):
        super().__init__(parent)
        self.setWindowTitle("Prepare Arc Readings")
        self.setMinimumWidth(460)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 20, 22, 20)

        hint = QLabel("Select floors where people were present. Copy the exported rows into your Arc Data Template.")
        hint.setWordWrap(True)
        layout.addWidget(hint)
        self.floors = QListWidget()
        self.floors.setAccessibleName("Occupied floors")
        for key, (floor, count) in arc_floor_options(document).items():
            item = QListWidgetItem(f"Floor {floor} · {count} {'reading' if count == 1 else 'readings'}")
            item.setData(Qt.UserRole, key)
            item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
            item.setCheckState(Qt.Unchecked)
            self.floors.addItem(item)
        layout.addWidget(self.floors, 1)

        self.audit = QLineEdit()
        self.audit.setPlaceholderText("Audit number (optional)")
        self.audit.setAccessibleName("Audit number")
        layout.addWidget(self.audit)
        note = QLabel("Complete missing audit numbers and TVOC end times in the official template.")
        note.setWordWrap(True)
        layout.addWidget(note)
        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        self.save_button = buttons.button(QDialogButtonBox.Save)
        self.save_button.setText("Export Readings")
        self.save_button.setEnabled(False)
        self.floors.itemChanged.connect(lambda: self.save_button.setEnabled(bool(self.occupied_floors())))
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def occupied_floors(self):
        return {
            item.data(Qt.UserRole)
            for index in range(self.floors.count())
            if (item := self.floors.item(index)).checkState() == Qt.Checked
        }


class SettingsDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Transcribbl Settings")
        self.setMinimumWidth(432)

        self.settings = QSettings("Transcribbl", "Transcribbl")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 22)
        layout.setSpacing(12)

        heading = QLabel("API key")
        heading.setObjectName("dialogTitle")
        layout.addWidget(heading)

        hint = QLabel("Enter the key used for cloud transcription.")
        hint.setObjectName("dialogHint")
        layout.addWidget(hint)

        self.key_input = QLineEdit()
        self.key_input.setEchoMode(QLineEdit.Password)
        self.key_input.setPlaceholderText("Paste your API key")
        self.key_input.setAccessibleName("API key")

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
        self.settings = QSettings("Transcribbl", "Transcribbl")
        self.dark_mode = bool(self.settings.value("dark_mode", False, type=bool))

        self.jobs = []
        self.pending = deque()
        self.running_index = None
        self.batch_count = 0
        self.page_index = None
        self.page_count = 0
        self.fields = []
        self.issues = []
        self.results = []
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
        self.apply_theme()
        self.pick.setFocus()
        self.update_actions()

        if not self.settings.value("api_key", ""):
            QTimer.singleShot(400, self.open_settings)

    def build_header(self):
        header = QFrame()
        header.setObjectName("masthead")
        layout = QHBoxLayout(header)
        layout.setContentsMargins(26, 16, 26, 16)
        layout.setSpacing(12)

        mark = document_mark(44, "#ffffff", "#2359d1")
        app_icon = QIcon(str(resource_path("app_icon.ico")))
        self.setWindowIcon(QIcon(mark) if app_icon.isNull() else app_icon)
        icon = QLabel()
        icon.setPixmap(mark)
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

        self.open_saved_btn = QPushButton("Open Saved…")
        self.open_saved_btn.setObjectName("secondary")
        self.open_saved_btn.clicked.connect(self.open_saved)
        layout.addWidget(self.open_saved_btn)

        self.settings_btn = QPushButton("Settings")
        self.settings_btn.setObjectName("secondary")
        settings_menu = QMenu(self.settings_btn)
        settings_menu.addAction("API Key…", self.open_settings)
        settings_menu.addSeparator()
        self.dark_mode_action = settings_menu.addAction("Dark Mode")
        self.dark_mode_action.setCheckable(True)
        self.dark_mode_action.setChecked(self.dark_mode)
        self.dark_mode_action.toggled.connect(self.set_dark_mode)
        self.settings_btn.setMenu(settings_menu)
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
        self.file_icon = QLabel()
        file_row.addWidget(self.file_icon)

        file_info = QVBoxLayout()
        file_info.setSpacing(2)
        self.fn = FileNameLabel()
        self.fd = QLabel("PDF, PNG, JPEG or TIFF")
        self.fd.setObjectName("muted")
        file_info.addWidget(self.fn)
        self.queue = QComboBox()
        self.queue.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.queue.setMinimumContentsLength(12)
        self.queue.setAccessibleName("Transcription queue")
        self.queue.currentIndexChanged.connect(self.show_job)
        self.queue.hide()
        file_info.addWidget(self.queue)
        file_info.addWidget(self.fd)
        file_row.addLayout(file_info, 1)

        self.pick = QPushButton("Choose Files…")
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
        self.tools = QPushButton("Actions")
        self.tools.setObjectName("secondary")
        self.tools.setProperty("compact", True)
        self.tools.setMenu(QMenu(self.tools))
        self.validate_action = self.tools.menu().addAction("Validate Readings…", self.show_validation)
        self.arc_action = self.tools.menu().addAction("Prepare Arc Readings…", self.prepare_arc)
        self.link_action = self.tools.menu().addAction("Link Original Form…", self.link_source)
        self.error_action = self.tools.menu().addAction("Show File Error…", self.show_file_error)
        results_heading.addWidget(self.tools)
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
        self.table.itemChanged.connect(self.commit_field_edit)
        self.table.itemDoubleClicked.connect(self.edit_note)
        self.table.currentCellChanged.connect(self.follow_field_page)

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
        self.edit_hint = QLabel("Double-click Recognized Text to edit.")
        self.edit_hint.setObjectName("muted")
        self.edit_hint.hide()
        results_layout.addWidget(self.edit_hint)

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
        self.zoom = QComboBox()
        self.zoom.setAccessibleName("Preview zoom")
        for label, scale in (("Fit page", 0.0), ("Fit width", -1.0), ("100%", 1.0),
                             ("150%", 1.5), ("200%", 2.0)):
            self.zoom.addItem(label, scale)
        self.zoom.setEnabled(False)
        self.zoom.currentIndexChanged.connect(self.update_zoom)
        preview_heading.addWidget(self.zoom)
        preview_layout.addLayout(preview_heading)

        preview_well = QFrame()
        preview_well.setObjectName("previewWell")
        well_layout = QVBoxLayout(preview_well)
        well_layout.setContentsMargins(11, 11, 11, 11)
        self.preview_stack = QStackedLayout()
        well_layout.addLayout(self.preview_stack)
        self.preview = FormPreview()
        self.preview_stack.addWidget(self.preview)

        self.preview_placeholder = QWidget()
        placeholder_layout = QVBoxLayout(self.preview_placeholder)
        placeholder_layout.setContentsMargins(0, 0, 0, 0)
        placeholder_layout.setSpacing(10)
        placeholder_layout.addStretch()
        self.preview_icon = QLabel()
        placeholder_layout.addWidget(self.preview_icon, 0, Qt.AlignHCenter)
        self.preview_empty = QLabel("Choose a file to preview the form")
        self.preview_empty.setObjectName("muted")
        self.preview_empty.setAlignment(Qt.AlignCenter)
        self.preview_empty.setWordWrap(True)
        placeholder_layout.addWidget(self.preview_empty)
        placeholder_layout.addStretch()
        self.preview_stack.addWidget(self.preview_placeholder)
        self.preview_stack.setCurrentWidget(self.preview_placeholder)
        preview_layout.addWidget(preview_well, 1)
        self.page_tools = QWidget()
        page_navigation = QHBoxLayout(self.page_tools)
        page_navigation.setContentsMargins(0, 0, 0, 0)
        page_navigation.addStretch()
        self.prev_page = QPushButton("‹")
        self.next_page = QPushButton("›")
        self.prev_page.setAccessibleName("Previous page")
        self.next_page.setAccessibleName("Next page")
        for button, delta in ((self.prev_page, -1), (self.next_page, 1)):
            button.setObjectName("secondary")
            button.setProperty("compact", True)
            button.clicked.connect(lambda checked=False, step=delta: self.change_page(step))
        self.page_label = QLabel()
        self.page_label.setObjectName("muted")
        self.page_label.setAlignment(Qt.AlignCenter)
        self.page_label.setMinimumWidth(86)
        page_navigation.addWidget(self.prev_page)
        page_navigation.addWidget(self.page_label)
        page_navigation.addWidget(self.next_page)
        page_navigation.addStretch()
        self.page_tools.hide()
        preview_layout.addWidget(self.page_tools)

        splitter.addWidget(results_panel)
        splitter.addWidget(preview_panel)
        splitter.setSizes([650, 500])
        return splitter

    def build_footer(self):
        footer = QHBoxLayout()
        self.msg = QLabel(OUTPUT_HINT)
        self.msg.setObjectName("outputStatus")
        self.msg.setWordWrap(True)
        footer.addWidget(self.msg, 1)
        credit = QLabel("By Harshaa Rajarajan & Becca Golden")
        credit.setObjectName("muted")
        footer.addWidget(credit)
        self.save_edits = QPushButton("Save Corrections")
        self.save_edits.setObjectName("secondary")
        self.save_edits.clicked.connect(self.save_corrections)
        self.save_edits.hide()
        footer.addWidget(self.save_edits)
        self.open = QPushButton("Open Excel Output")
        self.open.setObjectName("outputButton")
        self.open.setEnabled(False)
        self.open.clicked.connect(self.open_excel)
        footer.addWidget(self.open)
        return footer

    def open_settings(self):
        dialog = SettingsDialog(self)
        dialog.exec()

    def set_dark_mode(self, enabled):
        self.dark_mode = enabled
        self.settings.setValue("dark_mode", enabled)
        self.apply_theme()

    def apply_theme(self):
        palette = QApplication.palette()
        if self.dark_mode:
            for role, color in (
                (QPalette.Window, "#192436"),
                (QPalette.WindowText, "#e6edf7"),
                (QPalette.Base, "#152032"),
                (QPalette.AlternateBase, "#1c2a3e"),
                (QPalette.Text, "#e6edf7"),
                (QPalette.Button, "#223149"),
                (QPalette.ButtonText, "#e6edf7"),
                (QPalette.Highlight, "#365481"),
                (QPalette.HighlightedText, "#f0f5ff"),
                (QPalette.PlaceholderText, "#a4b3c9"),
                (QPalette.ToolTipBase, "#223149"),
                (QPalette.ToolTipText, "#e6edf7"),
            ):
                palette.setColor(role, QColor(color))
        self.setPalette(palette)
        self.setStyleSheet(STYLE + (DARK_STYLE if self.dark_mode else ""))
        file_colors = ("#a0c1ff", "#293f63") if self.dark_mode else ("#2359d1", "#ecf2ff")
        preview_colors = ("#a0c1ff", "#223149") if self.dark_mode else ("#4c6b99", "#dfe8f6")
        self.file_icon.setPixmap(document_mark(40, *file_colors))
        self.preview_icon.setPixmap(document_mark(52, *preview_colors))
        self.update_validation()

    @property
    def job(self):
        index = self.queue.currentIndex()
        return self.jobs[index] if 0 <= index < len(self.jobs) else None

    def confirm_discard(self, jobs):
        if not any(job.dirty for job in jobs):
            return True
        return QMessageBox.question(
            self, "Discard Unsaved Corrections?",
            "Save your corrections before switching files or discard the unsaved edits.",
            QMessageBox.Discard | QMessageBox.Cancel, QMessageBox.Cancel,
        ) == QMessageBox.Discard

    def select(self):
        paths, _ = QFileDialog.getOpenFileNames(self, "Select Handwritten Forms", "", FORM_FILTER)
        if not paths or not self.confirm_discard(self.jobs):
            return

        jobs = []
        seen = set()
        reserved = set()
        for selected in paths:
            source = Path(selected)
            key = str(source.resolve()).casefold()
            if key in seen:
                continue
            seen.add(key)
            output = source.with_name(f"{source.stem}_transcribed.xlsx")
            suffix = 1
            while str(output.resolve()).casefold() in reserved:
                tag = "" if suffix == 1 else f"_{suffix}"
                output = source.with_name(f"{source.name}_transcribed{tag}.xlsx")
                suffix += 1
            reserved.add(str(output.resolve()).casefold())
            jobs.append(FormJob(source.name, source, output))
        self.load_jobs(jobs)

    def open_saved(self):
        selected, _ = QFileDialog.getOpenFileName(
            self, "Open Saved Transcription", "", "Transcribbl JSON (*.json)"
        )
        if not selected:
            return
        path = Path(selected)
        try:
            document = load_transcription(path)
            source = self.find_original(path, document.source_name)
        except (OSError, ValueError, TypeError) as error:
            QMessageBox.warning(self, "Unable to Open Transcription", str(error))
            return
        if self.confirm_discard(self.jobs):
            name = source.name if source else document.source_name or path.name
            self.load_jobs([FormJob(name, source, path.with_suffix(".xlsx"), document, "Opened")])

    @staticmethod
    def find_original(sidecar, source_name):
        if source_name:
            candidate = sidecar.parent / source_name
            return candidate if candidate.suffix.lower() in FORM_SUFFIXES and candidate.is_file() else None
        prefix = sidecar.stem.removesuffix("_transcribed").casefold()
        candidates = [entry for entry in sidecar.parent.iterdir()
                      if entry.suffix.lower() in FORM_SUFFIXES and entry.is_file()
                      and prefix in (entry.stem.casefold(), entry.name.casefold())]
        return candidates[0] if len(candidates) == 1 else None

    def load_jobs(self, jobs):
        self.jobs = jobs
        with QSignalBlocker(self.queue):
            self.queue.clear()
            for job in jobs:
                self.queue.addItem("")
            self.queue.setCurrentIndex(0)
        self.queue.setVisible(len(jobs) > 1)
        self.fn.setVisible(len(jobs) == 1)
        self.update_queue()
        self.pick.setObjectName("secondary")
        self.pick.style().unpolish(self.pick)
        self.pick.style().polish(self.pick)
        self.show_job(0)

    def update_queue(self):
        for index, job in enumerate(self.jobs):
            marker = " · Unsaved edits" if job.dirty else ""
            self.queue.setItemText(index, f"{job.state} · {job.name}{marker}")

    def show_job(self, index):
        if not 0 <= index < len(self.jobs):
            return
        job = self.jobs[index]
        self.fn.set_name(job.name)
        self.fd.setText("Saved transcription")
        if job.source:
            file_type = job.source.suffix.lstrip(".").upper()
            try:
                size = QLocale().formattedDataSize(job.source.stat().st_size, 1, QLocale.DataSizeTraditionalFormat)
                self.fd.setText(f"{file_type} · {size}")
            except OSError:
                self.fd.setText(file_type)
        self.reset_preview()
        if job.source:
            self.show_page(0)
        self.refresh()
        self.show_job_status()
        self.update_actions()

    def start(self):
        current = self.job
        if current is None or self.running_index is not None:
            return
        if current.state == "Failed" or len(self.jobs) == 1:
            indexes = [self.queue.currentIndex()] if current.source else []
        else:
            indexes = [index for index, job in enumerate(self.jobs) if job.state == "Ready"]
        if not indexes or not self.confirm_discard([self.jobs[index] for index in indexes]):
            return
        if not configured_api_key():
            QMessageBox.warning(
                self, "API Key Missing",
                "Configure your API key in Settings before transcribing.",
            )
            self.open_settings()
            return

        self.pending = deque(indexes)
        self.batch_count = len(indexes)
        self.start_next()

    def start_next(self):
        index = self.pending.popleft()
        self.running_index = index
        job = self.jobs[index]
        job.state = "Working"
        job.error = ""
        self.queue.setCurrentIndex(index)
        self.update_queue()
        self.refresh()
        self.set_status_tone("active")
        self.progress(0, "Starting transcription")
        self.update_actions()
        self.worker = TranscriptionWorker(job.source, job.output)
        self.worker.progress.connect(self.progress)
        self.worker.status.connect(self.worker_status)
        self.worker.completed.connect(self.done)
        self.worker.failed.connect(self.fail)
        self.worker.finished.connect(self.finish_job)
        self.worker.start()

    def worker_status(self, message):
        if self.batch_count > 1:
            ordinal = self.batch_count - len(self.pending)
            message = f"File {ordinal} of {self.batch_count} · {message}"
        self.status.setText(message)

    def done(self, document, output):
        job = self.jobs[self.running_index]
        job.document = document
        job.output = Path(output)
        job.state = "Complete"
        job.dirty = False

    def fail(self, error):
        job = self.jobs[self.running_index]
        job.state = "Failed"
        job.error = error

    def finish_job(self):
        index = self.running_index
        job = self.jobs[index]
        worker = self.worker
        self.worker = None
        self.running_index = None
        worker.deleteLater()
        if job.state == "Working":
            job.state = "Failed"
            job.error = "The transcription ended before it produced a result."

        self.update_queue()
        if self.pending:
            self.start_next()
            return
        was_batch = self.batch_count > 1
        self.batch_count = 0
        self.refresh()
        self.show_job_status()
        self.update_actions()
        if was_batch:
            complete = sum(task.state == "Complete" for task in self.jobs)
            failed = sum(task.state == "Failed" for task in self.jobs)
            self.set_status_tone("error" if failed else "success")
            self.progress(100, f"Batch finished · {complete} complete · {failed} failed")
        elif len(self.jobs) == 1 and job.error:
            self.show_file_error()

    def update_actions(self):
        job = self.job
        busy = self.running_index is not None
        has_document = bool(job and job.document)
        has_workbook = bool(has_document and job.output.is_file())
        self.pick.setEnabled(not busy)
        self.open_saved_btn.setEnabled(not busy)
        self.queue.setEnabled(not busy)
        retry = job and job.state == "Failed"
        if retry:
            self.run.setText("Retry File")
        elif len(self.jobs) > 1:
            self.run.setText("Transcribe Batch")
        else:
            self.run.setText("Transcribe Form")
        ready = any(item.state == "Ready" for item in self.jobs)
        self.run.setEnabled(not busy and bool(job and job.source)
                            and (retry or len(self.jobs) == 1 or ready))
        self.save_edits.setVisible(has_document and not busy)
        self.save_edits.setEnabled(has_document and not busy and (job.dirty or not has_workbook))
        self.open.setEnabled(has_workbook and not busy and not job.dirty)
        self.validate_action.setEnabled(has_document and not busy)
        self.arc_action.setEnabled(has_document and not busy and bool(arc_floor_options(job.document)))
        self.link_action.setEnabled(has_document and not busy)
        self.error_action.setEnabled(not busy and bool(job and job.error))
        self.tools.setEnabled(not busy and (has_document or bool(job and job.error)))

    def show_job_status(self):
        job = self.job
        if job.state == "Failed":
            self.set_status_tone("error")
            self.progress(0, "Transcription failed")
        elif job.document:
            self.set_status_tone("success")
            self.progress(100, "Saved transcription opened" if job.state == "Opened" else "Transcription complete")
        elif job.state != "Working":
            self.set_status_tone("neutral")
            self.progress(0, "Ready to transcribe")
        self.update_output_status()

    def update_output_status(self):
        job = self.job
        if job and job.dirty:
            self.msg.setText("Save corrections to update the workbook and JSON.")
        elif job and job.document and job.output.is_file():
            self.msg.setText("Excel workbook and JSON are available.")
        elif job and job.document:
            self.msg.setText("Save corrections to create the Excel workbook.")
        else:
            self.msg.setText(OUTPUT_HINT)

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
        self.worker_status(message)

    def reset_preview(self):
        self.page_index = None
        self.page_count = 0
        self.preview.set_source(QPixmap())
        self.preview_stack.setCurrentWidget(self.preview_placeholder)
        self.zoom.setEnabled(False)
        self.page_tools.hide()
        self.preview_empty.setText("Link the original form to view its pages.")

    def show_page(self, index):
        job = self.job
        if not job or not job.source or index < 0:
            return
        if index == self.page_index and self.preview_stack.currentWidget() == self.preview:
            return
        if self.page_count and index >= self.page_count:
            return
        try:
            image, count = load_source_page(job.source, index)
        except Exception:
            self.preview.set_source(QPixmap())
            self.preview_stack.setCurrentWidget(self.preview_placeholder)
            self.preview_empty.setText("Preview unavailable for this page.")
            self.zoom.setEnabled(False)
            if self.page_count:
                self.update_page_navigation(index, self.page_count)
            return
        self.show_preview(image)
        self.page_tools.setVisible(job.source.suffix.lower() == ".pdf")
        self.update_page_navigation(index, count)
        self.zoom.setEnabled(True)

    def update_page_navigation(self, index, count):
        self.page_index = index
        self.page_count = count
        self.page_label.setText(f"Page {index + 1} of {count}")
        self.prev_page.setEnabled(index > 0)
        self.next_page.setEnabled(index + 1 < count)

    def change_page(self, delta):
        if self.page_index is not None:
            self.show_page(self.page_index + delta)

    def update_zoom(self):
        self.preview.set_zoom(self.zoom.currentData())

    def show_preview(self, pil_img):
        rgb = pil_img.convert("RGB")
        width, height = rgb.size
        image = QImage(
            rgb.tobytes("raw", "RGB"), width, height, 3 * width, QImage.Format_RGB888
        ).copy()
        self.preview_stack.setCurrentWidget(self.preview)
        self.preview.set_source(QPixmap.fromImage(image))

    def follow_field_page(self, row, column, old_row, old_column):
        if 0 <= row < len(self.fields):
            self.show_page(self.fields[row][0] - 1)

    def link_source(self):
        job = self.job
        selected, _ = QFileDialog.getOpenFileName(self, "Link Original Form", "", FORM_FILTER)
        if not selected:
            return
        source = Path(selected)
        try:
            _, page_count = load_source_page(source)
        except Exception as error:
            QMessageBox.warning(self, "Unable to Link Original Form", str(error))
            return
        expected = job.document.page_count
        if page_count != expected and QMessageBox.question(
            self, "Different Page Count",
            f"The saved transcription references {expected} pages. This file has {page_count}. Link it anyway?",
            QMessageBox.Yes | QMessageBox.Cancel, QMessageBox.Cancel,
        ) != QMessageBox.Yes:
            return
        job.source = source
        job.name = source.name
        job.document.source_name = source.name
        job.dirty = True
        self.update_queue()
        self.show_job(self.queue.currentIndex())

    def refresh(self):
        job = self.job
        busy = self.running_index is not None
        document = job.document if job and not busy else None
        self.results = document.mapped_results() if document else []
        self.fields = list(document.editable_fields()) if document else []
        with QSignalBlocker(self.table):
            self.table.setRowCount(len(self.fields))
            for row, (page, reference) in enumerate(self.fields):
                section, index, field = reference
                container = document.field_container(section, index)
                label = MEASUREMENT_LABELS.get(field, field.replace("_", " ").title())
                if section == "skipped_floors":
                    label = "Skipped Floor" if field == "floor" else "Skipped Reason"
                values = (str(page), label, "—" if index is None else str(index + 1), container[field])
                for column, value in enumerate(values):
                    item = QTableWidgetItem(value)
                    if column != 3 or field in ("misc_notes", "comments"):
                        item.setFlags(item.flags() & ~Qt.ItemIsEditable)
                    if column in (0, 2):
                        item.setTextAlignment(Qt.AlignCenter)
                    if column in (1, 3):
                        item.setToolTip(value)
                    self.table.setItem(row, column, item)
        self.field_count.setText(f"{len(self.fields)} fields" if document else "")
        self.results_empty.setText("Transcribing form…" if busy else "No results yet")
        self.results_empty.setVisible(not self.fields)
        self.edit_hint.setVisible(bool(document))
        self.update_validation()

    def edit_note(self, item):
        if item.column() != 3:
            return
        _, (_, _, field) = self.fields[item.row()]
        if field in ("misc_notes", "comments"):
            value, accepted = QInputDialog.getMultiLineText(
                self, "Edit Notes", self.table.item(item.row(), 1).text(), item.text()
            )
            if accepted:
                item.setText(value)

    def commit_field_edit(self, item):
        if item.column() != 3 or not self.job or not self.job.document or self.running_index is not None:
            return
        _, (section, index, field) = self.fields[item.row()]
        document = self.job.document
        container = document.field_container(section, index)
        if container[field] != item.text():
            container[field] = item.text()
            self.job.dirty = True
            document.acknowledged = []
            self.results = document.mapped_results()
            self.update_validation()
            self.update_queue()
            self.update_output_status()
            self.update_actions()

    def update_validation(self):
        job = self.job
        document = job.document if job and self.running_index is None else None
        self.issues = validation_issues(document) if document else []
        by_field = dict(self.issues)
        warning_fill = QBrush(QColor("#4f3a23" if self.dark_mode else "#fff1d6"))
        with QSignalBlocker(self.table):
            for row, (_, reference) in enumerate(self.fields):
                item = self.table.item(row, 3)
                issue = by_field.get(reference)
                item.setBackground(warning_fill if issue else QBrush())
                item.setToolTip(f"{item.text()}\n\n{issue}".lstrip() if issue else item.text())
        total = len(self.issues)
        self.validate_action.setText(f"Validate Readings ({total})…" if total else "Validate Readings…")

    def validation_dialog(self, confirmation=None):
        box = QMessageBox(self)
        box.setWindowTitle("Reading Validation")
        box.setTextFormat(Qt.PlainText)
        summary = "\n".join(message for _, message in self.issues[:6])
        if len(self.issues) > 6:
            summary += f"\n\n{len(self.issues) - 6} more notices are listed under Details."
            box.setDetailedText("\n".join(message for _, message in self.issues))
        box.setText(summary)
        box.setIcon(QMessageBox.Warning)
        box.setStandardButtons(QMessageBox.Cancel if confirmation else QMessageBox.Close)
        proceed = box.addButton(confirmation, QMessageBox.AcceptRole) if confirmation else None
        if confirmation:
            box.setDefaultButton(QMessageBox.Cancel)
        box.exec()
        return proceed is not None and box.clickedButton() == proceed

    def show_validation(self):
        if not self.issues:
            QMessageBox.information(self, "Reading Validation", "No measurement or missing-field issues found.")
        else:
            notices = [message for _, message in self.issues]
            if notices == self.job.document.acknowledged:
                self.validation_dialog()
            elif self.validation_dialog("Keep Values"):
                self.job.document.acknowledged = notices
                self.job.dirty = True
                self.update_queue()
                self.update_output_status()
                self.update_actions()

    def save_corrections(self):
        job = self.job
        if not job or not job.document:
            return
        document = job.document
        issues = [message for _, message in self.issues]
        previous_acknowledgement = document.acknowledged
        if issues and issues != previous_acknowledgement:
            if not self.validation_dialog("Save Anyway"):
                return
            document.acknowledged = issues
        try:
            save_transcription(document, job.output)
        except PermissionError:
            document.acknowledged = previous_acknowledgement
            QMessageBox.warning(self, "Unable to Save Corrections",
                                "Close the workbook and JSON file in other apps and check that this folder allows writing.")
            return
        except (OSError, ValueError) as error:
            document.acknowledged = previous_acknowledgement
            QMessageBox.warning(self, "Unable to Save Corrections", str(error))
            return
        job.dirty = False
        self.update_queue()
        self.update_output_status()
        self.update_actions()

    def prepare_arc(self):
        job = self.job
        if any(reference == ("header", None, "date") for reference, _ in self.issues):
            notices = [message for _, message in self.issues]
            if job.document.acknowledged != notices and not self.validation_dialog("Use Saved Date"):
                return
        dialog = ArcExportDialog(job.document, self)
        if dialog.exec() != QDialog.Accepted:
            return
        proposed = job.output.with_name(f"{job.output.stem.removesuffix('_transcribed')}_arc_readings.xlsx")
        name, _ = QFileDialog.getSaveFileName(self, "Save Arc Readings", str(proposed), "Excel Workbook (*.xlsx)")
        if not name:
            return
        target = Path(name)
        if target.suffix.lower() != ".xlsx":
            target = Path(f"{target}.xlsx")
        if any(str(other.output.resolve()).casefold() == str(target.resolve()).casefold() for other in self.jobs):
            QMessageBox.warning(self, "Choose a Different File", "Save Arc readings in a separate workbook.")
            return
        try:
            export_arc_readings(job.document, dialog.occupied_floors(), dialog.audit.text().strip(), target)
        except (OSError, ValueError) as error:
            QMessageBox.warning(self, "Unable to Save Arc Readings", str(error))
            return
        self.msg.setText("Arc workbook saved. Servidyne corrections are still unsaved." if job.dirty
                         else "Arc readings workbook saved.")

    def show_file_error(self):
        if self.job and self.job.error:
            message, _, details = self.job.error.partition("\n\nFull traceback:\n")
            box = QMessageBox(self)
            box.setWindowTitle("Transcription Error")
            box.setIcon(QMessageBox.Critical)
            box.setTextFormat(Qt.PlainText)
            box.setText(message)
            if details:
                box.setDetailedText(details)
            box.exec()

    def open_excel(self):
        if self.job and self.open.isEnabled():
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.job.output)))

    def closeEvent(self, event):
        if self.running_index is not None:
            QMessageBox.information(self, "Transcription in Progress", "Wait for the current queue to finish before closing.")
            event.ignore()
        elif self.confirm_discard(self.jobs):
            event.accept()
        else:
            event.ignore()

if __name__ == "__main__":
    if sys.platform == "win32":
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_USER_MODEL_ID)
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    x = Window()
    x.show()
    sys.exit(app.exec())
