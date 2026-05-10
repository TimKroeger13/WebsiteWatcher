"""Background scheduler that periodically checks all URLs and notifies users."""
import logging

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from telegram import Bot
from telegram.error import TelegramError

from .database import Database
from .monitor import WebsiteMonitor

logger = logging.getLogger(__name__)

NOTIFICATION_TEMPLATE = (
    "Hey!\n"
    "Seems like something changed here:\n"
    "{url}\n"
    "Have a look!"
)


class CheckScheduler:
    def __init__(
        self,
        bot: Bot,
        db: Database,
        monitor: WebsiteMonitor,
        interval_minutes: int,
    ):
        self.bot = bot
        self.db = db
        self.monitor = monitor
        self.interval_minutes = interval_minutes
        self.scheduler = AsyncIOScheduler()

    def start(self) -> None:
        self.scheduler.add_job(
            self._check_all,
            "interval",
            minutes=self.interval_minutes,
            id="check_all_urls",
            replace_existing=True,
        )
        self.scheduler.start()
        logger.info(
            "Scheduler started, checking every %d minutes", self.interval_minutes
        )

    def shutdown(self) -> None:
        if self.scheduler.running:
            self.scheduler.shutdown(wait=False)

    async def _check_all(self) -> None:
        rows = self.db.get_all_urls_for_check()
        logger.info("Checking %d URLs", len(rows))
        for url_id, telegram_id, url, last_hash in rows:
            new_hash = self.monitor.fetch_hash(url)
            if new_hash is None:
                # transient fetch failure: skip without updating, retry next cycle
                continue
            if last_hash is None:
                # First successful check for this URL: store baseline, do not notify.
                self.db.update_url_hash(url_id, new_hash)
                continue
            if new_hash != last_hash:
                self.db.update_url_hash(url_id, new_hash)
                try:
                    await self.bot.send_message(
                        chat_id=telegram_id,
                        text=NOTIFICATION_TEMPLATE.format(url=url),
                        disable_web_page_preview=False,
                    )
                except TelegramError as e:
                    logger.warning(
                        "Failed to notify telegram_id=%s: %s", telegram_id, e
                    )
