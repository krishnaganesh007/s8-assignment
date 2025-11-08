# # servers/mcp_server_google.py
# """
# Google MCP server exposing Google Sheets & Gmail tools.

# Tools:
#  - create_sheet(title: str) -> dict (spreadsheetId, spreadsheetUrl)
#  - write_rows(spreadsheet_id: str, values: list[list]) -> dict (API response)
#  - make_public(spreadsheet_id: str) -> dict (permission response)
#  - send_sheet_email(recipient: str, subject: str, body: str, sheet_url: str) -> dict
#  - create_and_send_sheet(query: str, markdown: str, recipient: str) -> dict

# Run:
#   python servers/mcp_server_google.py dev
#   python servers/mcp_server_google.py
# """
# import sys
# import asyncio
# import logging
# from typing import Any, Dict, List, Optional


# from mcp.server.fastmcp import FastMCP

# # google helpers (blocking). We'll run them in threads via asyncio.to_thread
# from google_mcp_server import (
#     get_creds,
#     create_spreadsheet,
#     write_values_to_sheet,
#     make_file_public_anyone_with_link,
#     send_gmail_text,
# )

# logger = logging.getLogger("mcp_google")
# logging.basicConfig(level=logging.INFO)

# mcp = FastMCP("Google Suite")


# @mcp.tool()
# async def create_sheet(title: str) -> Dict[str, Any]:
#     """
#     Create a Google Sheet with the given title.
#     Returns the create_spreadsheet response (spreadsheetId, spreadsheetUrl).
#     """
#     logger.info("Tool create_sheet called: title=%s", title)
#     creds = await asyncio.to_thread(get_creds)
#     resp = await asyncio.to_thread(create_spreadsheet, title, creds)
#     return resp


# @mcp.tool()
# async def write_rows(spreadsheet_id: str, values: List[List[Any]], range_name: str = "Sheet1!A1") -> Dict[str, Any]:
#     """
#     Write rows to a sheet. `values` should be a list of rows (each row is a list).
#     Returns the Google Sheets API response.
#     """
#     logger.info("Tool write_rows called: spreadsheet_id=%s rows=%d", spreadsheet_id, len(values) if values else 0)
#     creds = await asyncio.to_thread(get_creds)
#     resp = await asyncio.to_thread(write_values_to_sheet, spreadsheet_id, values, creds, range_name)
#     return resp


# @mcp.tool()
# async def make_public(spreadsheet_id: str) -> Dict[str, Any]:
#     """
#     Make the spreadsheet accessible to anyone with the link.
#     """
#     logger.info("Tool make_public called: spreadsheet_id=%s", spreadsheet_id)
#     creds = await asyncio.to_thread(get_creds)
#     resp = await asyncio.to_thread(make_file_public_anyone_with_link, spreadsheet_id, creds)
#     return resp


# @mcp.tool()
# async def send_sheet_email(recipient: str, subject: str, body: str, sheet_url: Optional[str] = None) -> Dict[str, Any]:
#     """
#     Send a simple text email using Gmail API. If sheet_url provided, it can be appended to body.
#     """
#     logger.info("Tool send_sheet_email called: recipient=%s", recipient)
#     creds = await asyncio.to_thread(get_creds)
#     body_text = body
#     if sheet_url:
#         body_text = f"{body}\n\nSheet: {sheet_url}"
#     resp = await asyncio.to_thread(send_gmail_text, recipient, subject, body_text, creds)
#     return resp


# @mcp.tool()
# async def create_and_send_sheet(query: str, markdown: str, recipient: str) -> Dict[str, Any]:
#     """
#     Full convenience tool: create a sheet, write markdown (chunked), make it public, and email the recipient.
#     Returns: {"status":"ok","spreadsheetUrl": "..."} or {"status":"error", "error": "..."}
#     """
#     logger.info("Tool create_and_send_sheet called: query=%s recipient=%s", query, recipient)
#     try:
#         creds = await asyncio.to_thread(get_creds)
#         title = f"Results for: {query[:40]}"
#         create_resp = await asyncio.to_thread(create_spreadsheet, title, creds)
#         spreadsheet_id = create_resp.get("spreadsheetId")
#         spreadsheet_url = create_resp.get("spreadsheetUrl")
#         if not spreadsheet_id or not spreadsheet_url:
#             return {"status": "error", "error": "Failed to create spreadsheet"}

#         # chunk markdown safely
#         from web_server import chunk_text_to_cells, SHEET_CELL_CHUNK
#         chunks = chunk_text_to_cells(markdown or "", SHEET_CELL_CHUNK) or []

#         # prepare values
#         values: List[List[Any]] = [["Query", query], ["Top URL", ""], [], ["Extracted markdown:"]]
#         if not chunks:
#             values.append(["No extracted markdown available."])
#         else:
#             for idx, c in enumerate(chunks, 1):
#                 values.append([f"--- chunk {idx}/{len(chunks)} ---"])
#                 values.append([c])

#         await asyncio.to_thread(write_values_to_sheet, spreadsheet_id, values, creds, "Sheet1!A1")
#         await asyncio.to_thread(make_file_public_anyone_with_link, spreadsheet_id, creds)

#         # send email
#         subj = f"{title}"
#         body = f"Hi,\n\nI've created the sheet for your query: {query}\n\nRegards"
#         await asyncio.to_thread(send_gmail_text, recipient, subj, body, creds)

#         return {"status": "ok", "spreadsheetUrl": spreadsheet_url}
#     except Exception as e:
#         logger.exception("create_and_send_sheet failed: %s", e)
#         return {"status": "error", "error": str(e)}


# # keep the dev/stdio behavior for launching through agent
# if __name__ == "__main__":
#     print("mcp_server_google.py starting")
#     if len(sys.argv) > 1 and sys.argv[1] == "dev":
#         mcp.run()
#     else:
#         mcp.run(transport="stdio")
#         #print("\nShutting down...")


# servers/mcp_server_google.py


# --------- VERSION 2:
# """
# Google MCP server exposing Google Sheets & Gmail tools.

# Tools (atomic):
#  - create_sheet_from_chunks(title: str, chunks: list[str]) -> dict {"status":"ok","spreadsheetId":...,"spreadsheetUrl":...}
#  - write_rows(spreadsheet_id: str, values: list[list], range_name: str = "Sheet1!A1") -> dict
#  - make_public(spreadsheet_id: str) -> dict
#  - send_sheet_link(recipient: str, subject: str, sheet_url: str, body: Optional[str]=None) -> dict
#  - create_and_send_sheet_tolerant(title: Optional[str]=None, chunks: Optional[list[str]]=None, recipient: Optional[str]=None) -> dict

# Run:
#   python servers/mcp_server_google.py dev
#   python servers/mcp_server_google.py
# """
# import sys
# import asyncio
# import logging
# from typing import Any, Dict, List, Optional

# from mcp.server.fastmcp import FastMCP

# # your google helpers (blocking). We'll call them via asyncio.to_thread
# from google_mcp_server import (
#     get_creds,
#     create_spreadsheet,
#     write_values_to_sheet,
#     make_file_public_anyone_with_link,
#     send_gmail_text,
# )

# # chunk helper from your web extraction module
# from web_server import chunk_text_to_cells, SHEET_CELL_CHUNK

# logger = logging.getLogger("mcp_google")
# logging.basicConfig(level=logging.INFO)

# mcp = FastMCP("Google Suite")


# # -------------------------
# # Atomic, well-typed tools
# # -------------------------

# @mcp.tool()
# async def create_sheet_from_chunks(title: Optional[str], chunks: Optional[List[str]]) -> Dict[str, Any]:
#     """
#     Create a Google Sheet and write provided chunked content into it.
#     Returns:
#       Success: {"status":"ok", "spreadsheetId":"...", "spreadsheetUrl":"..."}
#       Error:   {"status":"error", "error":"..."}
#     """
#     try:
#         title = title or "Results"
#         if not chunks:
#             return {"status": "error", "error": "No content provided (chunks empty)."}

#         creds = await asyncio.to_thread(get_creds)
#         create_resp = await asyncio.to_thread(create_spreadsheet, title, creds)
#         spreadsheet_id = create_resp.get("spreadsheetId")
#         spreadsheet_url = create_resp.get("spreadsheetUrl")

#         if not spreadsheet_id or not spreadsheet_url:
#             return {"status": "error", "error": "Failed to create spreadsheet."}

#         # Build values for sheet: header + chunk blocks
#         values: List[List[Any]] = [["Title", title], [], ["Extracted markdown (chunked):"]]
#         for idx, c in enumerate(chunks, start=1):
#             values.append([f"--- chunk {idx}/{len(chunks)} ---"])
#             values.append([c])

