import os
import logging
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    ChatJoinRequestHandler,
    CallbackQueryHandler,
    ContextTypes
)

# Setup logging
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s", level=logging.INFO
)
logger = logging.getLogger(__name__)

# Fetch the core bot token from Render Environment Variables
BOT_TOKEN = os.environ.get("BOT_TOKEN")

# Default message if an admin hasn't set up a custom one yet
DEFAULT_MESSAGE = "Thanks for your request to join! Please click below to verify."

async def handle_join_request(update: Update, context: ContextTypes.DEFAULT_TYPE):
    join_request = update.chat_join_request
    user = join_request.from_user
    chat = join_request.chat  # The private channel

    welcome_text = DEFAULT_MESSAGE

    try:
        # Get the list of current channel administrators in real-time
        chat_administrators = await context.bot.get_chat_administrators(chat_id=chat.id)
        
        # Check if ANY of this channel's admins have a custom message saved in Render
        for admin_member in chat_administrators:
            admin_uid = admin_member.user.id
            
            # Look for an environment variable named: ADMIN_MESSAGE_USERID
            custom_env_msg = os.environ.get(f"ADMIN_MESSAGE_{admin_uid}")
            if custom_env_msg:
                welcome_text = custom_env_msg
                logger.info(f"Found custom message for admin {admin_uid}")
                break
    except Exception as e:
        logger.error(f"Could not fetch admins for channel {chat.id}: {e}")

    # Set up the verification button targeting this exact channel
    keyboard = [[InlineKeyboardButton("✅ Verify & Join Channel", callback_data=f"approve_{chat.id}_{user.id}")]]
    reply_markup = InlineKeyboardMarkup(keyboard)

    try:
        await context.bot.send_message(
            chat_id=user.id,
            text=welcome_text,
            reply_markup=reply_markup
        )
        logger.info(f"Successfully sent custom DM to {user.first_name}")
    except Exception as e:
        logger.error(f"Failed to DM user {user.id}: {e}")

async def handle_verification_click(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    data_parts = query.data.split("_")
    channel_id = int(data_parts[1])
    user_id = int(data_parts[2])

    try:
        await context.bot.approve_chat_join_request(chat_id=channel_id, user_id=user_id)
        await query.edit_message_text(text="🎉 **Success!** Your request has been approved. You can now access the channel!")
        logger.info(f"Approved user {user_id} into channel {channel_id}")
    except Exception as e:
        logger.error(f"Failed approval action: {e}")
        await query.edit_message_text(text="⚠️ Auto-approval failed. The bot might be missing admin rights.")

def main():
    if not BOT_TOKEN:
        logger.error("BOT_TOKEN environment variable is missing!")
        return

    # No local database needed; Render reads env variables cleanly
    app = Application.builder().token(BOT_TOKEN).build()

    app.add_handler(ChatJoinRequestHandler(handle_join_request))
    app.add_handler(CallbackQueryHandler(handle_verification_click, pattern="^approve_"))

    print("Multi-Admin Gatekeeper Bot is running on Render...")
    app.run_polling()

if __name__ == "__main__":
    main()
