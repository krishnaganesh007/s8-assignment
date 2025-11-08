# # # servers/mcp_server_search.py
# # """
# # Search MCP server exposing web-search and extraction tools.

# # Tools:
# #  - web_search(query: str, max_results: int=5) -> list[dict]
# #  - extract_markdown(url: str) -> str
# #  - search_and_extract(query: str, max_results: int=5) -> dict

# # Run:
# #   python servers/mcp_server_search.py dev     # interactive dev mode
# #   python servers/mcp_server_search.py         # production: stdio transport (spawned by agent)
# # """
# # import sys
# # import asyncio
# # import logging
# # from typing import Any, Dict, List, Optional

# # from mcp.server.fastmcp import FastMCP
# # # imports from your existing extraction module
# # from web_server import ddg_search, clean_duck_link, trafi_extract_markdown, chunk_text_to_cells, SHEET_CELL_CHUNK, format_results

# # logger = logging.getLogger("mcp_search")
# # logging.basicConfig(level=logging.INFO)

# # mcp = FastMCP("Websearch Server")  # create MCP instance


# # @mcp.tool()
# # async def web_search(query: str, max_results: int = 5) -> List[Dict[str, Any]]:
# #     """
# #     Perform DuckDuckGo search and return list of results:
# #     [{position, title, link, snippet}, ...]
# #     Usage: web_search|query="Current F1 standings"|max_results=5
# #     """
# #     logger.info("Tool web_search called: query=%s", query)
# #     items = await ddg_search(query, max_results=max_results)
# #     return items


# # @mcp.tool()
# # async def extract_markdown(url: str) -> Dict[str, Optional[str]]:
# #     """
# #     Extract markdown for a given URL using trafilatura (with httpx fallback).
# #     Returns: {"top_url": <cleaned_url>, "markdown": <markdown_or_empty>}
# #     Usage: extract_markdown|url="https://example.com"
# #     """
# #     logger.info("Tool extract_markdown called: url=%s", url)
# #     cleaned = clean_duck_link(url)
# #     md = await trafi_extract_markdown(cleaned)
# #     return {"top_url": cleaned, "markdown": md}


# # @mcp.tool()
# # async def search_and_extract(query: str, max_results: int = 5) -> Dict[str, Any]:
# #     """
# #     Convenience tool: search and extract the first result's markdown.
# #     Returns:
# #       {
# #         "ok": bool,
# #         "query": str,
# #         "top_url": str | None,
# #         "markdown": str | None,
# #         "search_items": [ ... ],
# #         "chunks": [ ... ]    # optional list of chunk strings (sized for Sheets)
# #       }
# #     Usage: search_and_extract|query="Current F1 standings"|max_results=5
# #     """
# #     logger.info("Tool search_and_extract called: query=%s", query)
# #     items = await ddg_search(query, max_results=max_results)
# #     if not items:
# #         return {"ok": False, "query": query, "top_url": None, "markdown": None, "search_items": []}

# #     first = items[0]
# #     raw = first.get("link", "")
# #     cleaned = clean_duck_link(raw)
# #     markdown = await trafi_extract_markdown(cleaned)

# #     chunks = []
# #     if markdown:
# #         chunks = chunk_text_to_cells(markdown, SHEET_CELL_CHUNK)

# #     return {
# #         "ok": True,
# #         "query": query,
# #         "top_url": cleaned,
# #         "markdown": markdown,
# #         "search_items": items,
# #         "chunks": chunks,
# #     }


# # # Keep the familiar __main__ behaviour (dev vs stdio)
# # if __name__ == "__main__":
# #     print("mcp_server_search.py starting")
# #     # If first arg is 'dev' run FastMCP in dev mode (no stdio transport)
# #     if len(sys.argv) > 1 and sys.argv[1] == "dev":
# #         # In dev mode we run the mcp with default settings to allow local interactive testing
# #         mcp.run()
# #     else:
# #         # production: listen via stdio transport for agent spawn
# #         mcp.run(transport="stdio")
# #         #print("\nShutting down...")


# # servers/mcp_server_search.py
# """
# Search MCP server.

# Exposes:
#  - ddg_search_tool(query: str, max_results: int=10)
#  - search_and_extract(query: str, max_results: int=5, extract_index: int=0) -> structured search result
#  - extract_tables_from_url_tool(url: str) -> list of html tables

