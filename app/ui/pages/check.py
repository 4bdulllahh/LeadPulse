"""New check: drop in a spreadsheet, confirm its columns, and check every lead."""
from __future__ import annotations

from pathlib import Path

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import QFileDialog, QFrame, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from app.core import checker, checks, db
from app.ui import theme
from app.ui.pages.base import Page
from app.ui.widgets.common import (Card, FormRow, ProgressRow, StatTile, confirm_button,
                                   danger_button, hint, muted, row, secondary_button)
from app.ui.widgets.inputs import combo
from app.workers.base import Task
from app.workers.check import CheckWorker

NONE = "(none)"
SPEEDS = {"gentle": 15, "normal": 40, "fast": 80}   # websites checked at the same time
SHEET_TYPES = (".xlsx", ".xlsm", ".csv", ".xls")


class DropZone(QFrame):
    """The dashed box a spreadsheet is dropped on (or clicked to browse)."""

    dropped = pyqtSignal(str)
    clicked = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAcceptDrops(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        scale = theme.text_scale()
        self.setMinimumHeight(round(200 * scale))
        layout = QVBoxLayout(self)
        layout.setSpacing(round(6 * scale))
        layout.addStretch(1)
        self.icon = QLabel("⇪")
        self.icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.icon)
        self.title = QLabel("Drag and drop your spreadsheet here")
        self.title.setProperty("role", "subheading")
        self.title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.title)
        note = hint("or click to choose a file  ·  Excel (.xlsx) or CSV, with a column for "
                    "emails, websites or both")
        note.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(note)
        layout.addStretch(1)
        self._hover = False
        self.refresh_theme()

    def refresh_theme(self) -> None:
        edge = theme.color("accent" if self._hover else "border_strong")
        fill = theme.color("accent_soft" if self._hover else "bg_panel")
        self.setStyleSheet(f"DropZone {{ border: 2px dashed {edge}; border-radius: "
                           f"{theme.RADIUS_CARD}px; background-color: {fill}; }}")
        self.icon.setStyleSheet(f"font-size: {theme.px(34)}px; color: {theme.color('accent')};")

    def _set_hover(self, on: bool) -> None:
        self._hover = on
        self.refresh_theme()

    @staticmethod
    def _sheet(event) -> str | None:
        urls = event.mimeData().urls() if event.mimeData().hasUrls() else []
        path = urls[0].toLocalFile() if urls else ""
        return path if path.lower().endswith(SHEET_TYPES) else None

    def dragEnterEvent(self, event):  # noqa: N802 - Qt naming
        if self._sheet(event):
            event.acceptProposedAction()
            self._set_hover(True)

    def dragLeaveEvent(self, event):  # noqa: N802 - Qt naming
        self._set_hover(False)

    def dropEvent(self, event):  # noqa: N802 - Qt naming
        self._set_hover(False)
        path = self._sheet(event)
        if path:
            event.acceptProposedAction()
            self.dropped.emit(path)

    def mouseReleaseEvent(self, event):  # noqa: N802 - Qt naming
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()


