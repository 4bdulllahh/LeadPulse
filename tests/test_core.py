"""Tests for app/core and the updater. No network needed."""
from __future__ import annotations

import asyncio
import csv

import pytest
from openpyxl import Workbook, load_workbook

from app.core import checker, checks, db, exporter
from app.services import updater


@pytest.fixture()
def database(tmp_path):
    db.init(tmp_path / "test.db")
    yield
    db.close()


def test_read_csv_with_semicolons_and_blank_headers(tmp_path):
    path = tmp_path / "leads.csv"
    path.write_text("Name;E-mail;;Name\nAcme;a@acme.com;x;dup\n;;;\n", encoding="utf-8-sig")
    columns, rows = checker.read_sheet(path)
    assert columns == ["Name", "E-mail", "Column 3", "Name (2)"]
    assert rows == [{"Name": "Acme", "E-mail": "a@acme.com", "Column 3": "x", "Name (2)": "dup"}]


def test_read_xlsx_keeps_numbers(tmp_path):
    path = tmp_path / "leads.xlsx"
    book = Workbook()
    book.active.append(["Company", "Website", "Employees"])
    book.active.append(["Acme", "acme.com", 12.0])
    book.save(path)
    columns, rows = checker.read_sheet(path)
    assert columns == ["Company", "Website", "Employees"]
    assert rows[0]["Employees"] == 12


def test_read_sheet_errors_are_plain_english(tmp_path):
    (tmp_path / "old.xls").write_bytes(b"x")
    with pytest.raises(checker.SheetError, match="Save As"):
        checker.read_sheet(tmp_path / "old.xls")
    (tmp_path / "empty.csv").write_text("Email\n", encoding="utf-8")
    with pytest.raises(checker.SheetError, match="no leads"):
        checker.read_sheet(tmp_path / "empty.csv")


def test_detect_columns():
    assert checker.detect_columns(["Name", "Email Address", "Company Website"]) == \
        ("Email Address", "Company Website")
    assert checker.detect_columns(["EMAIL", "URL"]) == ("EMAIL", "URL")
    assert checker.detect_columns(["Name", "Phone"]) == (None, None)


def test_helpers():
    assert checker.url_candidates("acme.com/") == ["https://acme.com", "http://acme.com"]
    assert checker.url_candidates("http://acme.com") == ["http://acme.com"]
    assert checker.url_candidates("  ") == [] and checker.url_candidates(None) == []
    assert checker.email_domain("Jo <jo@Acme.CO.uk>") == "acme.co.uk"
    assert checker.valid_email("jo@acme.com") and not checker.valid_email("jo@acme")
    assert checker.host_of("https://www.acme.com/x") == "acme.com"


def test_check_mail_with_several_addresses():
    import dns.resolver

    class Resolver:
        async def resolve(self, domain, *_args, **_kwargs):
            if domain == "dead.com":
                raise dns.resolver.NXDOMAIN
            if domain == "slow.com":
                raise TimeoutError

    def check(cell):
        return asyncio.run(checker.check_mail(Resolver(), cell, asyncio.Semaphore(1)))

    found = ("Mail Server Found", True)
    assert check("a@acme.com") == check("a@acme.com, b@acme.com") == found
    assert check("a@dead.com; b@acme.com") == check("a@dead.com\nb@acme.com,") == found
    assert check("broken, b@acme.com") == found
    assert check("a@dead.com, b@dead.com") == ("No Mail Server (Dead)", False)
    assert check("a@slow.com, b@dead.com") == ("DNS Lookup Failed", False)  # not known to be dead
    assert check("john doe@acme.com") == check("a@acme, b") == ("Invalid Email Format", False)
    assert check(" ") == ("No Email Provided", False)


