# MCP Agent — Web + Google automation with Telegram interface

An asynchronous agent that uses **MCP servers** for modular tooling (web search, extraction, Google Sheets & Gmail), orchestrated by an agent loop and exposed to users via a **Telegram bot**.

This repository contains:
- `agent.py` — The agent entrypoint / orchestrator (also callable programmatically).
- `servers/mcp_server_search.py` — MCP server exposing web search + extraction tools.
- `servers/mcp_server_google.py` — MCP server exposing Google Sheets & Gmail tools.
- `google_mcp_server.py` — Blocking Google helpers (Sheets, Drive, Gmail).
- `web_server.py` — Web scraping + Trafilatura extraction utilities and orchestrator.
- `telegram_watcher.py` — Telegram bot integration to submit natural-language requests to the agent.
- `modules/`, `core/` — Agent internals (perception, planning, model manager, MCP session code).
- `config/` — Profiles, server configs and other runtime settings.

---

## Quick overview

Flow:

```
Telegram -> telegram_watcher.py -> agent.run_agent(user_input) -> AgentLoop ->
  Perception -> Planner -> Calls MCP tools via MultiMCP ->
    MCP servers (search, google) implement small tools -> perform actions (search, extract, create sheet, email)
Result returned to agent -> Telegram message to user
```

Key design goals:
- Modular tools exposed as MCP "tools" (easy to add/replace).
- Agent planning via LLM (ModelManager).
- Non-blocking Telegram bot that schedules agent runs as background tasks.
- Google operations executed in threads (to handle blocking OAuth client library).

---

## Requirements

- Python 3.11+
- `pip install -r requirements.txt` (project contains required libs; ensure you update for your environment)
- Google OAuth `client_secret.json` and permission token (first run will prompt for OAuth if token absent)

---

## Environment variables (create `.env`)

```env
# Telegram
TELEGRAM_TOKEN=xxx

# Google (matching google_mcp_server.py expectations)
GOOGLE_CLIENT_SECRET=client_secret.json

# Optional
AGENT_TIMEOUT=120
DEFAULT_RECIPIENT_EMAIL=you@example.com
```

> Keep `client_secret.json` and `.env` out of version control.

---

## How to run (development)

1. Install deps and activate virtualenv:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

2. Start MCP servers (each in its own terminal). Use `dev` mode to run locally without stdio transport if desired:

```bash
# from repo root
python servers/mcp_server_search.py dev
python servers/mcp_server_google.py dev
```

`dev` runs the MCP servers in-process (FastMCP dev mode). For production you can run without `dev` to use stdio transport or another transport.

3. Start the Telegram bot:

```bash
python telegram_watcher.py
```

4. Send a natural-language prompt to your bot, for example:

```
Insert current F1 standings in a google sheets file and send the link to ytscientist.krishna@gmail.com
```

The bot will acknowledge the request, run the agent (calling MCP tools), and reply with the result (sheet link / status).

---

## Developer notes & tips

- **Agent callable API**: `agent.run_agent(user_input: str)` — this is the programmatic entrypoint used by the Telegram handler.
- **Atomic Google tools**: The Google MCP server exposes atomic operations (`create_sheet`, `write_rows`, `make_public`, `send_sheet_email`) and a convenience tool `create_sheet_from_text_and_send` for simpler flows. Prefer atomic tools for clearer traces and retries.
- **Markdown vs HTML tables**: The pipeline supports:
  - direct markdown extraction via Trafilatura,
  - LLM-driven reformatting to produce markdown tables if necessary,
  - HTML table extraction from a URL (tool `extract_table_from_url_and_sheet`).
- **JSON-safe tool arguments**: Avoid pipes (`|`) in arguments when sending through the planner — tool calls are parsed; prefer JSON-safe values (strings, lists).
- **Allowlist**: Consider adding a simple allowlist (Telegram user IDs) in `telegram_watcher.py` to prevent unauthorized usage.
- **Timeouts**: `AGENT_TIMEOUT` defines how long the Telegram helper waits for the agent result. Increase it for longer MCP tasks.
- **Testing**: Run MCP servers first, then the bot. Logs are critical — set `logging.basicConfig(level=logging.INFO)` or `DEBUG` during development.

---

## Troubleshooting

- **Trafilatura extraction empty**: Trafilatura may not extract media-heavy or JS-rendered pages. Fallback uses `httpx` + trafilatura.extract(html). If still empty, consider LLM reformatter or HTML table extraction.
- **Google OAuth**: First run may open a browser to authorize. If running on headless server, pre-create `token.json` locally and copy it to the server.
- **Tool parsing errors**: Planner outputs should use JSON-safe arguments. If you see `Invalid parameter` or parsing failures, the planner likely emitted a function call with raw pipes or unescaped characters.
- **Embedding errors**: If your modules call an embeddings endpoint (local service), ensure it is running. Example error: `404 Client Error: Not Found for url: http://localhost:11434/api/embeddings` — start your embeddings server or mock it in dev.

---

## Useful commands

- Run agent locally (no Telegram):
```bash
python agent.py "Insert current f1 standings in a google sheets file and send the link to you@example.com"
```

- Run search MCP server only:
```bash
python servers/mcp_server_search.py dev
```

- Run google MCP server only:
```bash
python servers/mcp_server_google.py dev
```

---

## Contributing & next steps

- Improve the perception module to provide richer tool hints.
- Add streaming updates to Telegram while the agent runs.
- Add tests for tool input sanitization (planner → tool call parsing).
- Replace local embedding service calls with a managed embedding API or a mocked test endpoint.

---

## License

MIT (add `LICENSE` file).
