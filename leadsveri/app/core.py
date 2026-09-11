"""
LeadsVeri core verification engine.

Takes a spreadsheet of leads (emails / websites), checks whether each
website and email domain is still alive, and enriches each row with
whatever useful info it can pull from the homepage (company name, phone
number, social links, contact page) for cold outreach.

Designed to be driven from a GUI: call `run_verification(...)` with a
`progress_callback` that gets called after every row finishes.
"""

from __future__ import annotations

import asyncio
import re
import socket
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Optional

import aiohttp
import dns.asyncresolver
import pandas as pd
from bs4 import BeautifulSoup

# --------------------------------------------------------------------------
# Config
# --------------------------------------------------------------------------

DEFAULT_CONCURRENCY = 40
REQUEST_TIMEOUT = 8
DNS_TIMEOUT = 5

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
)

EMAIL_RE = re.compile(r"^[a-zA-Z0-9.!#$%&'*+/=?^_`{|}~-]+@[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?(?:\.[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?)+$")
PHONE_RE = re.compile(r"(\+?\d{1,3}[\s.-]?)?(\(?\d{2,4}\)?[\s.-]?){2,4}\d{3,4}")
CONTROL_CHARS_RE = re.compile(r"[\x00-\x08\x0B-\x0C\x0E-\x1F\x7F]")

# Candidate column name hints, checked case-insensitively.
EMAIL_COL_HINTS = ["email", "e-mail", "mail"]
WEBSITE_COL_HINTS = ["website", "web site", "url", "domain", "site", "homepage"]


# --------------------------------------------------------------------------
# Small data holders
# --------------------------------------------------------------------------

@dataclass
class RowResult:
    index: int
    email: Optional[str]
    website: Optional[str]
    company_name: str = ""
    website_status: str = "Not Checked"
    is_website_alive: bool = False
    email_status: str = "Not Checked"
    is_email_alive: bool = False
    phone: str = ""
    linkedin: str = ""
    contact_page: str = ""
    likely_alive: bool = False


@dataclass
class VerificationSummary:
    total: int = 0
    websites_alive: int = 0
    emails_alive: int = 0
    likely_alive: int = 0
    output_path: str = ""


class LeadsFileError(Exception):
    """Raised for problems with the user's input spreadsheet."""


# --------------------------------------------------------------------------
# Column detection
# --------------------------------------------------------------------------

def _find_column(columns, hints) -> Optional[str]:
    lowered = {c: str(c).strip().lower() for c in columns}
    # exact match first
    for col, low in lowered.items():
        if low in hints:
            return col
    # substring match second
    for col, low in lowered.items():
        if any(h in low for h in hints):
            return col
    return None


def detect_columns(df: pd.DataFrame) -> tuple[Optional[str], Optional[str]]:
    email_col = _find_column(df.columns, EMAIL_COL_HINTS)
    website_col = _find_column(df.columns, WEBSITE_COL_HINTS)
    return email_col, website_col


# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------

def clean_text(text):
    """Strip illegal control characters that corrupt Excel files."""
    if not isinstance(text, str):
        return text
    return CONTROL_CHARS_RE.sub("", text).strip()


def normalize_url_candidates(raw) -> list[str]:
    """Return candidate full URLs to try, https first then http."""
    if raw is None or (isinstance(raw, float) and pd.isna(raw)):
        return []
    url = str(raw).strip()
    if not url or url.lower() in ("nan", "none"):
        return []
    if url.startswith("http://") or url.startswith("https://"):
        return [url]
    url = url.rstrip("/")
    return [f"https://{url}", f"http://{url}"]


def extract_domain_from_email(email) -> Optional[str]:
    if email is None or (isinstance(email, float) and pd.isna(email)):
        return None
    email = str(email).strip()
    match = re.search(r"@([\w.-]+\.\w+)", email)
    return match.group(1).lower() if match else None


def _hostname_from_url(website_raw) -> str:
    if website_raw is None or (isinstance(website_raw, float) and pd.isna(website_raw)):
        return ""
    url = str(website_raw).strip()
    if not url:
        return ""
    if not url.startswith(("http://", "https://")):
        url = f"http://{url}"
    from urllib.parse import urlparse
    host = urlparse(url).netloc
    return host[4:] if host.startswith("www.") else host


def is_valid_email_syntax(email) -> bool:
    if email is None or (isinstance(email, float) and pd.isna(email)):
        return False
    return bool(EMAIL_RE.match(str(email).strip()))


def _guess_company_name(soup: BeautifulSoup, fallback_domain: str) -> str:
    if soup.title and soup.title.string:
        title = clean_text(soup.title.string)
        # Titles are often "Company Name | Tagline" or "Company - Tagline"
        title = re.split(r"\s*[\|\-–—]\s*", title)[0].strip()
        if 1 < len(title) <= 80:
            return title
    og_site = soup.find("meta", property="og:site_name")
    if og_site and og_site.get("content"):
        return clean_text(og_site["content"])[:80]
    return fallback_domain