def test_extras_from_home_page():
    html = """<html><head><title>Acme Ltd | Widgets</title></head><body>
        Call us on +44 20 7946 0958 today.
        <a href="https://www.linkedin.com/company/acme">in</a>
        <a href="mailto:contact@acme.com">mail</a><a href="/contact-us">Contact</a></body></html>"""
    found = checker.extras(html, "https://acme.com/", "acme.com")
    assert found["company_name"] == "Acme Ltd"
    assert found["phone"] == "+44 20 7946 0958"
    assert found["linkedin"] == "https://www.linkedin.com/company/acme"
    assert found["contact_page"] == "https://acme.com/contact-us"


def test_check_all_without_network_inputs():
    """Rows with no website and a bad or missing email are settled without any request."""
    results = {}
    checker.check_all([(0, "", ""), (1, "not-an-email", None)], 4,
                      lambda i, r: results.__setitem__(i, r))
    assert results[0]["website_status"] == "No Website Provided"
    assert results[0]["email_status"] == "No Email Provided"
    assert results[1]["email_status"] == "Invalid Email Format"
    assert not any(r["likely_alive"] for r in results.values())


def test_check_all_stops_when_cancelled():
    seen = []
    checker.check_all([(i, "", "") for i in range(5)], 2, lambda i, r: seen.append(i),
                      cancelled=lambda: True)
    assert seen == []


def test_store_and_export(database, tmp_path):
    rows = [{"Company": "Acme", "Email": "=cmd()", "Phone": "+971 50 123 4567"},
            {"Company": "Beta", "Email": "b@beta.com", "Phone": ""}]
    check_id = checks.create(str(tmp_path / "list.xlsx"), ["Company", "Email", "Phone"], rows,
                             "Email", None)
    leads = checks.leads(check_id)
    leads[0].update(company_name="Acme Ltd", website_status="No Website Provided",
                    website_alive=False, email_status="Invalid Email Format", email_alive=False,
                    likely_alive=False)
    checks.save_results(check_id, [(0, leads[0])])
    summary = checks.all_checks()[0]
    assert (summary["total"], summary["checked"], summary["alive"]) == (2, 1, 0)

    record = checks.get(check_id)
    out = exporter.save_next_to(record["path"], record["columns"], checks.leads(check_id))
    assert out.name == "list_verified.xlsx"
    sheet = load_workbook(out).active
    header = [c.value for c in sheet[1]]
    assert header[:4] == ["Company Name", "Company", "Email", "Phone"]
    assert sheet["C2"].value == "=cmd()" and sheet["C2"].data_type == "s"  # text, not a formula
    assert sheet.cell(2, header.index("Company Likely Active") + 1).value is False

    csv_path = tmp_path / "out.csv"
    exporter.to_csv(record["columns"], checks.leads(check_id), csv_path)
    with open(csv_path, encoding="utf-8-sig") as handle:
        first = list(csv.reader(handle))[1]
    assert first[2] == "'=cmd()" and first[3] == "+971 50 123 4567"

    checks.set_status(check_id, "running")
    checks.recover_interrupted()
    assert checks.get(check_id)["status"] == "stopped"
    checks.delete(check_id)
    assert checks.all_checks() == []


def test_export_never_clobbers_a_column_the_file_has():
    names = [h for _w, _k, h in exporter.layout(["Company Name", "Email"])]
    assert names[:3] == ["Company Name (2)", "Company Name", "Email"]


def test_versions():
    assert updater.version_tuple("v0.2.0 beta") == (0, 2, 0)
    assert updater.version_tuple("v0.2") == (0, 2, 0)
    assert updater.is_newer("v0.2.1", "v0.2.0 beta")
    assert not updater.is_newer("v0.2.0", "v0.2.0 beta")
    release = updater.parse_release({"tag_name": "v0.2.1", "assets": [
        {"name": "LeadPulse-v0.2.1-beta-windows.zip", "browser_download_url": "https://x/z",
         "size": 5, "digest": "sha256:ABC"}]})
    assert (release.zip_url, release.sha256) == ("https://x/z", "abc")
