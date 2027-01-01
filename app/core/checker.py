"""The check engine: is each lead's website up, and does its email domain take mail?

For every row of a spreadsheet LeadPulse visits the website (https first, then
http) and looks up the email domain's mail server (MX record). From the home page
it also picks up the company name, a phone number, a LinkedIn link and a contact
page for outreach.

All rows are checked at once, limited by ``concurrency``, on an asyncio loop that
runs inside a worker thread. No Qt here, so it can be tested alone.
"""
from __future__ import annotations

import asyncio
import csv
import re
from datetime import date, datetime, time
from pathlib import Path
from typing import Callable
from urllib.parse import urljoin, urlparse

READ_LIMIT = 200_000      # bytes of a home page read for the extras
REQUEST_TIMEOUT = 8
DNS_TIMEOUT = 5
POLL_SECONDS = 0.25       # how often a running check looks at the Stop button

USER_AGENT = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36")

EMAIL_RE = re.compile(r"^[a-zA-Z0-9.!#$%&'*+/=?^_`{|}~-]+@[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}"
                      r"[a-zA-Z0-9])?(?:\.[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?)+$")
PHONE_RE = re.compile(r"(\+?\d{1,3}[\s.-]?)?(\(?\d{2,4}\)?[\s.-]?){2,4}\d{3,4}")

EMAIL_HINTS = ["email", "e-mail", "email address", "mail"]
WEBSITE_HINTS = ["website", "web site", "url", "domain", "site", "homepage", "web"]

# (key, column header) of everything LeadPulse adds, in export order
FIELDS = [
    ("company_name", "Company Name"),
    ("website_status", "Website Status"),
    ("website_alive", "Is Website Alive"),
    ("email_status", "Email Server Status"),
    ("email_alive", "Is Email Alive"),
    ("phone", "Phone Number Found"),
    ("linkedin", "LinkedIn"),
    ("contact_page", "Contact Page"),
    ("likely_alive", "Company Likely Active"),
]


class SheetError(Exception):
    """A problem with the user's spreadsheet, worded for them."""


# --- reading the spreadsheet ---------------------------------------------------
def _cell(value):
    """A spreadsheet value as something JSON can store; numbers stay numbers."""
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        return int(value)
    if isinstance(value, (datetime, date, time)):
        return value.isoformat()
    if isinstance(value, (int, float, bool, str)):
        return value.strip() if isinstance(value, str) else value
    return str(value)


def _headers(raw: list) -> list[str]:
    """Column names: blanks get "Column N", repeats get " (2)"."""
    names: list[str] = []
    for number, value in enumerate(raw, start=1):
        name = str(value).strip() if value not in (None, "") else f"Column {number}"
        base, n = name, 2
        while name in names:
            name = f"{base} ({n})"
            n += 1
        names.append(name)
    return names


def _read_csv(path: Path) -> list[list]:
    for encoding in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            text = path.read_text(encoding=encoding)
            break
        except UnicodeDecodeError:
            continue
    try:  # Excel in much of Europe saves CSV with semicolons
        dialect = csv.Sniffer().sniff(text[:20_000], delimiters=",;\t|")
    except csv.Error:
        dialect = csv.excel
    return list(csv.reader(text.splitlines(), dialect))


def _read_xlsx(path: Path) -> list[list]:
    from openpyxl import load_workbook

    book = load_workbook(path, read_only=True, data_only=True)
    try:
        return [list(row) for row in book.active.iter_rows(values_only=True)]
    finally:
        book.close()


def read_sheet(path: str | Path) -> tuple[list[str], list[dict]]:
    """The column names and the rows (one dict each) of an .xlsx or .csv file."""
    path = Path(path)
    if not path.is_file():
        raise SheetError(f"LeadPulse can't find that file:\n{path}")
    suffix = path.suffix.lower()
    if suffix == ".xls":
        raise SheetError("That's an old-style Excel file (.xls). Open it in Excel, choose "
                         "File > Save As > Excel Workbook (.xlsx), then try the new file.")
    if suffix not in (".xlsx", ".xlsm", ".csv"):
        raise SheetError("Choose an Excel file (.xlsx) or a CSV file.")
    try:
        raw = _read_csv(path) if suffix == ".csv" else _read_xlsx(path)
    except PermissionError:
        raise SheetError("The file is open in another program. Close it there, then try "
                         "again.") from None
    except Exception as error:  # noqa: BLE001 - a broken file is the user's to fix
        raise SheetError(f"LeadPulse couldn't read that file. It may not be a real "
                         f"spreadsheet, or it may be damaged.\n\n({error})") from None

    rows = [r for r in raw if any(v not in (None, "") for v in r)]
    if len(rows) < 2:
        raise SheetError("That spreadsheet has no leads in it: it needs a row of column "
                         "names and at least one row under it.")
    columns = _headers(rows[0])
    leads = [{name: _cell(r[i]) if i < len(r) else "" for i, name in enumerate(columns)}
             for r in rows[1:]]
    return columns, leads