#         await asyncio.to_thread(write_values_to_sheet, spreadsheet_id, values, creds, "Sheet1!A1")
#         return {"status": "ok", "spreadsheetId": spreadsheet_id, "spreadsheetUrl": spreadsheet_url}

#     except Exception as e:
#         logger.exception("create_sheet_from_chunks failed: %s", e)
#         return {"status": "error", "error": str(e)}


# @mcp.tool()
# async def write_rows(spreadsheet_id: str, values: List[List[Any]], range_name: str = "Sheet1!A1") -> Dict[str, Any]:
#     """
#     Low-level write rows tool. Returns Sheets API response wrapped in {"status":"ok", "result": ...}
#     """
#     try:
#         if not spreadsheet_id:
#             return {"status": "error", "error": "Missing spreadsheet_id."}
#         if values is None:
#             return {"status": "error", "error": "Missing values to write."}
#         creds = await asyncio.to_thread(get_creds)
#         resp = await asyncio.to_thread(write_values_to_sheet, spreadsheet_id, values, creds, range_name)
#         return {"status": "ok", "result": resp}
#     except Exception as e:
#         logger.exception("write_rows failed: %s", e)
#         return {"status": "error", "error": str(e)}


# @mcp.tool()
# async def make_public(spreadsheet_id: str) -> Dict[str, Any]:
#     """
#     Make the spreadsheet accessible to anyone with the link.
#     Returns {"status":"ok","permissionId":"..."} or error dict.
#     """
#     try:
#         if not spreadsheet_id:
#             return {"status": "error", "error": "Missing spreadsheet_id."}
#         creds = await asyncio.to_thread(get_creds)
#         resp = await asyncio.to_thread(make_file_public_anyone_with_link, spreadsheet_id, creds)
#         # The helper returns permission info; wrap with status.
#         return {"status": "ok", "permissionId": resp.get("id") if isinstance(resp, dict) else resp}
#     except Exception as e:
#         logger.exception("make_public failed: %s", e)
#         return {"status": "error", "error": str(e)}


# @mcp.tool()
# async def send_sheet_link(recipient: str, subject: str, sheet_url: str, body: Optional[str] = None) -> Dict[str, Any]:
#     """
#     Send an email with the sheet link using Gmail API.
#     Returns {"status":"ok","messageId":"..."} or {"status":"error","error":"..."}.
#     """
#     try:
#         if not recipient:
#             return {"status": "error", "error": "Missing recipient email."}
#         if not sheet_url:
#             return {"status": "error", "error": "Missing sheet_url."}

#         creds = await asyncio.to_thread(get_creds)
#         body_text = body or f"Hi,\n\nHere is the sheet you requested: {sheet_url}\n\nRegards"
#         resp = await asyncio.to_thread(send_gmail_text, recipient, subject, body_text, creds)
#         # Google API returns an id in resp.get("id") typically
#         return {"status": "ok", "messageId": resp.get("id") if isinstance(resp, dict) else resp}
#     except Exception as e:
#         logger.exception("send_sheet_link failed: %s", e)
#         return {"status": "error", "error": str(e)}


# # -------------------------
# # Optional tolerant wrapper
# # -------------------------
# @mcp.tool()
# async def create_and_send_sheet_tolerant(title: Optional[str] = None, chunks: Optional[List[str]] = None, recipient: Optional[str] = None) -> Dict[str, Any]:
#     """
#     Tolerant wrapper: attempt to create a sheet from chunks and (optionally) send email.
#     Never throws Pydantic errors; returns structured result.
#     Return shapes:
#       - {"status":"ok", "spreadsheetUrl": "..."} on full success when recipient is None or email sent.
#       - {"status":"partial", "spreadsheetUrl":"...", "error":"email failed reason"} if sheet ok but email failed.
#       - {"status":"error","error":"..."} on sheet creation failure or missing content.
#     """
#     try:
#         if not chunks:
#             return {"status": "error", "error": "No content provided to write to sheet."}
#         title = title or "Results"

#         # 1) Create sheet and write chunks
#         cs = await create_sheet_from_chunks(title, chunks)
#         if cs.get("status") != "ok":
#             return cs  # already a structured error

#         spreadsheet_url = cs.get("spreadsheetUrl")
#         spreadsheet_id = cs.get("spreadsheetId")

#         # 2) Make public (best-effort)
#         mp = await make_public(spreadsheet_id)
#         if mp.get("status") != "ok":
#             # log but don't fail sheet creation
#             logger.warning("make_public returned non-ok: %s", mp)

#         # 3) Optionally send email
#         if recipient:
#             subj = title or "Results"
#             send_res = await send_sheet_link(recipient, subj, spreadsheet_url)
#             if send_res.get("status") != "ok":
#                 return {"status": "partial", "spreadsheetUrl": spreadsheet_url, "error": send_res.get("error")}
#         return {"status": "ok", "spreadsheetUrl": spreadsheet_url}

#     except Exception as e:
#         logger.exception("create_and_send_sheet_tolerant failed: %s", e)
#         return {"status": "error", "error": str(e)}


# # keep the dev/stdio behavior for launching through agent
# if __name__ == "__main__":
#     print("mcp_server_google.py starting")
#     if len(sys.argv) > 1 and sys.argv[1] == "dev":
#         mcp.run()
#     else:
#         mcp.run(transport="stdio")


# --------- VERSION  3:
# """
# Google MCP server exposing Google Sheets & Gmail tools.

# Tools:
#  - create_sheet(title: str)
#  - write_rows(spreadsheet_id: str, values: list[list])
#  - make_public(spreadsheet_id: str)
#  - send_sheet_email(recipient: str, subject: str, body: str, sheet_url: str)
#  - create_and_send_sheet(query: str, markdown: str, recipient: str)
#  - extract_table_to_sheet(title: str, markdown: str, table_index: int = 0, recipient: Optional[str] = None)
# """

# import sys
# import asyncio
# import logging
# import re
# from typing import Any, Dict, List, Optional

# from mcp.server.fastmcp import FastMCP

# # Google helpers (blocking)
# from google_mcp_server import (
#     get_creds,
#     create_spreadsheet,
#     write_values_to_sheet,
#     make_file_public_anyone_with_link,
#     send_gmail_text,
# )

# logger = logging.getLogger("mcp_google")
# logging.basicConfig(level=logging.INFO)

# mcp = FastMCP("Google Suite")

# # ------------------------------------------------------------------------------
# # Core tools
# # ------------------------------------------------------------------------------

# @mcp.tool()
# async def create_sheet(title: str) -> Dict[str, Any]:
#     """Create a Google Sheet with the given title."""
#     logger.info("Tool create_sheet called: title=%s", title)
#     creds = await asyncio.to_thread(get_creds)
#     return await asyncio.to_thread(create_spreadsheet, title, creds)


# @mcp.tool()
# async def write_rows(
#     spreadsheet_id: str, values: List[List[Any]], range_name: str = "Sheet1!A1"
# ) -> Dict[str, Any]:
#     """Write rows to a Google Sheet."""
#     logger.info(
#         "Tool write_rows called: spreadsheet_id=%s rows=%d",
#         spreadsheet_id,
#         len(values) if values else 0,
#     )
#     creds = await asyncio.to_thread(get_creds)
#     return await asyncio.to_thread(
#         write_values_to_sheet, spreadsheet_id, values, creds, range_name
#     )


# @mcp.tool()
# async def make_public(spreadsheet_id: str) -> Dict[str, Any]:
#     """Make the sheet accessible to anyone with the link."""
#     logger.info("Tool make_public called: spreadsheet_id=%s", spreadsheet_id)
#     creds = await asyncio.to_thread(get_creds)
#     return await asyncio.to_thread(make_file_public_anyone_with_link, spreadsheet_id, creds)


# @mcp.tool()
# async def send_sheet_email(
#     recipient: str, subject: str, body: str, sheet_url: Optional[str] = None
# ) -> Dict[str, Any]:
#     """Send an email via Gmail API, optionally including a sheet URL."""
#     logger.info("Tool send_sheet_email called: recipient=%s", recipient)
#     creds = await asyncio.to_thread(get_creds)
#     body_text = body + (f"\n\nSheet: {sheet_url}" if sheet_url else "")
#     return await asyncio.to_thread(send_gmail_text, recipient, subject, body_text, creds)


# # @mcp.tool()
# # async def create_and_send_sheet(query: str, markdown: str, recipient: str) -> Dict[str, Any]:
# #     """
# #     Legacy convenience tool — create a sheet, write markdown chunks, make public, and email link.
# #     """
# #     logger.info("Tool create_and_send_sheet called: query=%s recipient=%s", query, recipient)
# #     try:
# #         creds = await asyncio.to_thread(get_creds)
# #         title = f"Results for: {query[:40]}"
# #         create_resp = await asyncio.to_thread(create_spreadsheet, title, creds)
# #         spreadsheet_id = create_resp.get("spreadsheetId")
# #         spreadsheet_url = create_resp.get("spreadsheetUrl")
# #         if not spreadsheet_id or not spreadsheet_url:
# #             return {"status": "error", "error": "Failed to create spreadsheet"}