# This is async-friendly and uses trafilatura for markdown extraction.
# """
# import sys
# import asyncio
# import logging
# import urllib.parse
# from typing import Any, Dict, List, Optional

# import httpx
# from bs4 import BeautifulSoup
# import trafilatura

# from mcp.server.fastmcp import FastMCP

# logger = logging.getLogger("mcp_search")
# logging.basicConfig(level=logging.INFO)

# mcp = FastMCP("Web Search")

# BASE_URL = "https://html.duckduckgo.com/html/"
# HEADERS = {
#     "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"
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
#     """Synchronous trafilatura extraction wrapper (trafilatura is sync)."""
#     downloaded = trafilatura.fetch_url(url)
#     if not downloaded:
#         # try httpx fetch as fallback
#         try:
#             import httpx
#             resp = httpx.get(url, headers=HEADERS, timeout=20.0)
#             resp.raise_for_status()
#             html = resp.text
#             return trafilatura.extract(html, include_comments=False, include_tables=True, include_images=True, output_format='markdown') or ""
#         except Exception:
#             return ""
#     md = trafilatura.extract(downloaded, include_comments=False, include_tables=True, include_images=True, output_format='markdown') or ""
#     return md


# # ---------------- MCP tools ----------------

# @mcp.tool()
# async def ddg_search_tool(query: str, max_results: int = 5) -> Dict[str, Any]:
#     logger.info("ddg_search_tool called: %s", query)
#     try:
#         items = await ddg_search(query, max_results=max_results)
#         return {"ok": True, "query": query, "results": items}
#     except Exception as e:
#         logger.exception("ddg_search_tool failed: %s", e)
#         return {"ok": False, "error": str(e)}


# @mcp.tool()
# async def search_and_extract(query: str, max_results: int = 5, extract_index: int = 0) -> Dict[str, Any]:
#     """
#     High-level: run DDG search, pick top result (or extract_index), fetch and extract markdown.
#     Returns structured data: { ok, query, top_url, markdown, chunks (optional), search_items }
#     """
#     logger.info("search_and_extract called: %s", query)
#     try:
#         items = await ddg_search(query, max_results=max_results)
#         if not items:
#             return {"ok": False, "error": "No search results", "query": query, "search_items": []}

#         # clamp extract_index
#         idx = max(0, min(extract_index, len(items) - 1))
#         top = items[idx]
#         top_url = clean_duck_link(top.get("link", ""))

#         # Use trafilatura sync extractor in thread
#         md = await asyncio.to_thread(trafi_extract_markdown_sync, top_url)
#         # produce "chunks" as simple paragraph splits up to some length
#         chunks = []
#         if md:
#             # naive chunker: split by double newlines and group into chunks <= 10000 chars
#             parts = [p.strip() for p in md.split("\n\n") if p.strip()]
#             cur = []
#             cur_len = 0
#             for p in parts:
#                 if cur_len + len(p) + 2 > 8000:
#                     chunks.append("\n\n".join(cur))
#                     cur = [p]
#                     cur_len = len(p)
#                 else:
#                     cur.append(p)
#                     cur_len += len(p)
#             if cur:
#                 chunks.append("\n\n".join(cur))

#         return {
#             "ok": True,
#             "query": query,
#             "top_url": top_url,
#             "markdown": md or "",
#             "chunks": chunks,
#             "search_items": items,
#         }
#     except Exception as e:
#         logger.exception("search_and_extract failed: %s", e)
#         return {"ok": False, "error": str(e), "query": query}


# # ---------- HTML table extract helper and tool ----------
# def html_table_to_rows(table_tag) -> List[List[str]]:
#     rows = []
#     for tr in table_tag.find_all("tr"):
#         cells = []
#         for cell in tr.find_all(["th", "td"]):
#             text = " ".join(cell.get_text(separator=" ", strip=True).split())
#             cells.append(text)
#         if any(c != "" for c in cells):
#             rows.append(cells)
#     return rows


