import asyncio
import re
import pandas as pd
import aiohttp
import dns.resolver
from tqdm.asyncio import tqdm_asyncio
from tqdm import tqdm

# --- CONFIGURATION ---
INPUT_FILE = "leads.xlsx"           
OUTPUT_FILE = "leads_verified.xlsx" 
WEBSITE_COL = "WEBSITE"             
EMAIL_COL = "EMAIL"                 
CONCURRENCY = 50                    

def clean_text(text):
    """Remove illegal control characters that corrupt Excel files."""
    if not isinstance(text, str):
        return text
    # Removes non-printable characters except standard tabs/newlines
    return re.sub(r'[\x00-\x08\x0B-\x0C\x0E-\x1F\x7F]', '', text)

def clean_url(url):
    if pd.isna(url) or not str(url).strip():
        return None
    url = str(url).strip()
    if not url.startswith(("http://", "https://")):
        url = "http://" + url
    return url

def extract_domain_from_email(email):
    if pd.isna(email) or not str(email).strip():
        return None
    match = re.search(r"@[\w\.-]+\.\w+", str(email).strip())
    return match.group(0)[1:] if match else None

async def check_website(session, url, semaphore):
    if not url:
        return "No URL", False

    async with semaphore:
        try:
            async with session.head(url, timeout=7, allow_redirects=True) as response:
                if response.status < 400:
                    return f"Alive ({response.status})", True
            async with session.get(url, timeout=7, allow_redirects=True) as response:
                if response.status < 400:
                    return f"Alive ({response.status})", True
                return f"HTTP {response.status}", False
        except aiohttp.ClientConnectorError:
            return "Domain Unreachable", False
        except asyncio.TimeoutError:
            return "Timeout", False
        except Exception as e:
            return f"Error: {type(e).__name__}", False

def check_mx_record(domain):
    if not domain:
        return "No Email Domain", False
    try:
        dns.resolver.resolve(domain, 'MX')
        return "MX Found (Active Server)", True
    except (dns.resolver.NoAnswer, dns.resolver.NXDOMAIN, dns.resolver.NoNameservers):
        return "No Mail Server (Dead)", False
    except Exception:
        return "DNS Lookup Failed", False

async def process_leads():
    print(f"Reading {INPUT_FILE}...")
    df = pd.read_excel(INPUT_FILE)

    semaphore = asyncio.Semaphore(CONCURRENCY)
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    }

    print("\n[1/2] Checking websites...")
    async with aiohttp.ClientSession(headers=headers) as session:
        tasks = [
            check_website(session, clean_url(row[WEBSITE_COL]), semaphore)
            for _, row in df.iterrows()
        ]
        web_results = await tqdm_asyncio.gather(*tasks, desc="Websites Processed")

    df["Website Status"], df["Is Website Alive"] = zip(*web_results)

    print("\n[2/2] Checking email MX records...")
    email_results = []
    for idx, row in tqdm(df.iterrows(), total=len(df), desc="Emails Processed"):
        domain = extract_domain_from_email(row[EMAIL_COL])
        status, is_alive = check_mx_record(domain)
        email_results.append((status, is_alive))

    df["Email Server Status"], df["Is Email Alive"] = zip(*email_results)
    df["Company Likely Alive"] = df["Is Website Alive"] | df["Is Email Alive"]

    # Clean all string data in the DataFrame to prevent Excel corruption
    for col in df.select_dtypes(include=['object']).columns:
        df[col] = df[col].apply(clean_text)

    print("\nSaving clean results to Excel...")
    # Using xlsxwriter engine to ensure clean XML generation
    with pd.ExcelWriter(OUTPUT_FILE, engine='xlsxwriter') as writer:
        df.to_excel(writer, index=False)
    
    print("\n--- Summary ---")
    print(f"Total leads checked: {len(df)}")
    print(f"Websites alive: {df['Is Website Alive'].sum()}")
    print(f"Email servers active: {df['Is Email Alive'].sum()}")
    print(f"Total leads likely active: {df['Company Likely Alive'].sum()}")
    print(f"\nDone! Saved output cleanly to: {OUTPUT_FILE}")

if __name__ == "__main__":
    asyncio.run(process_leads())