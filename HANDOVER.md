# LeadPulse handover

Read this first when picking the work back up (person or Claude). It says what is done and the
decisions already made, so nobody re-asks them.

## Where things stand

**Current version: v0.2.1 beta (prepared 2027-01-01, a fix release; v0.2.0 was 2026-10-18).** LeadsVeri (v0.1, customtkinter, run as a loose
exe) was renamed to LeadPulse and rebuilt in PyQt6 on GeoHarvest's code
(github.com/4bdulllahh/GeoHarvest, local folder `MapScout`), which itself copies HomingPigeon
(`Email-Sender`). Keep `APP_VERSION` (app/config.py) equal to the GitHub tag's numbers.

- The GitHub repo was still called **LeadsVeri** when v0.2.0 was made. `config.REPO_URL`, the
  README and the installer already say **LeadPulse**: the repo must be renamed to `LeadPulse`
  for the updater and links to work (GitHub redirects the old name to the new one, not the
  other way round).
- Built locally: `dist/LeadPulse-v0.2.1-beta-windows.zip` (28 MB, packaged self-test OK).

**Fixed in v0.2.1:** a cell with several emails (`a@x.com, b@y.com`,
as GeoHarvest exports them) was marked "Invalid Email Format". The cell is now split on commas,
semicolons and line breaks, and counts as alive if any address has a mail server.

**Tested:** 12 unit tests; live checks of real sites; the real window offscreen (load a
semicolon CSV, start, Stop in 0.14 s, Resume from Past checks, `_verified.xlsx` saved, Results
filters); Setup from the extracted zip into a test folder (install, update over it with a stale
file removed and no `.new`/`.old` left, the app reopened, uninstall removed everything).
**Not tested:** a default-folder install with real shortcuts and the Settings > Apps entry (the
code is GeoHarvest's, tested there), Update now against a real published release
(v0.2.0 to v0.2.1 is the first chance), Windows 10.

## Decisions (do not re-ask)

| Topic | Decision |
|---|---|
| Name and logo | **LeadPulse**. A heartbeat line ending in a tick (`assets/logo.svg`), blue to green = the theme's `accent` and `confirm` colours. `python tools/make_icons.py` renders the PNGs and ico |
| UI | PyQt6, Fusion, GeoHarvest's `theme.py`, sidebar, widgets, workers, dialogs copied unchanged so the three apps look and navigate alike. Pages: New check, Results, Past checks, Settings |
| Engine | `app/core/checker.py`: aiohttp GET (https then http, 8 s, certificate errors ignored: a site with a bad certificate is still alive), dnspython MX lookup, bs4 for name / phone / LinkedIn / contact page. All rows on one asyncio loop in the worker thread, `concurrency` from Settings (Gentle 15, Normal 40, Fast 80). Stop is polled every 0.25 s and cancels in-flight requests |
| No pandas | Dropped to keep the download small (pandas + numpy ~40 MB). openpyxl reads .xlsx, `csv` reads CSV (encoding fallbacks, delimiter sniffing). `.xls` is refused with a "Save As .xlsx" message |
| Storage | SQLite in `%APPDATA%\LeadPulse`: `checks` (file, columns, picked columns, status, saved output) and `results` (one JSON doc per row: the file's own columns under `row`, plus the found fields). All rows are stored when a check starts, so Stop/close keeps unchecked rows for Resume |
| Output | Same columns as LeadsVeri 0.1: Company Name first, the file's columns, then the checks (`checker.FIELDS`). Saved as `<file>_verified.xlsx` next to the original (setting `save_copy`, default on; `_verified_2` if the first is open in Excel). Export writes the rows on screen |
| Installer | GeoHarvest's `installer/setup_app.py` with names changed and GeoHarvest's Inno Setup legacy removed. Per-user to `%LOCALAPPDATA%\Programs\LeadPulse`, staged install (`.new` swapped in when complete), uninstaller copy in `<app>\uninstall`, HKCU uninstall entry. **No console windows**: every PowerShell call uses `CREATE_NO_WINDOW` and never `DETACHED_PROCESS` (that combination shows a console, found in GeoHarvest) |
| Release | `LeadPulse-vX.Y.Z-windows.zip` with `LeadPulse-Setup.exe`, `runtime/`, `READ ME FIRST.txt`, licenses. One-folder PyInstaller builds, never one-file (Defender flags those) |
| Updater | `app/services/updater.py` (GeoHarvest's, standard library `urllib` instead of httpx so the app needs one HTTP library) |
| Licence | Code MIT; the download is GPL v3 because of PyQt6 (`THIRD-PARTY-NOTICES.md`, `licenses/` in the build) |

## Layout

```
run.py                     launcher (crash guard, theme, window, --self-test)
app/config.py              name, version, repo URL, %APPDATA%/LeadPulse
app/core/checker.py        read spreadsheets, detect columns, the website/MX checks
app/core/checks.py         saved checks and results (SQLite)
app/core/exporter.py       Excel/CSV export, _verified.xlsx
app/core/db.py, prefs.py   storage, appearance settings
app/workers/check.py       CheckWorker: runs a check, saves every 0.5 s, Stop
app/ui/pages/              check.py, results.py, history.py, settings.py
app/ui/...                 theme, main window, widgets (from GeoHarvest)
installer/setup_app.py     LeadPulse Setup: install, update, uninstall
tools/build.py             app + installer + zip + self-test
tools/screenshot.py        README screenshots from made-up data
```

## Commands

```
pip install -r requirements-dev.txt
python run.py
python -m pytest tests/ -q
python tools/build.py
python tools/screenshot.py
```

## Releasing a new version

1. Bump `APP_VERSION` in `app/config.py`; write `docs/releases/<tag>.md`.
2. Commit and push; check the Actions run is green.
3. GitHub: Releases > Draft a new release, tag `vX.Y.Z`, paste the notes, Publish. The workflow
   attaches the zip within about 5 minutes (or upload `dist/` yourself).
