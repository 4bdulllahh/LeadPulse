# Third-party notices

LeadPulse's own code is released under the [MIT License](LICENSE). The Windows download
also contains other people's software, each under its own license, listed below. The full
license texts travel with the download, in the `licenses` folder of the zip and of the
installed app (`%LOCALAPPDATA%\Programs\LeadPulse\licenses`).

## The Windows download as a whole is GPL v3

LeadPulse's window, buttons and tables are drawn with **PyQt6**, which is licensed under
the **GNU General Public License v3**. Because the Windows download combines LeadPulse with
PyQt6, that download is distributed under the terms of the GPL v3. In practice:

- You may use, copy, share and change it freely.
- If you pass a copy of the download on, you must pass these license terms on with it and
  offer the source code. The complete source of every version is in this repository: each
  release's source is under its tag on the
  [Releases page](https://github.com/4bdulllahh/LeadPulse/releases).
- LeadPulse's own source code stays under the MIT License, which is compatible with the
  GPL. You can reuse it in your own projects under MIT.

## Software

| Component | What LeadPulse uses it for | License |
|---|---|---|
| [Python](https://www.python.org/) | The language LeadPulse and its installer run on | PSF License |
| [PyQt6](https://www.riverbankcomputing.com/software/pyqt/) | The app's window and controls | GPL v3 |
| [Qt 6](https://www.qt.io/) (QtCore, QtGui, QtWidgets, QtSvg) | The toolkit under PyQt6 | LGPL v3 |
| [PyQt6-sip](https://pypi.org/project/PyQt6-sip/) | Connects Python to Qt | BSD 2-Clause |
| [aiohttp](https://github.com/aio-libs/aiohttp) and what it uses (aiohappyeyeballs, aiosignal, attrs, frozenlist, multidict, yarl, propcache) | Visiting each lead's website, many at once | Apache 2.0 and MIT (aiohappyeyeballs: PSF; attrs: MIT) |
| [idna](https://github.com/kjd/idna) | International web addresses | BSD 3-Clause |
| [dnspython](https://www.dnspython.org/) | Looking up each email domain's mail server | ISC |
| [Beautiful Soup](https://www.crummy.com/software/BeautifulSoup/), soupsieve | Reading company names, phones and links from home pages | MIT, MIT |
| [openpyxl](https://openpyxl.readthedocs.io/), et-xmlfile | Reading spreadsheets and the Excel export | MIT, MIT |
| typing-extensions | Used by the libraries above | PSF |
| OpenSSL, SQLite, libffi, zlib, Tcl/Tk (inside Python) | Secure connections, the saved data, the installer's window | Apache 2.0, public domain, MIT, zlib, Tcl/Tk license |

The exact versions are the ones in `licenses/` of each download. Qt is shipped as separate
DLL files in the app's `_internal` folder, so it can be replaced with another build of the
same Qt version, as the LGPL allows.

## Names and trademarks

Microsoft Excel and Windows are trademarks of Microsoft Corporation. LinkedIn is a trademark
of LinkedIn Corporation. LeadPulse is not affiliated with, endorsed by or sponsored by them;
the names are used only to say what LeadPulse works with.
