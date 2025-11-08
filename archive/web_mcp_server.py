import asyncio
import sys
import argparse
import urllib.parse
import httpx
from bs4 import BeautifulSoup
import trafilatura

BASE_URL = "https://html.duckduckgo.com/html/"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
}


def clean_duck_link(href: str) -> str:
    if not href: return ""
    if href.startswith("//"): return "https:" + href
    if "duckduckgo.com/l/?" in href:
        parsed = urllib.parse.urlsplit(href if href.startswith("http") else "https:" + href)
        uddg = urllib.parse.parse_qs(parsed.query).get("uddg", [None])[0]
        if uddg: return urllib.parse.unquote(uddg)
    return href

async def ddg_search(query: str, max_results: int = 10):
    params = {"q": query}
    async with httpx.AsyncClient(headers=HEADERS, timeout=30.0, follow_redirects=True) as client:
        resp = await client.get(BASE_URL, params=params)
        resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "html.parser")
    items = []
    for i, res in enumerate(soup.select("#links .result"), start=1):
        a = res.select_one(".result__a") or res.select_one(".result__title a")
        if not a:
            continue
        title = a.get_text(strip=True)
        href = clean_duck_link(a.get("href"))
        snippet_el = res.select_one(".result__snippet")
        snippet = snippet_el.get_text(strip=True) if snippet_el else ""
        items.append({"position": i, "title": title, "link": href, "snippet": snippet})
        if len(items) >= max_results:
            break
    return items

def format_results(items):
    if not items:
        return "No results."
    lines = [f"Found {len(items)} results:\n"]
    for it in items:
        lines.append(f"{it['position']}. {it['title']}")
        lines.append(f"   URL: {it['link']}")
        lines.append(f"   Summary: {it['snippet']}\n")
    return "\n".join(lines)


def trafi_extract_markdown(url: str):
    """Extract and convert webpage content to markdown. Usage: extract_webpage|input={"url": "https://example.com"}"""

    downloaded = trafilatura.fetch_url(url)
    if not downloaded:
        return "Failed to download the webpage."

    markdown = trafilatura.extract(
        downloaded,
        include_comments=False,
        include_tables=True,
        include_images=True,
        output_format='markdown'
    ) or ""

    # markdown = replace_images_with_captions(markdown)
    return markdown


async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("query", nargs="*", help="Search query")
    parser.add_argument("--extract", type=int, default=0, help="Extract Nth result (1-based)")
    parser.add_argument("--max", type=int, default=10, help="Max results")
    args = parser.parse_args()

    query = " ".join(args.query) or "Current Point Standings of F1 Racers"
    items = await ddg_search(query, max_results=args.max)
    print(format_results(items))

    if args.extract and 1 <= args.extract <= len(items):
        # print("HAHAHAH")
        url = clean_duck_link(items[args.extract - 1]["link"])
        print(url)
        print("\n=== Trafilatura Markdown ===\n")
        # Trafilatura calls are synchronous; call directly.
        md = trafi_extract_markdown(url)
        print(md)

if __name__ == "__main__":
    asyncio.run(main())


# How to run the code in terminal:
# python web_mcp_server.py "Current Point Standings of F1 Racers" --max 5 --extract 1