# #         from web_server import chunk_text_to_cells, SHEET_CELL_CHUNK
# #         chunks = chunk_text_to_cells(markdown or "", SHEET_CELL_CHUNK) or []

# #         values: List[List[Any]] = [["Query", query], ["Top URL", ""], [], ["Extracted markdown:"]]
# #         if not chunks:
# #             values.append(["No extracted markdown available."])
# #         else:
# #             for idx, c in enumerate(chunks, 1):
# #                 values.append([f"--- chunk {idx}/{len(chunks)} ---"])
# #                 values.append([c])

# #         await asyncio.to_thread(write_values_to_sheet, spreadsheet_id, values, creds, "Sheet1!A1")
# #         await asyncio.to_thread(make_file_public_anyone_with_link, spreadsheet_id, creds)

# #         subj = f"{title}"
# #         body = f"Hi,\n\nI've created the sheet for your query: {query}\n\nRegards"
# #         await asyncio.to_thread(send_gmail_text, recipient, subj, body, creds)

# #         return {"status": "ok", "spreadsheetUrl": spreadsheet_url}
# #     except Exception as e:
# #         logger.exception("create_and_send_sheet failed: %s", e)
# #         return {"status": "error", "error": str(e)}

# # ------------------------------------------------------------------------------
# # NEW TOOL: Extract table from markdown and write to sheet
# # ------------------------------------------------------------------------------

# def parse_markdown_tables(markdown: str) -> list[list[list[str]]]:
#     """
#     Finds markdown tables in the text and returns a list of tables.
#     Each table is a list of rows, each row is a list of cell strings.
#     """
#     if not markdown:
#         return []

#     lines = markdown.splitlines()
#     tables = []
#     i, n = 0, len(lines)

#     while i < n:
#         line = lines[i].strip()
#         if "|" in line and re.search(r"\w", line):
#             j = i + 1
#             while j < n and lines[j].strip() == "":
#                 j += 1
#             if j < n:
#                 sep = lines[j].strip()
#                 if re.match(r"^[\|\s:-]+$", sep) and "-" in sep:
#                     table_lines = [line]
#                     k = j + 1
#                     while k < n:
#                         cur = lines[k]
#                         if cur.strip() == "" or "|" not in cur:
#                             break
#                         table_lines.append(cur)
#                         k += 1
#                     rows = []
#                     for tl in table_lines:
#                         if re.match(r"^[\|\s:-]+$", tl.strip()):
#                             continue
#                         parts = [p.strip() for p in tl.split("|")]
#                         if parts and parts[0] == "":
#                             parts = parts[1:]
#                         if parts and parts[-1] == "":
#                             parts = parts[:-1]
#                         rows.append(parts)
#                     if rows:
#                         tables.append(rows)
#                     i = k
#                     continue
#         i += 1
#     return tables


# @mcp.tool()
# async def extract_table_to_sheet(
#     title: Optional[str],
#     markdown: str,
#     table_index: int = 0,
#     recipient: Optional[str] = None
# ) -> Dict[str, Any]:
#     """
#     Extracts the Nth markdown table (0-based) from `markdown`, writes it to a Google Sheet,
#     makes the sheet public, and optionally emails the sheet link to `recipient`.
#     """
#     try:
#         title = (title or "Extracted Table")[:80]
#         tables = parse_markdown_tables(markdown)
#         if not tables:
#             logger.warning("No table found in markdown — skipping sheet creation.")
#             return {"status": "error", "error": "No markdown table found in the input."}

#         if table_index < 0 or table_index >= len(tables):
#             return {"status": "error", "error": f"table_index {table_index} out of range (found {len(tables)} tables)."}

#         table = tables[table_index]
#         values: List[List[str]] = [[str(c) for c in row] for row in table]

#         creds = await asyncio.to_thread(get_creds)
#         create_resp = await asyncio.to_thread(create_spreadsheet, title, creds)
#         spreadsheet_id = create_resp.get("spreadsheetId")
#         spreadsheet_url = create_resp.get("spreadsheetUrl")
#         if not spreadsheet_id or not spreadsheet_url:
#             return {"status": "error", "error": "Failed to create spreadsheet."}

#         await asyncio.to_thread(write_values_to_sheet, spreadsheet_id, values, creds, "Sheet1!A1")
#         await asyncio.to_thread(make_file_public_anyone_with_link, spreadsheet_id, creds)

#         if recipient:
#             subj = f"{title}"
#             body_text = f"Hi,\n\nI've created a sheet with the extracted table: {spreadsheet_url}\n\nRegards"
#             try:
#                 await asyncio.to_thread(send_gmail_text, recipient, subj, body_text, creds)
#             except Exception as e:
#                 logger.warning("Email send failed: %s", e)
#                 return {
#                     "status": "partial",
#                     "spreadsheetId": spreadsheet_id,
#                     "spreadsheetUrl": spreadsheet_url,
#                     "rows_written": len(values),
#                     "error": f"email failed: {e}",
#                 }

#         return {
#             "status": "ok",
#             "spreadsheetId": spreadsheet_id,
#             "spreadsheetUrl": spreadsheet_url,
#             "rows_written": len(values),
#         }

#     except Exception as e:
#         logger.exception("extract_table_to_sheet failed: %s", e)
#         return {"status": "error", "error": str(e)}

# # ------------------------------------------------------------------------------
# # MCP runner
# # ------------------------------------------------------------------------------

# if __name__ == "__main__":
#     print("mcp_server_google.py starting")
#     if len(sys.argv) > 1 and sys.argv[1] == "dev":
#         mcp.run()
#     else:
#         mcp.run(transport="stdio")


# -------------- VERSION 4 --------------

# """
# servers/mcp_server_google.py

# Google MCP server exposing Google Sheets & Gmail tools, plus:
#  - extract_table_to_sheet (extracts markdown table -> sheet)
#  - reformat_table_markdown (LLM-driven): attempts to convert arbitrary text/HTML into a Markdown table

# Behavior notes:
#  - If no table is present after LLM fallback, no sheet is created.
#  - Uses ModelManager (modules.model_manager.ModelManager) for LLM calls.
# """

# import sys
# import asyncio
# import logging
# import re
# from typing import Any, Dict, List, Optional

# from mcp.server.fastmcp import FastMCP

# # Google helpers (blocking)
# from google_mcp_server import (
#     get_creds,
#     create_spreadsheet,
#     write_values_to_sheet,
#     make_file_public_anyone_with_link,
#     send_gmail_text,
# )

# # Model manager (LLM)
# from modules.model_manager import ModelManager

# logger = logging.getLogger("mcp_google")
# logging.basicConfig(level=logging.INFO)

# mcp = FastMCP("Google Suite")

# # initialize LLM model manager once for this module
# model = ModelManager()


# # ------------------------------------------------------------------------------
# # Core/atomic tools (unchanged behavior)
# # ------------------------------------------------------------------------------

# @mcp.tool()
# async def create_sheet(title: str) -> Dict[str, Any]:
#     """Create a Google Sheet with the given title."""
#     logger.info("Tool create_sheet called: title=%s", title)
#     creds = await asyncio.to_thread(get_creds)
#     return await asyncio.to_thread(create_spreadsheet, title, creds)


# @mcp.tool()
# async def write_rows(
#     spreadsheet_id: str, values: List[List[Any]], range_name: str = "Sheet1!A1"
# ) -> Dict[str, Any]:
#     """Write rows to a Google Sheet."""
#     logger.info(
#         "Tool write_rows called: spreadsheet_id=%s rows=%d",
#         spreadsheet_id,
#         len(values) if values else 0,
#     )
#     creds = await asyncio.to_thread(get_creds)
#     return await asyncio.to_thread(
#         write_values_to_sheet, spreadsheet_id, values, creds, range_name
#     )


# @mcp.tool()
# async def make_public(spreadsheet_id: str) -> Dict[str, Any]:
#     """Make the sheet accessible to anyone with the link."""
#     logger.info("Tool make_public called: spreadsheet_id=%s", spreadsheet_id)
#     creds = await asyncio.to_thread(get_creds)
#     return await asyncio.to_thread(make_file_public_anyone_with_link, spreadsheet_id, creds)


# @mcp.tool()
# async def send_sheet_email(
#     recipient: str, subject: str, body: str, sheet_url: Optional[str] = None
# ) -> Dict[str, Any]:
#     """Send an email via Gmail API, optionally including a sheet URL."""
#     logger.info("Tool send_sheet_email called: recipient=%s", recipient)
#     creds = await asyncio.to_thread(get_creds)
#     body_text = body + (f"\n\nSheet: {sheet_url}" if sheet_url else "")
#     return await asyncio.to_thread(send_gmail_text, recipient, subject, body_text, creds)


