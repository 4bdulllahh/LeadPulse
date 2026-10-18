"""Results: every lead of a check, filterable, and exportable to Excel or CSV."""
from __future__ import annotations

import os
from pathlib import Path

from PyQt6.QtCore import QAbstractTableModel, QModelIndex, Qt, QTimer
from PyQt6.QtWidgets import QFileDialog

from app.core import checks, exporter
from app.ui import theme
from app.ui.pages.base import Page
from app.ui.widgets.common import (Card, ChoiceButtons, hint, open_url, primary_button, row,
                                   secondary_button)
from app.ui.widgets.inputs import Debouncer, combo, line_edit, set_combo_values
from app.ui.widgets.tables import DataTable

HEADERS = ["Company", "Likely active", "Website status", "Email status", "Website", "Email",
           "Phone", "LinkedIn", "Contact page"]
WEBSITE = HEADERS.index("Website")
COLOURED = {HEADERS.index(name) for name in ("Likely active", "Website status", "Email status")}
SHOW = [("all", "All"), ("alive", "Likely active"), ("dead", "Not active"),
        ("waiting", "Not checked yet")]


def cells(lead: dict, email_col: str | None, website_col: str | None) -> list[str]:
    checked = "website_status" in lead
    data = lead.get("row") or {}
    return [str(lead.get("company_name") or ""),
            ("Yes" if lead.get("likely_alive") else "No") if checked else "",
            str(lead.get("website_status", "Not checked yet")),
            str(lead.get("email_status", "")),
            str(data.get(website_col, "")) if website_col else "",
            str(data.get(email_col, "")) if email_col else "",
            str(lead.get("phone") or ""), str(lead.get("linkedin") or ""),
            str(lead.get("contact_page") or "")]


class ResultsModel(QAbstractTableModel):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.rows: list[list[str]] = []
        self.leads: list[dict] = []

    def rowCount(self, parent=QModelIndex()) -> int:  # noqa: N802, B008
        return 0 if parent.isValid() else len(self.rows)

    def columnCount(self, parent=QModelIndex()) -> int:  # noqa: N802, B008
        return 0 if parent.isValid() else len(HEADERS)

    def headerData(self, section, orientation, role=Qt.ItemDataRole.DisplayRole):  # noqa: N802
        if role == Qt.ItemDataRole.DisplayRole and orientation == Qt.Orientation.Horizontal:
            return HEADERS[section]
        return None

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid():
            return None
        text = self.rows[index.row()][index.column()]
        if role in (Qt.ItemDataRole.DisplayRole, Qt.ItemDataRole.ToolTipRole):
            return text
        if role == Qt.ItemDataRole.ForegroundRole and index.column() in COLOURED:
            good = text.startswith(("Alive", "Mail Server", "Yes"))
            bad = text and not good and not text.startswith(("No Email", "No Website", "Not "))
            if good or bad:
                return theme.qcolor("success" if good else "error")
        return None

    def load(self, leads: list[dict], rows: list[list[str]]) -> None:
        self.beginResetModel()
        self.leads, self.rows = leads, rows
        self.endResetModel()


