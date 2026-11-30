import json
import os
import time
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

import openpyxl
import pymupdf
from PIL import Image
from PySide6.QtTest import QTest

import cloud_recognizer
import gui
from reading_tools import export_arc_readings, validation_issues
from transcription import combine_pages, load_transcription, save_transcription


def make_form(pages):
    return combine_pages(pages, "Visit.pdf", len(pages))


def make_pdf(path, *sizes):
    with pymupdf.open() as document:
        for width, height in sizes:
            document.new_page(width=width, height=height)
        document.save(path)


def workbook_values(path, addresses):
    with path.open("rb") as file:
        workbook = openpyxl.load_workbook(file)
    try:
        sheet = workbook["Transcribed Form"]
        return [sheet[address].value for address in addresses]
    finally:
        workbook.close()


PAGE_ONE = {
    "building_name": "Test Building",
    "completed_by": "J. Tester",
    "date": "11/29/2026",
    "misc_notes": "Meter zero before entry.",
    "table_data": [
        {"space": "Outside Air", "temp_f": "68", "co2_ppm": "417"},
        {"floor": "3", "space": "East office", "rh_pct": "105%", "co2_ppm": "550",
         "voc_ug_m3": "0.5", "time": "9:30am", "comments": "=example"},
    ],
    "skipped_floors": [{"floor": "5", "reason": "Vacant"}],
}
PAGE_TWO = {
    "building_name": "test building",
    "co2_meter_number": "TEST-02",
    "date": "11/30/2026",
    "misc_notes": "Rear entrance closed.",
    "table_data": [
        {"space": "Outside Air"},
        {"floor": "4", "space": "Reception", "co2_ppm": "600", "voc_ug_m3": "1.25", "time": "10:45"},
    ],
    "skipped_floors": [{"floor": "5", "reason": "vacant"}, {"floor": "6", "reason": "Unoccupied"}],
}


class ExportTests(unittest.TestCase):
    def test_merge_worksheet_and_legacy_sidecar(self):
        document = make_form([PAGE_ONE, PAGE_TWO])
        self.assertEqual(document.row_pages, [1, 1, 2, 2])
        self.assertEqual(document.data["building_name"], "Test Building")
        self.assertEqual(document.header_pages["co2_meter_number"], 2)
        self.assertEqual(document.skipped_pages, [1, 2])
        self.assertEqual(document.data["misc_notes"], "Meter zero before entry.\n\nRear entrance closed.")
        self.assertEqual({key for key, _ in validation_issues(document)},
                         {("header", None, "date"), ("table_data", 1, "rh_pct")})

        with TemporaryDirectory() as directory:
            xlsx = Path(directory) / "Visit_transcribed.xlsx"
            save_transcription(document, xlsx)
            self.assertEqual(workbook_values(xlsx, ["A6", "B12", "G12", "B13", "G13", "B14", "G14"]),
                             ["Test Building", "Outside Air", "417", "East office", "550", "Reception", "600"])
            with xlsx.open("rb") as file:
                book = openpyxl.load_workbook(file)
            try:
                sheet = book["Transcribed Form"]
                self.assertEqual([column.width for column in sheet.column_dimensions.values()],
                                 [11, 19, 9, 9, 13, 19, 9, 13, 52])
                self.assertEqual(sheet["A9"].fill.fgColor.rgb, "FFE2EEDA")
                self.assertEqual(sheet["C12"].fill.fgColor.rgb, "FFA6A6A6")
                self.assertEqual(sheet["I13"].data_type, "s")
                self.assertEqual(sheet["I13"].value, "=example")
                self.assertEqual(sheet["A17"].value, "Skipped Floors")
                self.assertEqual(sheet["A21"].value, "Miscellaneous Notes")
            finally:
                book.close()
            self.assertEqual(load_transcription(xlsx.with_suffix(".json")), document)
            legacy = xlsx.with_name("legacy.json")
            legacy.write_text(json.dumps({
                "structured_api_data": {
                    "general_notes": "Prior format", "table_data": [{"co2_ppm": 420, "rh_pct": None}],
                },
                "excel_mapped_results": [{"page": 3, "row": 0, "text": "420", "field": "co2_ppm"}],
            }), encoding="utf-8")
            restored = load_transcription(legacy)
            self.assertEqual(restored.row_pages, [3])
            self.assertEqual(restored.data["misc_notes"], "Prior format")
            self.assertEqual(restored.data["table_data"][0]["co2_ppm"], "420")
            self.assertEqual(restored.data["table_data"][0]["rh_pct"], "")

    def test_json_write_failure_rolls_back_existing_and_new_workbooks(self):
        document = make_form([PAGE_ONE])
        replace = os.replace

        def refuse_json(source, target):
            if Path(target).suffix == ".json":
                raise PermissionError("JSON is locked")
            return replace(source, target)

        with TemporaryDirectory() as directory:
            output = Path(directory) / "Visit_transcribed.xlsx"
            save_transcription(document, output)
            prior_book = output.read_bytes()
            prior_json = output.with_suffix(".json").read_bytes()
            document.data["building_name"] = "Edited"
            with patch("transcription.os.replace", side_effect=refuse_json):
                with self.assertRaises(PermissionError):
                    save_transcription(document, output)
                new_book = output.with_name("New.xlsx")
                with self.assertRaises(PermissionError):
                    save_transcription(document, new_book)
                self.assertFalse(new_book.exists())
            self.assertEqual(output.read_bytes(), prior_book)
            self.assertEqual(output.with_suffix(".json").read_bytes(), prior_json)

    def test_arc_preparation_contains_only_confirmed_indoor_readings(self):
        document = make_form([PAGE_ONE, PAGE_TWO])
        with TemporaryDirectory() as directory:
            target = Path(directory) / "Arc.xlsx"
            with self.assertRaises(ValueError):
                export_arc_readings(document, set(), "", target)
            export_arc_readings(document, {"3"}, "=audit", target)
            with target.open("rb") as file:
                book = openpyxl.load_workbook(file)
            try:
                co2 = book["CO2 Readings"]
                tvoc = book["TVOC Readings"]
                self.assertEqual(co2.max_row, 2)
                self.assertEqual(tvoc.max_row, 2)
                self.assertEqual(co2["A2"].value, "Floor 3 – East office")
                self.assertEqual(co2["B2"].data_type, "s")
                self.assertEqual(co2["C2"].value.strftime("%Y-%m-%d"), "2026-11-29")
                self.assertEqual(co2["D2"].value.strftime("%H:%M"), "09:30")
                self.assertEqual(co2["E2"].value, 550)
                self.assertIsNone(tvoc["E2"].value)
                self.assertEqual(tvoc["F2"].value, 0.5)
            finally:
                book.close()


class SettingsMenuTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = gui.QApplication.instance() or gui.QApplication([])
        cls.app.setStyle("Fusion")

    def test_dark_mode_is_independent_of_the_api_key_and_survives_reopen(self):
        with TemporaryDirectory() as directory:
            path = str(Path(directory) / "settings.ini")
            settings_type = gui.QSettings
            settings = settings_type(path, settings_type.IniFormat)
            settings.setValue("api_key", "synthetic-test-key")
            settings.sync()

            def settings_for_app(organization, application):
                self.assertEqual((organization, application), ("Transcribbl", "Transcribbl"))
                return settings_type(path, settings_type.IniFormat)

            with patch.object(gui, "QSettings", side_effect=settings_for_app):
                window = gui.Window()
                menu = window.settings_btn.menu()
                self.assertFalse(window.dark_mode_action.isChecked())
                self.assertEqual(menu.actions()[0].text(), "API Key…")
                self.assertEqual(window.styleSheet(), gui.STYLE)
                opened_keys = []

                def inspect_key_dialog(dialog):
                    title = dialog.findChild(gui.QLabel, "dialogTitle")
                    opened_keys.append((title.text(), dialog.key_input.accessibleName(), dialog.key_input.text()))

                with patch.object(gui.SettingsDialog, "exec", new=inspect_key_dialog):
                    menu.actions()[0].trigger()
                self.assertEqual(opened_keys, [("API key", "API key", "synthetic-test-key")])

                document = make_form([{}])
                window.load_jobs([gui.FormJob("Visit.json", None, Path(directory) / "Visit.xlsx", document)])
                row = window.fields.index((1, ("header", None, "co2_meter_number")))
                reading = window.table.item(row, 3)
                self.assertEqual(reading.background().color().name(), "#fff1d6")

                window.dark_mode_action.trigger()
                self.assertTrue(window.dark_mode)
                self.assertEqual(reading.background().color().name(), "#4f3a23")
                self.assertEqual(window.table.palette().color(gui.QPalette.Base).name(), "#152032")
                window.settings.sync()
                window.close()

                reopened = gui.Window()
                self.assertTrue(reopened.dark_mode_action.isChecked())
                self.assertTrue(reopened.styleSheet().endswith(gui.DARK_STYLE))
                reopened.dark_mode_action.trigger()
                self.assertFalse(reopened.dark_mode)
                self.assertEqual(reopened.styleSheet(), gui.STYLE)
                reopened.settings.sync()
                reopened.close()
            settings.sync()
            self.assertFalse(settings.value("dark_mode", type=bool))
            self.assertEqual(settings.value("api_key"), "synthetic-test-key")


class WindowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = gui.QApplication.instance() or gui.QApplication([])
        cls.app.setStyle("Fusion")

    def setUp(self):
        self.open_settings = self.enterContext(patch.object(gui.Window, "open_settings", autospec=True))
        self.enterContext(patch.object(gui, "configured_api_key", return_value="synthetic-key"))
        self.enterContext(patch.object(cloud_recognizer, "configured_api_key", return_value="synthetic-key"))
        self.enterContext(patch.object(gui.QSettings, "value", return_value=""))
        self.window = gui.Window()
        self.window.show()
        self.app.processEvents()
        self.addCleanup(self.window.close)

    def select(self, *paths):
        with patch.object(gui.QFileDialog, "getOpenFileNames", return_value=([str(p) for p in paths], "")):
            self.window.pick.click()

    def wait_for_worker(self):
        deadline = time.monotonic() + 20
        while self.window.running_index is not None and time.monotonic() < deadline:
            QTest.qWait(15)
        self.assertIsNone(self.window.running_index)

    def test_batch_preview_retries_reopen_and_edit_workbook(self):
        calls = []
        failed_once = False

        def generate(**kwargs):
            nonlocal failed_once
            image = kwargs["contents"][1]
            self.assertEqual(image.mode, "RGB")
            calls.append(image.size)
            if image.size == (250, 160) and not failed_once:
                failed_once = True
                raise RuntimeError("Temporary API failure")
            data = PAGE_TWO if image.size == (600, 400) else PAGE_ONE
            return SimpleNamespace(text=json.dumps(data))

        with TemporaryDirectory() as directory, patch.object(cloud_recognizer.genai, "Client", return_value=
                SimpleNamespace(models=SimpleNamespace(generate_content=generate))):
            root = Path(directory)
            pdf = root / "Visit.pdf"
            photo = root / "Visit.jpg"
            flaky = root / "Retry.png"
            make_pdf(pdf, (280, 190), (300, 200))
            image = Image.new("RGB", (200, 130))
            exif = image.getexif()
            exif[274] = 6
            image.save(photo, exif=exif)
            Image.new("RGB", (250, 160)).save(flaky)
            self.select(pdf, flaky, photo, pdf)
            window = self.window
            self.assertEqual(len(window.jobs), 3)
            self.assertEqual(window.page_label.text(), "Page 1 of 2")
            window.next_page.click()
            self.assertEqual(window.preview.source.size().toTuple(), (600, 400))
            window.zoom.setCurrentIndex(1)
            self.app.processEvents()
            self.assertLessEqual(window.preview.canvas.width(), window.preview.viewport().width())
            window.zoom.setCurrentIndex(4)
            self.assertGreater(window.preview.canvas.width(), window.preview.viewport().width())
            window.run.click()
            self.wait_for_worker()
            self.assertEqual([job.state for job in window.jobs], ["Complete", "Failed", "Complete"])
            self.assertEqual(calls, [(560, 380), (600, 400), (250, 160), (130, 200)])
            self.assertEqual(len({job.output for job in window.jobs}), 3)
            self.assertEqual(window.preview.source.size().toTuple(), (130, 200))
            window.queue.setCurrentIndex(1)
            self.assertEqual(window.run.text(), "Retry File")
            self.assertIn("Temporary API failure", window.job.error)
            window.run.click()
            self.wait_for_worker()
            self.assertEqual(calls[-1], (250, 160))
            self.assertEqual(len(calls), 5)
            self.assertEqual([job.state for job in window.jobs], ["Complete"] * 3)

            window.queue.setCurrentIndex(0)
            self.assertEqual(window.table.columnCount(), 4)
            self.assertFalse(window.table.item(0, 0).flags() & gui.Qt.ItemIsEditable)
            row = window.fields.index((2, ("table_data", 3, "co2_ppm")))
            window.table.setCurrentCell(row, 3)
            self.assertEqual(window.page_label.text(), "Page 2 of 2")
            window.table.item(row, 3).setText("625")
            self.assertTrue(window.job.dirty)
            self.assertFalse(window.open.isEnabled())
            output = window.job.output
            self.assertEqual(workbook_values(output, ["G14"]), ["600"])
            with patch.object(window, "validation_dialog", return_value=True) as validate:
                window.save_edits.click()
                validate.assert_called_once_with("Save Anyway")
            self.assertEqual(workbook_values(output, ["G14"]), ["625"])
            self.assertTrue(window.open.isEnabled())
            with patch.object(gui.QDesktopServices, "openUrl") as open_url:
                window.open.click()
                self.assertEqual(Path(open_url.call_args.args[0].toLocalFile()), output)
            saved = output.with_suffix(".json")
            self.assertTrue(load_transcription(saved).acknowledged)
            with patch.object(gui.QFileDialog, "getOpenFileName", return_value=(str(saved), "")):
                window.open_saved_btn.click()
            self.assertEqual(window.job.source, pdf)
            self.assertEqual(window.job.document.data["table_data"][3]["co2_ppm"], "625")
            self.assertEqual(len(calls), 5)
            self.assertEqual(window.job.document.row_pages, [1, 1, 2, 2])

            arc_file = root / "Arc.xlsx"
            confirmed = []

            def select_occupied_floor():
                dialog = self.app.activeModalWidget()
                if isinstance(dialog, gui.ArcExportDialog):
                    confirmed.append(not dialog.save_button.isEnabled())
                    dialog.floors.item(1).setCheckState(gui.Qt.Checked)
                    confirmed.append(dialog.save_button.isEnabled())
                    dialog.save_button.click()
                elif dialog:
                    dialog.reject()

            with patch.object(gui.QFileDialog, "getSaveFileName", return_value=(str(arc_file), "")):
                gui.QTimer.singleShot(0, select_occupied_floor)
                window.arc_action.trigger()
            self.assertEqual(confirmed, [True, True])
            with arc_file.open("rb") as file:
                book = openpyxl.load_workbook(file)
            try:
                self.assertEqual(book["CO2 Readings"]["A2"].value, "Floor 4 – Reception")
                self.assertEqual(book["CO2 Readings"]["E2"].value, 625)
            finally:
                book.close()
            self.assertEqual(workbook_values(output, ["G12", "G13", "G14"]), ["417", "550", "625"])

    def test_saved_json_can_recreate_missing_workbook_and_link_original(self):
        with TemporaryDirectory() as directory:
            path = Path(directory)
            workbook = path / "Visit_transcribed.xlsx"
            sidecar = workbook.with_suffix(".json")
            document = make_form([PAGE_ONE, PAGE_TWO])
            document.acknowledged = [message for _, message in validation_issues(document)]
            sidecar.write_text(json.dumps(document.sidecar()), encoding="utf-8")
            with patch.object(gui.QFileDialog, "getOpenFileName", return_value=(str(sidecar), "")):
                self.window.open_saved_btn.click()
            self.assertIsNone(self.window.job.source)
            self.assertFalse(self.window.open.isEnabled())
            self.assertTrue(self.window.save_edits.isEnabled())
            self.window.save_edits.click()
            self.assertTrue(self.window.open.isEnabled())
            self.assertEqual(workbook_values(workbook, ["G12", "G14"]), ["417", "600"])

            original = path / "Renamed Visit.pdf"
            make_pdf(original, (280, 190), (300, 200))
            with patch.object(gui.QFileDialog, "getOpenFileName", return_value=(str(original), "")):
                self.window.link_action.trigger()
            self.assertEqual(self.window.page_label.text(), "Page 1 of 2")
            self.assertTrue(self.window.job.dirty)
            self.window.save_edits.click()
            self.assertEqual(load_transcription(sidecar).source_name, original.name)

    def test_late_page_failure_leaves_prior_outputs_untouched(self):
        def generate(**kwargs):
            if kwargs["contents"][1].size == (600, 400):
                raise RuntimeError("Second page failed")
            return SimpleNamespace(text=json.dumps(PAGE_ONE))

        with TemporaryDirectory() as directory, patch.object(cloud_recognizer.genai, "Client", return_value=
                SimpleNamespace(models=SimpleNamespace(generate_content=generate))):
            source = Path(directory) / "Visit.pdf"
            make_pdf(source, (280, 190), (300, 200))
            self.select(source)
            output = self.window.job.output
            save_transcription(make_form([PAGE_ONE]), output)
            workbook = output.read_bytes()
            sidecar = output.with_suffix(".json").read_bytes()
            with patch.object(self.window, "show_file_error"):
                self.window.run.click()
                self.wait_for_worker()
            self.assertIn("Page 2 of 2", self.window.job.error)
            self.assertEqual(output.read_bytes(), workbook)
            self.assertEqual(output.with_suffix(".json").read_bytes(), sidecar)


if __name__ == "__main__":
    unittest.main()
