# # web_mcp_server.py
# import asyncio
# import urllib.parse
# from typing import Dict, Any, List, Optional
# import httpx
# from bs4 import BeautifulSoup
# import trafilatura
# import functools

# BASE_URL = "https://html.duckduckgo.com/html/"
# HEADERS = {
#     "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
# }


# def clean_duck_link(href: str) -> str:
#     if not href:
#         return ""
#     if href.startswith("//"):
#         return "https:" + href
#     if "duckduckgo.com/l/?" in href:
#         parsed = urllib.parse.urlsplit(href if href.startswith("http") else "https:" + href)
#         uddg = urllib.parse.parse_qs(parsed.query).get("uddg", [None])[0]
#         if uddg:
#             return urllib.parse.unquote(uddg)
#     return href


# async def ddg_search(query: str, max_results: int = 10) -> List[Dict[str, Any]]:
#     params = {"q": query}
#     async with httpx.AsyncClient(headers=HEADERS, timeout=30.0, follow_redirects=True) as client:
#         resp = await client.get(BASE_URL, params=params)
#         resp.raise_for_status()
#     soup = BeautifulSoup(resp.text, "html.parser")
#     items = []
#     for i, res in enumerate(soup.select("#links .result"), start=1):
#         a = res.select_one(".result__a") or res.select_one(".result__title a")
#         if not a:
#             continue
#         title = a.get_text(strip=True)
#         href = clean_duck_link(a.get("href"))
#         snippet_el = res.select_one(".result__snippet")
#         snippet = snippet_el.get_text(strip=True) if snippet_el else ""
#         items.append({"position": i, "title": title, "link": href, "snippet": snippet})
#         if len(items) >= max_results:
#             break
#     return items


# def trafi_extract_markdown_sync(url: str) -> str:
#     """Blocking extraction using trafilatura (kept sync)."""
#     downloaded = trafilatura.fetch_url(url)
#     if not downloaded:
#         return ""
#     markdown = trafilatura.extract(
#         downloaded,
#         include_comments=False,
#         include_tables=True,
#         include_images=True,
#         output_format="markdown",
#     ) or ""
#     return markdown


# async def trafi_extract_markdown(url: str) -> str:
#     # Run blocking trafilatura in a thread to avoid blocking the event loop
#     return await asyncio.to_thread(trafi_extract_markdown_sync, url)


# async def extract_top_result_markdown(query: str, which: int = 1, max_results: int = 5) -> Dict[str, Optional[str]]:
#     """
#     Searches DuckDuckGo for `query`, returns dict with 'top_url' and 'markdown' keys.
#     which is 1-based index of which result to extract.
#     """
#     items = await ddg_search(query, max_results=max_results)
#     if not items:
#         return {"top_url": None, "markdown": None, "search_items": []}
#     if which < 1 or which > len(items):
#         which = 1
#     top = items[which - 1]
#     url = top.get("link")
#     if not url:
#         return {"top_url": None, "markdown": None, "search_items": items}
#     md = await trafi_extract_markdown(url)
#     return {"top_url": url, "markdown": md, "search_items": items}


# # Orchestration entrypoint used by Telegram bot
# async def process_query(query: str, recipient_email: str, sheet_title: str = "Result Sheet"):
#     """
#     Orchestrates: search -> extract -> create sheet -> share -> email.
#     Returns a dict: { "ok": bool, "message": str, "sheet_url": Optional[str] }
#     Note: this function imports the google module at runtime to avoid cycles.
#     """
#     from google_mcp_server import get_creds, create_spreadsheet, write_values_to_sheet, make_file_public_anyone_with_link, send_gmail_text  # local import

#     try:
#         # 1) Search & extract
#         search_and_extract = await extract_top_result_markdown(query, which=1, max_results=5)
#         if not search_and_extract.get("top_url"):
#             return {"ok": False, "message": "No search results found.", "sheet_url": None}

#         top_url = search_and_extract["top_url"]
#         markdown = search_and_extract.get("markdown") or ""
#         # Prepare sheet data (simple single cell with URL + markdown)
#         values = [
#             ["Query", query],
#             ["Top URL", top_url],
#             [],
#             ["Extracted (markdown, truncated to 100000 chars)"],
#             [markdown[:100000]]  # limit size to avoid very large payloads
#         ]

#         # 2) Google API: get credentials (blocking)
#         creds = await asyncio.to_thread(get_creds)

