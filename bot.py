import os
import logging
import uvicorn
from fastapi import FastAPI, Request
from telegram import Update
from telegram.ext import Application, ChatJoinRequestHandler, ContextTypes

# Setup logging
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s", level=logging.INFO
)
logger = logging.getLogger(__name__)

# Fetch essential variables from Render Environment Variables
BOT_TOKEN = os.environ.get("BOT_TOKEN")
RENDER_URL = os.environ.get("RENDER_EXTERNAL_URL") 

# Fallback default message if the environment variable is missing
DEFAULT_TEXT = "Thanks for your request to join! Please wait for admin review."

# Initialize FastAPI app
api_app = FastAPI()

# Initialize Telegram Application
ptb_app = Application.builder().token(BOT_TOKEN).build()

async def handle_join_request(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.chat_join_request.from_user

    # Dynamically pull the message from Render Environment Variables every time
    raw_message = os.environ.get("WELCOME_MESSAGE", DEFAULT_TEXT)

    # Decodes any literal \n strings into actual line breaks for Telegram
    welcome_text = raw_message.replace("\\n", "\n")

    try:
        # Sends strictly the text message without any inline buttons
        await context.bot.send_message(chat_id=user.id, text=welcome_text)
        logger.info(f"Successfully sent text DM to user {user.id}")
    except Exception as e:
        logger.error(f"Failed to DM user {user.id}: {e}")

# Register the join request handler
ptb_app.add_handler(ChatJoinRequestHandler(handle_join_request))

@api_app.post("/webhook")
async def telegram_webhook(request: Request):
    json_data = await request.json()
    update = Update.de_json(json_data, ptb_app.bot)
    async with ptb_app:
        await ptb_app.process_update(update)
    return {"status": "ok"}

@api_app.on_event("startup")
async def on_startup():
    webhook_url = f"{RENDER_URL}/webhook"
    logger.info(f"Setting webhook to: {webhook_url}")
    await ptb_app.initialize()
    await ptb_app.bot.set_webhook(url=webhook_url)

@api_app.on_event("shutdown")
async def on_shutdown():
    logger.info("Stopping webhook...")
    await ptb_app.bot.delete_webhook()
    await ptb_app.shutdown()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8000))
    uvicorn.run(api_app, host="0.0.0.0", port=port)