# # @mcp.tool()
# # async def create_and_send_sheet(query: str, markdown: str, recipient: str) -> Dict[str, Any]:
# #     """
# #     Legacy convenience tool — create a sheet, write markdown chunks, make public, and email link.
# #     """
# #     logger.info("Tool create_and_send_sheet called: query=%s recipient=%s", query, recipient)
# #     try:
# #         creds = await asyncio.to_thread(get_creds)
# #         title = f"Results for: {query[:40]}"
# #         create_resp = await asyncio.to_thread(create_spreadsheet, title, creds)
# #         spreadsheet_id = create_resp.get("spreadsheetId")
# #         spreadsheet_url = create_resp.get("spreadsheetUrl")
# #         if not spreadsheet_id or not spreadsheet_url:
# #             return {"status": "error", "error": "Failed to create spreadsheet"}

# #         from web_server import chunk_text_to_cells, SHEET_CELL_CHUNK
# #         chunks = chunk_text_to_cells(markdown or "", SHEET_CELL_CHUNK) or []

# #         values: List[List[Any]] = [["Query", query], ["Top URL", ""], [], ["Extracted markdown:"]]
# #         if not chunks:
# #             values.append(["No extracted markdown available."])
# #         else:
# #             for idx, c in enumerate(chunks, 1):
# #                 values.append([f"--- chunk {idx}/{len(chunks)} ---"])
# #                 values.append([c])

# #         await asyncio.to_thread(write_values_to_sheet, spreadsheet_id, values, creds, "Sheet1!A1")
# #         await asyncio.to_thread(make_file_public_anyone_with_link, spreadsheet_id, creds)

# #         subj = f"{title}"
# #         body = f"Hi,\n\nI've created the sheet for your query: {query}\n\nRegards"
# #         await asyncio.to_thread(send_gmail_text, recipient, subj, body, creds)

# #         return {"status": "ok", "spreadsheetUrl": spreadsheet_url}
# #     except Exception as e:
# #         logger.exception("create_and_send_sheet failed: %s", e)
# #         return {"status": "error", "error": str(e)}


# # ------------------------------------------------------------------------------
# # Markdown table parsing helper
# # ------------------------------------------------------------------------------
# def parse_markdown_tables(markdown: str) -> List[List[List[str]]]:
#     """
#     More tolerant Markdown table finder.

#     - Filters out image-only lines and stray noise.
#     - Accepts a header if it has >=2 non-empty pipe cells and a separator (|-like-) within next 2 non-empty lines.
#     - Collects following pipe-rows until a blank or non-pipe line.
#     - Pads uneven rows to header column count with empty strings.
#     """
#     if not markdown:
#         return []

#     # Pre-clean: remove obvious image-only lines and trim
#     lines = []
#     for ln in markdown.splitlines():
#         s = ln.rstrip()
#         # Skip lines that are only images / image + small noise
#         if re.match(r'^\s*!?\[.*\]\(.*\)\s*(\|.*)?$', s) and not '|' in s:
#             continue
#         # remove inline images that occupy full cell like " ![]() | " -> keep the rest
#         s = re.sub(r'!\[.*?\]\(.*?\)', '', s)
#         lines.append(s)

#     # collapse multiple blank lines (keep single)
#     cleaned = []
#     prev_blank = False
#     for ln in lines:
#         if ln.strip() == "":
#             if not prev_blank:
#                 cleaned.append("")
#             prev_blank = True
#         else:
#             cleaned.append(ln)
#             prev_blank = False

#     tables = []
#     i = 0
#     n = len(cleaned)
#     while i < n:
#         line = cleaned[i].strip()
#         # must contain '|' and at least two non-empty cells to be header-like
#         if "|" in line:
#             parts = [p.strip() for p in line.split("|")]
#             # remove empty leading/trailing if used leading/trailing pipe
#             if parts and parts[0] == "":
#                 parts = parts[1:]
#             if parts and parts[-1] == "":
#                 parts = parts[:-1]
#             nonempty_count = sum(1 for p in parts if p != "")
#             if nonempty_count >= 2:
#                 # look ahead 0..2 non-empty lines for a separator like |---|
#                 sep_found = False
#                 j = i + 1
#                 lines_seen = 0
#                 while j < n and lines_seen < 2:
#                     if cleaned[j].strip() == "":
#                         j += 1
#                         continue
#                     lines_seen += 1
#                     sep_line = cleaned[j].strip()
#                     if re.match(r'^[\|\s:-]+$', sep_line) and "-" in sep_line:
#                         sep_found = True
#                         break
#                     j += 1
#                 if sep_found:
#                     # collect table lines starting at i
#                     table_lines = [line]
#                     k = j + 1
#                     while k < n:
#                         cur = cleaned[k]
#                         if cur.strip() == "" or "|" not in cur:
#                             break
#                         table_lines.append(cur)
#                         k += 1
#                     # parse table lines
#                     # determine max columns from header
#                     header_parts = [p.strip() for p in table_lines[0].split("|")]
#                     if header_parts and header_parts[0] == "":
#                         header_parts = header_parts[1:]
#                     if header_parts and header_parts[-1] == "":
#                         header_parts = header_parts[:-1]
#                     col_count = max(1, len(header_parts))
#                     rows = []
#                     for tl in table_lines:
#                         if re.match(r'^[\|\s:-]+$', tl.strip()):
#                             continue
#                         row_parts = [p.strip() for p in tl.split("|")]
#                         if row_parts and row_parts[0] == "":
#                             row_parts = row_parts[1:]
#                         if row_parts and row_parts[-1] == "":
#                             row_parts = row_parts[:-1]
#                         # pad or trim
#                         if len(row_parts) < col_count:
#                             row_parts += [""] * (col_count - len(row_parts))
#                         elif len(row_parts) > col_count:
#                             row_parts = row_parts[:col_count]
#                         rows.append(row_parts)
#                     if rows:
#                         tables.append(rows)
#                     i = k
#                     continue
#         i += 1

#     return tables



# # ------------------------------------------------------------------------------
# # LLM-driven reformatter tool (uses ModelManager)
# # ------------------------------------------------------------------------------

# @mcp.tool()
# async def reformat_table_markdown(text: str, prefer_header: bool = True) -> Dict[str, Any]:
#     """
#     Uses the ModelManager to detect tabular data (HTML tables, space-separated blocks, bullet lists, plain lines)
#     and convert it into a clean Markdown table.

#     Returns:
#       {"status":"ok","markdown": "<markdown_table>"} on success (markdown_table contains one or more tables),
#       {"status":"error","error":"reason"} on failure.

#     The model is instructed to output ONLY valid Markdown table(s) or an explicit empty string if none found.
#     """
#     try:
#         if not text or not text.strip():
#             return {"status": "error", "error": "Input text empty."}

#         # Prompt: ask the model to produce a Markdown table, only the table(s) or an explicit empty string
#         prompt = (
#             "You are an assistant that converts webpage text / scraped content / HTML into clean Markdown tables.\n"
#             "Input may be HTML, plain text, or rough structured text. Your job is to RETURN ONLY a Markdown table\n"
#             "(or multiple Markdown tables separated by a blank line) that best represents any tabular data present.\n"
#             "If no tabular data can be directly produced, try extracting clear key:value pairs (like 'Founded: 1946', 'ISIN: INE018A01030')\n"
#             "and return them as a simple two-column Markdown table with header 'Key' and 'Value'. If you cannot reliably extract structured data, return an empty string.\n\n"
#             "Rules:\n"
#             "- Output only Markdown table(s). Do NOT add commentary, headings, or backticks.\n"
#             "- Use pipes (|) and a separator line with dashes (e.g. |---|---|) for each table.\n"
#             "- If headers can be inferred, include them. If not, use 'Key' and 'Value'.\n"
#             "- Avoid inventing facts. Only use data present in the input.\n"
#             "- Keep cells short and prefer a single cell value per column.\n\n"
#             "Now, convert the following input into Markdown tables (or a key/value table) or return empty if not possible:\n\n"
#             "INPUT:\n"
#             f"{text}\n\n"
#             "OUTPUT (only Markdown table or empty):"
#         )

#         # ModelManager.generate_text is async in your codebase
#         raw = await model.generate_text(prompt)
#         if raw is None:
#             return {"status": "error", "error": "LLM returned no output."}

#         md = raw.strip()
#         # If model returns nothing or only whitespace, treat as empty
#         if md == "" or md.lower() in ("none", "no", "n/a"):
#             return {"status": "error", "error": "LLM could not find tabular data."}