class ResultsPage(Page):
    def __init__(self, window):
        super().__init__(window)
        self.checks: list[dict] = []
        self.check: dict | None = None
        self.all_leads: list[dict] = []
        self.add_header("Results", "Every lead of a check, with what LeadPulse found. Filter "
                                   "them, then export the ones on screen.")

        self.picker = combo([], translate=False, on_change=lambda _v: self._picked())
        self.picker.setMinimumWidth(round(340 * theme.text_scale()))
        self.search = line_edit("Filter by any word...")
        self.filter_later = Debouncer(250, self)
        self.filter_later.connect(self._apply_filter)
        self.search.textChanged.connect(lambda _t: self.filter_later.poke())
        self.show_buttons = ChoiceButtons(SHOW, "all", on_change=lambda _v: self._apply_filter())
        self.root.addWidget(row(self.picker, self.search, stretch=1, spacing=10))
        self.root.addWidget(self.show_buttons)

        self.model = ResultsModel(self)
        self.table = DataTable(self.model, "No results yet. Check a spreadsheet on the New "
                                           "check page.")
        self.table.double_clicked.connect(self._open_website)
        self.count = hint("")
        card = Card(padding=12)
        card.add(self.table, 1)
        card.add(row(self.count, None, hint("Double-click a lead to open its website.", wrap=False)))
        self.root.addWidget(card, 1)

        self.saved_button = secondary_button("Open the saved Excel file", self.open_saved)
        self.root.addWidget(row(self.saved_button, None,
                                secondary_button("Export CSV", lambda: self.export("csv")),
                                primary_button("Export to Excel", lambda: self.export("xlsx"))))

        self.reload_later = QTimer(self)
        self.reload_later.setSingleShot(True)
        self.reload_later.setInterval(1000)
        self.reload_later.timeout.connect(self._load_leads)
        window.results_saved.connect(self._saved)
        window.check_finished.connect(lambda check_id: self.on_show(check_id))
        self.on_show()

    # --- which check ------------------------------------------------------------
    def on_show(self, select: int | None = None) -> None:
        current = select or (self.check["id"] if self.check else None)
        self.checks = checks.all_checks()
        labels = [self._label(c) for c in self.checks]
        chosen = next((self._label(c) for c in self.checks if c["id"] == current),
                      labels[0] if labels else None)
        set_combo_values(self.picker, labels, chosen)
        self._picked()

    @staticmethod
    def _label(check: dict) -> str:
        return f"{check['title']}  ·  {check['created'].replace('T', ' ')[:16]}  ·  #{check['id']}"

    def select_check(self, check_id: int) -> None:
        self.on_show(check_id)

    def _picked(self) -> None:
        label = self.picker.currentText()
        self.check = next((c for c in self.checks if self._label(c) == label), None)
        self._load_leads()

    def _saved(self, check_id: int) -> None:
        """A running check saved more results: reload soon if it is the one on screen."""
        if self.check and self.check["id"] == check_id and self.isVisible():
            if not self.reload_later.isActive():
                self.reload_later.start()

    def _load_leads(self) -> None:
        self.all_leads = checks.leads(self.check["id"]) if self.check else []
        self._apply_filter()
        output = (self.check or {}).get("output") or ""
        self.saved_button.setVisible(bool(output) and Path(output).is_file())

    # --- filtering ----------------------------------------------------------------
    def _apply_filter(self) -> None:
        show = self.show_buttons.get()
        words = self.search.text().lower().split()
        email_col = self.check["email_col"] if self.check else None
        website_col = self.check["website_col"] if self.check else None
        leads, rows = [], []
        for lead in self.all_leads:
            checked = "website_status" in lead
            if (show == "alive" and not lead.get("likely_alive")) or \
                    (show == "dead" and (not checked or lead.get("likely_alive"))) or \
                    (show == "waiting" and checked):
                continue
            values = cells(lead, email_col, website_col)
            if words:
                blob = " ".join(values + [str(v) for v in (lead.get("row") or {}).values()]).lower()
                if not all(word in blob for word in words):
                    continue
            leads.append(lead)
            rows.append(values)
        self.model.load(leads, rows)
        self.count.setText(f"{len(leads):,} of {len(self.all_leads):,} leads shown")

    # --- actions ------------------------------------------------------------------
    def _open_website(self, index: int) -> None:
        site = self.model.rows[index][WEBSITE] if 0 <= index < len(self.model.rows) else ""
        if site:
            open_url(site if "://" in site else f"https://{site}")

    def open_saved(self) -> None:
        output = (self.check or {}).get("output") or ""
        if Path(output).is_file():
            os.startfile(output)  # noqa: S606

    def export(self, kind: str) -> None:
        if not self.check or not self.model.leads:
            self.notify("There are no leads on screen to export.", "warn")
            return
        source = Path(self.check["path"])
        name = f"{source.stem}_leadpulse.{kind}"
        folder = source.parent if source.parent.is_dir() else Path.home()
        path, _ = QFileDialog.getSaveFileName(
            self, "Export the leads on screen", str(folder / name),
            "Excel workbook (*.xlsx)" if kind == "xlsx" else "CSV file (*.csv)")
        if not path:
            return
        try:
            count = exporter.export(self.check["columns"], self.model.leads, Path(path))
        except PermissionError:
            self.notify("That file is open in another program. Close it, then export again.",
                        "error", 8000)
            return
        except OSError as error:
            self.notify(f"The export failed: {error}", "error", 8000)
            return
        self.notify(f"Exported {count:,} leads to {Path(path).name}.", "success")
        os.startfile(path)  # noqa: S606
