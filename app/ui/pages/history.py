"""Past checks: reopen the results of any check, resume a stopped one, or run it again."""
from __future__ import annotations

from pathlib import Path

from PyQt6.QtCore import QAbstractTableModel, QModelIndex, Qt

from app.core import checker, checks
from app.ui.pages.base import Page
from app.ui.widgets.common import Card, danger_button, hint, primary_button, row, secondary_button
from app.ui.widgets.dialogs import ConfirmDialog
from app.ui.widgets.tables import DataTable
from app.workers.base import Task

HEADERS = ["Spreadsheet", "Leads", "Checked", "Likely active", "Status", "Started"]


class ChecksModel(QAbstractTableModel):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.rows: list[dict] = []

    def rowCount(self, parent=QModelIndex()) -> int:  # noqa: N802, B008
        return 0 if parent.isValid() else len(self.rows)

    def columnCount(self, parent=QModelIndex()) -> int:  # noqa: N802, B008
        return 0 if parent.isValid() else len(HEADERS)

    def headerData(self, section, orientation, role=Qt.ItemDataRole.DisplayRole):  # noqa: N802
        if role == Qt.ItemDataRole.DisplayRole and orientation == Qt.Orientation.Horizontal:
            return HEADERS[section]
        return None

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid() or role not in (Qt.ItemDataRole.DisplayRole,
                                               Qt.ItemDataRole.ToolTipRole):
            return None
        item = self.rows[index.row()]
        return [item["title"], f"{item['total']:,}", f"{item['checked']:,}",
                f"{item['alive']:,}", checks.STATUS.get(item["status"], item["status"]),
                item["created"].replace("T", "  ")[:17]][index.column()]

    def load(self, rows: list[dict]) -> None:
        self.beginResetModel()
        self.rows = rows
        self.endResetModel()


class HistoryPage(Page):
    def __init__(self, window):
        super().__init__(window)
        self.add_header("Past checks", "Every spreadsheet you have checked. Load its results, "
                                       "resume one that stopped (closing the app or pressing "
                                       "Stop), or run it again to see what changed.")
        self.model = ChecksModel(self)
        self.table = DataTable(self.model, "No checks yet. Start one on the New check page.")
        self.table.double_clicked.connect(lambda _row: self.load())
        self.table.selection_changed.connect(self._update_buttons)

        self.open_button = primary_button("Load", self.load)
        self.resume_button = secondary_button("Resume", self.resume)
        self.again_button = secondary_button("Run again", self.run_again)
        self.delete_button = danger_button("Delete...", self.delete)
        self.root.addWidget(row(self.open_button, self.resume_button, self.again_button, None,
                                self.delete_button))
        card = Card(padding=12)
        card.add(self.table, 1)
        card.add(hint("Resume checks only the leads that weren't checked yet. Run again reads "
                      "the spreadsheet again from where it was, so changes you made to it are "
                      "included."))
        self.root.addWidget(card, 1)
        window.check_finished.connect(lambda _id: self.on_show())
        self.on_show()

    def on_show(self) -> None:
        self.model.load(checks.all_checks())
        self._update_buttons()

    def _selected(self) -> dict | None:
        index = self.table.selected_row()
        return self.model.rows[index] if 0 <= index < len(self.model.rows) else None

    def _check_page(self):
        return self.window_.ensure_page("check")

    def _update_buttons(self) -> None:
        item = self._selected()
        busy = self._check_page().worker is not None
        for button in (self.open_button, self.delete_button):
            button.setEnabled(item is not None)
        self.resume_button.setEnabled(item is not None and item["checked"] < item["total"]
                                      and not busy)
        self.again_button.setEnabled(item is not None and not busy)

    def load(self) -> None:
        """Put this check's leads on the Results page, staying here."""
        item = self._selected()
        if item is None:
            return
        self.window_.ensure_page("results").select_check(item["id"])
        self.notify(f"Check loaded ({item['total']:,} leads). See the Results tab.", "success")

    def resume(self) -> None:
        item = self._selected()
        if item is None:
            return
        page = self._check_page()
        self.window_.show_page("check")
        page.run(item["id"])

    def run_again(self) -> None:
        item = self._selected()
        if item is None:
            return
        if not Path(item["path"]).is_file():
            self.notify(f"{item['title']} isn't at {item['path']} any more. Drop it on the "
                        "New check page instead.", "warn", 8000)
            return

        def start(result) -> None:
            columns, rows = result
            keep = [c if c in columns else None for c in (item["email_col"], item["website_col"])]
            if not any(keep):  # the columns were renamed: guess again
                keep = list(checker.detect_columns(columns))
            page = self._check_page()
            self.window_.show_page("check")
            page.run(checks.create(item["path"], columns, rows, *keep))

        Task(checker.read_sheet, item["path"]).start(
            on_result=self.guard(start),
            on_error=self.guard(lambda message: self.notify(message, "error", 8000)))

    def delete(self) -> None:
        item = self._selected()
        if item is None:
            return
        page = self._check_page()
        if page.worker is not None and page.check_id == item["id"]:
            self.notify("That check is running. Stop it first.", "warn")
            return
        if not ConfirmDialog.ask(self, "Delete this check?",
                                 f"'{item['title']}' and its {item['total']:,} results are "
                                 "removed from LeadPulse. Your spreadsheet and any files you "
                                 "exported are not touched.",
                                 confirm_text="Delete", danger=True):
            return
        checks.delete(item["id"])
        self.on_show()
        results = self.window_.page("results")
        if results is not None:
            results.on_show()
        self.window_.refresh_status()