def _extract_extras(html: str, base_domain: str) -> dict:
    """Pull company name / phone / linkedin / contact link out of homepage HTML."""
    extras = {"company_name": base_domain, "phone": "", "linkedin": "", "contact_page": ""}
    if not html:
        return extras
    try:
        soup = BeautifulSoup(html, "html.parser")
    except Exception:
        return extras

    extras["company_name"] = _guess_company_name(soup, base_domain)

    phone_match = PHONE_RE.search(soup.get_text(" ", strip=True)[:5000])
    if phone_match:
        candidate = phone_match.group(0).strip()
        digits = re.sub(r"\D", "", candidate)
        if 7 <= len(digits) <= 15:
            extras["phone"] = candidate

    for a in soup.find_all("a", href=True):
        href = a["href"]
        if "linkedin.com" in href and not extras["linkedin"]:
            extras["linkedin"] = href
        if not extras["contact_page"] and re.search(r"contact", href, re.I):
            extras["contact_page"] = href

    return extras


# --------------------------------------------------------------------------
# Async checks
# --------------------------------------------------------------------------

async def _fetch(session: aiohttp.ClientSession, url: str):
    """Try HEAD then GET (some servers reject HEAD). Returns (status, html_or_none)."""
    try:
        async with session.head(url, timeout=REQUEST_TIMEOUT, allow_redirects=True) as resp:
            if resp.status < 400:
                # HEAD succeeded but we still want the body for enrichment -> GET it.
                pass
            else:
                return resp.status, None
    except Exception:
        pass  # fall through to GET, some servers 405 or hang up on HEAD

    async with session.get(url, timeout=REQUEST_TIMEOUT, allow_redirects=True) as resp:
        status = resp.status
        html = None
        if status < 400:
            try:
                raw = await resp.content.read(200_000)
                encoding = resp.charset or "utf-8"
                html = raw.decode(encoding, errors="ignore")
            except Exception:
                html = None
        return status, html


async def check_website(session: aiohttp.ClientSession, website_raw, semaphore: asyncio.Semaphore):
    candidates = normalize_url_candidates(website_raw)
    if not candidates:
        return "No Website Provided", False, ""

    last_error = "Unreachable"
    async with semaphore:
        for url in candidates:
            try:
                status, html = await _fetch(session, url)
                if status < 400:
                    return f"Alive ({status})", True, html or ""
                last_error = f"HTTP {status}"
            except aiohttp.ClientConnectorCertificateError:
                last_error = "SSL Error"
            except aiohttp.ClientConnectorError:
                last_error = "Domain Unreachable"
            except asyncio.TimeoutError:
                last_error = "Timeout"
            except Exception as e:
                last_error = f"Error: {type(e).__name__}"
    return last_error, False, ""


async def check_mx_record(resolver: "dns.asyncresolver.Resolver", domain: Optional[str], semaphore: asyncio.Semaphore):
    if not domain:
        return "No Email Provided", False
    async with semaphore:
        try:
            await resolver.resolve(domain, "MX", lifetime=DNS_TIMEOUT)
            return "Mail Server Found", True
        except (dns.resolver.NoAnswer, dns.resolver.NXDOMAIN):
            return "No Mail Server (Dead)", False
        except dns.resolver.NoNameservers:
            return "DNS Servers Unreachable", False
        except Exception:
            return "DNS Lookup Failed", False


async def check_one_lead(session, resolver, index, email_raw, website_raw, web_sem, dns_sem):
    domain_from_email = extract_domain_from_email(email_raw)
    email_valid = is_valid_email_syntax(email_raw)

    web_task = asyncio.create_task(check_website(session, website_raw, web_sem))
    if email_valid:
        mx_task = asyncio.create_task(check_mx_record(resolver, domain_from_email, dns_sem))
    else:
        mx_task = None

    website_status, website_alive, html = await web_task

    if mx_task is not None:
        email_status, email_alive = await mx_task
    elif email_raw is None or (isinstance(email_raw, float) and pd.isna(email_raw)) or not str(email_raw).strip():
        email_status, email_alive = "No Email Provided", False
    else:
        email_status, email_alive = "Invalid Email Format", False

    fallback_domain = domain_from_email or _hostname_from_url(website_raw)
    extras = _extract_extras(html, fallback_domain)

    result = RowResult(
        index=index,
        email=str(email_raw).strip() if email_raw and not (isinstance(email_raw, float) and pd.isna(email_raw)) else "",
        website=str(website_raw).strip() if website_raw and not (isinstance(website_raw, float) and pd.isna(website_raw)) else "",
        company_name=extras["company_name"],
        website_status=website_status,
        is_website_alive=website_alive,
        email_status=email_status,
        is_email_alive=email_alive,
        phone=extras["phone"],
        linkedin=extras["linkedin"],
        contact_page=extras["contact_page"],
        likely_alive=website_alive or email_alive,
    )
    return result


# --------------------------------------------------------------------------
# Public API
# --------------------------------------------------------------------------