#         # 3) Create spreadsheet (blocking)
#         create_resp = await asyncio.to_thread(create_spreadsheet, sheet_title, creds)
#         spreadsheet_id = create_resp.get("spreadsheetId")
#         spreadsheet_url = create_resp.get("spreadsheetUrl")

#         # 4) Write values
#         await asyncio.to_thread(write_values_to_sheet, spreadsheet_id, values, creds, "Sheet1!A1")

#         # 5) Make public
#         await asyncio.to_thread(make_file_public_anyone_with_link, spreadsheet_id, creds)

#         # 6) Send email
#         subject = f"{sheet_title} - results for: {query[:50]}"
#         body = f"Hi,\n\nI created a sheet for your query: {query}\n\nTop URL: {top_url}\n\nSheet link: {spreadsheet_url}\n\nRegards"
#         await asyncio.to_thread(send_gmail_text, recipient_email, subject, body, creds)

#         return {"ok": True, "message": "SUCCESS", "sheet_url": spreadsheet_url}
#     except Exception as e:
#         return {"ok": False, "message": f"ERROR: {repr(e)}", "sheet_url": None}

# web_mcp_server.py
import asyncio
import urllib.parse
from typing import Dict, Any, List, Optional
import httpx
from bs4 import BeautifulSoup
import trafilatura
import logging

# configure simple logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

BASE_URL = "https://html.duckduckgo.com/html/"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
}

# safe chunk size for Google Sheets cell (keep under ~50k)
SHEET_CELL_CHUNK = 45000

import urllib.parse

def _iterative_unquote(s: str, max_iters: int = 4) -> str:
    prev = s
    for _ in range(max_iters):
        curr = urllib.parse.unquote(prev)
        if curr == prev:
            break
        prev = curr
    return prev

def clean_duck_link(href: str) -> str:
    """
    Normalize DuckDuckGo links and extract uddg target when present.
    Handles:
      - //duckduckgo.com/...
      - https://duckduckgo.com/...
      - /l/?uddg=...
      - uddg present in query or fragment
      - double-encoded uddg values
    Returns the best-guess target URL (or the original href if nothing found).
    """
    if not href:
        return ""
    href = href.strip()

    # If it's protocol-relative or starts with '/', we'll parse it as though it's on duckduckgo.com
    proto_relative = href.startswith("//")
    path_like = href.startswith("/")

    # quick heuristic: if href contains 'duckduckgo.com/l/' or '/l/?uddg=' anywhere, try to extract uddg
    try:
        # Add a base so urlsplit always works; this won't affect query parsing
        candidate = href if href.startswith(("http://", "https://")) else "https://duckduckgo.com" + href
        parsed = urllib.parse.urlsplit(candidate)

        # Look in query
        qs = urllib.parse.parse_qs(parsed.query)
        uddg = qs.get("uddg", [None])[0]

        # If not in query, some links put params in fragment like '#uddg=...'
        if not uddg:
            frag_qs = urllib.parse.parse_qs(parsed.fragment)
            uddg = frag_qs.get("uddg", [None])[0]

        if uddg:
            # decode repeatedly to handle double encoding
            target = _iterative_unquote(uddg, max_iters=4)
            target = target.strip()
            # normalize protocol-relative and path-only targets
            if target.startswith("//"):
                return "https:" + target
            if target.startswith("/"):
                # relative path -> assume https domain from original host if possible
                # if uddg was relative, fallback to duckduckgo base
                return "https://duckduckgo.com" + target
            if target.startswith(("http://", "https://")):
                return target
            # If it looks like domain/path without scheme, prefix https
            if "." in target:
                return "https://" + target
            # else fall through and return cleaned original
        # If no uddg found, but href is protocol-relative, return https: + href
        if proto_relative:
            return "https:" + href
        if path_like:
            return "https://duckduckgo.com" + href
        # Otherwise return href as-is
        return href
    except Exception:
        # Fallback to simple protocol prefix if possible
        if proto_relative:
            return "https:" + href
        if path_like:
            return "https://duckduckgo.com" + href
        return href