class CheckPage(Page):
    def __init__(self, window):
        super().__init__(window)
        self.worker: CheckWorker | None = None
        self.check_id: int | None = None
        self.path: str | None = None
        self.columns: list[str] = []
        self.rows: list[dict] = []
        self.add_header("New check", "Drop in a spreadsheet of leads. LeadPulse checks that "
                                     "every website still loads and every email domain still "
                                     "takes mail, and fills in what it finds for outreach.")
        body = self.scroll_body()
        layout = body.body_layout

        self.drop = DropZone()
        self.drop.dropped.connect(self.load_file)
        self.drop.clicked.connect(self.browse)
        layout.addWidget(self.drop)

        # Shown once a file is read: which columns hold the emails and websites
        self.file_card = Card(padding=16)
        self.file_name = QLabel("")
        self.file_name.setProperty("role", "subheading")
        self.file_name.setTextFormat(Qt.TextFormat.PlainText)
        self.file_meta = muted("")
        change = secondary_button("Choose another file", self.browse)
        top = QHBoxLayout()
        names = QVBoxLayout()
        names.addWidget(self.file_name)
        names.addWidget(self.file_meta)
        top.addLayout(names, 1)
        top.addWidget(change, 0, Qt.AlignmentFlag.AlignTop)
        self.file_card.add_layout(top)
        self.email_box = combo([NONE], translate=False)
        self.website_box = combo([NONE], translate=False)
        email_row = FormRow("Email column")
        email_row.add(self.email_box)
        website_row = FormRow("Website column")
        website_row.add(self.website_box)
        self.file_card.add(row(email_row, website_row, spacing=16))
        self.file_card.add(hint("LeadPulse guessed these from the column names. Change them if "
                                "it picked the wrong ones; one of the two is enough. Every other "
                                "column is kept and comes back in the results."))
        self.file_card.hide()
        layout.addWidget(self.file_card)
        layout.addStretch(1)

        # --- run bar (stays visible below the scrolling part) -------------------
        bar = Card(padding=14)
        stats = QHBoxLayout()
        stats.setSpacing(10)
        self.tile_done = StatTile("Leads checked", "0")
        self.tile_web = StatTile("Websites alive", "0", tone="success")
        self.tile_mail = StatTile("Email servers working", "0", tone="success")
        self.tile_alive = StatTile("Likely active", "0", tone="accent")
        self.tile_dead = StatTile("Not responding", "0", tone="error")
        for tile in (self.tile_done, self.tile_web, self.tile_mail, self.tile_alive,
                     self.tile_dead):
            stats.addWidget(tile)
        self.stats = QWidget()
        self.stats.setProperty("role", "plain")
        self.stats.setLayout(stats)
        self.stats.hide()
        bar.add(self.stats)

        self.progress = ProgressRow()
        self.progress.hide()
        bar.add(self.progress)
        self.status = muted("Choose a spreadsheet to start.", wrap=False)
        self.start_button = confirm_button("Start check", self.start)
        self.start_button.setEnabled(False)
        self.stop_button = danger_button("Stop", self.stop)
        self.stop_button.hide()
        self.open_button = secondary_button("Open results", self.open_results)
        self.open_button.hide()
        self.file_button = secondary_button("Open the Excel file", self.open_output)
        self.file_button.hide()
        bar.add(row(self.status, self.file_button, self.open_button, self.stop_button,
                    self.start_button, stretch=0))
        self.root.addWidget(bar)

    # --- the file -------------------------------------------------------------
    def browse(self) -> None:
        if self.worker is not None:
            return
        start = db.get_setting("last_folder", "") or str(Path.home())
        path, _ = QFileDialog.getOpenFileName(self, "Choose your leads spreadsheet", start,
                                              "Spreadsheets (*.xlsx *.xlsm *.csv *.xls)")
        if path:
            self.load_file(path)

    def load_file(self, path: str) -> None:
        if self.worker is not None:
            self.notify("Wait until this check has finished, or stop it first.", "warn")
            return
        self.start_button.setEnabled(False)
        self.status.setText(f"Reading {Path(path).name}...")
        Task(checker.read_sheet, path).start(
            on_result=self.guard(lambda result: self._loaded(path, *result)),
            on_error=self.guard(self._load_failed))

    def _load_failed(self, message: str) -> None:
        self.status.setText("Choose a spreadsheet to start.")
        self.start_button.setEnabled(self.path is not None)
        self.notify(message, "error", 10000)

    def _loaded(self, path: str, columns: list[str], rows: list[dict]) -> None:
        self.path, self.columns, self.rows = path, columns, rows
        db.set_setting("last_folder", str(Path(path).parent))
        email, website = checker.detect_columns(columns)
        from app.ui.widgets.inputs import set_combo_values

        set_combo_values(self.email_box, [NONE] + columns, email or NONE)
        set_combo_values(self.website_box, [NONE] + columns, website or NONE)
        self.file_name.setText(Path(path).name)
        self.file_meta.setText(f"{len(rows):,} leads  ·  {len(columns)} columns  ·  {path}")
        self.file_card.show()
        self.start_button.setEnabled(True)
        if email or website:
            self.status.setText(f"Ready to check {len(rows):,} leads.")
        else:
            self.status.setText("Pick the email column, the website column, or both.")

    def _chosen(self, box) -> str | None:
        value = box.currentText()
        return None if value == NONE else value

    # --- running ----------------------------------------------------------------
    def start(self) -> None:
        if self.worker is not None or not self.path:
            return
        email, website = self._chosen(self.email_box), self._chosen(self.website_box)
        if not email and not website:
            self.notify("Pick the column with the emails, the websites, or both.", "warn")
            return
        self.run(checks.create(self.path, self.columns, self.rows, email, website))

    def run(self, check_id: int) -> None:
        """Start a new check or resume a stopped one (only its unchecked rows run)."""
        if self.worker is not None:
            return
        record = checks.get(check_id)
        self.check_id = check_id
        speed = SPEEDS.get(db.get_setting("check_speed", "normal"), SPEEDS["normal"])
        self.worker = CheckWorker(check_id, speed, bool(db.get_setting("save_copy", True)))
        self.worker.signals.counted.connect(self._on_counted)
        self.worker.signals.finished.connect(self._on_finished)
        self.worker.signals.failed.connect(self._on_failed)
        self._set_running(True)
        self.status.setText(f"Checking {record['title']}...")
        results = self.window_.page("results")
        if results is not None:
            results.select_check(check_id)
        self.worker.start()

    def stop(self) -> None:
        if self.worker is not None:
            self.worker.stop()
            self.stop_button.setEnabled(False)
            self.stop_button.setText("Stopping...")

    def _set_running(self, running: bool) -> None:
        self.start_button.setVisible(not running)
        self.stop_button.setVisible(running)
        self.stop_button.setEnabled(True)
        self.stop_button.setText("Stop")
        self.open_button.setVisible(True)
        self.file_button.hide()
        self.stats.show()
        self.progress.setVisible(running)
        self.drop.setEnabled(not running)
        self.file_card.setEnabled(not running)
        if running:
            self.progress.set_busy()
        self.window_.set_status(left="Checking..." if running else "")

    def _on_counted(self, tally: dict) -> None:
        done, total = tally["done"], tally["total"]
        self.tile_done.update_value(f"{done:,} of {total:,}")
        self.tile_web.update_value(f"{tally['websites']:,}")
        self.tile_mail.update_value(f"{tally['emails']:,}")
        self.tile_alive.update_value(f"{tally['alive']:,}")
        self.tile_dead.update_value(f"{done - tally['alive']:,}")
        self.progress.set_progress(done, total)
        self.window_.results_saved.emit(self.check_id)

    def _on_finished(self, result: dict) -> None:
        self.worker = None
        self._set_running(False)
        self._on_counted(result)
        alive, done = result["alive"], result["done"]
        if result["status"] == "done":
            self.status.setText(f"Done: {alive:,} of {done:,} leads look active.")
            self.notify(f"Check finished: {alive:,} of {done:,} leads look active.", "success")
        else:
            self.status.setText(f"Stopped after {done:,} of {result['total']:,}. Resume it "
                                "from Past checks.")
        if result["output"]:
            self.output = result["output"]
            self.file_button.show()
            self.status.setText(self.status.text() + f" Saved {Path(self.output).name}.")
        elif result["output_error"]:
            self.notify("The results couldn't be saved next to your spreadsheet "
                        f"({result['output_error']}). Export them from Results instead.",
                        "warn", 8000)
        self.window_.check_finished.emit(self.check_id)
        self.window_.refresh_status()

    def _on_failed(self, message: str) -> None:
        self.worker = None
        self._set_running(False)
        if self.check_id is not None:
            checks.set_status(self.check_id, "failed")
        self.status.setText("The check stopped because of an error.")
        self.notify(f"The check stopped: {message}", "error", 8000)
        self.window_.check_finished.emit(self.check_id)

    def open_results(self) -> None:
        self.window_.show_page("results")
        if self.check_id is not None:
            self.window_.page("results").select_check(self.check_id)

    def open_output(self) -> None:
        import os

        if Path(getattr(self, "output", "")).is_file():
            os.startfile(self.output)  # noqa: S606

    def busy_reason(self) -> str | None:
        return "a check is running" if self.worker is not None else None
