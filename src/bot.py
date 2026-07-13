"""Bot entry point: wires up handlers, database, monitor and scheduler."""
import logging

from telegram.ext import (
    Application,
    CommandHandler,
    ConversationHandler,
    MessageHandler,
    filters,
)

from . import config
from .database import Database
from .handlers import WAITING_FOR_DELETE_NUMBER, make_handlers
from .monitor import WebsiteMonitor
from .scheduler import CheckScheduler


def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    logger = logging.getLogger(__name__)

    db = Database(config.DATABASE_PATH)
    monitor = WebsiteMonitor(config.USER_AGENT, config.HTTP_TIMEOUT)
    handlers = make_handlers(db)

    app = Application.builder().token(config.TELEGRAM_BOT_TOKEN).build()

    # /deleteurl is multi-step: command → list → number reply
    delete_conv = ConversationHandler(
        entry_points=[CommandHandler("deleteurl", handlers["deleteurl_entry"])],
        states={
            WAITING_FOR_DELETE_NUMBER: [
                MessageHandler(
                    filters.TEXT & ~filters.COMMAND, handlers["deleteurl_choose"]
                ),
                CommandHandler("cancel", handlers["cancel"]),
            ],
        },
        fallbacks=[CommandHandler("cancel", handlers["cancel"])],
        # A user who abandons the conversation (sends another command instead
        # of a number) would otherwise be stuck: /deleteurl would no longer
        # match anything and fall through to the unknown-command handler.
        allow_reentry=True,
        conversation_timeout=120,
    )

    app.add_handler(CommandHandler("start", handlers["start"]))
    app.add_handler(CommandHandler("help", handlers["help"]))
    app.add_handler(CommandHandler("join", handlers["join"]))
    app.add_handler(CommandHandler("leave", handlers["leave"]))
    app.add_handler(CommandHandler("addurl", handlers["addurl"]))
    app.add_handler(CommandHandler("showurl", handlers["showurl"]))
    app.add_handler(delete_conv)
    # Catch-all for unknown commands - registered last so it doesn't shadow real ones.
    app.add_handler(MessageHandler(filters.COMMAND, handlers["unknown"]))

    scheduler = CheckScheduler(
        bot=app.bot,
        db=db,
        monitor=monitor,
        interval_minutes=config.CHECK_INTERVAL_MINUTES,
    )

    async def post_init(application):
        scheduler.start()

    async def post_shutdown(application):
        scheduler.shutdown()

    app.post_init = post_init
    app.post_shutdown = post_shutdown

    logger.info("Starting bot")
    app.run_polling(allowed_updates=["message"])


if __name__ == "__main__":
    main()
