<p align="center"><img src="assets/logo-256.png" alt="LeadPulse logo: a heartbeat line that ends in a tick" width="110" /></p>

<h1 align="center">LeadPulse</h1>

<p align="center"><b>Check your leads are still alive before you call or email them. Free, fast, and nothing to sign up for.</b></p>

Drop in a spreadsheet of leads and LeadPulse checks every one of them: **does the website
still load, and does the email domain still take mail?** While it's there it fills in what it
finds for outreach (the **company name, a phone number, the LinkedIn page and the contact
page**), then hands you back your spreadsheet with all your columns plus the answers. No
account, no subscription, nothing to pay: everything runs on your own computer.

**Download:** [latest release](https://github.com/4bdulllahh/LeadPulse/releases/latest) ·
**Version:** 0.2.1 (free beta) · **Works on:** Windows 10 and 11

[![Build](https://github.com/4bdulllahh/LeadPulse/actions/workflows/build.yml/badge.svg)](https://github.com/4bdulllahh/LeadPulse/actions/workflows/build.yml)
[![Latest release](https://img.shields.io/github/v/release/4bdulllahh/LeadPulse?label=download&color=3b86dd)](https://github.com/4bdulllahh/LeadPulse/releases/latest)
[![License: MIT](https://img.shields.io/badge/license-MIT-3b86dd.svg)](LICENSE)
![Windows 10 and 11](https://img.shields.io/badge/Windows-10%20%7C%2011-34373f.svg)

<p align="center"><img src="docs/screenshots/results.png" alt="The Results page: 24 leads with Likely active Yes or No, website status such as Alive (200) or Domain Unreachable, and email status such as Mail Server Found" width="860" /></p>

> **Free while in beta.** Please [report anything confusing or broken](https://github.com/4bdulllahh/LeadPulse/issues/new).
> The businesses in these screenshots are made up.

**Coming from [GeoHarvest](https://github.com/4bdulllahh/GeoHarvest) or
[HomingPigeon](https://github.com/4bdulllahh/HomingPigeon)?** LeadPulse is built the same way:
the same sidebar, themes, Settings, installer and updates, so you already know your way
around. Find leads with GeoHarvest, check them with LeadPulse, email them with HomingPigeon.

## Features

- **Drag and drop.** Drop an Excel (.xlsx) or CSV file on the window, or click to pick one.
  Semicolon CSVs from European Excel work too.
- **Finds your columns by itself.** LeadPulse spots the email and website columns from their
  names (`Email`, `E-mail`, `Website`, `URL`, `Domain`...). If it picks the wrong ones, choose
  them from a list. One of the two is enough.
- **Is the website alive?** Each website is visited (secure https first, then http), and you
  get its answer: `Alive (200)`, `HTTP 404`, `Domain Unreachable`, `Timeout` or `SSL Error`.
- **Does the email still work?** LeadPulse looks up the email domain's mail server (its MX
  record), so you know whether mail to it can be delivered at all. It never sends an email.
- **Filled in for outreach.** From each live home page: the company's name, a phone number
  (from the site's own call links first), its LinkedIn page and its contact page.
- **One clear answer per lead.** "Likely active" is **Yes** when the website or the email
  works, so you know who's worth your time.
- **Fast.** LeadPulse checks up to 80 leads at the same time instead of one by one; in
  testing, 10 well-known websites were checked in about a second. Choose Gentle, Normal or
  Fast in Settings.
- **Live tiles.** Watch leads checked, websites alive, email servers working, likely active
  and not responding count up while it runs.
- **Your spreadsheet, back with answers.** When a check finishes LeadPulse saves
  `<your file>_verified.xlsx` next to the original: Company Name first, then **every column
  you had**, then the results. Nothing of yours is changed or lost.
- **Results you can filter.** Show all leads, only the likely active ones, only the dead ones,
  or type any word. Double-click a lead to open its website.
- **Export what's on screen** to Excel (with clickable links) or CSV, safe against
  spreadsheet formula tricks hidden in cells.
- **A Stop that stops.** Stop takes effect in under a second, and every lead checked so far
  is saved. **Resume** from Past checks carries on with only the leads that weren't checked.
- **Past checks.** Load any check's results, resume it, run it again on the latest version of
  the spreadsheet, or delete it.
- **Updates itself.** When a new version comes out, LeadPulse offers to install it, checks the
  download is genuine, and keeps all your checks and settings.
- **Light and easy to install.** A 27 MB download with its own installer: no administrator
  rights, no Python, no black command windows, and Cancel never leaves a half-installed app.
- **Uninstall from inside the app.** Settings > **Uninstall LeadPulse**, or Windows Settings >
  Apps. It asks whether to keep your checks and settings.
- **Easy to read.** Dark, light or match-your-computer themes, four text sizes, high contrast
  and bold text.

## Screenshots

| A check running, with live tiles | Past checks: load, resume, run again |
| --- | --- |
| <img src="docs/screenshots/check.png" alt="New check: the drop zone, the spreadsheet with its email and website columns picked, and a check running at 15 of 24 with tiles for websites alive, email servers working, likely active and not responding" width="420" /> | <img src="docs/screenshots/history.png" alt="Past checks: a finished check of 24 leads and a stopped one of 14 that can be resumed" width="420" /> |

| Settings: theme, text size, speed and saving | Results in the light theme |
| --- | --- |
| <img src="docs/screenshots/settings.png" alt="Settings: Dark, Light or Match my computer, four text sizes, high contrast, bold text, check speed Gentle, Normal or Fast, and saving next to the spreadsheet" width="420" /> | <img src="docs/screenshots/results-light.png" alt="The Results page in the light theme" width="420" /> |

## How it works

1. **New check.** Drag your spreadsheet onto the window (or click to choose it). LeadPulse
   shows how many leads it found and which columns hold the emails and websites; change them
   if needed. Press **Start check**.
2. **Watch it work.** The tiles count up as each lead is checked. Press **Stop** whenever you
   like; **Resume** in Past checks finishes the rest later.
3. **Results.** Filter by Likely active, Not active or any word. Double-click a lead to open its
   website.
4. **Your file.** `<your file>_verified.xlsx` is already saved next to your spreadsheet (you can
   switch this off in Settings). Or use **Export to Excel** / **Export CSV** for just the
   leads on screen.

### What the answers mean

| Column | What it means |
| --- | --- |
| Company Name | The name the website gives itself, or the domain if it doesn't say |
| Website Status | `Alive (200)`, `HTTP 404`, `Domain Unreachable`, `Timeout`, `SSL Error` or `No Website Provided` |
| Is Website Alive | TRUE when the website answered |
| Email Server Status | `Mail Server Found`, `No Mail Server (Dead)`, `Invalid Email Format` or `No Email Provided` |
| Is Email Alive | TRUE when the email's domain has a mail server. With several emails in one cell, one working domain is enough |
| Phone Number Found | From the home page, if it shows one |
| LinkedIn | The company's LinkedIn link, if the home page has one |
| Contact Page | A link to the contact page, if the home page has one |
| Company Likely Active | TRUE when the website or the email works |

## Install

1. Download `LeadPulse-vX.Y.Z-windows.zip` from the
   [latest release](https://github.com/4bdulllahh/LeadPulse/releases/latest).
2. Right-click it and choose **Extract All** (Setup can't run from inside the zip).
3. Open the extracted folder, double-click **LeadPulse-Setup.exe** and click **Install**. At
   the end, choose the Start menu entry, a desktop shortcut and whether LeadPulse opens when
   Windows starts. No administrator rights needed.

**"Windows protected your PC"?** LeadPulse is new and not yet code-signed (a signing
certificate costs money every year), so Windows SmartScreen doesn't recognise it. Press
**More info**, then **Run anyway**. You only need to do this once.

Your checks, results and settings are kept in `%APPDATA%\LeadPulse`, outside the app folder,
so updating never loses them. To remove LeadPulse, use **Settings > Uninstall LeadPulse** or
Windows Settings > Apps; it asks whether to keep your data.

## Privacy

LeadPulse has no accounts, no servers of its own, no analytics and no tracking. Your
spreadsheets stay where they are and your checks stay in `%APPDATA%\LeadPulse` on your
computer. It connects only to your leads' websites (their home pages), your normal DNS
service (to look up mail servers) and GitHub (to check for updates). It never sends an email.

## Principles

- **Free for good.** No paid APIs, no subscription, no sign-up.
- **Nothing slow on screen.** Reading files, checking and exporting all run in the background,
  so the window never freezes.
- **Never lose a result.** Every result is saved as it arrives, and every check can be resumed.
- **Your data stays yours.** Every column of your spreadsheet comes back untouched.
- **Plain English.** No jargon on screen; every setting says what it does.

## Tech stack

| Area | Choice |
| --- | --- |
| Language | Python 3.12 |
| Interface | PyQt6 (Qt 6 Widgets), Fusion style, one stylesheet with dark and light themes (shared with GeoHarvest and HomingPigeon) |
| Website checks | aiohttp, many at once on one asyncio loop in a background thread |
| Mail servers | dnspython (MX records) |
| Home page details | Beautiful Soup |
| Spreadsheets | openpyxl for Excel, Python's csv for CSV |
| Storage | SQLite, one JSON document per row, so any spreadsheet layout fits |
| Installer | Its own, written in Python with Tkinter, built with PyInstaller (one folder, not one file) |
| Quality | pytest (no network needed), a packaged self-test, GitHub Actions on every push |

## Good to know

- **"Likely active" is a strong hint, not a promise.** A live website and a working mail
  server mean the business is very likely still trading; they don't prove a particular
  person still reads that inbox.
- **Lots of Timeouts?** Some websites are slow, and checking many at once on a slow
  connection makes it worse. Set **Check speed** to **Gentle** in Settings and run the check
  again from Past checks.
- **Old .xls files** need saving as .xlsx first: open in Excel, File > Save As > Excel Workbook.
- **`_verified.xlsx` is open in Excel?** LeadPulse saves `_verified_2.xlsx` instead, so it
  never fails because of that.

## Testing the beta

The most useful feedback: what kind of spreadsheet you checked, and what went wrong or looked
odd. Post it as a [GitHub issue](https://github.com/4bdulllahh/LeadPulse/issues/new). If the
app crashed, attach `%APPDATA%\LeadPulse\logs\crash.log`; if Setup failed, attach
`%TEMP%\LeadPulse-setup-log.txt` (Setup's **Open log file** button shows it).

## Run from source

```
git clone https://github.com/4bdulllahh/LeadPulse
cd LeadPulse
pip install -r requirements-dev.txt
python run.py                      # run the app
python -m pytest tests/ -q         # tests (no network needed)
python tools/build.py              # dist/LeadPulse-vX.Y.Z-windows.zip (installer inside), self-tested
python tools/screenshot.py         # these README screenshots, from made-up demo data
python tools/make_icons.py         # after editing assets/logo.svg
```

Publishing a release on GitHub builds the zip and attaches it automatically
(`.github/workflows/build.yml`). [HANDOVER.md](HANDOVER.md) explains how everything works and
where each part lives.

## Roadmap

- [x] **v0.1**: LeadsVeri, the first desktop version (run from source)
- [x] **v0.2**: renamed to LeadPulse; rebuilt in PyQt6 in the GeoHarvest and HomingPigeon
  style; a real installer, updates and uninstall; column picker, results page, past checks,
  stop and resume, export; faster, more accurate checks
- [ ] **Ideas for later**: checking whether each mailbox exists (not just the domain), more
  languages, and a Mac version

## Legal

- [LICENSE](LICENSE): LeadPulse's code is MIT licensed.
- [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md): the libraries LeadPulse uses and their
  licenses. The Windows download includes PyQt6, so the download as a whole is distributed
  under the GPL v3.

## License

[MIT](LICENSE) © 2026 Abdullah