# async def ddg_search(query: str, max_results: int = 10) -> List[Dict[str, Any]]:
#     """Perform an async DuckDuckGo search and return result items."""
#     params = {"q": query}
#     async with httpx.AsyncClient(headers=HEADERS, timeout=30.0, follow_redirects=True) as client:
#         resp = await client.get(BASE_URL, params=params)
#         resp.raise_for_status()
#     soup = BeautifulSoup(resp.text, "html.parser")
#     items: List[Dict[str, Any]] = []
#     for i, res in enumerate(soup.select("#links .result"), start=1):
#         a = res.select_one(".result__a") or res.select_one(".result__title a")
#         if not a:
#             continue
#         title = a.get_text(strip=True)
#         href = clean_duck_link(a.get("href"))
#         snippet_el = res.select_one(".result__snippet")
#         snippet = snippet_el.get_text(strip=True) if snippet_el else ""
#         items.append({"position": i, "title": title, "link": href, "snippet": snippet})
#         if len(items) >= max_results:
#             break
#     return items

async def ddg_search(query: str, max_results: int = 10) -> List[Dict[str, Any]]:
    """Perform an async DuckDuckGo search and return cleaned result items (raw href -> cleaned logged)."""
    params = {"q": query}
    async with httpx.AsyncClient(headers=HEADERS, timeout=30.0, follow_redirects=True) as client:
        resp = await client.get(BASE_URL, params=params)
        resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "html.parser")
    items: List[Dict[str, Any]] = []
    for i, res in enumerate(soup.select("#links .result"), start=1):
        a = res.select_one(".result__a") or res.select_one(".result__title a")
        if not a:
            continue
        title = a.get_text(strip=True)

        raw_href = a.get("href") or ""
        cleaned_href = clean_duck_link(raw_href)  # <- USE the cleaned URL
        # log both so you can verify the cleaning
        logger.info("DDG raw href=%s -> cleaned=%s", raw_href, cleaned_href)

        snippet_el = res.select_one(".result__snippet")
        snippet = snippet_el.get_text(strip=True) if snippet_el else ""
        items.append({"position": i, "title": title, "link": cleaned_href, "snippet": snippet})
        if len(items) >= max_results:
            break
    return items

def format_results(items: List[Dict[str, Any]]) -> str:
    """Return a human-friendly string of the search results (for debug/CLI)."""
    if not items:
        return "No results."
    lines = [f"Found {len(items)} results:\n"]
    for it in items:
        lines.append(f"{it['position']}. {it['title']}")
        lines.append(f"   URL: {it['link']}")
        lines.append(f"   Summary: {it['snippet']}\n")
    return "\n".join(lines)


def trafi_extract_from_html_sync(html_text: str) -> str:
    """
    Blocking call: extract using trafilatura from raw HTML text.
    Returns extracted markdown or empty string.
    """
    try:
        markdown = trafilatura.extract(html_text, include_comments=False, include_tables=True, include_images=True, output_format="markdown") or ""
        return markdown
    except Exception as e:
        logger.exception("trafilatura.extract() failed on provided html: %s", e)
        return ""


def trafi_extract_markdown_sync(url: str) -> str:
    """
    Blocking extraction using trafilatura.fetch_url.
    If fetch_url returns None, this function returns empty string (caller can fallback to fetching html).
    """
    try:
        downloaded = trafilatura.fetch_url(url)
        if not downloaded:
            return ""
        markdown = trafilatura.extract(
            downloaded,
            include_comments=False,
            include_tables=True,
            include_images=True,
            output_format="markdown",
        ) or ""
        return markdown
    except Exception as e:
        logger.exception("trafilatura.fetch_url or extract failed: %s", e)
        return ""


async def trafi_extract_markdown(url: str) -> str:
    """Attempt to extract markdown for the given URL. Will try fetch_url first, then httpx fallback."""
    # 1) Try trafilatura.fetch_url (runs in thread)
    md = await asyncio.to_thread(trafi_extract_markdown_sync, url)
    if md:
        logger.info("trafilatura.fetch_url succeeded for: %s (len=%d)", url, len(md))
        return md

    # 2) Fallback: fetch raw HTML via httpx and pass it to trafilatura.extract
    logger.info("trafilatura.fetch_url returned empty; trying httpx fetch for: %s", url)
    try:
        async with httpx.AsyncClient(headers=HEADERS, timeout=30.0, follow_redirects=True) as client:
            resp = await client.get(url)
            resp.raise_for_status()
            html_text = resp.text
    except Exception as e:
        logger.exception("httpx fetch failed for %s: %s", url, e)
        return ""

    # Run extraction in thread (blocking)
    md = await asyncio.to_thread(trafi_extract_from_html_sync, html_text)
    if md:
        logger.info("trafilatura.extract succeeded on httpx-fetched HTML for: %s (len=%d)", url, len(md))
    else:
        logger.warning("trafilatura.extract produced empty result for: %s", url)
    return md


