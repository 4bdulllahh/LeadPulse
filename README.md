# LeadsVeri

**LeadsVeri** is a desktop app that checks whether the leads in your
spreadsheet are still worth calling or emailing. Drop in an Excel/CSV file
with emails and/or websites, and it checks:

- Is the website still online?
- Does the email's domain still have a working mail server?

...and enriches each row with whatever it can find for outreach: company
name, phone number, LinkedIn URL, and a contact page link. You get back a
clean Excel file with everything filled in.

> **Status:** `v0.1 Beta` — free to use, still early.

## Running the app

There's no installer to download yet — you run it from source. This takes
about 5 minutes and works on Windows, macOS, and Linux.

**1. Install Python** (3.10 or newer) from [python.org](https://www.python.org/downloads/)
if you don't already have it. On Windows, tick **"Add python.exe to PATH"**
during setup.

**2. Get the code**

```
git clone https://github.com/<your-username>/Auto-Leads-Checker-.git
cd Auto-Leads-Checker-/leadsveri
```

(Or click **Code → Download ZIP** on GitHub and extract it, then open a
terminal in the `leadsveri` folder.)

**3. Install dependencies**

```
pip install -r requirements.txt
```

**4. Run it**

```
python main.py
```

The app window should open. Drag your spreadsheet in and hit **Start Scan**.

## Building a standalone .exe (Windows)

If you'd rather have a single double-clickable app instead of running
`python main.py` every time:

```
python make_icon.py
python -m PyInstaller LeadsVeri.spec --noconfirm
```

This produces `leadsveri/dist/LeadsVeri.exe` — a self-contained file. Anyone
you send it to can run it with no Python or setup required. Since it isn't
code-signed, Windows SmartScreen will flag it on first launch; click
**More info → Run anyway**.

## Your spreadsheet format

LeadsVeri looks for columns with names like `Email` / `Email Address` and
`Website` / `URL` / `Domain` — it doesn't need to be exact, and you only
need one of the two columns for it to work. Any other columns in your file
(names, notes, etc.) are left alone and carried through to the output.

## What you get back

A new file named `<yourfile>_verified.xlsx` next to your original, with
these columns added:

| Column | What it means |
|---|---|
| Company Name | Best guess, pulled from the site's homepage |
| Website Status / Is Website Alive | e.g. `Alive (200)`, `Domain Unreachable`, `Timeout` |
| Email Server Status / Is Email Alive | Whether the email's domain has a working mail server |
| Phone Number Found | Pulled from the homepage, if present |
| LinkedIn | Company LinkedIn link, if found on the homepage |
| Contact Page | Link to a contact page, if found |
| Company Likely Active | `True` if the website and/or email looked alive |

## Project layout

```
leadsveri/
  main.py            entry point
  app/core.py         verification engine (async website + MX checks, scraping)
  app/gui.py           the window (customtkinter + drag-and-drop)
  app/theme.py          color palette
  assets/icon.ico        app icon
  LeadsVeri.spec          PyInstaller build config
```

`Leads Checker.py` at the repo root is the original command-line script this
app grew out of — kept for reference, superseded by `leadsveri/`.