#         # Small safety: only keep output until two consecutive newlines after last table
#         # but we keep entire output; it should be markdown tables only by instruction.
#         return {"status": "ok", "markdown": md}
#     except Exception as e:
#         logger.exception("reformat_table_markdown failed: %s", e)
#         return {"status": "error", "error": str(e)}


# # ------------------------------------------------------------------------------
# # Extract table -> sheet tool (with LLM fallback)
# # ------------------------------------------------------------------------------

# @mcp.tool()
# async def extract_table_to_sheet(
#     title: Optional[str],
#     markdown: str,
#     table_index: int = 0,
#     recipient: Optional[str] = None,
#     llm_fallback: bool = True
# ) -> Dict[str, Any]:
#     """
#     Extracts the Nth markdown table (0-based) from `markdown`, writes it to a Google Sheet,
#     makes the sheet public, and optionally emails the sheet link to `recipient`.

#     Behavior:
#      - Parse markdown for table(s). If found, write the specified table and return status ok.
#      - If not found and llm_fallback=True, call reformat_table_markdown(text) to ask the LLM to produce a markdown table,
#        then retry extraction using the LLM-produced markdown.
#      - If still not found, return {"status":"error","error":"No markdown table found in the input."}

#     Returns:
#       - Success: {"status":"ok", "spreadsheetId":"...", "spreadsheetUrl":"...", "rows_written": <int>}
#       - Partial (sheet ok, email failed): {"status":"partial", ...}
#       - Error: {"status":"error", "error":"..."}
#     """
#     try:
#         title = (title or "Extracted Table")[:80]
#         # First attempt: parse as-is
#         tables = parse_markdown_tables(markdown)

#         # If no tables and llm fallback allowed, call the LLM reformatter
#         tried_llm = False
#         if not tables and llm_fallback:
#             tried_llm = True
#             logger.info("No markdown table found; invoking LLM reformatter as fallback.")
#             llm_resp = await reformat_table_markdown(markdown)
#             if llm_resp.get("status") == "ok":
#                 new_md = llm_resp.get("markdown", "")
#                 if new_md:
#                     # retry parsing with model-produced markdown
#                     tables = parse_markdown_tables(new_md)
#                     markdown = new_md  # update for debugging/tracing
#                 else:
#                     logger.info("LLM returned empty markdown (no table).")
#             else:
#                 logger.info("LLM reformatter returned error: %s", llm_resp.get("error"))

#         if not tables:
#             logger.warning("No table found in markdown — skipping sheet creation.")
#             return {"status": "error", "error": "No markdown table found in the input."}

#         if table_index < 0 or table_index >= len(tables):
#             return {"status": "error", "error": f"table_index {table_index} out of range (found {len(tables)} tables)."}

#         table = tables[table_index]
#         values: List[List[str]] = [[str(c) for c in row] for row in table]

#         creds = await asyncio.to_thread(get_creds)
#         create_resp = await asyncio.to_thread(create_spreadsheet, title, creds)
#         spreadsheet_id = create_resp.get("spreadsheetId")
#         spreadsheet_url = create_resp.get("spreadsheetUrl")
#         if not spreadsheet_id or not spreadsheet_url:
#             return {"status": "error", "error": "Failed to create spreadsheet."}

#         await asyncio.to_thread(write_values_to_sheet, spreadsheet_id, values, creds, "Sheet1!A1")
#         try:
#             await asyncio.to_thread(make_file_public_anyone_with_link, spreadsheet_id, creds)
#         except Exception as e:
#             logger.warning("make_public failed but sheet created: %s", e)

#         if recipient:
#             subj = f"{title}"
#             body_text = f"Hi,\n\nI've created a sheet with the extracted table: {spreadsheet_url}\n\nRegards"
#             try:
#                 await asyncio.to_thread(send_gmail_text, recipient, subj, body_text, creds)
#             except Exception as e:
#                 logger.warning("Email send failed: %s", e)
#                 return {
#                     "status": "partial",
#                     "spreadsheetId": spreadsheet_id,
#                     "spreadsheetUrl": spreadsheet_url,
#                     "rows_written": len(values),
#                     "error": f"email failed: {e}",
#                 }

#         return {
#             "status": "ok",
#             "spreadsheetId": spreadsheet_id,
#             "spreadsheetUrl": spreadsheet_url,
#             "rows_written": len(values),
#             "used_llm_fallback": tried_llm,
#         }

#     except Exception as e:
#         logger.exception("extract_table_to_sheet failed: %s", e)
#         return {"status": "error", "error": str(e)}


# # ------------------------------------------------------------------------------
# # MCP runner
# # ------------------------------------------------------------------------------

# if __name__ == "__main__":
#     print("mcp_server_google.py starting")
#     if len(sys.argv) > 1 and sys.argv[1] == "dev":
#         mcp.run()
#     else:
#         mcp.run(transport="stdio")




# ## -- ------------- VERSION 5:
# # servers/mcp_server_google.py
# """
# Google MCP server exposing atomic Google Sheets & Gmail tools plus:
#  - reformat_table_markdown (LLM-driven conversion)
#  - extract_table_to_sheet (parses markdown table or uses LLM fallback)
#  - create_sheet, write_rows, make_public, send_sheet_email (atomic tools)

# Note: create_and_send_sheet is deprecated and returns an explicit error stub.
# """
# import sys
# import asyncio
# import logging
# import re
# from typing import Any, Dict, List, Optional

# from mcp.server.fastmcp import FastMCP

# # Google helpers (blocking)
# from google_mcp_server import (
#     get_creds,
#     create_spreadsheet,
#     write_values_to_sheet,
#     make_file_public_anyone_with_link,
#     send_gmail_text,
# )

# # Model manager (LLM)
# from modules.model_manager import ModelManager

# logger = logging.getLogger("mcp_google")
# logging.basicConfig(level=logging.INFO)

# mcp = FastMCP("Google Suite")
# model = ModelManager()


# # ------------------ atomic Google tools ------------------

# @mcp.tool()
# async def create_sheet(title: str) -> Dict[str, Any]:
#     creds = await asyncio.to_thread(get_creds)
#     resp = await asyncio.to_thread(create_spreadsheet, title, creds)
#     return resp


# @mcp.tool()
# async def write_rows(spreadsheet_id: str, values: List[List[Any]], range_name: str = "Sheet1!A1") -> Dict[str, Any]:
#     creds = await asyncio.to_thread(get_creds)
#     resp = await asyncio.to_thread(write_values_to_sheet, spreadsheet_id, values, creds, range_name)
#     return resp


# @mcp.tool()
# async def make_public(spreadsheet_id: str) -> Dict[str, Any]:
#     creds = await asyncio.to_thread(get_creds)
#     resp = await asyncio.to_thread(make_file_public_anyone_with_link, spreadsheet_id, creds)
#     return resp


# @mcp.tool()
# async def send_sheet_email(recipient: str, subject: str, body: str, sheet_url: Optional[str] = None) -> Dict[str, Any]:
#     creds = await asyncio.to_thread(get_creds)
#     body_text = body + (f"\n\nSheet: {sheet_url}" if sheet_url else "")
#     resp = await asyncio.to_thread(send_gmail_text, recipient, subject, body_text, creds)
#     return resp


# # Deprecated convenience: replace with stub to force atomic usage
# @mcp.tool()
# async def create_and_send_sheet(*args, **kwargs) -> Dict[str, Any]:
#     return {
#         "status": "error",
#         "error": "create_and_send_sheet is deprecated. Use atomic tools: create_sheet -> write_rows -> make_public -> send_sheet_email"
#     }


# # ------------------ markdown table parsing (tolerant) ------------------

# def parse_markdown_tables(markdown: str) -> List[List[List[str]]]:
#     """
#     Tolerant markdown table finder: returns list of tables, each table is list of rows (list[str]).
#     """
#     if not markdown:
#         return []

#     # cleanup: remove image-only lines and inline images
#     lines = []
#     for ln in markdown.splitlines():
#         s = ln.rstrip()
#         if re.match(r'^\s*!?\[.*\]\(.*\)\s*$', s):
#             continue
#         s = re.sub(r'!\[.*?\]\(.*?\)', '', s)
#         lines.append(s)

#     # collapse multiple blank lines
#     cleaned = []
#     prev_blank = False
#     for ln in lines:
#         if ln.strip() == "":
#             if not prev_blank:
#                 cleaned.append("")
#             prev_blank = True
#         else:
#             cleaned.append(ln)
#             prev_blank = False

