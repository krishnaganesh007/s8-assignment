from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes
import os
from dotenv import load_dotenv

load_dotenv()
TOKEN = os.getenv('TELEGRAM_TOKEN')

# This variable will store the last message sent to the bot
last_message = None

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text('Hello! I am your bot. Send me a message!')

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    global last_message  # allow access to modify the global variable
    user_message = update.message.text
    last_message = user_message  # store it

    # Echo back the message
    await update.message.reply_text(f"You said: {user_message}")
    print(f"Stored message: {last_message}")  # just to see in console

def main() -> None:
    application = Application.builder().token(TOKEN).build()
    application.add_handler(CommandHandler("start", start))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    application.run_polling()

if __name__ == '__main__':
    main()
