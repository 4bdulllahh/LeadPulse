"""LeadPulse launcher."""
from __future__ import annotations

import sys
import traceback
from datetime import datetime


def report(message: str) -> None:
    """Show a message even in a windowed build, where stdout may not exist."""
    try:
        print(message)
    except Exception:
        pass
    try:
        from PyQt6.QtWidgets import QApplication, QMessageBox

        app = QApplication.instance() or QApplication(sys.argv)
        QMessageBox.critical(None, "LeadPulse", message)
        del app
    except Exception:
        pass


def install_crash_guard() -> None:
    """Log an unhandled error and carry on, instead of PyQt aborting the process.

    A check in progress keeps every result it already saved, so losing one action
    is far better than the window vanishing.
    """
    from app import config

    def hook(kind, value, trace) -> None:
        details = "".join(traceback.format_exception(kind, value, trace))
        try:
            print(details)
        except Exception:
            pass
        try:
            config.ensure_dirs()
            with (config.LOGS_DIR / "crash.log").open("a", encoding="utf-8") as log:
                log.write(f"\n--- {datetime.now().isoformat(timespec='seconds')} ---\n{details}")
        except Exception:
            pass
        try:
            from PyQt6.QtWidgets import QApplication

            from app.ui.widgets.common import toast

            window = QApplication.activeWindow()
            if window is not None:
                toast(window, f"Something went wrong: {type(value).__name__}: {value}",
                      "error", 8000)
        except Exception:
            pass

    sys.excepthook = hook


def self_test(out: str) -> int:
    """LeadPulse.exe --self-test RESULT.json: prove a build works, without a window.

    Loads every bundled library, reads a spreadsheet, checks two leads and exports
    the result to Excel. The build script and CI run it, because a missing hidden
    import only shows up in the packaged app.
    """
    import json
    import tempfile
    from pathlib import Path

    result: dict = {"ok": False}
    try:
        from PyQt6.QtWidgets import QApplication  # noqa: F401

        from app.core import checker, exporter
        from app.services import updater  # noqa: F401

        sheet = Path(tempfile.gettempdir()) / "leadpulse-self-test.csv"
        sheet.write_text("Name,Email,Website\nPython,info@python.org,python.org\n"
                         "Nobody,someone@no-such-domain.invalid,no-such-domain.invalid\n",
                         encoding="utf-8")
        columns, leads = checker.read_sheet(sheet)
        email, website = checker.detect_columns(columns)
        found: dict = {}
        # The live check is reported, not required: a build server may be offline
        checker.check_all([(i, lead[email], lead[website]) for i, lead in enumerate(leads)], 4,
                          lambda i, r: found.__setitem__(i, r))
        for index, lead in enumerate(leads):
            lead.update(found[index])
        result["checks"] = [f"{lead['website_status']} / {lead['email_status']}" for lead in leads]
        exporter.to_xlsx(columns, leads, sheet.with_suffix(".xlsx"))
        result["ok"] = len(found) == 2 and not found[1]["likely_alive"]
    except Exception as error:  # noqa: BLE001 - the point is to report it
        result["error"] = f"{type(error).__name__}: {error}"
    Path(out).write_text(json.dumps(result), encoding="utf-8")
    return 0 if result["ok"] else 1


def main() -> int:
    if len(sys.argv) == 3 and sys.argv[1] == "--self-test":
        return self_test(sys.argv[2])
    from PyQt6.QtCore import Qt
    from PyQt6.QtGui import QIcon
    from PyQt6.QtWidgets import QApplication

    if sys.platform == "win32":
        # Own taskbar identity, so it shows the LeadPulse icon rather than Python's
        try:
            import ctypes

            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("LeadPulse.App")
        except (AttributeError, OSError):
            pass

    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.RoundPreferFloor)
    app = QApplication(sys.argv)
    app.setApplicationName("LeadPulse")
    app.setOrganizationName("LeadPulse")
    # Fusion is the only style QSS can fully restyle
    app.setStyle("Fusion")

    from app import config
    from app.core import checks, db

    config.ensure_dirs()
    install_crash_guard()
    db.init()
    checks.recover_interrupted()

    for name in ("assets/icon.ico", "assets/logo-256.png"):
        path = config.resource_path(name)
        if path.exists():
            app.setWindowIcon(QIcon(str(path)))
            break

    from app.ui import theme

    theme.apply_preferences()
    app.setStyleSheet(theme.stylesheet())

    from app.ui.main_window import MainWindow

    window = MainWindow()
    window.show()
    window.check_for_update_soon()
    return app.exec()


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as error:  # noqa: BLE001 - never fail silently
        details = traceback.format_exc()
        try:
            from app import config

            config.ensure_dirs()
            (config.LOGS_DIR / "crash.log").write_text(details, encoding="utf-8")
        except Exception:
            pass
        report(f"LeadPulse could not start.\n\n{type(error).__name__}: {error}")
        sys.exit(1)