#     tables = []
#     i = 0
#     n = len(cleaned)
#     while i < n:
#         line = cleaned[i].strip()
#         if "|" in line:
#             parts = [p.strip() for p in line.split("|")]
#             if parts and parts[0] == "":
#                 parts = parts[1:]
#             if parts and parts[-1] == "":
#                 parts = parts[:-1]
#             nonempty_count = sum(1 for p in parts if p != "")
#             if nonempty_count >= 1:
#                 # look ahead for separator in next 0..2 non-empty lines
#                 sep_found = False
#                 j = i + 1
#                 lines_seen = 0
#                 while j < n and lines_seen < 2:
#                     if cleaned[j].strip() == "":
#                         j += 1
#                         continue
#                     lines_seen += 1
#                     if re.match(r'^[\|\s:-]+$', cleaned[j].strip()) and "-" in cleaned[j]:
#                         sep_found = True
#                         break
#                     j += 1
#                 if sep_found:
#                     # collect table lines from i..k
#                     table_lines = [cleaned[i]]
#                     k = j + 1
#                     while k < n:
#                         cur = cleaned[k]
#                         if cur.strip() == "" or "|" not in cur:
#                             break
#                         table_lines.append(cur)
#                         k += 1
#                     # parse rows with padding/trimming
#                     header_parts = [p.strip() for p in table_lines[0].split("|")]
#                     if header_parts and header_parts[0] == "":
#                         header_parts = header_parts[1:]
#                     if header_parts and header_parts[-1] == "":
#                         header_parts = header_parts[:-1]
#                     col_count = max(1, len(header_parts))
#                     rows = []
#                     for tl in table_lines:
#                         if re.match(r'^[\|\s:-]+$', tl.strip()):
#                             continue
#                         row_parts = [p.strip() for p in tl.split("|")]
#                         if row_parts and row_parts[0] == "":
#                             row_parts = row_parts[1:]
#                         if row_parts and row_parts[-1] == "":
#                             row_parts = row_parts[:-1]
#                         if len(row_parts) < col_count:
#                             row_parts += [""] * (col_count - len(row_parts))
#                         elif len(row_parts) > col_count:
#                             row_parts = row_parts[:col_count]
#                         rows.append(row_parts)
#                     if rows:
#                         tables.append(rows)
#                     i = k
#                     continue
#         i += 1
#     return tables


# # ------------------ LLM reformatter (ModelManager) ------------------

# @mcp.tool()
# async def reformat_table_markdown(text: str) -> Dict[str, Any]:
#     """
#     Use the ModelManager to convert messy text/HTML into a Markdown table.
#     Returns {"status":"ok","markdown": "..."} or {"status":"error", "error": "..."}
#     """
#     try:
#         if not text or not text.strip():
#             return {"status": "error", "error": "empty input"}

#         prompt = (
#             "You are an assistant that converts webpage text / scraped content / HTML into clean Markdown tables.\n"
#             "Input may be HTML, plain text, or rough structured text. RETURN ONLY a Markdown table\n"
#             "(or multiple Markdown tables separated by a blank line) that best represents any tabular data present.\n"
#             "If no tabular data can be directly produced, try extracting clear key:value pairs and return them as a simple two-column\n"
#             "Markdown table with header 'Key' and 'Value'. If you cannot reliably extract structured data, return an empty string.\n\n"
#             "Rules:\n"
#             "- Output only Markdown table(s). Do NOT add commentary, headings, or backticks.\n"
#             "- Use pipes (|) and a separator line with dashes (e.g. |---|---|) for each table.\n"
#             "- Avoid inventing facts. Only use data present in the input.\n\n"
#             "INPUT:\n"
#             f"{text}\n\n"
#             "OUTPUT (only Markdown table or empty):"
#         )

#         raw = await model.generate_text(prompt)
#         if raw is None:
#             return {"status": "error", "error": "LLM returned nothing"}
#         md = raw.strip()
#         if md == "" or md.lower() in ("none", "no", "n/a"):
#             return {"status": "error", "error": "LLM could not produce markdown table"}
#         return {"status": "ok", "markdown": md}
#     except Exception as e:
#         logger.exception("reformat_table_markdown failed: %s", e)
#         return {"status": "error", "error": str(e)}


# # ------------------ extract_table_to_sheet tool (with fallback) ------------------

# @mcp.tool()
# async def extract_table_to_sheet(
#     title: Optional[str],
#     markdown: str,
#     table_index: int = 0,
#     recipient: Optional[str] = None,
#     llm_fallback: bool = True
# ) -> Dict[str, Any]:
#     """
#     Extract Nth markdown table from markdown (or use LLM fallback), create sheet, write rows, make public,
#     optionally email recipient. Returns detailed status.
#     """
#     try:
#         if not markdown:
#             return {"status": "error", "error": "Empty markdown provided. Use search_and_extract or extract_tables_from_url_tool first."}

#         tried_llm = False
#         tables = parse_markdown_tables(markdown)

#         if not tables and llm_fallback:
#             tried_llm = True
#             logger.info("No markdown table found — calling LLM reformatter")
#             llm_resp = await reformat_table_markdown(markdown)
#             if llm_resp.get("status") == "ok":
#                 md2 = llm_resp.get("markdown", "")
#                 tables = parse_markdown_tables(md2)
#                 markdown = md2  # update for traceability

#         if not tables:
#             return {"status": "error", "error": "No markdown table found in the input."}

#         if table_index < 0 or table_index >= len(tables):
#             return {"status": "error", "error": f"table_index {table_index} out of range (found {len(tables)} tables)."}

#         table = tables[table_index]
#         values = [[str(c) for c in row] for row in table]

#         creds = await asyncio.to_thread(get_creds)
#         sheet_title = (title or "Extracted Table")[:80]
#         create_resp = await asyncio.to_thread(create_spreadsheet, sheet_title, creds)
#         spreadsheet_id = create_resp.get("spreadsheetId")
#         spreadsheet_url = create_resp.get("spreadsheetUrl")
#         if not spreadsheet_id or not spreadsheet_url:
#             return {"status": "error", "error": "Failed to create spreadsheet."}

#         await asyncio.to_thread(write_values_to_sheet, spreadsheet_id, values, creds, "Sheet1!A1")
#         try:
#             await asyncio.to_thread(make_file_public_anyone_with_link, spreadsheet_id, creds)
#         except Exception as e:
#             logger.warning("make_public failed: %s", e)

#         if recipient:
#             subj = sheet_title
#             body_text = f"Hi,\n\nI've created a sheet with the extracted table: {spreadsheet_url}\n\nRegards"
#             try:
#                 await asyncio.to_thread(send_gmail_text, recipient, subj, body_text, creds)
#             except Exception as e:
#                 logger.warning("send_sheet_email failed: %s", e)
#                 return {
#                     "status": "partial",
#                     "spreadsheetId": spreadsheet_id,
#                     "spreadsheetUrl": spreadsheet_url,
#                     "rows_written": len(values),
#                     "error": f"email failed: {e}",
#                     "used_llm_fallback": tried_llm,
#                 }

#         return {
#             "status": "ok",
#             "spreadsheetId": spreadsheet_id,
#             "spreadsheetUrl": spreadsheet_url,
#             "rows_written": len(values),
#             "used_llm_fallback": tried_llm,
#         }

#     except Exception as e:
#         logger.exception("extract_table_to_sheet failed: %s", e)
#         return {"status": "error", "error": str(e)}

# # Add these imports at the top of servers/mcp_server_google.py if not already present:
# import httpx
# from bs4 import BeautifulSoup

# # Then paste this tool function into the file (inside the module, where other @mcp.tool() functions are defined):

# @mcp.tool()
# async def extract_table_from_url_and_sheet(
#     url: str,
#     table_number: int = 1,
#     title: Optional[str] = None,
#     recipient: Optional[str] = None,
#     timeout: float = 20.0
# ) -> Dict[str, Any]:
#     """
#     Convenience wrapper: fetch URL, extract HTML tables, pick Nth table (1-based),
#     create Google Sheet, write the table rows, make it public, optionally email recipient.
#     Returns status dict: {status, spreadsheetId, spreadsheetUrl, rows_written, error?}
#     """
#     try:
#         if not url or not url.strip():
#             return {"status": "error", "error": "Empty url provided."}

#         # fetch page
#         async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
#             resp = await client.get(url, headers={"User-Agent": "Mozilla/5.0"})
#             resp.raise_for_status()
#             html = resp.text

#         soup = BeautifulSoup(html, "html.parser")

#         # gather all <table> tags and convert to row lists
#         def html_table_to_rows_local(table_tag):
#             rows = []
#             for tr in table_tag.find_all("tr"):
#                 cells = []
#                 for cell in tr.find_all(["th", "td"]):
#                     text = " ".join(cell.get_text(separator=" ", strip=True).split())
#                     cells.append(text)
#                 if any(c != "" for c in cells):
#                     rows.append(cells)
#             return rows

#         candidate_tables = []
#         for t in soup.find_all("table"):
#             rows = html_table_to_rows_local(t)
#             if rows:
#                 candidate_tables.append(rows)

