# LeadsVeri

Desktop app that checks whether the leads in an Excel/CSV file (emails +
websites) are still active, and enriches each row with whatever it can find
for cold outreach (company name, phone number, LinkedIn, contact page).

## Running from source (dev only)

```
pip install -r requirements.txt
python main.py
```

## Rebuilding LeadsVeri.exe

Whenever you change the code, rebuild the single-file exe with:

```
pip install -r requirements.txt
python make_icon.py          # only needed if you change the icon
python -m PyInstaller LeadsVeri.spec --noconfirm
```

The finished app appears at `dist/LeadsVeri.exe`. That's the one file to
upload to your website's download button — it's fully standalone, the
person downloading it does not need Python or anything else installed.

Every rebuild overwrites `dist/LeadsVeri.exe`; re-upload it to replace the
version on your site.

## Project layout

- `app/core.py` — verification engine (async website + MX checks, scraping)
- `app/gui.py` — the window (customtkinter + drag-and-drop)
- `app/theme.py` — color palette
- `assets/icon.ico` — app/taskbar icon
- `LeadsVeri.spec` — PyInstaller build config