def _find_column(columns: list[str], hints: list[str]) -> str | None:
    lowered = [(c, c.strip().lower()) for c in columns]
    for column, low in lowered:  # exact name first, then a name containing a hint
        if low in hints:
            return column
    for column, low in lowered:
        if any(h in low for h in hints):
            return column
    return None


def detect_columns(columns: list[str]) -> tuple[str | None, str | None]:
    """The email and website columns, guessed from their names."""
    email = _find_column(columns, EMAIL_HINTS)
    website = _find_column([c for c in columns if c != email], WEBSITE_HINTS)
    return email, website


# --- small helpers ----------------------------------------------------------------
def url_candidates(raw) -> list[str]:
    """Full addresses to try for a website cell: https first, then http."""
    url = str(raw or "").strip()
    if not url or url.lower() in ("nan", "none", "n/a", "-"):
        return []
    if url.lower().startswith(("http://", "https://")):
        return [url]
    url = url.rstrip("/")
    return [f"https://{url}", f"http://{url}"]


def email_domain(email) -> str | None:
    match = re.search(r"@([\w.-]+\.\w+)", str(email or "").strip())
    return match.group(1).lower() if match else None


def host_of(website) -> str:
    url = str(website or "").strip()
    if not url:
        return ""
    host = urlparse(url if "://" in url else f"http://{url}").netloc
    return host[4:] if host.startswith("www.") else host


def valid_email(email) -> bool:
    return bool(EMAIL_RE.match(str(email or "").strip()))


def split_emails(cell) -> list[str]:
    """The valid addresses in a cell, which may hold several ("a@x.com, b@y.com")."""
    # Not split on spaces: "john doe@acme.com" is a typo, not the address doe@acme.com
    return [e.strip() for e in re.split(r"[,;\r\n]", str(cell or "")) if valid_email(e)]


def extras(html: str, base_url: str, fallback_name: str) -> dict:
    """Company name, phone, LinkedIn and contact page from a home page."""
    found = {"company_name": fallback_name, "phone": "", "linkedin": "", "contact_page": ""}
    if not html:
        return found
    from bs4 import BeautifulSoup

    try:
        soup = BeautifulSoup(html, "html.parser")
    except Exception:  # noqa: BLE001 - a broken page just gives no extras
        return found

    title = soup.title.string if soup.title and soup.title.string else ""
    # Titles are often "Company | Tagline", "Company - Tagline" or "Company · Tagline"
    title = re.split(r"\s*[|\-–—·:]\s*", " ".join(title.split()))[0].strip()
    site_name = soup.find("meta", property="og:site_name")
    site_name = " ".join((site_name.get("content") or "").split()) if site_name else ""
    if 1 < len(site_name) <= 80:  # the site's own name for itself; titles are often taglines
        found["company_name"] = site_name
    elif 1 < len(title) <= 80:
        found["company_name"] = title

    links = soup.find_all("a", href=True)
    # A tel: link is the site saying "this is our number". Numbers in the text are only a
    # guess: keep those written like a phone (+, brackets or dashes), not like a price,
    # map coordinates or a row of figures
    phones = [a["href"][4:].strip() for a in links if a["href"].lower().startswith("tel:")]
    phones += [m.group(0).strip() for m in PHONE_RE.finditer(soup.get_text(" ", strip=True)[:5000])
               if re.search(r"[+(-]", m.group(0)) and "." not in m.group(0)]
    found["phone"] = next((p for p in phones if 7 <= len(re.sub(r"\D", "", p)) <= 15), "")

    for link in links:
        href = link["href"].strip()
        if not found["linkedin"] and "linkedin.com" in href:
            found["linkedin"] = href
        if not found["contact_page"] and re.search(r"contact", href, re.I) \
                and not href.lower().startswith(("mailto:", "tel:")):
            found["contact_page"] = urljoin(base_url, href)
    return found


