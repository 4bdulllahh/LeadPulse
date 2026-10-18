"""CheckWorker: runs a saved check's unchecked rows, saving results as they arrive."""
from __future__ import annotations

import time

from PyQt6.QtCore import pyqtSignal

from app.core import checker, checks, db, exporter
from app.workers.base import Signals, Worker

SAVE_EVERY = 0.5   # seconds between saves (and screen updates) while checking


class CheckSignals(Signals):
    counted = pyqtSignal(dict)   # done, total, websites, emails, alive


class CheckWorker(Worker):
    def __init__(self, check_id: int, concurrency: int, save_copy: bool):
        super().__init__()
        self.signals = CheckSignals()
        self.check_id = check_id
        self.concurrency = concurrency
        self.save_copy = save_copy
        self._stop = False

    def stop(self) -> None:
        """Stop soon; unlike cancel(), the result (what was saved) is still delivered."""
        self._stop = True

    def work(self) -> dict:
        record = checks.get(self.check_id)
        leads = checks.leads(self.check_id)
        email_col, website_col = record["email_col"], record["website_col"]
        jobs = [(i, (lead["row"].get(email_col) if email_col else ""),
                 (lead["row"].get(website_col) if website_col else ""))
                for i, lead in enumerate(leads) if "website_status" not in lead]
        tally = {"done": len(leads) - len(jobs), "total": len(leads),
                 "websites": sum(bool(lead.get("website_alive")) for lead in leads),
                 "emails": sum(bool(lead.get("email_alive")) for lead in leads),
                 "alive": sum(bool(lead.get("likely_alive")) for lead in leads)}
        checks.set_status(self.check_id, "running")
        pending: list[tuple[int, dict]] = []
        last = [0.0]

        def flush() -> None:
            if pending:
                checks.save_results(self.check_id, pending)
                pending.clear()
            self.signals.counted.emit(dict(tally))
            last[0] = time.monotonic()

        def on_result(index: int, found: dict) -> None:
            leads[index].update(found)
            pending.append((index, leads[index]))
            tally["done"] += 1
            tally["websites"] += found["website_alive"]
            tally["emails"] += found["email_alive"]
            tally["alive"] += found["likely_alive"]
            if time.monotonic() - last[0] >= SAVE_EVERY:
                flush()

        flush()
        try:
            checker.check_all(jobs, self.concurrency, on_result,
                              lambda: self._stop or self.cancelled)
        finally:
            flush()
            status = "stopped" if self._stop or self.cancelled else "done"
            checks.set_status(self.check_id, status)

        result = {**tally, "status": status, "output": "", "output_error": ""}
        if self.save_copy and status == "done":
            try:
                result["output"] = str(exporter.save_next_to(record["path"], record["columns"],
                                                             leads))
                checks.set_output(self.check_id, result["output"])
            except OSError as error:
                result["output_error"] = str(error)
        db.close()  # this pool thread's connection
        return result
