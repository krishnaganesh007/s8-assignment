# # telegram_monitoring.py
# import os
# import asyncio
# from dotenv import load_dotenv

# load_dotenv()
# TOKEN = os.getenv("TELEGRAM_TOKEN")
# DEFAULT_RECIPIENT = os.getenv("DEFAULT_RECIPIENT_EMAIL")  # optional default recipient

# from telegram import Update
# from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes

# # Import orchestrator and extraction helpers from web_mcp_server
# from web_server import (
#     process_query,
#     extract_top_result_markdown,
#     chunk_text_to_cells,
#     SHEET_CELL_CHUNK,
# )

# async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
#     await update.message.reply_text("Hello! I am your bot. Send me a message in this format:\n\n<query>  OR  <query> | <recipient@example.com>\n\nI'll search, extract and send you a Google Sheet with results.")

# async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
#     user_message = update.message.text.strip()
#     chat_id = update.effective_chat.id

#     # 1) Acknowledge quickly
#     ack_msg = await update.message.reply_text("✅ Received — starting pre-check. I will update you here as I progress...")

#     # Determine recipient: prefer explicit "query | email", else DEFAULT_RECIPIENT
#     recipient = DEFAULT_RECIPIENT
#     query = user_message
#     if "|" in user_message:
#         parts = [p.strip() for p in user_message.split("|", 1)]
#         if len(parts) == 2 and "@" in parts[1]:
#             query, recipient = parts[0], parts[1]

#     if not recipient:
#         await update.message.reply_text(
#             "⚠️ No recipient email configured. Either set DEFAULT_RECIPIENT_EMAIL in .env "
#             "or send message as:\n\n<query> | <recipient@example.com>"
#         )
#         return

#     # 2) Pre-check extraction to inform user about extraction success and chunk count
#     try:
#         pre_msg = await update.message.reply_text("🔎 Running quick extraction pre-check (this is fast)...")
#         pre_check = await extract_top_result_markdown(query, which=1, max_results=5)
#         top_url = pre_check.get("top_url")
#         markdown = pre_check.get("markdown") or ""
#         if not top_url:
#             await update.message.reply_text("❌ I couldn't find any search results for your query.")
#             return

#         if not markdown:
#             # no markdown extracted
#             await update.message.reply_text(
#                 f"⚠️ Found top result: {top_url}\n"
#                 "But I couldn't extract readable content from that page using trafilatura.\n"
#                 "I'll still attempt to create a sheet with the search results and the page URL."
#             )
#         else:
#             # compute chunking info
#             chunks = chunk_text_to_cells(markdown, SHEET_CELL_CHUNK)
#             await update.message.reply_text(
#                 f"✅ Found top result: {top_url}\n"
#                 f"Extraction succeeded: approximately {len(markdown)} characters.\n"
#                 f"This will be split into {len(chunks)} sheet chunk(s) (≈{SHEET_CELL_CHUNK} chars per chunk)."
#             )
#     except Exception as e:
#         # Pre-check failure is non-fatal; proceed but inform user
#         await update.message.reply_text(f"⚠️ Pre-check failed with error: {repr(e)}\nI'll attempt the full pipeline anyway.")
    
#     # 3) Run the full pipeline (this may take a while)
#     processing_msg = await update.message.reply_text("🚀 Running full pipeline: search → extract → create sheet → send email...")
#     try:
#         result = await process_query(query, recipient, sheet_title=f"Results for: {query[:40]}")

#         if result.get("ok"):
#             sheet_url = result.get("sheet_url") or "No URL returned"
#             await update.message.reply_text(f"✅ Done! I've created the sheet and emailed it to {recipient}.\n\nSheet: {sheet_url}")
#         else:
#             await update.message.reply_text(f"❌ Pipeline failed: {result.get('message')}")
#     except Exception as e:
#         await update.message.reply_text(f"❌ Unexpected error while running pipeline: {repr(e)}")

# def main() -> None:
#     if not TOKEN:
#         raise RuntimeError("Missing TELEGRAM_TOKEN in environment. Add it to .env")

#     application = Application.builder().token(TOKEN).build()
#     application.add_handler(CommandHandler("start", start))
#     application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

#     print("Starting bot...")
#     application.run_polling()

# if __name__ == "__main__":
#     main()


# telegram_monitoring.py (updated async version)
import os
import asyncio
from dotenv import load_dotenv
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes

# load TELEGRAM_TOKEN from .env or environment
load_dotenv()
TOKEN = os.getenv("TELEGRAM_TOKEN")

# Import the run_agent function (assumes agent.py in same package / path)
# If agent.py is in a subpackage, adjust import accordingly
from agent import run_agent

# Optional: limit maximum run time per agent invocation (seconds)
AGENT_TIMEOUT = int(os.getenv("AGENT_TIMEOUT", "120"))  # 2 minutes default; tune as needed

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text('Hello! Send me an instruction (e.g., "Insert current f1 standings in a google sheets file and send the link to you@example.com").')

async def _call_agent_and_reply(chat_id: int, user_input: str, context: ContextTypes.DEFAULT_TYPE):
    """
    Helper that runs the agent and sends back the result.
    Runs in the bot's asyncio loop as a background task.
    """
    try:
        # Run agent with a timeout to avoid runaway tasks
        # If you want to stream intermediate progress, you'd need a different mechanism.
        final_text = await asyncio.wait_for(run_agent(user_input), timeout=AGENT_TIMEOUT)
        # Send final result back to user
        await context.bot.send_message(chat_id=chat_id, text=f"✅ Done. Agent response:\n\n{final_text}")
    except asyncio.TimeoutError:
        await context.bot.send_message(chat_id=chat_id, text="⚠️ Agent timed out. Try a shorter request or increase AGENT_TIMEOUT.")
    except Exception as e:
        # Log server-side and inform the user
        import traceback
        tb = traceback.format_exc()
        print("Agent invocation error:", tb)
        await context.bot.send_message(chat_id=chat_id, text=f"❌ Agent failed: {e}")

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user_message = update.message.text.strip()
    chat_id = update.effective_chat.id

    # 1) Acknowledge quickly
    ack_msg = await update.message.reply_text("Processing your request — I'll reply here when it's done. (This may take a little while.)")

    # 2) Launch background task to run the agent
    # We intentionally don't 'await' run_agent here so polling remains responsive.
    # Use create_task to schedule the job on the bot's loop.
    # Pass the context so the helper can send replies.
    context.application.create_task(_call_agent_and_reply(chat_id, user_message, context))

def main() -> None:
    application = Application.builder().token(TOKEN).build()
    application.add_handler(CommandHandler("start", start))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    application.run_polling()

if __name__ == '__main__':
    main()