# --- the checks --------------------------------------------------------------------
async def check_website(session, website, semaphore) -> tuple[str, bool, str, str]:
    """(status, alive, html, final url)."""
    import aiohttp

    candidates = url_candidates(website)
    if not candidates:
        return "No Website Provided", False, "", ""
    problem = "Unreachable"
    async with semaphore:
        for url in candidates:
            try:
                async with session.get(url, allow_redirects=True) as reply:
                    if reply.status >= 400:
                        problem = f"HTTP {reply.status}"
                        continue
                    try:
                        raw = b""  # read() returns what has arrived so far, not READ_LIMIT
                        while len(raw) < READ_LIMIT:
                            chunk = await reply.content.read(READ_LIMIT - len(raw))
                            if not chunk:
                                break
                            raw += chunk
                        html = raw.decode(reply.charset or "utf-8", errors="ignore")
                    except Exception:  # noqa: BLE001 - alive either way
                        html = ""
                    return f"Alive ({reply.status})", True, html, str(reply.url)
            except aiohttp.ClientConnectorCertificateError:
                problem = "SSL Error"
            except aiohttp.ClientConnectorError:
                problem = "Domain Unreachable"
            except asyncio.TimeoutError:
                problem = "Timeout"
            except Exception as error:  # noqa: BLE001 - one bad site must not stop the rest
                problem = f"Error: {type(error).__name__}"
    return problem, False, "", ""


async def check_mail(resolver, email, semaphore) -> tuple[str, bool]:
    """(status, alive). With several addresses, one working mail server is enough."""
    import dns.resolver

    if not str(email or "").strip():
        return "No Email Provided", False
    domains = dict.fromkeys(e.rsplit("@", 1)[1].lower() for e in split_emails(email))
    if not domains:
        return "Invalid Email Format", False
    problem = "No Mail Server (Dead)"  # only if every domain says so
    for domain in domains:
        async with semaphore:
            try:
                await resolver.resolve(domain, "MX", lifetime=DNS_TIMEOUT)
                return "Mail Server Found", True
            except (dns.resolver.NoAnswer, dns.resolver.NXDOMAIN):
                pass
            except dns.resolver.NoNameservers:
                problem = "DNS Servers Unreachable"
            except Exception:  # noqa: BLE001
                problem = "DNS Lookup Failed"
    return problem, False


async def check_lead(session, resolver, email, website, web_sem, dns_sem) -> dict:
    (web_status, web_alive, html, url), (mail_status, mail_alive) = await asyncio.gather(
        check_website(session, website, web_sem), check_mail(resolver, email, dns_sem))
    found = extras(html, url, email_domain(email) or host_of(website))
    return {**found, "website_status": web_status, "website_alive": web_alive,
            "email_status": mail_status, "email_alive": mail_alive,
            "likely_alive": web_alive or mail_alive}


def _resolver():
    import dns.asyncresolver

    try:
        resolver = dns.asyncresolver.Resolver()
    except Exception:  # noqa: BLE001 - no readable DNS settings: use public servers
        resolver = dns.asyncresolver.Resolver(configure=False)
        resolver.nameservers = ["1.1.1.1", "8.8.8.8"]
    resolver.timeout = resolver.lifetime = DNS_TIMEOUT
    return resolver


async def _check_all(jobs, concurrency, on_result, cancelled) -> None:
    import aiohttp

    web_sem = asyncio.Semaphore(concurrency)
    dns_sem = asyncio.Semaphore(min(concurrency, 25))
    resolver = _resolver()
    connector = aiohttp.TCPConnector(limit=concurrency, ssl=False)  # a bad certificate is still alive
    timeout = aiohttp.ClientTimeout(total=REQUEST_TIMEOUT)
    async with aiohttp.ClientSession(headers={"User-Agent": USER_AGENT}, connector=connector,
                                     timeout=timeout) as session:
        tasks = {asyncio.ensure_future(check_lead(session, resolver, email, website,
                                                  web_sem, dns_sem)): index
                 for index, email, website in jobs}
        pending = set(tasks)
        while pending:
            if cancelled():
                for task in pending:
                    task.cancel()
                await asyncio.gather(*pending, return_exceptions=True)
                return
            done, pending = await asyncio.wait(pending, timeout=POLL_SECONDS,
                                               return_when=asyncio.FIRST_COMPLETED)
            for task in done:
                error = task.exception()
                on_result(tasks[task], task.result() if error is None else {
                    "website_status": f"Error: {type(error).__name__}", "website_alive": False,
                    "email_status": "Not checked", "email_alive": False, "likely_alive": False})


def check_all(jobs: list[tuple[int, object, object]], concurrency: int,
              on_result: Callable[[int, dict], None],
              cancelled: Callable[[], bool] = lambda: False) -> None:
    """Check every (row index, email, website) and call ``on_result(index, result)`` for each.

    Blocks until done or until ``cancelled()`` turns true (within a quarter second).
    Call it from a worker thread.
    """
    if jobs:
        asyncio.run(_check_all(jobs, concurrency, on_result, cancelled))
