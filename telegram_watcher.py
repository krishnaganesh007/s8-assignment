# # telegram_monitoring.py
# import os
# import asyncio
# from dotenv import load_dotenv

# load_dotenv()
# TOKEN = os.getenv("TELEGRAM_TOKEN")
# DEFAULT_RECIPIENT = os.getenv("DEFAULT_RECIPIENT_EMAIL")  # set this in .env if you want a default

# # python-telegram-bot v20+ imports
# from telegram import Update
# from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes

# # We'll import process_query from web_mcp_server
# from web_server import process_query

# async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
#     await update.message.reply_text("Hello! I am your bot. Send me a message!")

# async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
#     user_message = update.message.text.strip()
#     chat_id = update.effective_chat.id

#     # 1) Acknowledge quickly
#     ack = await update.message.reply_text("Processing your request... (this may take a little while)")

#     # Decide recipient email: either the env DEFAULT_RECIPIENT or user passes "query | email"
#     recipient = DEFAULT_RECIPIENT
#     query = user_message
#     # allow simple "query | email" style input
#     if "|" in user_message:
#         parts = [p.strip() for p in user_message.split("|", 1)]
#         if len(parts) == 2 and "@" in parts[1]:
#             query, recipient = parts[0], parts[1]

#     if not recipient:
#         # tell user to set recipient (can't proceed)
#         await update.message.reply_text("No recipient email configured. Send message as: <query> | <recipient@example.com> or set DEFAULT_RECIPIENT_EMAIL in .env")
#         return

#     try:
#         # call orchestrator (this may block for many seconds; runs inside async)
#         result = await process_query(query, recipient, sheet_title=f"Results for: {query[:40]}")

#         if result.get("ok"):
#             sheet_url = result.get("sheet_url") or "No URL"
#             await update.message.reply_text(f"✅ Done! Sheet created: {sheet_url}")
#         else:
#             await update.message.reply_text(f"❌ Failed: {result.get('message')}")
#     except Exception as e:
#         await update.message.reply_text(f"❌ Unexpected error: {repr(e)}")

# def main() -> None:
#     if not TOKEN:
#         raise RuntimeError("Missing TELEGRAM_TOKEN in environment")

#     application = Application.builder().token(TOKEN).build()
#     application.add_handler(CommandHandler("start", start))
#     application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

#     print("Starting bot...")
#     application.run_polling()

# if __name__ == "__main__":
#     main()


# telegram_monitoring.py
import os
import asyncio
from dotenv import load_dotenv

load_dotenv()
TOKEN = os.getenv("TELEGRAM_TOKEN")
DEFAULT_RECIPIENT = os.getenv("DEFAULT_RECIPIENT_EMAIL")  # optional default recipient

from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes

# Import orchestrator and extraction helpers from web_mcp_server
from web_server import (
    process_query,
    extract_top_result_markdown,
    chunk_text_to_cells,
    SHEET_CELL_CHUNK,
)

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text("Hello! I am your bot. Send me a message in this format:\n\n<query>  OR  <query> | <recipient@example.com>\n\nI'll search, extract and send you a Google Sheet with results.")

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user_message = update.message.text.strip()
    chat_id = update.effective_chat.id

    # 1) Acknowledge quickly
    ack_msg = await update.message.reply_text("✅ Received — starting pre-check. I will update you here as I progress...")

    # Determine recipient: prefer explicit "query | email", else DEFAULT_RECIPIENT
    recipient = DEFAULT_RECIPIENT
    query = user_message
    if "|" in user_message:
        parts = [p.strip() for p in user_message.split("|", 1)]
        if len(parts) == 2 and "@" in parts[1]:
            query, recipient = parts[0], parts[1]

    if not recipient:
        await update.message.reply_text(
            "⚠️ No recipient email configured. Either set DEFAULT_RECIPIENT_EMAIL in .env "
            "or send message as:\n\n<query> | <recipient@example.com>"
        )
        return

    # 2) Pre-check extraction to inform user about extraction success and chunk count
    try:
        pre_msg = await update.message.reply_text("🔎 Running quick extraction pre-check (this is fast)...")
        pre_check = await extract_top_result_markdown(query, which=1, max_results=5)
        top_url = pre_check.get("top_url")
        markdown = pre_check.get("markdown") or ""
        if not top_url:
            await update.message.reply_text("❌ I couldn't find any search results for your query.")
            return

        if not markdown:
            # no markdown extracted
            await update.message.reply_text(
                f"⚠️ Found top result: {top_url}\n"
                "But I couldn't extract readable content from that page using trafilatura.\n"
                "I'll still attempt to create a sheet with the search results and the page URL."
            )
        else:
            # compute chunking info
            chunks = chunk_text_to_cells(markdown, SHEET_CELL_CHUNK)
            await update.message.reply_text(
                f"✅ Found top result: {top_url}\n"
                f"Extraction succeeded: approximately {len(markdown)} characters.\n"
                f"This will be split into {len(chunks)} sheet chunk(s) (≈{SHEET_CELL_CHUNK} chars per chunk)."
            )
    except Exception as e:
        # Pre-check failure is non-fatal; proceed but inform user
        await update.message.reply_text(f"⚠️ Pre-check failed with error: {repr(e)}\nI'll attempt the full pipeline anyway.")
    
    # 3) Run the full pipeline (this may take a while)
    processing_msg = await update.message.reply_text("🚀 Running full pipeline: search → extract → create sheet → send email...")
    try:
        result = await process_query(query, recipient, sheet_title=f"Results for: {query[:40]}")

        if result.get("ok"):
            sheet_url = result.get("sheet_url") or "No URL returned"
            await update.message.reply_text(f"✅ Done! I've created the sheet and emailed it to {recipient}.\n\nSheet: {sheet_url}")
        else:
            await update.message.reply_text(f"❌ Pipeline failed: {result.get('message')}")
    except Exception as e:
        await update.message.reply_text(f"❌ Unexpected error while running pipeline: {repr(e)}")

def main() -> None:
    if not TOKEN:
        raise RuntimeError("Missing TELEGRAM_TOKEN in environment. Add it to .env")

    application = Application.builder().token(TOKEN).build()
    application.add_handler(CommandHandler("start", start))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

    print("Starting bot...")
    application.run_polling()

if __name__ == "__main__":
    main()