def chunk_text_to_cells(text: str, max_chunk: int = SHEET_CELL_CHUNK) -> List[str]:
    """
    Split text into chunks each <= max_chunk characters.
    This keeps chunks at natural newline boundaries where possible.
    Returns list of chunk strings.
    """
    if not text:
        return []
    # If already small enough, return as single chunk
    if len(text) <= max_chunk:
        return [text]

    chunks: List[str] = []
    start = 0
    n = len(text)
    while start < n:
        end = min(start + max_chunk, n)
        # try to expand end backwards to the last newline so we keep lines intact
        if end < n:
            nl = text.rfind("\n", start, end)
            if nl > start:
                chunk = text[start:nl]
                chunks.append(chunk)
                start = nl + 1
                continue
        # otherwise, take the raw slice
        chunks.append(text[start:end])
        start = end
    return chunks


async def extract_top_result_markdown(query: str, which: int = 1, max_results: int = 5) -> Dict[str, Optional[str]]:
    """
    Search DDG and extract the `which`-th result's markdown.
    Returns dict: { "top_url": str|None, "markdown": str|None, "search_items": list }
    """
    items = await ddg_search(query, max_results=max_results)
    if not items:
        return {"top_url": None, "markdown": None, "search_items": []}
    if which < 1 or which > len(items):
        which = 1
    top = items[which - 1]
    url = top.get("link")
    if not url:
        return {"top_url": None, "markdown": None, "search_items": items}
    md = await trafi_extract_markdown(url)
    return {"top_url": url, "markdown": md, "search_items": items}


async def process_query(query: str, recipient_email: str, sheet_title: str = "Result Sheet") -> Dict[str, Optional[str]]:
    """
    Orchestrator entrypoint:
     - search -> extract -> create Google Sheet -> write -> make shareable -> email
    Returns: {"ok": bool, "message": str, "sheet_url": Optional[str]}
    """
    # Local import to use your existing google.py
    from google_mcp_server import (  # noqa: E402
        get_creds,
        create_spreadsheet,
        write_values_to_sheet,
        make_file_public_anyone_with_link,
        send_gmail_text,
    )

    try:
        # 1) Search & extract (async)
        search_and_extract = await extract_top_result_markdown(query, which=1, max_results=5)
        if not search_and_extract.get("top_url"):
            return {"ok": False, "message": "No search results found.", "sheet_url": None}

        top_url = search_and_extract["top_url"]
        markdown = search_and_extract.get("markdown") or ""

        # 2) Prepare values for the sheet
        header_rows = [
            ["Query", query],
            ["Top URL", top_url],
            []
        ]

        if not markdown:
            # If no markdown, still write search items and exit gracefully
            search_items = search_and_extract.get("search_items", [])
            # Flatten search items for sheet (position, title, url, snippet)
            search_rows = [["Pos", "Title", "URL", "Snippet"]]
            for it in search_items:
                search_rows.append([str(it.get("position")), it.get("title", ""), it.get("link", ""), it.get("snippet", "")])
            values = header_rows + [["No extracted markdown available."]] + [["Search results:"]] + search_rows
        else:
            # Chunk markdown to safe cell sizes
            chunks = chunk_text_to_cells(markdown, SHEET_CELL_CHUNK)
            # Build rows: metadata + each chunk in its own row (column A)
            values = header_rows + [["Extracted markdown (split across rows):"]]
            for idx, c in enumerate(chunks, start=1):
                # one chunk per row in column A
                values.append([f"--- chunk {idx}/{len(chunks)} ---"])
                values.append([c])

        # 3) Google API: get credentials (blocking)
        creds = await asyncio.to_thread(get_creds)

        # 4) Create spreadsheet (blocking)
        create_resp = await asyncio.to_thread(create_spreadsheet, sheet_title, creds)
        spreadsheet_id = create_resp.get("spreadsheetId")
        spreadsheet_url = create_resp.get("spreadsheetUrl")

        if not spreadsheet_id or not spreadsheet_url:
            return {"ok": False, "message": "Failed to create spreadsheet.", "sheet_url": None}

        # 5) Write values to sheet (blocking)
        await asyncio.to_thread(write_values_to_sheet, spreadsheet_id, values, creds, "Sheet1!A1")

        # 6) Make file shareable (blocking)
        await asyncio.to_thread(make_file_public_anyone_with_link, spreadsheet_id, creds)

        # 7) Send email with sheet link (blocking)
        subject = f"{sheet_title} - results for: {query[:50]}"
        body = f"Hi,\n\nI created a sheet for your query: {query}\n\nTop URL: {top_url}\n\nSheet link: {spreadsheet_url}\n\nRegards"
        await asyncio.to_thread(send_gmail_text, recipient_email, subject, body, creds)

        logger.info("Process completed successfully for query: %s", query)
        return {"ok": True, "message": "SUCCESS", "sheet_url": spreadsheet_url}
    except Exception as exc:
        logger.exception("process_query failed: %s", exc)
        return {"ok": False, "message": repr(exc), "sheet_url": None}


