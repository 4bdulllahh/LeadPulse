"""Excel and CSV export: the spreadsheet's own columns plus everything LeadPulse found.

Company Name comes first, then the original columns, then the checks. Text from
spreadsheets and websites is untrusted: a cell holding "=HYPERLINK(...)" must
reach the sheet as text, never as a formula.
"""
from __future__ import annotations

import csv
import re
from pathlib import Path

from app.core.checker import FIELDS

LINK_KEYS = {"linkedin", "contact_page"}
_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")  # Excel refuses these outright
_PHONE = re.compile(r"^[+-][\d\s().-]+$")
EXCEL_CELL_LIMIT = 32767


def layout(columns: list[str]) -> list[tuple[str, str, str]]:
    """(where, key, header) per output column: where is "row" (the file) or "found"."""
    taken = set(columns)

    def header(name: str) -> str:  # never clobber a column the file already has
        candidate, n = name, 2
        while candidate in taken:
            candidate = f"{name} ({n})"
            n += 1
        taken.add(candidate)
        return candidate

    found = [("found", key, header(name)) for key, name in FIELDS]
    return found[:1] + [("row", c, c) for c in columns] + found[1:]


def value(lead: dict, where: str, key: str):
    return (lead.get("row") or {}).get(key, "") if where == "row" else lead.get(key, "")


def _text(item) -> str:
    if item is None:
        return ""
    return _CONTROL.sub("", str(item))[:EXCEL_CELL_LIMIT]


def safe_csv(item) -> str:
    """Stop spreadsheet apps treating a cell as a formula; phone numbers stay as they are."""
    if isinstance(item, bool):
        return "TRUE" if item else "FALSE"
    text = _text(item)
    if text[:1] in ("=", "@") or (text[:1] in ("+", "-") and not _PHONE.match(text)):
        return "'" + text
    return text


def to_csv(columns: list[str], leads: list[dict], path: Path) -> int:
    cols = layout(columns)
    # utf-8-sig: the byte-order mark is what makes Excel read accents and Arabic correctly
    with open(path, "w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.writer(handle)
        writer.writerow([h for _w, _k, h in cols])
        for lead in leads:
            writer.writerow([safe_csv(value(lead, w, k)) for w, k, _h in cols])
    return len(leads)


def to_xlsx(columns: list[str], leads: list[dict], path: Path) -> int:
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill
    from openpyxl.utils import get_column_letter

    cols = layout(columns)
    book = Workbook()
    sheet = book.active
    sheet.title = "Leads"
    sheet.append([h for _w, _k, h in cols])
    header_fill = PatternFill("solid", fgColor="2B5F96")
    for cell in sheet[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = header_fill

    link_font = Font(color="0563C1", underline="single")
    for row_number, lead in enumerate(leads, start=2):
        for col_number, (where, key, _h) in enumerate(cols, start=1):
            item = value(lead, where, key)
            cell = sheet.cell(row_number, col_number)
            if isinstance(item, (int, float)):  # bool too: Excel shows TRUE / FALSE
                cell.value = item
                continue
            text = _text(item)
            cell.value = text
            cell.data_type = "s"  # never a formula, whatever the text starts with
            if key in LINK_KEYS and where == "found" and text.startswith(("http://", "https://")):
                cell.hyperlink = text
                cell.font = link_font

    for col_number, (where, key, header) in enumerate(cols, start=1):
        sample = [len(_text(value(lead, where, key))) for lead in leads[:200]]
        width = max([len(header)] + sample) + 2
        sheet.column_dimensions[get_column_letter(col_number)].width = min(max(width, 8), 50)
    sheet.freeze_panes = "B2"
    sheet.auto_filter.ref = sheet.dimensions
    book.save(path)
    return len(leads)


def export(columns: list[str], leads: list[dict], path: Path) -> int:
    path = Path(path)
    return (to_csv if path.suffix.lower() == ".csv" else to_xlsx)(columns, leads, path)


def save_next_to(original: str, columns: list[str], leads: list[dict]) -> Path:
    """<file>_verified.xlsx beside the original; a numbered name if that one is open in Excel."""
    source = Path(original)
    for n in range(1, 50):
        target = source.with_name(f"{source.stem}_verified{'' if n == 1 else f'_{n}'}.xlsx")
        try:
            to_xlsx(columns, leads, target)
            return target
        except PermissionError:
            continue
    raise PermissionError("every file name LeadPulse tried is open in another program")
