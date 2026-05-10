"""Telegram command handlers."""
import logging
import re

from telegram import Update
from telegram.ext import ContextTypes, ConversationHandler

from .database import Database

logger = logging.getLogger(__name__)

URL_REGEX = re.compile(r"^https?://[^\s]+$", re.IGNORECASE)

# Conversation state for /deleteurl
WAITING_FOR_DELETE_NUMBER = 1

HELP_TEXT = (
    "Available commands:\n\n"
    "/help - Show this help message\n"
    "/join - Register and start monitoring\n"
    "/leave - Unregister and delete all your URLs\n"
    "/addurl <url> - Add a URL to your watch list\n"
    "/showurl - Show all URLs you are monitoring\n"
    "/deleteurl - Delete a URL from your list"
)

WELCOME_TEXT = (
    "Welcome! You are now registered.\n"
    "I will check your URLs every hour and notify you when something changes.\n\n"
    + HELP_TEXT
)

START_TEXT = (
    "Hi! I monitor websites for changes and notify you here when something updates.\n\n"
    "Send /join to register, then add websites with /addurl <url>.\n\n"
    + HELP_TEXT
)


def make_handlers(db: Database):
    """Builds command handlers bound to the given database."""

    async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
        await update.message.reply_text(HELP_TEXT)

    async def start_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
        # /start fires automatically when a user opens the bot for the first time.
        await update.message.reply_text(START_TEXT)

    async def join_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
        tid = update.effective_user.id
        added = db.add_user(tid)
        if added:
            await update.message.reply_text(WELCOME_TEXT)
        else:
            await update.message.reply_text(
                "You are already registered.\n\n" + HELP_TEXT
            )

    async def leave_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
        tid = update.effective_user.id
        if db.remove_user(tid):
            await update.message.reply_text(
                "You have been unregistered. All your saved URLs were deleted.\n"
                "Send /join anytime to come back."
            )
        else:
            await update.message.reply_text(
                "You are not registered. Send /join first."
            )

    async def addurl_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
        tid = update.effective_user.id
        if not db.user_exists(tid):
            await update.message.reply_text("Please /join first.")
            return
        if not context.args:
            await update.message.reply_text("Usage: /addurl <url>")
            return
        url = context.args[0].strip()
        if not URL_REGEX.match(url):
            await update.message.reply_text(
                "That does not look like a valid URL. "
                "It must start with http:// or https://"
            )
            return
        if db.add_url(tid, url):
            await update.message.reply_text(f"Added:\n{url}")
        else:
            await update.message.reply_text("This URL is already on your list.")

    async def showurl_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
        tid = update.effective_user.id
        if not db.user_exists(tid):
            await update.message.reply_text("Please /join first.")
            return
        urls = db.get_urls(tid)
        if not urls:
            await update.message.reply_text(
                "Your list is empty. Add one with /addurl <url>"
            )
            return
        lines = [f"{i + 1}. {url}" for i, (_, url) in enumerate(urls)]
        await update.message.reply_text("Your URLs:\n\n" + "\n".join(lines))

    async def deleteurl_entry(update: Update, context: ContextTypes.DEFAULT_TYPE):
        tid = update.effective_user.id
        if not db.user_exists(tid):
            await update.message.reply_text("Please /join first.")
            return ConversationHandler.END
        urls = db.get_urls(tid)
        if not urls:
            await update.message.reply_text(
                "Your list is empty. Nothing to delete."
            )
            return ConversationHandler.END
        lines = [f"{i + 1}. {url}" for i, (_, url) in enumerate(urls)]
        await update.message.reply_text(
            "Which URL do you want to delete?\n\n"
            + "\n".join(lines)
            + "\n\nReply with a number, or send /cancel to abort."
        )
        return WAITING_FOR_DELETE_NUMBER

    async def deleteurl_choose(update: Update, context: ContextTypes.DEFAULT_TYPE):
        tid = update.effective_user.id
        text = update.message.text.strip()
        try:
            n = int(text)
        except ValueError:
            await update.message.reply_text(
                "That is not a number. Send a number from the list, or /cancel."
            )
            return WAITING_FOR_DELETE_NUMBER
        deleted = db.delete_url_by_position(tid, n)
        if deleted:
            await update.message.reply_text(f"Deleted:\n{deleted}")
        else:
            await update.message.reply_text("Invalid number. Nothing deleted.")
        return ConversationHandler.END

    async def cancel_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
        await update.message.reply_text("Cancelled.")
        return ConversationHandler.END

    async def unknown_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
        await update.message.reply_text(
            "Unknown command. Send /help to see available commands."
        )

    return {
        "help": help_cmd,
        "start": start_cmd,
        "join": join_cmd,
        "leave": leave_cmd,
        "addurl": addurl_cmd,
        "showurl": showurl_cmd,
        "deleteurl_entry": deleteurl_entry,
        "deleteurl_choose": deleteurl_choose,
        "cancel": cancel_cmd,
        "unknown": unknown_cmd,
    }