# CLI runner for local testing
# if __name__ == "__main__":
#     import argparse

#     parser = argparse.ArgumentParser(prog="web_mcp_server.py")
#     parser.add_argument("query", nargs="*", help="Search query")
#     parser.add_argument("--extract", type=int, default=0, help="Extract Nth result (1-based)")
#     parser.add_argument("--max", type=int, default=5, help="Max results to fetch")
#     parser.add_argument("--email", type=str, default=None, help="Recipient email for testing (required for full pipeline)")
#     args = parser.parse_args()

#     query = " ".join(args.query) if args.query else "Current Point Standings of F1 Racers"

#     async def _cli_run():
#         if args.email:
#             res = await process_query(query, args.email, sheet_title=f"Results for: {query[:40]}")
#             print("Result:", res)
#         else:
#             items = await ddg_search(query, max_results=args.max)
#             print(format_results(items))
#             if args.extract and 1 <= args.extract <= len(items):
#                 url = clean_duck_link(items[args.extract - 1]["link"])
#                 print("\n=== Trafilatura Markdown (preview) ===\n")
#                 print(f"cleaned URL: {url}")
#                 md = await trafi_extract_markdown(url)
#                 print(md[:2000])  # print a preview

#     asyncio.run(_cli_run())


# -------------------------
# Simple environment-driven CLI runner
# -------------------------
if __name__ == "__main__":
    """
    CLI now ignores arguments and uses environment variables:
      - DEFAULT_QUERY (optional)       -> query text (defaults to "Current F1 standings")
      - DEFAULT_RECIPIENT_EMAIL (req)  -> recipient for the resulting sheet/email

    Behavior:
      1) Search DuckDuckGo for DEFAULT_QUERY and print the (cleaned) first result.
      2) Attempt extraction from the first result and print a short preview.
      3) If a DEFAULT_RECIPIENT_EMAIL is present, run the full pipeline (create sheet, write, share, email).
    """
    import os
    import dotenv
    from dotenv import load_dotenv
    load_dotenv()

    DEFAULT_QUERY = os.getenv("DEFAULT_QUERY", "Current F1 standings")
    DEFAULT_RECIPIENT = os.getenv("DEFAULT_RECIPIENT_EMAIL")

    async def _cli_run_default():
        query = DEFAULT_QUERY
        print(f"Running default pipeline for query: {query}")

        # 1) Get search results (first link only)
        items = await ddg_search(query, max_results=5)
        print(format_results(items))

        if not items:
            print("No search results found. Exiting.")
            return

        # Use first item
        first = items[0]
        cleaned_url = first.get("link")
        print(f"\nUsing first result (cleaned): {cleaned_url}")

        # 2) Try to extract markdown preview
        md = await trafi_extract_markdown(cleaned_url)
        if not md:
            print("No markdown extracted from the first URL. Check logs for diagnostics.")
        else:
            print("\n=== Preview: first 1000 chars of extracted markdown ===\n")
            print(md[:1000])

        # 3) If recipient is configured, run full pipeline (sheet + email)
        if not DEFAULT_RECIPIENT:
            print("\nNo DEFAULT_RECIPIENT_EMAIL set in environment — skipping sheet/email step.")
            return

        print(f"\nDEFAULT_RECIPIENT_EMAIL found: {DEFAULT_RECIPIENT}. Running full pipeline (this may take a while)...")
        res = await process_query(query, DEFAULT_RECIPIENT, sheet_title=f"Results for: {query[:40]}")
        print("Result:", res)

    asyncio.run(_cli_run_default())