# @mcp.tool()
# async def extract_tables_from_url_tool(url: str, timeout: float = 20.0) -> Dict[str, Any]:
#     """
#     Fetch url and return all HTML table blocks as rows.
#     """
#     logger.info("extract_tables_from_url_tool called: %s", url)
#     try:
#         if not url:
#             return {"status": "error", "error": "empty url"}
#         async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
#             resp = await client.get(url, headers=HEADERS)
#             resp.raise_for_status()
#             html = resp.text
#         soup = BeautifulSoup(html, "html.parser")
#         tables = []
#         for t in soup.find_all("table"):
#             rows = html_table_to_rows(t)
#             if rows:
#                 cols = max((len(r) for r in rows), default=0)
#                 tables.append({"rows": rows, "rows_count": len(rows), "cols_count": cols})
#         return {"status": "ok", "tables": tables}
#     except Exception as e:
#         logger.exception("extract_tables_from_url_tool failed: %s", e)
#         return {"status": "error", "error": str(e)}


# # ---------------- runner ----------------
# if __name__ == "__main__":
#     print("mcp_server_search.py starting")
#     if len(sys.argv) > 1 and sys.argv[1] == "dev":
#         mcp.run()
#     else:
#         mcp.run(transport="stdio")







# VERSION 2:::::::::::::::
# # servers/mcp_server_search.py
# import sys
# import asyncio
# import logging
# import urllib.parse
# from typing import Any, Dict, List, Optional

# import httpx
# from bs4 import BeautifulSoup
# import trafilatura

# from mcp.server.fastmcp import FastMCP

# logger = logging.getLogger("mcp_search")
# logging.basicConfig(level=logging.INFO)

# mcp = FastMCP("Web Search")

# BASE_URL = "https://html.duckduckgo.com/html/"
# HEADERS = {
#     "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"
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
#     downloaded = trafilatura.fetch_url(url)
#     if not downloaded:
#         try:
#             import httpx
#             resp = httpx.get(url, headers=HEADERS, timeout=20.0)
#             resp.raise_for_status()
#             html = resp.text
#             return trafilatura.extract(html, include_comments=False, include_tables=True, include_images=True, output_format='markdown') or ""
#         except Exception:
#             return ""
#     md = trafilatura.extract(downloaded, include_comments=False, include_tables=True, include_images=True, output_format='markdown') or ""
#     return md


# # ---------------- MCP tools ----------------

# @mcp.tool()
# async def ddg_search_tool(query: str, max_results: int = 5) -> Dict[str, Any]:
#     logger.info("ddg_search_tool called: %s", query)
#     try:
#         items = await ddg_search(query, max_results=max_results)
#         return {"ok": True, "query": query, "results": items}
#     except Exception as e:
#         logger.exception("ddg_search_tool failed: %s", e)
#         return {"ok": False, "error": str(e)}


# @mcp.tool()
# async def search_and_extract(query: str, max_results: int = 5, extract_index: int = 0) -> Dict[str, Any]:
#     logger.info("search_and_extract called: %s", query)
#     try:
#         items = await ddg_search(query, max_results=max_results)
#         if not items:
#             return {"ok": False, "error": "No search results", "query": query, "search_items": []}

#         idx = max(0, min(extract_index, len(items) - 1))
#         top = items[idx]
#         top_url = clean_duck_link(top.get("link", ""))

#         md = await asyncio.to_thread(trafi_extract_markdown_sync, top_url)
#         chunks = []
#         if md:
#             parts = [p.strip() for p in md.split("\n\n") if p.strip()]
#             cur = []
#             cur_len = 0
#             for p in parts:
#                 if cur_len + len(p) + 2 > 8000:
#                     chunks.append("\n\n".join(cur))
#                     cur = [p]
#                     cur_len = len(p)
#                 else:
#                     cur.append(p)
#                     cur_len += len(p)
#             if cur:
#                 chunks.append("\n\n".join(cur))

#         return {
#             "ok": True,
#             "query": query,
#             "top_url": top_url,
#             "markdown": md or "",
#             "chunks": chunks,
#             "search_items": items,
#         }
#     except Exception as e:
#         logger.exception("search_and_extract failed: %s", e)
#         return {"ok": False, "error": str(e), "query": query}


