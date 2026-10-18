"""Settings: appearance, check speed, saving, updates and the user's data."""
from __future__ import annotations

import os
import sys
from pathlib import Path

from app import config
from app.core import checks, db, prefs
from app.services import updater
from app.ui.pages.base import Page
from app.ui.widgets.common import (ChoiceButtons, FormRow, Section, danger_button, hint, muted,
                                   open_url, row, secondary_button)
from app.ui.widgets.dialogs import ChoiceDialog, ConfirmDialog
from app.ui.widgets.inputs import checkbox

SPEEDS = [("gentle", "Gentle"), ("normal", "Normal"), ("fast", "Fast")]


class SettingsPage(Page):
    def __init__(self, window):
        super().__init__(window)
        self.add_header("Settings", "How LeadPulse looks and behaves.")
        body = self.scroll_body()
        layout = body.body_layout

        look = Section("Appearance")
        theme_row = FormRow("Theme")
        theme_row.add(ChoiceButtons(prefs.THEMES, prefs.get("appearance"),
                                    on_change=window.change_appearance))
        look.add(theme_row)
        size_row = FormRow("Text size")
        size_row.add(ChoiceButtons([(k, label) for k, label, _ in prefs.TEXT_SIZES],
                                   prefs.get("text_size"), on_change=window.change_text_size))
        look.add(size_row)
        look.add(checkbox("High contrast", bool(prefs.get("high_contrast")),
                          on_change=window.change_contrast))
        look.add(checkbox("Bold text", bool(prefs.get("bold_text")),
                          on_change=window.change_bold_text))
        layout.addWidget(look)

        speed = Section("Check speed", "How many websites LeadPulse checks at the same time.")
        speed.add(ChoiceButtons(SPEEDS, db.get_setting("check_speed", "normal"),
                                on_change=lambda v: db.set_setting("check_speed", v)))
        speed.add(hint("Gentle checks 15 at a time, Normal 40, Fast 80. Fast finishes big lists "
                       "sooner, but on a slow connection more websites time out and look dead. "
                       "If many leads say Timeout, run the check again on Gentle. Applies to "
                       "the next check."))
        layout.addWidget(speed)

        saving = Section("Saving")
        saving.add(checkbox("Save the results next to my spreadsheet when a check finishes",
                            bool(db.get_setting("save_copy", True)),
                            on_change=lambda on: db.set_setting("save_copy", bool(on))))
        saving.add(hint("Saved as <your file>_verified.xlsx in the same folder, with all your "
                        "columns plus what LeadPulse found. You can always export again from "
                        "Results."))
        layout.addWidget(saving)

        updates = Section("Updates", f"You have LeadPulse {config.APP_VERSION}.")
        updates.add(checkbox("Check for a new version when LeadPulse opens",
                             bool(db.get_setting("check_updates", True)),
                             on_change=lambda on: db.set_setting("check_updates", bool(on))))
        updates.add(row(secondary_button("Check now",
                                         lambda: window.check_for_update(tell_if_none=True)),
                        secondary_button("Open the GitHub page",
                                         lambda: open_url(config.REPO_URL)), None))
        layout.addWidget(updates)

        data = Section("Your data",
                       "Checks, results and settings are kept on this computer only, in your "
                       "user folder. Updating LeadPulse never touches them.")
        data.add(row(secondary_button("Open the data folder",
                                      lambda: os.startfile(config.DATA_DIR)),  # noqa: S606
                     danger_button("Delete all checks...", self.delete_all), None))
        layout.addWidget(data)

        if updater.uninstaller():
            remove = Section("Uninstall", "Remove LeadPulse from this computer.")
            remove.add(row(danger_button("Uninstall LeadPulse...", self.uninstall), None))
            layout.addWidget(remove)

        fair = Section("Use it fairly")
        fair.add(muted("LeadPulse only visits each lead's public home page and looks up its "
                       "email domain's public mail record; it never sends an email. When you "
                       "contact the leads, follow the rules where you and they are, such as "
                       "GDPR in the EU and UK and CAN-SPAM in the US."))
        layout.addWidget(fair)

        about = Section("About")
        about.add(muted(f"LeadPulse {config.APP_VERSION}, © 2026 Abdullah. Free software: "
                        "LeadPulse's code is MIT licensed, and this download, which includes "
                        "PyQt6, is distributed under the GNU GPL v3. It comes with no "
                        "warranty."))
        about.add(row(secondary_button("Open the licenses", self.open_licenses),
                      secondary_button("Source code", lambda: open_url(config.REPO_URL)), None))
        layout.addWidget(about)
        layout.addStretch(1)

    def open_licenses(self) -> None:
        """The licenses folder beside the installed app, or the notices page from source."""
        folder = Path(sys.executable).parent / "licenses"
        if getattr(sys, "frozen", False) and folder.is_dir():
            os.startfile(folder)  # noqa: S606
        else:
            open_url(f"{config.REPO_URL}/blob/main/THIRD-PARTY-NOTICES.md")

    def delete_all(self) -> None:
        if self.window_.busy_page_reason():
            self.notify("Wait until the check has finished, or stop it first.", "warn")
            return
        if not ConfirmDialog.ask(self, "Delete every check?",
                                 "This empties LeadPulse's results and Past checks. Your "
                                 "spreadsheets and files you exported are not touched, and your "
                                 "settings are kept.",
                                 confirm_text="Delete everything", danger=True):
            return
        checks.delete_all()
        self.window_.refresh_status()
        for key in ("results", "history"):
            page = self.window_.page(key)
            if page is not None:
                page.on_show()
        self.notify("All checks deleted.", "success")

    def uninstall(self) -> None:
        if self.window_.busy_page_reason():
            self.notify("Wait until the check has finished, or stop it first.", "warn")
            return
        choice = ChoiceDialog.ask(
            self, "Uninstall LeadPulse?",
            "LeadPulse will close and be removed from this computer, with its shortcuts.",
            [("keep", "Uninstall, keep my checks and settings", "danger"),
             ("delete", "Uninstall and delete my checks and settings too", "secondary"),
             (None, "Cancel", "secondary")])
        if choice is None:
            return
        try:
            updater.start_uninstall(delete_data=choice == "delete")
        except OSError as error:
            self.notify(f"The uninstaller didn't start: {error}", "error")
            return
        self.window_.quit_app()
