import os
import logging
import uvicorn
from fastapi import FastAPI, Request
from telegram import Update, Bot
from telegram.ext import Application, ChatJoinRequestHandler, ContextTypes

# Setup logging
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s", level=logging.INFO
)
logger = logging.getLogger(__name__)

# Fetch variables from Render Environment Variables
BOT_TOKEN = os.environ.get("BOT_TOKEN")
RENDER_URL = os.environ.get("RENDER_EXTERNAL_URL") # Render provides this automatically!
DEFAULT_MESSAGE = "Thanks for your request to join! Please wait for admin review."

# Initialize FastAPI app for Render to connect to
api_app = FastAPI()

# Initialize Telegram Application (but don't use app.run_polling)
ptb_app = Application.builder().token(BOT_TOKEN).build()

async def handle_join_request(update: Update, context: ContextTypes.DEFAULT_TYPE):
    join_request = update.chat_join_request
    user = join_request.from_user
    chat = join_request.chat

    raw_welcome_text = DEFAULT_MESSAGE
    try:
        chat_administrators = await context.bot.get_chat_administrators(chat_id=chat.id)
        for admin_member in chat_administrators:
            admin_uid = admin_member.user.id
            custom_env_msg = os.environ.get(f"ADMIN_MESSAGE_{admin_uid}")
            if custom_env_msg:
                raw_welcome_text = custom_env_msg
                break
    except Exception as e:
        logger.error(f"Could not fetch admins for channel {chat.id}: {e}")

    # Decodes any literal \n strings into actual line breaks for Telegram
    welcome_text = raw_welcome_text.replace("\\n", "\n")

    try:
        # Sends strictly the message text without any inline buttons
        await context.bot.send_message(chat_id=user.id, text=welcome_text)
        logger.info(f"Successfully sent text DM to user {user.id}")
    except Exception as e:
        logger.error(f"Failed to DM user {user.id}: {e}")

# Register only the join request handler to our PTB Application
ptb_app.add_handler(ChatJoinRequestHandler(handle_join_request))

# FastAPI endpoint where Telegram will send our join requests
@api_app.post("/webhook")
async def telegram_webhook(request: Request):
    json_data = await request.json()
    update = Update.de_json(json_data, ptb_app.bot)
    
    # Process the update through our telegram handlers asynchronously
    async with ptb_app:
        await ptb_app.process_update(update)
    return {"status": "ok"}

# Startup event: Tell Telegram where to send incoming updates
@api_app.on_event("startup")
async def on_startup():
    webhook_url = f"{RENDER_URL}/webhook"
    logger.info(f"Setting webhook to: {webhook_url}")
    
    # Initialize the underlying framework manually
    await ptb_app.initialize()
    await ptb_app.bot.set_webhook(url=webhook_url)

# Shutdown event: Clean up connections
@api_app.on_event("shutdown")
async def on_shutdown():
    logger.info("Stopping webhook...")
    await ptb_app.bot.delete_webhook()
    await ptb_app.shutdown()

if __name__ == "__main__":
    # Read the PORT environment variable provided by Render automatically (defaults to 8000)
    port = int(os.environ.get("PORT", 8000))
    uvicorn.run(api_app, host="0.0.0.0", port=port)