def load_leads_file(path: str) -> pd.DataFrame:
    p = Path(path)
    if not p.exists():
        raise LeadsFileError(f"File not found:\n{path}")
    if p.suffix.lower() not in (".xlsx", ".xls", ".csv"):
        raise LeadsFileError("Please choose an Excel file (.xlsx / .xls) or a CSV file.")

    try:
        if p.suffix.lower() == ".csv":
            df = pd.read_csv(p)
        else:
            df = pd.read_excel(p)
    except Exception as e:
        raise LeadsFileError(f"Couldn't read that file. It may be open in another\n"
                              f"program or not a valid spreadsheet.\n\n({e})")

    if df.empty:
        raise LeadsFileError("That spreadsheet doesn't have any rows in it.")

    email_col, website_col = detect_columns(df)
    if not email_col and not website_col:
        raise LeadsFileError(
            "Couldn't find an Email or Website column.\n\n"
            "Make sure your spreadsheet has a column named something like\n"
            "'Email' and/or 'Website'."
        )

    return df, email_col, website_col


def _unique_output_path(input_path: str) -> Path:
    p = Path(input_path)
    out = p.with_name(f"{p.stem}_verified.xlsx")
    n = 1
    while True:
        try:
            if out.exists():
                out.unlink()
            return out
        except PermissionError:
            n += 1
            out = p.with_name(f"{p.stem}_verified_{n}.xlsx")


def save_results(df: pd.DataFrame, input_path: str) -> Path:
    for col in df.select_dtypes(include=["object"]).columns:
        df[col] = df[col].apply(clean_text)

    out_path = _unique_output_path(input_path)
    with pd.ExcelWriter(out_path, engine="xlsxwriter") as writer:
        df.to_excel(writer, index=False, sheet_name="Leads")
        worksheet = writer.sheets["Leads"]
        for i, col in enumerate(df.columns):
            width = min(max(len(str(col)), df[col].astype(str).str.len().max() if len(df) else 10) + 2, 60)
            worksheet.set_column(i, i, width)
    return out_path


async def run_verification_async(
    input_path: str,
    concurrency: int = DEFAULT_CONCURRENCY,
    progress_callback: Optional[Callable[[int, int, RowResult], None]] = None,
    cancel_event: Optional[asyncio.Event] = None,
) -> tuple[pd.DataFrame, VerificationSummary]:
    df, email_col, website_col = load_leads_file(input_path)

    web_sem = asyncio.Semaphore(concurrency)
    dns_sem = asyncio.Semaphore(min(concurrency, 25))

    resolver = dns.asyncresolver.Resolver()
    resolver.timeout = DNS_TIMEOUT
    resolver.lifetime = DNS_TIMEOUT

    headers = {"User-Agent": USER_AGENT}
    connector = aiohttp.TCPConnector(limit=concurrency, ssl=False)
    total = len(df)

    results: list[Optional[RowResult]] = [None] * total

    async with aiohttp.ClientSession(headers=headers, connector=connector) as session:
        tasks = []
        for idx, row in df.iterrows():
            email_val = row[email_col] if email_col else None
            website_val = row[website_col] if website_col else None
            tasks.append(check_one_lead(session, resolver, idx, email_val, website_val, web_sem, dns_sem))

        completed = 0
        for coro in asyncio.as_completed(tasks):
            if cancel_event is not None and cancel_event.is_set():
                break
            result: RowResult = await coro
            results[result.index] = result
            completed += 1
            if progress_callback:
                progress_callback(completed, total, result)

    # Fill in any rows skipped by cancellation with placeholders so lengths match.
    for i, r in enumerate(results):
        if r is None:
            row = df.iloc[i]
            results[i] = RowResult(
                index=i,
                email=str(row[email_col]) if email_col else "",
                website=str(row[website_col]) if website_col else "",
                website_status="Skipped",
                email_status="Skipped",
            )

    out_df = df.copy()
    # Avoid clobbering a same-named column that was already in the user's file.
    existing = set(out_df.columns)

    def col(name: str) -> str:
        candidate = name
        n = 2
        while candidate in existing:
            candidate = f"{name} ({n})"
            n += 1
        existing.add(candidate)
        return candidate

    out_df.insert(0, col("Company Name"), [r.company_name for r in results])
    out_df[col("Website Status")] = [r.website_status for r in results]
    out_df[col("Is Website Alive")] = [r.is_website_alive for r in results]
    out_df[col("Email Server Status")] = [r.email_status for r in results]
    out_df[col("Is Email Alive")] = [r.is_email_alive for r in results]
    out_df[col("Phone Number Found")] = [r.phone for r in results]
    out_df[col("LinkedIn")] = [r.linkedin for r in results]
    out_df[col("Contact Page")] = [r.contact_page for r in results]
    out_df[col("Company Likely Active")] = [r.likely_alive for r in results]

    summary = VerificationSummary(
        total=total,
        websites_alive=sum(r.is_website_alive for r in results),
        emails_alive=sum(r.is_email_alive for r in results),
        likely_alive=sum(r.likely_alive for r in results),
    )
    return out_df, summary


def has_internet() -> bool:
    try:
        socket.setdefaulttimeout(3)
        socket.socket(socket.AF_INET, socket.SOCK_STREAM).connect(("8.8.8.8", 53))
        return True
    except OSError:
        return False