# # ------------------ comment-out HTML table extraction ----------------#
# # (uncomment later if you want to restore HTML table -> rows functionality)
# """
# def html_table_to_rows(table_tag) -> List[List[str]]:
#     rows = []
#     for tr in table_tag.find_all("tr"):
#         cells = []
#         for cell in tr.find_all(["th", "td"]):
#             text = " ".join(cell.get_text(separator=" ", strip=True).split())
#             cells.append(text)
#         if any(c != "" for c in cells):
#             rows.append(cells)
#     return rows


# @mcp.tool()
# async def extract_tables_from_url_tool(url: str, timeout: float = 20.0) -> Dict[str, Any]:
#     logger.info("extract_tables_from_url_tool called: %s", url)
#     try:
#         if not url:
#             return {"status": "error", "error": "empty url"}
#         async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
#             resp = await client.get(url, headers=HEADERS)
#             resp.raise_for_status()
#             html = resp.text
#         soup = BeautifulSoup(html, "html.parser")
#         tables = []
#         for t in soup.find_all("table"):
#             rows = html_table_to_rows(t)
#             if rows:
#                 cols = max((len(r) for r in rows), default=0)
#                 tables.append({"rows": rows, "rows_count": len(rows), "cols_count": cols})
#         return {"status": "ok", "tables": tables}
#     except Exception as e:
#         logger.exception("extract_tables_from_url_tool failed: %s", e)
#         return {"status": "error", "error": str(e)}
# """

# # ------------------ runner ----------------
# if __name__ == "__main__":
#     print("mcp_server_search.py starting")
#     if len(sys.argv) > 1 and sys.argv[1] == "dev":
#         mcp.run()
#     else:
#         mcp.run(transport="stdio")



from mcp.server.fastmcp import FastMCP, Context
import httpx
from bs4 import BeautifulSoup
from typing import List, Dict, Optional, Any
from dataclasses import dataclass
import urllib.parse
import sys
import traceback
import asyncio
from datetime import datetime, timedelta
import time
import re


@dataclass
class SearchResult:
    title: str
    link: str
    snippet: str
    position: int


class RateLimiter:
    def __init__(self, requests_per_minute: int = 30):
        self.requests_per_minute = requests_per_minute
        self.requests = []

    async def acquire(self):
        now = datetime.now()
        # Remove requests older than 1 minute
        self.requests = [
            req for req in self.requests if now - req < timedelta(minutes=1)
        ]

        if len(self.requests) >= self.requests_per_minute:
            # Wait until we can make another request
            wait_time = 60 - (now - self.requests[0]).total_seconds()
            if wait_time > 0:
                await asyncio.sleep(wait_time)

        self.requests.append(now)


class DuckDuckGoSearcher:
    BASE_URL = "https://html.duckduckgo.com/html"
    HEADERS = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
    }

    def __init__(self):
        self.rate_limiter = RateLimiter()

    def format_results_for_llm(self, results: List[SearchResult]) -> str:
        """Format results in a natural language style that's easier for LLMs to process"""
        if not results:
            return "No results were found for your search query. This could be due to DuckDuckGo's bot detection or the query returned no matches. Please try rephrasing your search or try again in a few minutes."

        output = []
        output.append(f"Found {len(results)} search results:\n")

        for result in results:
            output.append(f"{result.position}. {result.title}")
            output.append(f"   URL: {result.link}")
            output.append(f"   Summary: {result.snippet}")
            output.append("")  # Empty line between results

        return "\n".join(output)

    async def search(
        self, query: str, ctx: Context, max_results: int = 10
    ) -> List[SearchResult]:
        try:
            # Apply rate limiting
            await self.rate_limiter.acquire()

            # Create form data for POST request
            data = {
                "q": query,
                "b": "",
                "kl": "",
            }

            await ctx.info(f"Searching DuckDuckGo for: {query}")

            async with httpx.AsyncClient() as client:
                response = await client.post(
                    self.BASE_URL, data=data, headers=self.HEADERS, timeout=30.0
                )
                response.raise_for_status()

            # Parse HTML response
            soup = BeautifulSoup(response.text, "html.parser")
            if not soup:
                await ctx.error("Failed to parse HTML response")
                return []

            results = []
            for result in soup.select(".result"):
                title_elem = result.select_one(".result__title")
                if not title_elem:
                    continue

                link_elem = title_elem.find("a")
                if not link_elem:
                    continue

                title = link_elem.get_text(strip=True)
                link = link_elem.get("href", "")

                # Skip ad results
                if "y.js" in link:
                    continue

                # Clean up DuckDuckGo redirect URLs
                if link.startswith("//duckduckgo.com/l/?uddg="):
                    link = urllib.parse.unquote(link.split("uddg=")[1].split("&")[0])

                snippet_elem = result.select_one(".result__snippet")
                snippet = snippet_elem.get_text(strip=True) if snippet_elem else ""

                results.append(
                    SearchResult(
                        title=title,
                        link=link,
                        snippet=snippet,
                        position=len(results) + 1,
                    )
                )

                if len(results) >= max_results:
                    break

            await ctx.info(f"Successfully found {len(results)} results")
            return results

        except httpx.TimeoutException:
            await ctx.error("Search request timed out")
            return []
        except httpx.HTTPError as e:
            await ctx.error(f"HTTP error occurred: {str(e)}")
            return []
        except Exception as e:
            await ctx.error(f"Unexpected error during search: {str(e)}")
            traceback.print_exc(file=sys.stderr)
            return []