#         if not candidate_tables:
#             return {"status": "error", "error": "No HTML tables found at URL."}

#         # table_number is 1-based
#         idx = max(1, table_number) - 1
#         if idx >= len(candidate_tables):
#             return {"status": "error", "error": f"table_number {table_number} out of range (found {len(candidate_tables)} tables)."}

#         table = candidate_tables[idx]
#         max_cols = max((len(r) for r in table), default=0)
#         values = []
#         for r in table:
#             if len(r) < max_cols:
#                 r = r + [""] * (max_cols - len(r))
#             else:
#                 r = r[:max_cols]
#             values.append([str(c) for c in r])

#         # create sheet + write rows + make public
#         creds = await asyncio.to_thread(get_creds)
#         sheet_title = (title or f"Table from {url}")[:80]
#         create_resp = await asyncio.to_thread(create_spreadsheet, sheet_title, creds)
#         spreadsheet_id = create_resp.get("spreadsheetId")
#         spreadsheet_url = create_resp.get("spreadsheetUrl")
#         if not spreadsheet_id or not spreadsheet_url:
#             return {"status": "error", "error": "Failed to create spreadsheet."}

#         await asyncio.to_thread(write_values_to_sheet, spreadsheet_id, values, creds, "Sheet1!A1")
#         try:
#             await asyncio.to_thread(make_file_public_anyone_with_link, spreadsheet_id, creds)
#         except Exception as e:
#             # Non-fatal; continue but report warning
#             logger.warning("make_file_public_anyone_with_link failed: %s", e)

#         if recipient:
#             subj = sheet_title
#             body = f"Hi,\n\nI extracted a table from {url} and saved it here:\n\n{spreadsheet_url}\n\nRegards"
#             try:
#                 await asyncio.to_thread(send_gmail_text, recipient, subj, body, creds)
#             except Exception as e:
#                 logger.warning("send_gmail_text failed: %s", e)
#                 return {
#                     "status": "partial",
#                     "spreadsheetId": spreadsheet_id,
#                     "spreadsheetUrl": spreadsheet_url,
#                     "rows_written": len(values),
#                     "error": f"email failed: {e}",
#                 }

#         return {"status": "ok", "spreadsheetId": spreadsheet_id, "spreadsheetUrl": spreadsheet_url, "rows_written": len(values)}
#     except Exception as e:
#         logger.exception("extract_table_from_url_and_sheet failed: %s", e)
#         return {"status": "error", "error": str(e)}

# # --- Add this tool into servers/mcp_server_google.py ---

# import math
# from typing import Any, Dict, List, Optional

# SHEET_CELL_CHUNK = 6000  # max characters per cell (tune as needed)

# def chunk_text_to_cells(text: str, chunk_size: int = SHEET_CELL_CHUNK) -> List[str]:
#     """Naive chunker: splits text into chunks <= chunk_size on paragraph/newline boundaries when possible."""
#     if not text:
#         return []
#     paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
#     chunks: List[str] = []
#     cur = ""
#     for p in paragraphs:
#         if len(p) > chunk_size:
#             # long paragraph: split by sentences approximately
#             start = 0
#             while start < len(p):
#                 end = min(len(p), start + chunk_size)
#                 chunks.append(p[start:end].strip())
#                 start = end
#             continue
#         if len(cur) + len(p) + 2 <= chunk_size:
#             cur = (cur + "\n\n" + p).strip() if cur else p
#         else:
#             if cur:
#                 chunks.append(cur)
#             cur = p
#     if cur:
#         chunks.append(cur)
#     # final safety: ensure none exceed chunk_size
#     out = []
#     for c in chunks:
#         if len(c) <= chunk_size:
#             out.append(c)
#         else:
#             # forced split
#             for i in range(0, len(c), chunk_size):
#                 out.append(c[i:i+chunk_size])
#     return out


# @mcp.tool()
# async def create_sheet_from_text_and_send(
#     query: Optional[str] = None,
#     text: Optional[str] = None,
#     chunks: Optional[List[str]] = None,
#     title: Optional[str] = None,
#     recipient: Optional[str] = None,
#     make_public_flag: bool = True
# ) -> Dict[str, Any]:
#     """
#     Convenience tool:
#     - Accepts either `text` (string) or `chunks` (list of strings).
#     - Creates a Google Sheet, writes the text/chunks, optionally makes it public and emails `recipient`.
#     Returns a dict with status and spreadsheet URL/ID.
#     """
#     try:
#         # choose source
#         used = "none"
#         if chunks and isinstance(chunks, list) and len(chunks) > 0:
#             source_chunks = [str(c) for c in chunks]
#             used = "chunks"
#         elif text and isinstance(text, str) and text.strip():
#             source_chunks = chunk_text_to_cells(text.strip(), SHEET_CELL_CHUNK)
#             used = "text"
#         else:
#             return {"status": "error", "error": "No text or chunks provided."}

#         # prepare title
#         sheet_title = (title or (f"Results for: {query[:40]}" if query else "Results"))[:80]

#         # Build values: header rows + chunk rows
#         values: List[List[Any]] = [["Query", query or ""] , [], ["Extracted content (chunks below):"], []]
#         for idx, c in enumerate(source_chunks, start=1):
#             values.append([f"--- chunk {idx}/{len(source_chunks)} ---"])
#             values.append([c])

#         # Create sheet and write rows (blocking google helpers on thread)
#         creds = await asyncio.to_thread(get_creds)
#         create_resp = await asyncio.to_thread(create_spreadsheet, sheet_title, creds)
#         spreadsheet_id = create_resp.get("spreadsheetId")
#         spreadsheet_url = create_resp.get("spreadsheetUrl")
#         if not spreadsheet_id or not spreadsheet_url:
#             return {"status": "error", "error": "Failed to create spreadsheet."}

#         await asyncio.to_thread(write_values_to_sheet, spreadsheet_id, values, creds, "Sheet1!A1")

#         if make_public_flag:
#             try:
#                 await asyncio.to_thread(make_file_public_anyone_with_link, spreadsheet_id, creds)
#             except Exception as e:
#                 # non-fatal: proceed but record warning
#                 logger = logging.getLogger("mcp_google")
#                 logger.warning("make_file_public_anyone_with_link failed: %s", e)

#         if recipient:
#             subj = sheet_title
#             body = f"Hi,\n\nI created a sheet for your query: {query or sheet_title}\n\nLink: {spreadsheet_url}\n\nRegards"
#             try:
#                 await asyncio.to_thread(send_gmail_text, recipient, subj, body, creds)
#             except Exception as e:
#                 logger = logging.getLogger("mcp_google")
#                 logger.warning("send_gmail_text failed: %s", e)
#                 # still return success but mark partial
#                 return {
#                     "status": "partial",
#                     "spreadsheetId": spreadsheet_id,
#                     "spreadsheetUrl": spreadsheet_url,
#                     "rows_written": len(values),
#                     "used_chunks_source": used,
#                     "error": f"email failed: {e}"
#                 }

#         return {
#             "status": "ok",
#             "spreadsheetId": spreadsheet_id,
#             "spreadsheetUrl": spreadsheet_url,
#             "rows_written": len(values),
#             "used_chunks_source": used
#         }

#     except Exception as e:
#         logger = logging.getLogger("mcp_google")
#         logger.exception("create_sheet_from_text_and_send failed: %s", e)
#         return {"status": "error", "error": str(e)}



# # ------------------ runner ----------------
# if __name__ == "__main__":
#     print("mcp_server_google.py starting")
#     if len(sys.argv) > 1 and sys.argv[1] == "dev":
#         mcp.run()
#     else:
#         mcp.run(transport="stdio")


# servers/mcp_server_google.py
import sys
import asyncio
import logging
import re
from typing import Any, Dict, List, Optional

from mcp.server.fastmcp import FastMCP

# Google helpers (blocking)
from google_mcp_server import (
    get_creds,
    create_spreadsheet,
    write_values_to_sheet,
    make_file_public_anyone_with_link,
    send_gmail_text,
)

logger = logging.getLogger("mcp_google")
logging.basicConfig(level=logging.INFO)

mcp = FastMCP("Google Suite")


# ------------------ atomic Google tools ------------------

# @mcp.tool()
# async def create_sheet(title: str) -> Dict[str, Any]:
#     creds = await asyncio.to_thread(get_creds)
#     resp = await asyncio.to_thread(create_spreadsheet, title, creds)
#     return resp


# @mcp.tool()
# async def write_rows(spreadsheet_id: str, values: List[List[Any]], range_name: str = "Sheet1!A1") -> Dict[str, Any]:
#     creds = await asyncio.to_thread(get_creds)
#     resp = await asyncio.to_thread(write_values_to_sheet, spreadsheet_id, values, creds, range_name)
#     return resp


