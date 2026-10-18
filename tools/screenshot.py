"""README screenshots from made-up demo data, rendered without showing a window.

    python tools/screenshot.py        -> docs/screenshots/*.png

Uses a throwaway data folder, so your own checks and settings are never touched.
The companies, emails and websites are fictional (example.com style domains).
"""
import os
import random
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ["APPDATA"] = tempfile.mkdtemp(prefix="leadpulse-shots-")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", "C:/Windows/Fonts")
OUT = ROOT / "docs" / "screenshots"

NAMES = ["Harbor Dental Studio", "Northwind Roofing", "Bluepeak Marketing", "Cedar & Stone Realty",
         "Brightline Plumbing", "Atlas Fitness Club", "Greenleaf Landscaping", "Summit Legal Group",
         "Copperpot Bistro", "Nova Physio Clinic", "Ironclad Security", "Lumen Photography",
         "Pinecrest Vet Care", "Quillstone Accounting", "Riverside Auto Repair", "Sage Interiors",
         "Tidewater Charters", "Urban Nest Properties", "Vantage IT Services", "Willow Bakery",
         "Zenith Solar", "Oakridge Tutors", "Maple Street Florist", "Keystone Builders"]


def demo_rows() -> tuple[list[str], list[dict]]:
    random.seed(7)
    rows = []
    for i, name in enumerate(NAMES):
        slug = name.lower().replace(" & ", "and").replace(" ", "")
        domain = f"{slug}.example"
        rows.append({"Business": name, "Contact": random.choice(["Sam", "Alex", "Priya", "Omar",
                                                                 "Lena", "Chris"]),
                     "Email": f"hello@{domain}" if i % 5 else f"info@{slug}.invalid",
                     "Website": domain if i % 6 else "", "City": random.choice(
                         ["Austin", "Dubai", "Leeds", "Toronto", "Sydney"])})
    return ["Business", "Contact", "Email", "Website", "City"], rows


def found_for(index: int, row: dict) -> dict:
    web = bool(row["Website"]) and index % 7 != 3
    mail = "invalid" not in row["Email"] and index % 9 != 4
    return {"company_name": row["Business"],
            "website_status": ("Alive (200)" if web else "No Website Provided" if not row["Website"]
                               else random.choice(["Domain Unreachable", "Timeout", "HTTP 404"])),
            "website_alive": web,
            "email_status": "Mail Server Found" if mail else "No Mail Server (Dead)",
            "email_alive": mail, "likely_alive": web or mail,
            "phone": f"+1 512-555-{1000 + index * 37}" if web and index % 3 else "",
            "linkedin": f"https://www.linkedin.com/company/{row['Website'].split('.')[0]}"
            if web and index % 2 else "",
            "contact_page": f"https://{row['Website']}/contact" if web and index % 4 else ""}


def main() -> None:
    from PyQt6.QtWidgets import QApplication

    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    from app.core import checks, db
    from app.ui import theme

    db.init()
    columns, rows = demo_rows()
    sheet = Path(os.environ["APPDATA"]) / "Dental and trades leads.xlsx"
    older = checks.create(str(sheet.with_name("Dubai agencies.csv")), columns, rows[:14], "Email",
                          "Website")
    leads = checks.leads(older)
    checks.save_results(older, [(i, {**lead, **found_for(i, lead["row"])})
                                for i, lead in enumerate(leads[:9])])
    checks.set_status(older, "stopped")
    check_id = checks.create(str(sheet), columns, rows, "Email", "Website")
    leads = checks.leads(check_id)
    checks.save_results(check_id, [(i, {**lead, **found_for(i, lead["row"])})
                                   for i, lead in enumerate(leads)])
    checks.set_status(check_id, "done")

    theme.apply_preferences()
    app.setStyleSheet(theme.stylesheet())
    from app.ui.main_window import MainWindow

    window = MainWindow()
    window.check_for_update_soon = lambda *a, **k: None
    window.resize(1280, 800)
    window.show()
    OUT.mkdir(parents=True, exist_ok=True)

    def shot(name: str) -> None:
        for _ in range(5):
            app.processEvents()
        window.grab().save(str(OUT / f"{name}.png"))
        print("saved", name)

    page = window.ensure_page("check")
    page._loaded(str(sheet), columns, rows)
    page.email_box.setCurrentText("Email")
    page.website_box.setCurrentText("Website")
    tally = {"done": len(rows), "total": len(rows), "status": "done", "output": "",
             "output_error": "",
             "websites": sum(found_for(i, r)["website_alive"] for i, r in enumerate(rows)),
             "emails": sum(found_for(i, r)["email_alive"] for i, r in enumerate(rows)),
             "alive": sum(found_for(i, r)["likely_alive"] for i, r in enumerate(rows))}
    page.check_id = check_id
    page._set_running(True)
    page._on_counted({**tally, "done": 15, "websites": 10, "emails": 12, "alive": 13})
    page.status.setText(f"Checking {sheet.name}...")
    window.show_page("check")
    shot("check")

    window.show_page("results")
    window.page("results").select_check(check_id)
    shot("results")
    window.show_page("history")
    shot("history")
    window.show_page("settings")
    shot("settings")
    window.change_appearance("Light")
    window.show_page("results")
    shot("results-light")
    window.change_appearance("Dark")
    window.close()


if __name__ == "__main__":
    main()