class WebContentFetcher:
    def __init__(self):
        self.rate_limiter = RateLimiter(requests_per_minute=20)

    async def fetch_and_parse(self, url: str, ctx: Context) -> str:
        """Fetch and parse content from a webpage"""
        try:
            await self.rate_limiter.acquire()

            await ctx.info(f"Fetching content from: {url}")

            async with httpx.AsyncClient() as client:
                response = await client.get(
                    url,
                    headers={
                        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
                    },
                    follow_redirects=True,
                    timeout=30.0,
                )
                response.raise_for_status()

            # Parse the HTML
            soup = BeautifulSoup(response.text, "html.parser")

            # Remove script and style elements
            for element in soup(["script", "style", "nav", "header", "footer"]):
                element.decompose()

            # Get the text content
            text = soup.get_text()

            # Clean up the text
            lines = (line.strip() for line in text.splitlines())
            chunks = (phrase.strip() for line in lines for phrase in line.split("  "))
            text = " ".join(chunk for chunk in chunks if chunk)

            # Remove extra whitespace
            text = re.sub(r"\s+", " ", text).strip()

            # Truncate if too long
            if len(text) > 8000:
                text = text[:8000] + "... [content truncated]"

            await ctx.info(
                f"Successfully fetched and parsed content ({len(text)} characters)"
            )
            return text

        except httpx.TimeoutException:
            await ctx.error(f"Request timed out for URL: {url}")
            return "Error: The request timed out while trying to fetch the webpage."
        except httpx.HTTPError as e:
            await ctx.error(f"HTTP error occurred while fetching {url}: {str(e)}")
            return f"Error: Could not access the webpage ({str(e)})"
        except Exception as e:
            await ctx.error(f"Error fetching content from {url}: {str(e)}")
            return f"Error: An unexpected error occurred while fetching the webpage ({str(e)})"


# Initialize FastMCP server
mcp = FastMCP("ddg-search")
searcher = DuckDuckGoSearcher()
fetcher = WebContentFetcher()


@mcp.tool()
async def search(query: str, ctx: Context, max_results: int = 10) -> str:
    """
    Search DuckDuckGo and return formatted results.

    Args:
        query: The search query string
        max_results: Maximum number of results to return (default: 10)
        ctx: MCP context for logging
    """
    try:
        results = await searcher.search(query, ctx, max_results)
        return searcher.format_results_for_llm(results)
    except Exception as e:
        traceback.print_exc(file=sys.stderr)
        return f"An error occurred while searching: {str(e)}"


@mcp.tool()
async def fetch_content(url: str, ctx: Context) -> str:
    """
    Fetch and parse content from a webpage URL.

    Args:
        url: The webpage URL to fetch content from
        ctx: MCP context for logging
    """
    return await fetcher.fetch_and_parse(url, ctx)



if __name__ == "__main__":
    print("mcp_server_search.py starting")
    if len(sys.argv) > 1 and sys.argv[1] == "dev":
            mcp.run()  # Run without transport for dev server
    else:
        mcp.run(transport="stdio")  # Run with stdio for direct execution
        print("\nShutting down...")