# @mcp.tool()
# async def make_sheet_public(spreadsheet_id: str) -> Dict[str, Any]:
#     creds = await asyncio.to_thread(get_creds)
#     resp = await asyncio.to_thread(make_file_public_anyone_with_link, spreadsheet_id, creds)
#     return resp

@mcp.tool()
def create_and_publish_sheet(
    title: str,
    values: List[List[Any]],
    range_name: str = "Sheet1!A1",
    make_public: bool = True,
) -> Dict[str, Any]:
    """
    Create a Google Sheet, write data, and optionally make it public.

    Args:
        title: The title of the new Google Sheet
        values: A list of lists representing rows to write into the sheet
        range_name: The A1 range where the data should be written (default: "Sheet1!A1")
        make_public: Whether to make the sheet viewable by anyone with the link (default: True)

    Returns:
        A dictionary containing:
            - spreadsheet_id: The ID of the created Google Sheet
            - spreadsheet_url: The full URL of the created sheet
            - create_response: Raw API response from the sheet creation step
            - write_response: Raw API response from writing data
            - public_response: Raw API response from making the sheet public (if enabled)
            - error: Error message, if an exception occurred

    Raises:
        ValueError: If the Google Sheets API response does not include a spreadsheet ID
        Exception: For any unexpected errors during creation, writing, or permission update
    """

    result: Dict[str, Any] = {}

    try:
        # Step 1: Get credentials
        creds = get_creds()

        # Step 2: Create the spreadsheet
        create_resp = create_spreadsheet(title, creds)
        spreadsheet_id = (
            create_resp.get("spreadsheetId")
            or create_resp.get("id")
            or create_resp.get("sheetId")
        )
        spreadsheet_url = create_resp.get("spreadsheetUrl") or f"https://docs.google.com/spreadsheets/d/{spreadsheet_id}"

        result["spreadsheet_id"] = spreadsheet_id
        result["spreadsheet_url"] = spreadsheet_url
        result["create_response"] = create_resp

        if not spreadsheet_id:
            raise ValueError("create_spreadsheet did not return a spreadsheet ID")

        # Step 3: Write the provided values
        write_resp = write_values_to_sheet(spreadsheet_id, values, creds, range_name)
        result["write_response"] = write_resp

        # Step 4: Optionally make the sheet public
        if make_public:
            public_resp = make_file_public_anyone_with_link(spreadsheet_id, creds)
            result["public_response"] = public_resp

        return result

    except Exception as e:
        result["error"] = str(e)
        return result


@mcp.tool()
async def send_email(to: str, subject: str, body_text: str, sender: str = "me") -> Dict[str, Any]:
    """
    Send an email using the Gmail API.

    Args:
        to: The recipient email address
        subject: The subject line of the email
        body_text: The plain text body content of the email
        sender: The sender email address (default: "me" — uses the authenticated account)

    Returns:
        A dictionary containing the Gmail API response, including:
            - id: The unique ID of the sent message
            - threadId: The ID of the thread containing the message
            - labelIds: Gmail labels applied to the message
            - other metadata fields returned by the API

    Raises:
        Exception: If sending the email fails due to invalid credentials, network issues, or API errors
    """
    creds = await asyncio.to_thread(get_creds)
    resp = await asyncio.to_thread(send_gmail_text, to, subject, body_text, creds, sender)
    return resp

# # Keep the convenient, single-call "paste anything" tool (recommended)
# import math
# from typing import Any as AnyType
# SHEET_CELL_CHUNK = 6000  # max characters per cell (tune as needed)

# def chunk_text_to_cells(text: str, chunk_size: int = SHEET_CELL_CHUNK) -> List[str]:
#     if not text:
#         return []
#     paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
#     chunks: List[str] = []
#     cur = ""
#     for p in paragraphs:
#         if len(p) > chunk_size:
#             start = 0
#             while start < len(p):
#                 end = min(len(p), start + chunk_size)
#                 chunks.append(p[start:end].strip())
#                 start = end
#             continue
#         if len(cur) + len(p) + 2 <= chunk_size:
#             cur = (cur + "\n\n" + p).strip() if cur else p
#         else:
#             if cur:
#                 chunks.append(cur)
#             cur = p
#     if cur:
#         chunks.append(cur)
#     out = []
#     for c in chunks:
#         if len(c) <= chunk_size:
#             out.append(c)
#         else:
#             for i in range(0, len(c), chunk_size):
#                 out.append(c[i:i+chunk_size])
#     return out


# @mcp.tool()
# async def create_sheet_from_text_and_send(
#     query: Optional[str] = None,
#     text: Optional[str] = None,
#     chunks: Optional[List[str]] = None,
#     title: Optional[str] = None,
#     recipient: Optional[str] = None,
#     make_public_flag: bool = True
# ) -> Dict[str, Any]:
#     try:
#         used = "none"
#         if chunks and isinstance(chunks, list) and len(chunks) > 0:
#             source_chunks = [str(c) for c in chunks]
#             used = "chunks"
#         elif text and isinstance(text, str) and text.strip():
#             source_chunks = chunk_text_to_cells(text.strip(), SHEET_CELL_CHUNK)
#             used = "text"
#         else:
#             return {"status": "error", "error": "No text or chunks provided."}

#         sheet_title = (title or (f"Results for: {query[:40]}" if query else "Results"))[:80]

#         values: List[List[Any]] = [["Query", query or ""] , [], ["Extracted content (chunks below):"], []]
#         for idx, c in enumerate(source_chunks, start=1):
#             values.append([f"--- chunk {idx}/{len(source_chunks)} ---"])
#             values.append([c])

#         creds = await asyncio.to_thread(get_creds)
#         create_resp = await asyncio.to_thread(create_spreadsheet, sheet_title, creds)
#         spreadsheet_id = create_resp.get("spreadsheetId")
#         spreadsheet_url = create_resp.get("spreadsheetUrl")
#         if not spreadsheet_id or not spreadsheet_url:
#             return {"status": "error", "error": "Failed to create spreadsheet."}

#         await asyncio.to_thread(write_values_to_sheet, spreadsheet_id, values, creds, "Sheet1!A1")

#         if make_public_flag:
#             try:
#                 await asyncio.to_thread(make_file_public_anyone_with_link, spreadsheet_id, creds)
#             except Exception as e:
#                 logger.warning("make_file_public_anyone_with_link failed: %s", e)

#         if recipient:
#             subj = sheet_title
#             body = f"Hi,\n\nI created a sheet for your query: {query or sheet_title}\n\nLink: {spreadsheet_url}\n\nRegards"
#             try:
#                 await asyncio.to_thread(send_gmail_text, recipient, subj, body, creds)
#             except Exception as e:
#                 logger.warning("send_gmail_text failed: %s", e)
#                 return {
#                     "status": "partial",
#                     "spreadsheetId": spreadsheet_id,
#                     "spreadsheetUrl": spreadsheet_url,
#                     "rows_written": len(values),
#                     "used_chunks_source": used,
#                     "error": f"email failed: {e}"
#                 }

#         return {
#             "status": "ok",
#             "spreadsheetId": spreadsheet_id,
#             "spreadsheetUrl": spreadsheet_url,
#             "rows_written": len(values),
#             "used_chunks_source": used
#         }

#     except Exception as e:
#         logger.exception("create_sheet_from_text_and_send failed: %s", e)
#         return {"status": "error", "error": str(e)}


# ------------------ comment-out advanced table tools ------------------
# (If you want to re-enable later, remove the triple-quotes and restart MCP)
"""
# ------------------ markdown table parsing (tolerant) ------------------
def parse_markdown_tables(markdown: str) -> List[List[List[str]]]:
    ...  # original implementation (commented out)
    
# ------------------ LLM reformatter (ModelManager) ------------------
from modules.model_manager import ModelManager
model = ModelManager()

@mcp.tool()
async def reformat_table_markdown(text: str) -> Dict[str, Any]:
    ...  # original implementation (commented out)

# ------------------ extract_table_to_sheet tool (with fallback) ------------------
@mcp.tool()
async def extract_table_to_sheet(title: Optional[str], markdown: str, table_index: int = 0, recipient: Optional[str] = None, llm_fallback: bool = True) -> Dict[str, Any]:
    ...  # original implementation (commented out)

# ------------------ URL->table wrapper ------------------
import httpx
from bs4 import BeautifulSoup

@mcp.tool()
async def extract_table_from_url_and_sheet(url: str, table_number: int = 1, title: Optional[str] = None, recipient: Optional[str] = None, timeout: float = 20.0) -> Dict[str, Any]:
    ...  # original implementation (commented out)
"""

# ------------------ runner ----------------
if __name__ == "__main__":
    print("mcp_server_google.py starting")
    if len(sys.argv) > 1 and sys.argv[1] == "dev":
        mcp.run()
    else:
        mcp.run(transport="stdio")

